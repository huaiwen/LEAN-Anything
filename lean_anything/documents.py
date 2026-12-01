"""Read rule texts, retaining stable passage locations and exact source hashes."""
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
from zipfile import ZipFile
import io
import re
import xml.etree.ElementTree as ET


class VisibleText(HTMLParser):
    blocks = {"p", "div", "article", "section", "li", "tr", "br", *(f"h{i}" for i in range(1, 7))}

    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "head"}:
            self.hidden += 1
        if tag in self.blocks:
            self.parts.append("\n")
        if tag in {"td", "th"}:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in {"script", "style", "head"}:
            self.hidden = max(0, self.hidden - 1)
        if tag in self.blocks:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def passages(path, data):
    ext = path.suffix.lower()
    if ext == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise ValueError("Install lean-anything[pdf] to read PDF files") from exc
        for i, page in enumerate(PdfReader(io.BytesIO(data)).pages, 1):
            value = (page.extract_text() or "").strip()
            if not value:
                raise ValueError(f"{path.name}, page {i}: no text layer; apply OCR first")
            yield f"page {i}", value
    elif ext == ".docx":
        word = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        with ZipFile(io.BytesIO(data)) as archive:
            root = ET.fromstring(archive.read("word/document.xml"))
        for i, p in enumerate(root.iter(word + "p"), 1):
            value = "".join(t.text or "" for t in p.iter(word + "t")).strip()
            if value:
                yield f"paragraph {i}", value
    else:
        try:
            value = data.decode("utf-8-sig")
            if any(ord(c) < 32 and c not in "\t\r\n\f" for c in value):
                raise ValueError("binary input")
        except (UnicodeError, ValueError) as exc:
            raise ValueError(f"{path.name}: supply extracted text or a custom reader for this binary format") from exc
        unit = "line"
        if ext in {".html", ".htm"}:
            parser = VisibleText()
            parser.feed(value)
            parser.close()
            value = "".join(parser.parts)
            unit = "text block"
        for i, line in enumerate(value.splitlines(), 1):
            if line.strip():
                yield f"{unit} {i}", line.strip()


def read_documents(paths):
    result = []
    for n, name in enumerate(paths, 1):
        path = Path(name)
        data = path.read_bytes()
        parts = [{"id": f"d{n}p{i}", "location": loc, "text": text}
                 for i, (loc, text) in enumerate(passages(path, data), 1)]
        if not parts:
            raise ValueError(f"{path.name}: no readable passages")
        result.append({"file": path.name, "sha256": sha256(data).hexdigest(), "passages": parts})
    if not result:
        raise ValueError("Supply at least one document")
    return result


def source_index(documents):
    if not isinstance(documents, list) or not documents:
        raise ValueError("Expected a nonempty documents list")
    index = {}
    for doc in documents:
        if not isinstance(doc.get("file"), str) or not re.fullmatch("[0-9a-f]{64}", doc.get("sha256", "")):
            raise ValueError("Invalid document metadata")
        if not doc["passages"]:
            raise ValueError("Document has no passages")
        for passage in doc["passages"]:
            key = passage["id"]
            if key in index or not all(isinstance(passage[k], str) and passage[k] for k in ("id", "location", "text")):
                raise ValueError("Invalid or duplicate passage")
            index[key] = (doc["file"], passage)
    return index
