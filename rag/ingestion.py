"""Bounded, local text extraction for authorized uploads."""
import csv
import hashlib
import io
import json
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree

MAX_BYTES = 2_000_000
MAX_TEXT = 1_000_000

def redact(text):
    text = re.sub(r"(?i)(authorization\s*[:=]\s*(?:bearer|basic)\s+)[^\s,;]+", r"\1[redacted]", text)
    text = re.sub(r"(?i)(\b(?:password|passwd|api[_-]?key|access[_-]?token|secret)\b[\"']?\s*[:=]\s*[\"']?)[^\s,\"';}]+", r"\1[redacted]", text)
    return re.sub(r"(?i)(://[^/\s:@]+:)[^@/\s]+@", r"\1[redacted]@", text)

def extract(name, payload):
    if not isinstance(payload, bytes) or len(payload) > MAX_BYTES:
        raise ValueError("Upload must be at most 2 MB")
    suffix = Path(name).suffix.lower()
    if suffix == ".docx":
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            info = archive.getinfo("word/document.xml")
            if info.file_size > MAX_TEXT * 3:
                raise ValueError("DOCX text exceeds the extraction limit")
            xml = archive.read(info)
            if b"<!DOCTYPE" in xml or b"<!ENTITY" in xml:
                raise ValueError("Custom XML entities are unsupported")
            root = ElementTree.fromstring(xml)
            ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
            text = "\n".join("".join(t.text or "" for t in p.iter(ns+"t")) for p in root.iter(ns+"p"))
    elif suffix == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise ValueError("Install the optional pypdf dependency to extract PDF text") from exc
        reader = PdfReader(io.BytesIO(payload))
        if len(reader.pages) > 80:
            raise ValueError("PDF exceeds the 80-page extraction limit")
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    elif suffix in {".txt", ".md", ".log", ".json", ".csv"}:
        text = payload.decode("utf-8-sig")
        if suffix == ".json":
            text = json.dumps(json.loads(text), ensure_ascii=False, indent=2)
        if suffix == ".csv":
            text = "\n".join(" | ".join(row) for row in csv.reader(io.StringIO(text)))
    else:
        raise ValueError("Supported formats are TXT, Markdown, LOG, JSON, CSV, DOCX and PDF")
    text = redact(text.replace("\x00", "").strip())
    if not text or len(text) > MAX_TEXT:
        raise ValueError("Document must contain between 1 and 1,000,000 text characters")
    return {"id": hashlib.sha256(text.encode()).hexdigest(), "title": Path(name).name, "text": text}

def chunks(text, limit=1150, overlap=120):
    if limit < 100 or not 0 <= overlap < limit // 2:
        raise ValueError("Invalid chunk bounds")
    index = 0
    text = text.strip()
    while index < len(text):
        end = min(index + limit, len(text))
        if end < len(text):
            for boundary in ("\n\n", ". ", "\n", " "):
                split = text.rfind(boundary, index + limit // 2, end)
                if split > index:
                    end = split + len(boundary)
                    break
        yield text[index:end].strip()
        if end == len(text):
            break
        index = end - overlap
