"""Main pipeline for FAQ generation: question generation, clustering, and RAG answering."""

import asyncio
import json
import logging
import re
from typing import List, Dict, Any, Optional
from datetime import datetime
import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics.pairwise import cosine_similarity
from langchain_google_genai import ChatGoogleGenerativeAI

from app.schemas import (
    IngestSpec, ChunkMeta, QuestionCandidate, FAQItem, FAQPackage, Style
)
from app.config import get_settings
from app.vector import get_vector_store
from app.prompts import (
    QUESTION_GENERATION_FEW_SHOT, ANSWER_GENERATION_WITH_STYLE,
    QUALITY_VALIDATION_PROMPT, QUESTION_TYPE_CLASSIFICATION
)
from app.utils import api_rate_limiter, truncate_text
from app.cache import response_cache

logger = logging.getLogger(__name__)
settings = get_settings()


class FAQPipeline:
    """Main pipeline for FAQ generation."""
    
    def __init__(self):
        """Initialize pipeline."""
        self.llm = ChatGoogleGenerativeAI(
            model=settings.gemini_model,
            temperature=settings.gemini_temperature,
            max_output_tokens=settings.gemini_max_tokens,
            google_api_key=settings.google_api_key
        )
        self.vector_store = get_vector_store()
    
    async def generate_questions(
        self,
        chunks: List[ChunkMeta],
        max_candidates: int = 40
    ) -> List[QuestionCandidate]:
        """
        Generate candidate questions from chunks.
        
        Args:
            chunks: List of chunks to generate questions from
            max_candidates: Maximum number of candidates
            
        Returns:
            List of QuestionCandidate objects
        """
        logger.info(f"Generating questions from {len(chunks)} chunks")
        
        # Group chunks by source for better question generation
        source_groups: Dict[str, List[ChunkMeta]] = {}
        for chunk in chunks:
            source = chunk.source
            if source not in source_groups:
                source_groups[source] = []
            source_groups[source].append(chunk)
        
        all_candidates: List[QuestionCandidate] = []
        
        # Generate questions for each source
        tasks = []
        for source, source_chunks in list(source_groups.items())[:settings.max_pages]:
            # Combine first few chunks from source
            combined_text = "\n\n".join([
                chunk.text for chunk in source_chunks[:3]
            ])
            if len(combined_text) > 4000:
                combined_text = combined_text[:4000]
            
            tasks.append(self._generate_questions_for_content(combined_text, source_chunks))
        
        # Generate questions in parallel
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for result in results:
            if isinstance(result, Exception):
                logger.error(f"Error generating questions: {result}")
            elif isinstance(result, list):
                all_candidates.extend(result)
        
        # Score and filter candidates
        scored_candidates = await self._score_candidates(all_candidates)
        
        # Sort by score and limit
        scored_candidates.sort(key=lambda x: x.score, reverse=True)
        final_candidates = scored_candidates[:max_candidates]
        
        logger.info(f"Generated {len(final_candidates)} candidate questions")
        return final_candidates
    
    async def _generate_questions_for_content(
        self,
        content: str,
        source_chunks: List[ChunkMeta]
    ) -> List[QuestionCandidate]:
        """Generate questions for a specific content block."""
        try:
            await api_rate_limiter.acquire()
            
            prompt = QUESTION_GENERATION_FEW_SHOT.format(content=content)
            
            # Check cache
            cached = response_cache.get(prompt, settings.gemini_model)
            if cached:
                response_text = cached
            else:
                try:
                    response = await asyncio.to_thread(
                        self.llm.invoke, prompt
                    )
                    response_text = response.content
                    response_cache.set(prompt, response_text, settings.gemini_model)
                except Exception as e:
                    # Handle Google API specific errors
                    error_str = str(e).lower()
                    if "quota" in error_str or "rate limit" in error_str:
                        logger.error(f"Google API rate limit/quota exceeded: {e}")
                        raise
                    elif "invalid" in error_str or "authentication" in error_str:
                        logger.error(f"Google API authentication error: {e}")
                        raise
                    elif "safety" in error_str or "blocked" in error_str:
                        logger.warning(f"Content blocked by safety filters: {e}")
                        # Return empty list instead of failing
                        return []
                    else:
                        logger.error(f"Google API error: {e}")
                        raise
            
            # Parse JSON array
            questions = self._parse_question_json(response_text)
            
            # Create candidates
            candidates = []
            source_ids = [chunk.id for chunk in source_chunks]
            
            for q in questions:
                # Classify question type
                q_type = await self._classify_question_type(q)
                
                candidates.append(QuestionCandidate(
                    text=q,
                    score=0.5,  # Will be rescored later
                    source_ids=source_ids,
                    question_type=q_type
                ))
            
            return candidates
        
        except Exception as e:
            logger.error(f"Error generating questions: {e}")
            return []
    
    def _parse_question_json(self, text: str) -> List[str]:
        """Parse JSON array of questions from LLM response."""
        try:
            # Try to extract JSON array
            json_match = re.search(r'\[.*\]', text, re.DOTALL)
            if json_match:
                questions = json.loads(json_match.group())
                if isinstance(questions, list):
                    return [str(q).strip() for q in questions if q]
        except Exception:
            pass
        
        # Fallback: extract lines that look like questions
        questions = []
        for line in text.split('\n'):
            line = line.strip()
            if line and ('?' in line or line.startswith(('How', 'What', 'Why', 'When', 'Where', 'Can', 'Is', 'Does'))):
                # Clean up
                line = re.sub(r'^[\d\-\*\s"]+', '', line)
                line = line.strip('"\'')
                if line and len(line) > 10:
                    questions.append(line)
        
        return questions[:5]  # Limit to 5
    
    async def _classify_question_type(self, question: str) -> str:
        """Classify question type."""
        try:
            prompt = QUESTION_TYPE_CLASSIFICATION.format(question=question)
            await api_rate_limiter.acquire()
            
            response = await asyncio.to_thread(self.llm.invoke, prompt)
            q_type = response.content.strip().lower()
            
            valid_types = ["how-to", "what-is", "troubleshooting", "comparison", "other"]
            if q_type in valid_types:
                return q_type
            return "other"
        except Exception:
            return "other"
    
    async def _score_candidates(
        self,
        candidates: List[QuestionCandidate]
    ) -> List[QuestionCandidate]:
        """Score candidate questions for quality."""
        scored = []
        
        # Get embeddings for all questions using batch processing (optimized)
        question_texts = [c.text for c in candidates]
        embeddings_list = await self.vector_store.get_embeddings_batch_async(question_texts)
        embeddings = np.array(embeddings_list)
        
        # Score each candidate
        for i, candidate in enumerate(candidates):
            score = 0.0
            
            # Novelty: distance to other questions
            if len(embeddings) > 1:
                similarities = cosine_similarity(
                    [embeddings[i]], embeddings
                )[0]
                # Remove self-similarity
                similarities = np.delete(similarities, i)
                avg_similarity = np.mean(similarities)
                novelty = 1.0 - avg_similarity
                score += novelty * 0.4
                candidate.novelty_score = float(novelty)
            
            # Specificity: avoid generic questions
            generic_patterns = [
                r'^what is\s+\w+\?$',
                r'^what are\s+\w+\?$',
                r'^tell me about',
            ]
            is_generic = any(re.match(p, candidate.text.lower()) for p in generic_patterns)
            if not is_generic:
                score += 0.3
            
            # Question type bonus
            if candidate.question_type in ["how-to", "troubleshooting"]:
                score += 0.2
            
            # Length check (good questions are 10-100 chars)
            q_len = len(candidate.text)
            if 10 <= q_len <= 100:
                score += 0.1
            
            candidate.score = min(score, 1.0)
            scored.append(candidate)
        
        return scored
    
    async def cluster_questions(
        self,
        candidates: List[QuestionCandidate],
        max_faqs: int
    ) -> List[QuestionCandidate]:
        """
        Cluster and deduplicate questions.
        
        Args:
            candidates: List of candidate questions
            max_faqs: Maximum number of final questions
            
        Returns:
            List of deduplicated, clustered questions
        """
        if not settings.enable_clustering or len(candidates) <= max_faqs:
            # Simple deduplication
            return await self._deduplicate_questions(candidates, max_faqs)
        
        logger.info(f"Clustering {len(candidates)} candidates into {max_faqs} FAQs")
        
        # Get embeddings using batch processing (optimized)
        candidate_texts = [c.text for c in candidates]
        embeddings_list = await self.vector_store.get_embeddings_batch_async(candidate_texts)
        embeddings = np.array(embeddings_list)
        
        # Determine optimal k
        k = min(max_faqs, len(candidates) // 2, len(candidates))
        if k < 2:
            return await self._deduplicate_questions(candidates, max_faqs)
        
        # KMeans clustering
        kmeans = KMeans(n_clusters=k, random_state=42, n_init=10)
        cluster_labels = kmeans.fit_predict(embeddings)
        
        # Select medoid (closest to centroid) for each cluster
        selected: List[QuestionCandidate] = []
        for cluster_id in range(k):
            cluster_indices = np.where(cluster_labels == cluster_id)[0]
            if len(cluster_indices) == 0:
                continue
            
            cluster_embeddings = embeddings[cluster_indices]
            centroid = kmeans.cluster_centers_[cluster_id]
            
            # Find closest to centroid
            distances = cosine_similarity([centroid], cluster_embeddings)[0]
            medoid_idx = cluster_indices[np.argmax(distances)]
            selected.append(candidates[medoid_idx])
        
        # Final deduplication
        final = await self._deduplicate_questions(selected, max_faqs)
        
        logger.info(f"Selected {len(final)} questions after clustering")
        return final
    
    async def _deduplicate_questions(
        self,
        candidates: List[QuestionCandidate],
        max_faqs: int
    ) -> List[QuestionCandidate]:
        """Remove duplicate questions using cosine similarity."""
        if len(candidates) <= max_faqs:
            return candidates
        
        # Get embeddings using batch processing (optimized)
        candidate_texts = [c.text for c in candidates]
        embeddings_list = await self.vector_store.get_embeddings_batch_async(candidate_texts)
        embeddings = np.array(embeddings_list)
        
        # Remove duplicates
        selected: List[QuestionCandidate] = []
        used_indices = set()
        similarity_threshold = 0.92
        
        for i, candidate in enumerate(candidates):
            if i in used_indices:
                continue
            
            selected.append(candidate)
            used_indices.add(i)
            
            if len(selected) >= max_faqs:
                break
            
            # Mark similar questions as used
            similarities = cosine_similarity([embeddings[i]], embeddings)[0]
            for j, sim in enumerate(similarities):
                if j != i and j not in used_indices and sim > similarity_threshold:
                    used_indices.add(j)
        
        return selected[:max_faqs]
    
    async def generate_answers(
        self,
        questions: List[QuestionCandidate],
        style: Style
    ) -> List[FAQItem]:
        """
        Generate answers for questions using RAG.
        
        Args:
            questions: List of questions to answer
            style: Answer style
            
        Returns:
            List of FAQItem objects
        """
        logger.info(f"Generating answers for {len(questions)} questions")
        
        # Generate answers in parallel
        tasks = [self._answer_question(q, style) for q in questions]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        faqs = []
        for result in results:
            if isinstance(result, Exception):
                logger.error(f"Error generating answer: {result}")
            elif isinstance(result, FAQItem):
                faqs.append(result)
        
        # Filter low confidence
        faqs = [f for f in faqs if f.confidence >= 0.4]
        
        logger.info(f"Generated {len(faqs)} FAQs")
        return faqs
    
    async def _answer_question(
        self,
        question: QuestionCandidate,
        style: Style
    ) -> FAQItem:
        """Generate answer for a single question."""
        try:
            # Retrieve relevant chunks
            results = self.vector_store.retrieve(question.text, k=settings.retrieval_k)
            
            if not results:
                return FAQItem(
                    question=question.text,
                    answer_md="We don't have enough information to answer this question confidently.",
                    citations=[],
                    sources=[],
                    confidence=0.0,
                    question_type=question.question_type
                )
            
            # Build context with citations
            context_parts = []
            citations = []
            sources = []
            
            for i, result in enumerate(results):
                source = result.get("source", "Unknown")
                text = result.get("text", "")
                chunk_id = result.get("chunk_id", "")
                
                context_parts.append(f"[{i+1}] {source}\n{text}")
                citations.append(source)
                sources.append(chunk_id)
            
            context = "\n\n".join(context_parts)
            
            # Generate answer
            await api_rate_limiter.acquire()
            
            prompt = ANSWER_GENERATION_WITH_STYLE.format(
                question=question.text,
                context=context,
                style=style.value
            )
            
            # Check cache
            cached = response_cache.get(prompt, settings.gemini_model)
            if cached:
                answer = cached
            else:
                try:
                    response = await asyncio.to_thread(self.llm.invoke, prompt)
                    answer = response.content
                    response_cache.set(prompt, answer, settings.gemini_model)
                except Exception as e:
                    # Handle Google API specific errors
                    error_str = str(e).lower()
                    if "quota" in error_str or "rate limit" in error_str:
                        logger.error(f"Google API rate limit/quota exceeded: {e}")
                        raise
                    elif "invalid" in error_str or "authentication" in error_str:
                        logger.error(f"Google API authentication error: {e}")
                        raise
                    elif "safety" in error_str or "blocked" in error_str:
                        logger.warning(f"Content blocked by safety filters: {e}")
                        answer = "I cannot generate an answer due to content safety restrictions."
                    else:
                        logger.error(f"Google API error: {e}")
                        raise
            
            # Extract citations from answer
            citation_markers = re.findall(r'\[(\d+)\]', answer)
            used_citations = [citations[int(m)-1] for m in citation_markers if int(m) <= len(citations)]
            
            # Calculate confidence
            confidence = self._calculate_confidence(answer, results, question)
            
            # Validate and truncate answer
            answer = truncate_text(answer, max_length=1200)
            
            return FAQItem(
                question=question.text,
                answer_md=answer,
                citations=used_citations if used_citations else citations[:2],
                sources=sources,
                confidence=confidence,
                question_type=question.question_type
            )
        
        except Exception as e:
            logger.error(f"Error answering question {question.text}: {e}")
            return FAQItem(
                question=question.text,
                answer_md="An error occurred while generating the answer.",
                citations=[],
                sources=[],
                confidence=0.0,
                question_type=question.question_type
            )
    
    def _calculate_confidence(
        self,
        answer: str,
        retrieved_results: List[Dict],
        question: QuestionCandidate
    ) -> float:
        """Calculate confidence score for an answer."""
        confidence = 0.5  # Base confidence
        
        # Check if answer indicates insufficient info
        if "don't have enough information" in answer.lower() or "insufficient" in answer.lower():
            return 0.3
        
        # Relevance: check if answer mentions question keywords
        q_words = set(question.text.lower().split())
        a_words = set(answer.lower().split())
        overlap = len(q_words & a_words) / max(len(q_words), 1)
        confidence += overlap * 0.2
        
        # Retrieval quality: average similarity score
        if retrieved_results:
            avg_score = np.mean([r.get("score", 0.5) for r in retrieved_results])
            confidence += avg_score * 0.2
        
        # Answer completeness: length check
        if 100 <= len(answer) <= 800:
            confidence += 0.1
        
        return min(confidence, 1.0)
    
    async def run_pipeline(
        self,
        spec: IngestSpec,
        chunks: List[ChunkMeta]
    ) -> FAQPackage:
        """
        Run the complete FAQ generation pipeline.
        
        Args:
            spec: Ingestion specification
            chunks: Processed chunks
            
        Returns:
            FAQPackage with generated FAQs
        """
        start_time = datetime.now()
        build_notes = []
        
        try:
            # Step 1: Add chunks to vector store
            logger.info("Step 1: Adding chunks to vector store")
            await self.vector_store.upsert_chunks(chunks)
            build_notes.append(f"Indexed {len(chunks)} chunks")
            
            # Step 2: Generate candidate questions
            logger.info("Step 2: Generating candidate questions")
            candidates = await self.generate_questions(chunks, max_candidates=40)
            build_notes.append(f"Generated {len(candidates)} candidate questions")
            
            # Step 3: Cluster and deduplicate
            logger.info("Step 3: Clustering questions")
            final_questions = await self.cluster_questions(candidates, spec.max_faqs)
            build_notes.append(f"Selected {len(final_questions)} questions after clustering")
            
            # Step 4: Generate answers
            logger.info("Step 4: Generating answers")
            faqs = await self.generate_answers(final_questions, spec.style)
            build_notes.append(f"Generated {len(faqs)} FAQs")
            
            # Calculate build time
            build_time = (datetime.now() - start_time).total_seconds()
            
            package = FAQPackage(
                faqs=faqs,
                total_sources=len(set(chunk.source for chunk in chunks)),
                build_notes="; ".join(build_notes),
                style=spec.style,
                build_time_seconds=build_time
            )
            
            logger.info(f"Pipeline completed in {build_time:.2f}s")
            return package
        
        except Exception as e:
            logger.error(f"Pipeline error: {e}")
            raise

