import os
from pathlib import Path
from typing import Dict, Optional

tool_definition = {
    "name": "document_summarizer",
    "description": "Generate concise summaries of documents by leveraging the document_parser tool and LLM capabilities. Can create executive summaries, key points extraction, or section-wise summaries. Useful for quickly understanding large documents, reports, and contracts.",
    "input_schema": {
        "type": "object",
        "properties": {
            "file_path": {
                "type": "string",
                "description": "Path to document file to summarize (PDF, DOCX, PPTX, TXT, XLSX)"
            },
            "summary_type": {
                "type": "string",
                "description": "Type of summary: 'brief' (2-3 sentences), 'detailed' (1 paragraph), 'key_points' (bullet list), or 'executive' (executive summary format)",
                "enum": ["brief", "detailed", "key_points", "executive"],
                "default": "detailed"
            },
            "max_input_length": {
                "type": "integer",
                "description": "Maximum characters to read from document (to avoid token limits)",
                "default": 20000
            },
            "focus_area": {
                "type": "string",
                "description": "Optional: Specific area to focus on (e.g., 'financial data', 'legal terms', 'technical specifications')",
                "default": ""
            }
        },
        "required": ["file_path"]
    }
}


def read_document_content(file_path: str, max_length: int) -> Dict:
    from .document_parser import handle_call as parse_document
    
    parse_result = parse_document({
        "file_path": file_path,
        "extract_metadata": True,
        "max_length": max_length
    })
    
    return parse_result


def generate_summary_prompt(content: str, summary_type: str, focus_area: str, metadata: Dict) -> str:
    prompts = {
        "brief": f"Provide a brief 2-3 sentence summary of this document:\n\n{content}",
        
        "detailed": f"Provide a detailed one-paragraph summary that captures the main ideas and key information from this document:\n\n{content}",
        
        "key_points": f"Extract and list the key points from this document as bullet points. Focus on the most important information:\n\n{content}",
        
        "executive": f"Create an executive summary of this document. Include: main purpose, key findings/conclusions, important data points, and recommendations if any:\n\n{content}"
    }
    
    base_prompt = prompts.get(summary_type, prompts["detailed"])
    
    if focus_area:
        base_prompt = f"Focus specifically on: {focus_area}\n\n" + base_prompt
    
    if metadata:
        meta_info = []
        if metadata.get("title"):
            meta_info.append(f"Document Title: {metadata['title']}")
        if metadata.get("author"):
            meta_info.append(f"Author: {metadata['author']}")
        if metadata.get("created"):
            meta_info.append(f"Created: {metadata['created']}")
        
        if meta_info:
            base_prompt = "Document Metadata:\n" + "\n".join(meta_info) + "\n\n" + base_prompt
    
    return base_prompt


def handle_call(input_data):
    file_path = input_data.get("file_path")
    summary_type = input_data.get("summary_type", "detailed")
    max_input_length = input_data.get("max_input_length", 20000)
    focus_area = input_data.get("focus_area", "")
    
    if not file_path:
        return {
            "status": "error",
            "message": "No file path provided"
        }
    
    if not os.path.exists(file_path):
        return {
            "status": "error",
            "message": f"File not found: {file_path}"
        }
    
    try:
        parse_result = read_document_content(file_path, max_input_length)
        
        if parse_result.get("status") == "error":
            return parse_result
        
        if parse_result.get("error"):
            return {
                "status": "error",
                "message": f"Failed to parse document: {parse_result['error']}"
            }
        
        text_content = parse_result.get("text", "")
        
        if not text_content or len(text_content.strip()) < 50:
            return {
                "status": "error",
                "message": "Document appears to be empty or too short to summarize"
            }
        
        metadata = parse_result.get("metadata", {})
        
        summary_instructions = generate_summary_prompt(
            text_content,
            summary_type,
            focus_area,
            metadata
        )
        
        result = {
            "status": "success",
            "file_path": file_path,
            "file_name": Path(file_path).name,
            "document_type": parse_result.get("type"),
            "summary_type": summary_type,
            "document_stats": {
                "text_length": parse_result.get("text_length", 0),
                "word_count": parse_result.get("word_count", 0),
                "pages": parse_result.get("pages"),
                "slides": parse_result.get("slides"),
                "sheets": parse_result.get("sheets")
            },
            "summary_prompt": summary_instructions,
            "note": "The LLM will now process this prompt to generate the summary based on the document content."
        }
        
        if parse_result.get("truncated"):
            result["warning"] = f"Document was truncated to {max_input_length} characters. Summary may not include entire document."
        
        if metadata:
            result["metadata"] = metadata
        
        return result
        
    except Exception as error:
        return {
            "status": "error",
            "message": f"Error generating summary: {error}"
        }