"""LLM prompt templates for FAQ generation."""

SYSTEM_PROMPT = """You are an information architect specializing in creating precise, helpful FAQs from documentation and web content. 

Your responsibilities:
- Generate questions that real users would ask
- Provide accurate answers based only on the provided context
- Include inline citation markers [1], [2], etc. that map to source URLs
- Use clear, concise language appropriate for the target audience
- If information is insufficient, clearly state that
- Maintain factual accuracy and avoid speculation

Output format: Markdown with inline citations."""


QUESTION_GENERATION_PROMPT = """Given the following document content, propose 3-5 unique, user-centric questions that a site visitor would likely ask.

Guidelines:
- Avoid generic questions like "What is X?" unless X is a core concept
- Focus on actionable, specific questions
- Consider different user personas (beginners, advanced users, troubleshooters)
- Questions should be answerable from the provided content
- Avoid duplicates or near-duplicates

Content:
{content}

Output a JSON array of question strings. Example format:
["How do I configure X?", "What are the requirements for Y?", "How can I troubleshoot Z?"]

Questions:"""


QUESTION_GENERATION_FEW_SHOT = """Given document content, propose 3-5 unique, user-centric questions.

Examples:
Content: "Our API requires authentication via API keys. Keys can be generated in the dashboard under Settings > API Keys."
Questions: ["How do I get an API key?", "Where can I generate API keys?", "What authentication method does the API use?"]

Content: "The system supports batch processing of up to 1000 items. Processing time varies from 5-30 minutes depending on item complexity."
Questions: ["What is the maximum batch size?", "How long does batch processing take?", "What affects processing time?"]

Now generate questions for this content:
{content}

Output a JSON array of question strings:"""


ANSWER_GENERATION_PROMPT = """Answer the following question using ONLY the provided context. 

Question: {question}

Context (with source citations):
{context}

Instructions:
1. Provide a crisp, helpful answer in Markdown format
2. Include 1-2 inline citation markers like [1] or [2] that reference the source numbers above
3. If the context is insufficient to answer confidently, write: "We don't have enough information to answer this question confidently."
4. Keep the answer concise but complete (aim for 2-4 sentences)
5. Use bullet points or numbered lists if helpful
6. Do not make up information not present in the context

Answer:"""


ANSWER_GENERATION_WITH_STYLE = """Answer the following question using ONLY the provided context, in a {style} style.

Question: {question}

Context (with source citations):
{context}

Style guidelines:
- concise: Brief, direct, no fluff
- friendly: Warm, approachable, conversational
- technical: Precise terminology, detailed explanations

Instructions:
1. Provide the answer in Markdown format with {style} tone
2. Include 1-2 inline citation markers like [1] or [2]
3. If context is insufficient, state: "We don't have enough information to answer this question confidently."
4. Maintain factual accuracy regardless of style

Answer:"""


STYLE_ADAPTATION_PROMPT = """Rephrase the following answer in a {style} style while preserving all facts and citations.

Original answer:
{answer}

Style: {style}

Guidelines:
- concise: Brief, direct, no fluff
- friendly: Warm, approachable, conversational  
- technical: Precise terminology, detailed explanations

Rephrased answer (preserve citations [1], [2], etc.):"""


QUALITY_VALIDATION_PROMPT = """Evaluate the quality of this FAQ answer:

Question: {question}
Answer: {answer}
Context used: {context_summary}

Rate the answer on:
1. Relevance (0-1): Does it answer the question?
2. Completeness (0-1): Is the answer complete?
3. Citation quality (0-1): Are citations appropriate?

Output JSON: {{"relevance": 0.0-1.0, "completeness": 0.0-1.0, "citation_quality": 0.0-1.0}}"""


QUESTION_TYPE_CLASSIFICATION = """Classify this question into one of these types:
- how-to: Step-by-step instructions
- what-is: Definition or explanation
- troubleshooting: Problem-solving
- comparison: Comparing options
- other: Other types

Question: {question}

Output just the type (e.g., "how-to"):"""

