"""Export modules for Markdown, HTML, JSON, and CSV formats."""

import csv
import json
import logging
from pathlib import Path
from typing import List
from datetime import datetime

from app.schemas import FAQPackage, FAQItem

logger = logging.getLogger(__name__)


def export_markdown(package: FAQPackage, output_path: str = None) -> str:
    """
    Export FAQs to Markdown format.
    
    Args:
        package: FAQPackage to export
        output_path: Optional output file path
        
    Returns:
        Markdown content string
    """
    lines = [
        "# Frequently Asked Questions",
        "",
        f"*Generated on {package.generated_at.strftime('%Y-%m-%d %H:%M:%S')}*",
        f"*Total FAQs: {package.faq_count} | Sources: {package.total_sources}*",
        "",
        "---",
        ""
    ]
    
    for i, faq in enumerate(package.faqs, 1):
        lines.append(f"## {i}. {faq.question}")
        lines.append("")
        lines.append(faq.answer_md)
        lines.append("")
        
        if faq.citations:
            lines.append("**Sources:**")
            for j, citation in enumerate(faq.citations, 1):
                lines.append(f"- [{j}] {citation}")
            lines.append("")
        
        lines.append("---")
        lines.append("")
    
    # Add footer
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append(f"*Average confidence: {package.average_confidence:.2%}*")
    if package.build_notes:
        lines.append(f"*Build notes: {package.build_notes}*")
    
    content = "\n".join(lines)
    
    if output_path:
        Path(output_path).write_text(content, encoding="utf-8")
        logger.info(f"Exported Markdown to {output_path}")
    
    return content


def export_html(package: FAQPackage, output_path: str = None, include_css: bool = True) -> str:
    """
    Export FAQs to HTML format with accordion widget.
    
    Args:
        package: FAQPackage to export
        output_path: Optional output file path
        include_css: Whether to include inline CSS
        
    Returns:
        HTML content string
    """
    css = """
    <style>
        .ai-faq-container {
            max-width: 800px;
            margin: 0 auto;
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
            line-height: 1.6;
            color: #333;
        }
        .ai-faq-header {
            text-align: center;
            margin-bottom: 2rem;
            padding-bottom: 1rem;
            border-bottom: 2px solid #e0e0e0;
        }
        .ai-faq-header h1 {
            margin: 0 0 0.5rem 0;
            color: #2c3e50;
        }
        .ai-faq-header p {
            margin: 0.25rem 0;
            color: #7f8c8d;
            font-size: 0.9rem;
        }
        .ai-faq-item {
            margin-bottom: 1rem;
            border: 1px solid #e0e0e0;
            border-radius: 8px;
            overflow: hidden;
            background: #fff;
            transition: box-shadow 0.2s;
        }
        .ai-faq-item:hover {
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }
        .ai-faq-item details {
            cursor: pointer;
        }
        .ai-faq-item summary {
            padding: 1rem 1.5rem;
            font-weight: 600;
            font-size: 1.1rem;
            color: #2c3e50;
            background: #f8f9fa;
            list-style: none;
            position: relative;
        }
        .ai-faq-item summary::-webkit-details-marker {
            display: none;
        }
        .ai-faq-item summary::after {
            content: '+';
            position: absolute;
            right: 1.5rem;
            font-size: 1.5rem;
            font-weight: 300;
            color: #7f8c8d;
            transition: transform 0.2s;
        }
        .ai-faq-item details[open] summary::after {
            content: '−';
        }
        .ai-faq-item details[open] summary {
            border-bottom: 1px solid #e0e0e0;
        }
        .ai-faq-answer {
            padding: 1.5rem;
            color: #555;
        }
        .ai-faq-answer p {
            margin: 0 0 1rem 0;
        }
        .ai-faq-answer ul, .ai-faq-answer ol {
            margin: 0 0 1rem 1.5rem;
        }
        .ai-faq-citations {
            margin-top: 1rem;
            padding-top: 1rem;
            border-top: 1px solid #e0e0e0;
            font-size: 0.9rem;
        }
        .ai-faq-citations strong {
            color: #7f8c8d;
        }
        .ai-faq-citations a {
            color: #3498db;
            text-decoration: none;
        }
        .ai-faq-citations a:hover {
            text-decoration: underline;
        }
        .ai-faq-footer {
            margin-top: 2rem;
            padding-top: 1rem;
            border-top: 2px solid #e0e0e0;
            text-align: center;
            color: #7f8c8d;
            font-size: 0.85rem;
        }
        @media (max-width: 600px) {
            .ai-faq-container {
                padding: 0 1rem;
            }
            .ai-faq-item summary {
                padding: 0.75rem 1rem;
                font-size: 1rem;
            }
            .ai-faq-item summary::after {
                right: 1rem;
            }
            .ai-faq-answer {
                padding: 1rem;
            }
        }
    </style>
    """ if include_css else ""
    
    html_parts = [
        "<!DOCTYPE html>",
        "<html lang='en'>",
        "<head>",
        "    <meta charset='UTF-8'>",
        "    <meta name='viewport' content='width=device-width, initial-scale=1.0'>",
        "    <title>Frequently Asked Questions</title>",
        css,
        "</head>",
        "<body>",
        "    <div class='ai-faq-container'>",
        "        <div class='ai-faq-header'>",
        f"            <h1>Frequently Asked Questions</h1>",
        f"            <p>Generated on {package.generated_at.strftime('%B %d, %Y at %H:%M')}</p>",
        f"            <p>{package.faq_count} FAQs from {package.total_sources} sources</p>",
        "        </div>",
        ""
    ]
    
    for i, faq in enumerate(package.faqs, 1):
        # Convert markdown citations to HTML links
        answer_html = faq.answer_md
        # Simple markdown to HTML conversion for citations
        import re
        answer_html = re.sub(r'\[(\d+)\]', r'<sup><a href="#cite-\1">[\1]</a></sup>', answer_html)
        answer_html = answer_html.replace('\n', '<br>\n')
        
        html_parts.append("        <div class='ai-faq-item'>")
        html_parts.append("            <details>")
        html_parts.append(f"                <summary>{faq.question}</summary>")
        html_parts.append("                <div class='ai-faq-answer'>")
        html_parts.append(f"                    <div>{answer_html}</div>")
        
        if faq.citations:
            html_parts.append("                    <div class='ai-faq-citations'>")
            html_parts.append("                        <strong>Sources:</strong><br>")
            for j, citation in enumerate(faq.citations, 1):
                html_parts.append(f"                        <a id='cite-{j}' href='{citation}' target='_blank' rel='noopener'>[{j}] {citation}</a><br>")
            html_parts.append("                    </div>")
        
        html_parts.append("                </div>")
        html_parts.append("            </details>")
        html_parts.append("        </div>")
        html_parts.append("")
    
    html_parts.extend([
        "        <div class='ai-faq-footer'>",
        f"            <p>Average confidence: {package.average_confidence:.2%}</p>",
        "        </div>",
        "    </div>",
        "</body>",
        "</html>"
    ])
    
    content = "\n".join(html_parts)
    
    if output_path:
        Path(output_path).write_text(content, encoding="utf-8")
        logger.info(f"Exported HTML to {output_path}")
    
    return content


