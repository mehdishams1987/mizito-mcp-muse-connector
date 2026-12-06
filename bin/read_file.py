#!/usr/bin/env python3
"""Download a Mizito attachment and print its text.

Usage:
    python3 read_file.py --file-id <file_id> --source task:<task_id>
    python3 read_file.py --file-id <file_id> --source conversation:<dialog_id>:<message_id>
    python3 read_file.py --file-id <file_id> --source letter:<thread_id>
    python3 read_file.py --file-id <file_id> --source task:<task_id> --offset 60000 --max-chars 60000

The source tells the helper where to find the file, because a stateless
helper cannot know a file_id on its own. Scanned PDFs and images return
metadata only, because this helper has no PDF parser or vision step.
"""

import argparse
import io
import json
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mizito_api import (
    MizitoError,
    download_file_bytes,
    fail,
    resolve_file_content,
)

TEXT_EXTENSIONS = {
    ".txt", ".md", ".csv", ".json", ".xml", ".html", ".htm", ".log",
}


def _xml_texts(data, tag_suffix):
    """Collect the text of every element whose tag ends with tag_suffix."""
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return []
    texts = []
    for element in root.iter():
        if element.tag.endswith(tag_suffix) and element.text:
            texts.append(element.text)
    return texts


def _extract_docx(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        data = archive.read("word/document.xml")
    return "".join(_xml_texts(data, "}t"))


def _extract_xlsx(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = archive.namelist()
        shared = []
        if "xl/sharedStrings.xml" in names:
            shared = _xml_texts(archive.read("xl/sharedStrings.xml"), "}t")
        sheets = sorted(
            name for name in names
            if name.startswith("xl/worksheets/sheet") and name.endswith(".xml")
        )
        rows = []
        for sheet in sheets:
            data = archive.read(sheet)
            root = ET.fromstring(data)
            for row in root.iter():
                if not row.tag.endswith("}row"):
                    continue
                cells = []
                for cell in row:
                    cell_type = cell.get("t")
                    value = None
                    for child in cell:
                        if child.tag.endswith("}v"):
                            value = child.text
                        elif child.tag.endswith("}is"):
                            value = "".join(
                                part.text or ""
                                for part in child.iter()
                                if part.tag.endswith("}t")
                            )
                    if value is None:
                        cells.append("")
                    elif cell_type == "s":
                        try:
                            cells.append(shared[int(value)])
                        except (ValueError, IndexError):
                            cells.append(value)
                    else:
                        cells.append(value)
                rows.append("\t".join(cells))
        return "\n".join(rows)


def _extract_pptx(raw):
    texts = []
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        slides = sorted(
            name for name in archive.namelist()
            if name.startswith("ppt/slides/slide") and name.endswith(".xml")
        )
        for slide in slides:
            texts.extend(_xml_texts(archive.read(slide), "}t"))
    return "\n".join(texts)


def _strip_html(text):
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def extract_text(raw, file_name):
    """Return (text, kind) for raw file bytes, or (None, kind)."""
    lower = file_name.lower()
    if lower.endswith(".docx"):
        return _extract_docx(raw), "docx"
    if lower.endswith(".xlsx"):
        return _extract_xlsx(raw), "xlsx"
    if lower.endswith(".pptx"):
        return _extract_pptx(raw), "pptx"
    if lower.endswith(".pdf"):
        return None, "pdf"
    if lower.endswith((".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp")):
        return None, "image"
    if lower.endswith((".html", ".htm")):
        return _strip_html(raw.decode("utf-8", errors="replace")), "html"
    if any(lower.endswith(ext) for ext in TEXT_EXTENSIONS):
        return raw.decode("utf-8", errors="replace"), "text"
    try:
        return raw.decode("utf-8"), "text"
    except UnicodeDecodeError:
        return None, "binary"


def main():
    parser = argparse.ArgumentParser(
        description="Download a Mizito attachment and print its text.")
    parser.add_argument("--file-id", required=True,
                        help="file_id from a task, message or letter.")
    parser.add_argument("--source", required=True,
                        help="Where the file is: task:<task_id>, "
                        "conversation:<dialog_id>:<message_id> or "
                        "letter:<thread_id>.")
    parser.add_argument("--offset", type=int, default=0,
                        help="Start at this character.")
    parser.add_argument("--max-chars", type=int, default=60000,
                        help="Maximum characters to return.")
    args = parser.parse_args()
    try:
        content, file_name = resolve_file_content(args.file_id, args.source)
        raw = download_file_bytes(content)
        text, kind = extract_text(raw, file_name)
    except MizitoError as exc:
        fail(exc)
    except (zipfile.BadZipFile, ET.ParseError, KeyError) as exc:
        fail(MizitoError("could not parse %s: %s" % (file_name, exc)))
    if text is None:
        print(json.dumps({
            "file_id": args.file_id,
            "file_name": file_name,
            "size_bytes": len(raw),
            "kind": kind,
            "text": None,
            "note": "this file type has no text extraction in this helper.",
        }, ensure_ascii=False, indent=2))
        return
    window = text[args.offset:args.offset + args.max_chars]
    print(json.dumps({
        "file_id": args.file_id,
        "file_name": file_name,
        "size_bytes": len(raw),
        "kind": kind,
        "text": window,
        "next_offset": args.offset + len(window),
        "truncated": args.offset + len(window) < len(text),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
