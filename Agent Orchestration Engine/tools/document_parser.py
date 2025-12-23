import os
from pathlib import Path
from typing import Dict, List, Optional
import PyPDF2
import pdfplumber
from docx import Document
from pptx import Presentation
import openpyxl

tool_definition = {
    "name": "document_parser",
    "description": "Extract text and metadata from various document formats including PDF, DOCX, PPTX, TXT, and XLSX. Handles corporate documents, contracts, reports, and presentations. Essential for document processing automation and content extraction.",
    "input_schema": {
        "type": "object",
        "properties": {
            "file_path": {
                "type": "string",
                "description": "Path to document file (PDF, DOCX, PPTX, TXT, XLSX)"
            },
            "extract_metadata": {
                "type": "boolean",
                "description": "Extract document metadata (author, creation date, etc.)",
                "default": True
            },
            "max_length": {
                "type": "integer",
                "description": "Maximum text length to extract (characters). 0 = no limit",
                "default": 50000
            }
        },
        "required": ["file_path"]
    }
}


def detect_file_type(file_path: str) -> str:
    extension = Path(file_path).suffix.lower()
    file_types = {
        ".pdf": "pdf",
        ".docx": "docx",
        ".doc": "doc",
        ".txt": "txt",
        ".pptx": "pptx",
        ".xlsx": "xlsx",
        ".xls": "xls"
    }
    return file_types.get(extension, "unknown")


def parse_pdf(file_path: str, extract_metadata: bool, max_length: int) -> Dict:
    result = {
        "type": "pdf",
        "text": "",
        "pages": 0,
        "metadata": {}
    }
    
    try:
        with pdfplumber.open(file_path) as pdf:
            result["pages"] = len(pdf.pages)
            
            if extract_metadata:
                result["metadata"] = pdf.metadata or {}
            
            text_parts = []
            for page_num, page in enumerate(pdf.pages, 1):
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(page_text)
                
                if max_length > 0 and len("".join(text_parts)) >= max_length:
                    break
            
            result["text"] = "".join(text_parts)
            
            if max_length > 0 and len(result["text"]) > max_length:
                result["text"] = result["text"][:max_length]
                result["truncated"] = True
    
    except Exception as error:
        result["error"] = f"PDF parsing error: {str(error)}"
        
        try:
            with open(file_path, "rb") as file:
                pdf_reader = PyPDF2.PdfReader(file)
                result["pages"] = len(pdf_reader.pages)
                
                if extract_metadata:
                    if pdf_reader.metadata:
                        result["metadata"] = {
                            k: str(v) for k, v in pdf_reader.metadata.items()
                        }
                
                text_parts = []
                for page in pdf_reader.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text_parts.append(page_text)
                    
                    if max_length > 0 and len("".join(text_parts)) >= max_length:
                        break
                
                result["text"] = "".join(text_parts)
                
                if max_length > 0 and len(result["text"]) > max_length:
                    result["text"] = result["text"][:max_length]
                    result["truncated"] = True
                
                result["error"] = None
        
        except Exception as fallback_error:
            result["error"] = f"Both PDF parsers failed: {str(fallback_error)}"
    
    return result


def parse_docx(file_path: str, extract_metadata: bool, max_length: int) -> Dict:
    result = {
        "type": "docx",
        "text": "",
        "paragraphs": 0,
        "metadata": {}
    }
    
    try:
        doc = Document(file_path)
        
        if extract_metadata:
            core_props = doc.core_properties
            result["metadata"] = {
                "author": core_props.author or "",
                "title": core_props.title or "",
                "subject": core_props.subject or "",
                "created": str(core_props.created) if core_props.created else "",
                "modified": str(core_props.modified) if core_props.modified else ""
            }
        
        text_parts = []
        for paragraph in doc.paragraphs:
            if paragraph.text.strip():
                text_parts.append(paragraph.text)
                result["paragraphs"] += 1
            
            if max_length > 0 and len("\n".join(text_parts)) >= max_length:
                break
        
        result["text"] = "\n".join(text_parts)
        
        if max_length > 0 and len(result["text"]) > max_length:
            result["text"] = result["text"][:max_length]
            result["truncated"] = True
    
    except Exception as error:
        result["error"] = f"DOCX parsing error: {str(error)}"
    
    return result