def export_json(package: FAQPackage, output_path: str = None) -> str:
    """
    Export FAQs to JSON format.
    
    Args:
        package: FAQPackage to export
        output_path: Optional output file path
        
    Returns:
        JSON content string
    """
    data = {
        "metadata": {
            "generated_at": package.generated_at.isoformat(),
            "faq_count": package.faq_count,
            "total_sources": package.total_sources,
            "style": package.style.value,
            "average_confidence": package.average_confidence,
            "build_time_seconds": package.build_time_seconds,
            "build_notes": package.build_notes
        },
        "faqs": [
            {
                "question": faq.question,
                "answer": faq.answer_md,
                "citations": faq.citations,
                "sources": faq.sources,
                "confidence": faq.confidence,
                "question_type": faq.question_type
            }
            for faq in package.faqs
        ]
    }
    
    content = json.dumps(data, indent=2, ensure_ascii=False)
    
    if output_path:
        Path(output_path).write_text(content, encoding="utf-8")
        logger.info(f"Exported JSON to {output_path}")
    
    return content


def export_csv(package: FAQPackage, output_path: str = None) -> str:
    """
    Export FAQs to CSV format.
    
    Args:
        package: FAQPackage to export
        output_path: Optional output file path
        
    Returns:
        CSV content string
    """
    import io
    
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Header
    writer.writerow([
        "Question", "Answer", "Citations", "Sources", "Confidence", "Question Type"
    ])
    
    # Rows
    for faq in package.faqs:
        writer.writerow([
            faq.question,
            faq.answer_md.replace('\n', ' '),
            '; '.join(faq.citations),
            '; '.join(faq.sources),
            faq.confidence,
            faq.question_type or ""
        ])
    
    content = output.getvalue()
    output.close()
    
    if output_path:
        Path(output_path).write_text(content, encoding="utf-8")
        logger.info(f"Exported CSV to {output_path}")
    
    return content

