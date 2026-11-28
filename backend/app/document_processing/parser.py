import hashlib
import io
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple
from fastapi import HTTPException, status
import pypdf
import docx
from app.core.config import settings

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}
FORBIDDEN_SIGNATURES = [
    b"MZ",          # Windows PE executable
    b"\x7fELF",     # Linux ELF executable
    b"#!/bin/",     # Shell script
    b"#!/usr/bin/",
    b"<script",     # Raw XSS script payload
]


@dataclass
class PageText:
    page_number: int
    text: str


@dataclass
class TextChunkData:
    chunk_index: int
    page_number: Optional[int]
    content: str
    token_count: int


def sanitize_filename(filename: str) -> str:
    base = os.path.basename(filename or "document.txt")
    cleaned = re.sub(r"[^a-zA-Z0-9._\- ()]+", "_", base).strip(" ._")
    return cleaned or "document.txt"


def validate_upload_file(filename: str, content_bytes: bytes) -> Tuple[str, str]:
    if not filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename is required.",
        )

    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format '{ext}'. Allowed formats: PDF, DOCX, TXT, MD.",
        )

    if len(content_bytes) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    if len(content_bytes) > settings.MAX_UPLOAD_SIZE:
        max_mb = settings.MAX_UPLOAD_SIZE / (1024 * 1024)
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File size exceeds maximum allowed limit of {max_mb:.1f} MB.",
        )

    head = content_bytes[:64]
    for sig in FORBIDDEN_SIGNATURES:
        if head.startswith(sig) or sig in head.lower():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File rejected by security check: executable or script content detected.",
            )

    if ext == ".pdf" and not content_bytes.startswith(b"%PDF"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid PDF file header.",
        )

    return safe_name, ext


def compute_sha256(content_bytes: bytes) -> str:
    return hashlib.sha256(content_bytes).hexdigest()


def clean_extracted_text(text: str) -> str:
    text = text.replace("\x00", " ").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_pages_from_bytes(content_bytes: bytes, file_extension: str) -> List[PageText]:
    ext = file_extension.lower()
    pages: List[PageText] = []

    if ext == ".pdf":
        try:
            reader = pypdf.PdfReader(io.BytesIO(content_bytes))
            for idx, page in enumerate(reader.pages, start=1):
                raw = page.extract_text() or ""
                cleaned = clean_extracted_text(raw)
                if cleaned:
                    pages.append(PageText(page_number=idx, text=cleaned))
        except Exception as exc:
            raise ValueError(f"Failed to extract text from PDF: {exc}") from exc

    elif ext == ".docx":
        try:
            doc = docx.Document(io.BytesIO(content_bytes))
            paragraphs = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
            # Also extract table cells if present
            for table in doc.tables:
                for row in table.rows:
                    row_cells = [c.text.strip() for c in row.cells if c.text and c.text.strip()]
                    if row_cells:
                        paragraphs.append(" | ".join(row_cells))
            full_text = clean_extracted_text("\n\n".join(paragraphs))
            if full_text:
                # Partition DOCX into virtual pages (~1800 chars per page) for citation clarity
                page_chars = 1800
                for i in range(0, len(full_text), page_chars):
                    segment = full_text[i : i + page_chars].strip()
                    if segment:
                        pages.append(PageText(page_number=(i // page_chars) + 1, text=segment))
        except Exception as exc:
            raise ValueError(f"Failed to extract text from DOCX: {exc}") from exc

    elif ext in (".txt", ".md"):
        try:
            decoded = content_bytes.decode("utf-8", errors="replace")
        except Exception as exc:
            raise ValueError(f"Failed to decode text file: {exc}") from exc
        cleaned = clean_extracted_text(decoded)
        if cleaned:
            # Split by explicit page breaks or every ~2000 chars
            sections = cleaned.split("\f") if "\f" in cleaned else [cleaned]
            page_num = 1
            for sec in sections:
                sec = sec.strip()
                if not sec:
                    continue
                if len(sec) <= 2200:
                    pages.append(PageText(page_number=page_num, text=sec))
                    page_num += 1
                else:
                    # Group paragraphs into ~1800-char pages
                    paras = [p.strip() for p in sec.split("\n\n") if p.strip()]
                    buf = ""
                    for p in paras:
                        if buf and len(buf) + len(p) + 2 > 1800:
                            pages.append(PageText(page_number=page_num, text=buf.strip()))
                            page_num += 1
                            buf = p
                        else:
                            buf = f"{buf}\n\n{p}" if buf else p
                    if buf.strip():
                        pages.append(PageText(page_number=page_num, text=buf.strip()))
                        page_num += 1
    else:
        raise ValueError(f"Unsupported extension: {ext}")

    if not pages:
        raise ValueError("No readable text content could be extracted from the document.")

    return pages


def chunk_document_pages(
    pages: List[PageText],
    chunk_size: int = 600,
    chunk_overlap: int = 100,
) -> List[TextChunkData]:
    chunk_size = max(150, min(chunk_size, 2500))
    chunk_overlap = max(0, min(chunk_overlap, chunk_size // 2))

    chunks: List[TextChunkData] = []
    chunk_idx = 0

    for page in pages:
        # Split on double newlines or single newlines for bullet lists so bullets stay intact
        paragraphs = [p.strip() for p in re.split(r"\n+", page.text) if p.strip()]
        current_buf = ""

        for para in paragraphs:
            if len(para) > chunk_size:
                if current_buf:
                    words = current_buf.split()
                    chunks.append(
                        TextChunkData(
                            chunk_index=chunk_idx,
                            page_number=page.page_number,
                            content=current_buf.strip(),
                            token_count=len(words),
                        )
                    )
                    chunk_idx += 1
                    current_buf = ""

                # Sliding window split across long paragraph
                step = max(80, chunk_size - chunk_overlap)
                start = 0
                while start < len(para):
                    sub = para[start : start + chunk_size].strip()
                    if len(sub) >= 25:
                        chunks.append(
                            TextChunkData(
                                chunk_index=chunk_idx,
                                page_number=page.page_number,
                                content=sub,
                                token_count=len(sub.split()),
                            )
                        )
                        chunk_idx += 1
                    if start + chunk_size >= len(para):
                        break
                    start += step
            else:
                if current_buf and len(current_buf) + len(para) + 2 > chunk_size:
                    chunks.append(
                        TextChunkData(
                            chunk_index=chunk_idx,
                            page_number=page.page_number,
                            content=current_buf.strip(),
                            token_count=len(current_buf.split()),
                        )
                    )
                    chunk_idx += 1
                    prev_lines = [ln for ln in current_buf.split("\n") if ln.strip()]
                    overlap_tail = (
                        prev_lines[-1]
                        if (chunk_overlap > 0 and prev_lines and len(prev_lines[-1]) <= chunk_overlap * 2)
                        else ""
                    )
                    current_buf = f"{overlap_tail}\n{para}".strip() if overlap_tail else para
                else:
                    current_buf = f"{current_buf}\n\n{para}".strip() if current_buf else para

        if current_buf and len(current_buf.strip()) >= 10:
            chunks.append(
                TextChunkData(
                    chunk_index=chunk_idx,
                    page_number=page.page_number,
                    content=current_buf.strip(),
                    token_count=len(current_buf.split()),
                )
            )
            chunk_idx += 1

    return chunks