def parse_pptx(file_path: str, extract_metadata: bool, max_length: int) -> Dict:
    result = {
        "type": "pptx",
        "text": "",
        "slides": 0,
        "metadata": {}
    }
    
    try:
        prs = Presentation(file_path)
        result["slides"] = len(prs.slides)
        
        if extract_metadata:
            core_props = prs.core_properties
            result["metadata"] = {
                "author": core_props.author or "",
                "title": core_props.title or "",
                "subject": core_props.subject or "",
                "created": str(core_props.created) if core_props.created else "",
                "modified": str(core_props.modified) if core_props.modified else ""
            }
        
        text_parts = []
        for slide_num, slide in enumerate(prs.slides, 1):
            slide_text = []
            slide_text.append(f"\n--- Slide {slide_num} ---\n")
            
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text.strip():
                    slide_text.append(shape.text)
            
            text_parts.append("\n".join(slide_text))
            
            if max_length > 0 and len("\n".join(text_parts)) >= max_length:
                break
        
        result["text"] = "\n".join(text_parts)
        
        if max_length > 0 and len(result["text"]) > max_length:
            result["text"] = result["text"][:max_length]
            result["truncated"] = True
    
    except Exception as error:
        result["error"] = f"PPTX parsing error: {str(error)}"
    
    return result


def parse_txt(file_path: str, max_length: int) -> Dict:
    result = {
        "type": "txt",
        "text": "",
        "lines": 0
    }
    
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as file:
            if max_length > 0:
                result["text"] = file.read(max_length)
                if len(result["text"]) >= max_length:
                    result["truncated"] = True
            else:
                result["text"] = file.read()
            
            result["lines"] = result["text"].count("\n") + 1
    
    except Exception as error:
        result["error"] = f"TXT parsing error: {str(error)}"
    
    return result


def parse_xlsx(file_path: str, extract_metadata: bool, max_length: int) -> Dict:
    result = {
        "type": "xlsx",
        "text": "",
        "sheets": 0,
        "metadata": {}
    }
    
    try:
        workbook = openpyxl.load_workbook(file_path, data_only=True)
        result["sheets"] = len(workbook.sheetnames)
        
        if extract_metadata:
            result["metadata"] = {
                "sheet_names": workbook.sheetnames
            }
        
        text_parts = []
        for sheet_name in workbook.sheetnames:
            sheet = workbook[sheet_name]
            text_parts.append(f"\n--- Sheet: {sheet_name} ---\n")
            
            for row in sheet.iter_rows(values_only=True):
                row_text = "\t".join([str(cell) if cell is not None else "" for cell in row])
                if row_text.strip():
                    text_parts.append(row_text)
            
            if max_length > 0 and len("\n".join(text_parts)) >= max_length:
                break
        
        result["text"] = "\n".join(text_parts)
        
        if max_length > 0 and len(result["text"]) > max_length:
            result["text"] = result["text"][:max_length]
            result["truncated"] = True
    
    except Exception as error:
        result["error"] = f"XLSX parsing error: {str(error)}"
    
    return result


def handle_call(input_data):
    file_path = input_data.get("file_path")
    extract_metadata = input_data.get("extract_metadata", True)
    max_length = input_data.get("max_length", 50000)
    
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
        file_type = detect_file_type(file_path)
        
        if file_type == "unknown":
            return {
                "status": "error",
                "message": f"Unsupported file type: {Path(file_path).suffix}"
            }
        
        file_size = os.path.getsize(file_path)
        file_size_mb = round(file_size / (1024 * 1024), 2)
        
        result = {
            "status": "success",
            "file_path": file_path,
            "file_name": Path(file_path).name,
            "file_size_mb": file_size_mb
        }
        
        if file_type == "pdf":
            parsed = parse_pdf(file_path, extract_metadata, max_length)
        elif file_type == "docx":
            parsed = parse_docx(file_path, extract_metadata, max_length)
        elif file_type == "pptx":
            parsed = parse_pptx(file_path, extract_metadata, max_length)
        elif file_type == "txt":
            parsed = parse_txt(file_path, max_length)
        elif file_type == "xlsx":
            parsed = parse_xlsx(file_path, extract_metadata, max_length)
        else:
            return {
                "status": "error",
                "message": f"Parser not implemented for {file_type}"
            }
        
        result.update(parsed)
        
        result["text_length"] = len(result.get("text", ""))
        result["word_count"] = len(result.get("text", "").split())
        
        return result
        
    except Exception as error:
        return {
            "status": "error",
            "message": f"Error parsing document: {error}"
        }