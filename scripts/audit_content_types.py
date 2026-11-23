#!/usr/bin/env python3

"""Audit content types for WARC/ARC inputs.

Supports either:
    - one archive file, or
    - a directory (scans for *.warc, *.warc.gz, *.arc, *.arc.gz)

WAT files can be included with ``--include-wat``.

Prints aggregate stage-1 audit metrics and can optionally export JSON/CSV.

Examples:
    python scripts/audit_content_types.py /path/to/file.warc.gz
    python scripts/audit_content_types.py /path/to/raw_dir --per-file
    python scripts/audit_content_types.py /path/to/raw_dir --json-out raw_audit.json
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import os
import re
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable
from urllib.parse import urlparse


MIME_TO_CONTENT_TYPE = {
    # HTML
    "text/html": "HTML",
    "application/xhtml+xml": "HTML",
    # PDF
    "application/pdf": "PDF",
    "application/x-pdf": "PDF",
    # XML / feeds / GIS
    "application/xml": "XML",
    "text/xml": "XML",
    "application/rss+xml": "XML",
    "application/atom+xml": "XML",
    "application/opensearchdescription+xml": "XML",
    "application/vnd.google-earth.kml+xml": "XML",
    "application/gml+xml": "XML",
    "application/x-votable+xml": "XML",
    "application/vnd.wap.xhtml+xml": "XML",
    "application/xaml+xml": "XML",
    "application/xml-dtd": "XML",
    # JSON
    "application/json": "JSON",
    "text/json": "JSON",
    "application/ld+json": "JSON",
    "application/x-ndjson": "JSON",
    "application/jsonlines": "JSON",
    # Plain text
    "text/plain": "Plain Text",
    # Images
    "image/jpeg": "Images",
    "image/jpg": "Images",
    "image/gif": "Images",
    "image/png": "Images",
    "image/bmp": "Images",
    "image/webp": "Images",
    "image/svg+xml": "Images",
    "image/tiff": "Images",
    "image/x-icon": "Images",
    "image/vnd.microsoft.icon": "Images",
    "image/x-png": "Images",
    "image/pjpeg": "Images",
    "image/vnd.djvu": "Images",
    # JavaScript
    "application/javascript": "JavaScript",
    "application/x-javascript": "JavaScript",
    "text/javascript": "JavaScript",
    "text/x-js": "JavaScript",
    "application/ecmascript": "JavaScript",
    "text/ecmascript": "JavaScript",
    # CSS
    "text/css": "CSS",
    # CSV / tabular
    "text/csv": "CSV",
    "text/tab-separated-values": "CSV",
    "text/x-comma-separated-values": "CSV",
    "application/csv": "CSV",
    "application/tab-separated-values": "CSV",
    # Video
    "video/mp4": "Video",
    "video/webm": "Video",
    "video/x-flv": "Video",
    "video/x-ms-wmv": "Video",
    "video/x-ms-asf": "Video",
    "video/x-ms-wvx": "Video",
    "video/x-msvideo": "Video",
    "video/quicktime": "Video",
    "video/mpeg": "Video",
    "application/x-shockwave-flash": "Video",
    # Audio
    "audio/mpeg": "Audio",
    "audio/mp3": "Audio",
    "audio/x-wav": "Audio",
    "audio/wav": "Audio",
    "audio/webm": "Audio",
    "audio/ogg": "Audio",
    # Office documents
    "application/msword": "Office",
    "application/vnd.ms-excel": "Office",
    "application/vnd.ms-powerpoint": "Office",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "Office",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "Office",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation": "Office",
    "application/vnd.ms-word.document.12": "Office",
    "application/vnd.ms-powerpoint.presentation.12": "Office",
    "application/vnd.ms-word.document.macroenabled.12": "Office",
    "application/rtf": "Office",
    "text/rtf": "Office",
    "application/wordperfect5.1": "Office",
    "application/vnd.wordperfect": "Office",
    "application/postscript": "Office",
    # Archives
    "application/zip": "Archive",
    "application/x-zip-compressed": "Archive",
    "application/x-compress": "Archive",
    "application/x-gzip": "Archive",
    "application/gzip": "Archive",
    "application/x-tar": "Archive",
    "application/x-bzip2": "Archive",
    "application/x-7z-compressed": "Archive",
    "application/vnd.rar": "Archive",
    "application/x-rar-compressed": "Archive",
    # Fonts
    "application/font-woff": "Font",
    "font/ttf": "Font",
    "font/woff": "Font",
    "font/woff2": "Font",
    "application/vnd.ms-fontobject": "Font",
    "application/font-sfnt": "Font",
    # Misc / calendar / epub
    "application/epub+zip": "Ebook",
    "application/x-mobipocket-ebook": "Ebook",
    "text/calendar": "Calendar",
    "application/calendar": "Calendar",
    "application/ics": "Calendar",
}

EXT_TO_CONTENT_TYPE = {
    # HTML
    ".html": "HTML",
    ".htm": "HTML",
    ".xhtml": "HTML",
    # PDF
    ".pdf": "PDF",
    # Text
    ".txt": "Plain Text",
    ".text": "Plain Text",
    ".md": "Plain Text",
    ".log": "Plain Text",
    # Images
    ".jpg": "Images",
    ".jpeg": "Images",
    ".gif": "Images",
    ".png": "Images",
    ".bmp": "Images",
    ".webp": "Images",
    ".svg": "Images",
    ".tif": "Images",
    ".tiff": "Images",
    ".ico": "Images",
    # JS
    ".js": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    # CSS
    ".css": "CSS",
    # JSON
    ".json": "JSON",
    ".jsonl": "JSON",
    ".ndjson": "JSON",
    # XML
    ".xml": "XML",
    ".rss": "XML",
    ".atom": "XML",
    ".kml": "XML",
    ".kmz": "XML",
    # CSV
    ".csv": "CSV",
    ".tsv": "CSV",
    # Video
    ".mp4": "Video",
    ".webm": "Video",
    ".flv": "Video",
    ".wmv": "Video",
    ".avi": "Video",
    ".mov": "Video",
    ".mpg": "Video",
    ".mpeg": "Video",
    # Audio
    ".mp3": "Audio",
    ".wav": "Audio",
    ".ogg": "Audio",
    # Office
    ".doc": "Office",
    ".docx": "Office",
    ".xls": "Office",
    ".xlsx": "Office",
    ".ppt": "Office",
    ".pptx": "Office",
    ".rtf": "Office",
    ".ps": "Office",
    ".odt": "Office",
    ".ods": "Office",
    ".odp": "Office",
    # Archives
    ".zip": "Archive",
    ".gz": "Archive",
    ".tar": "Archive",
    ".7z": "Archive",
    ".rar": "Archive",
    ".bz2": "Archive",
    ".xz": "Archive",
    # Fonts
    ".woff": "Font",
    ".woff2": "Font",
    ".ttf": "Font",
    ".otf": "Font",
    ".eot": "Font",
    # Misc
    ".epub": "Ebook",
    ".ics": "Calendar",
}

CANONICAL_CONTENT_TYPES = (
    "HTML",
    "PDF",
    "XML",
    "JSON",
    "Plain Text",
    "Images",
    "JavaScript",
    "CSS",
    "Office",
    "CSV",
    "Video",
    "Audio",
    "Archive",
    "Calendar",
    "Font",
    "Ebook",
    "Other",
)

LANGUAGE_BUCKETS = ("English", "French", "Bilingual", "Other", "Unknown")

QUALITY_BUCKETS = (
    "empty_documents",
    "duplicate_documents",
    "near_duplicates",
    "error_pages",
    "corrupted_documents",
    "extraction_failures",
)

EN_HINTS = {
    "the", "and", "for", "with", "this", "that", "from", "have", "not", "you",
    "your", "about", "can", "will", "was", "were", "are", "is", "on", "in",
}

FR_HINTS = {
    "le", "la", "les", "des", "pour", "avec", "dans", "est", "sont", "une",
    "un", "vous", "nous", "que", "qui", "pas", "sur", "au", "aux", "et",
}


def _safe_percent(numerator: int, denominator: int) -> float:
    if denominator <= 0:
        return 0.0
    return numerator / denominator


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def _is_error_page(url: str, text: str) -> bool:
    haystack = f"{url} {text[:2000]}".lower()
    patterns = (
        "404", "403", "500", "error", "not found", "forbidden", "access denied",
        "service unavailable", "bad request",
    )
    return any(pat in haystack for pat in patterns)


def _guess_language(text: str) -> str:
    tokens = re.findall(r"[a-zA-Z\u00C0-\u017F]{2,}", text.lower())
    if len(tokens) < 20:
        return "Unknown"

    en_score = sum(1 for token in tokens if token in EN_HINTS)
    fr_score = sum(1 for token in tokens if token in FR_HINTS)
    total_signal = en_score + fr_score

    if total_signal == 0:
        return "Other"

    en_ratio = en_score / total_signal
    fr_ratio = fr_score / total_signal

    if en_ratio >= 0.7:
        return "English"
    if fr_ratio >= 0.7:
        return "French"
    return "Bilingual"


TEXT_NON_PLAIN_MIME_TYPES = {
    "text/html",
    "text/css",
    "text/javascript",
    "text/ecmascript",
    "text/xml",
    "text/csv",
    "text/tab-separated-values",
    "text/x-comma-separated-values",
    "text/calendar",
    "text/rtf",
    "text/json",
}


TEXT_EXCLUDED_FROM_PLAIN_TEXT = {
    "text/dns",
    "text/event-stream",
}


def _classify_mime(mime_type: str | None) -> str | None:
    if not mime_type:
        return None

    mime_norm = _normalize_mime(mime_type)
    if not mime_norm:
        return None

    base_mime = mime_norm.split(";", 1)[0].strip()
    if not base_mime:
        return None

    if base_mime in MIME_TO_CONTENT_TYPE:
        return MIME_TO_CONTENT_TYPE[base_mime]

    if base_mime.startswith("image/"):
        return "Images"
    if base_mime.startswith("video/"):
        return "Video"
    if base_mime.startswith("audio/"):
        return "Audio"
    if base_mime.startswith("font/"):
        return "Font"
    if base_mime.startswith("application/vnd.openxmlformats-officedocument"):
        return "Office"

    if base_mime.endswith("+json"):
        return "JSON"
    if base_mime.endswith("+xml"):
        return "XML"

    if base_mime.startswith("text/"):
        if base_mime in TEXT_NON_PLAIN_MIME_TYPES:
            return MIME_TO_CONTENT_TYPE.get(base_mime)
        if base_mime in TEXT_EXCLUDED_FROM_PLAIN_TEXT:
            return None
        return "Plain Text"

    return None


def _extract_tld(domain: str) -> str:
    d = domain.lower().strip(".")
    if not d:
        return "unknown"
    if d.endswith(".gc.ca"):
        return ".gc.ca"
    if d.endswith(".ca"):
        return ".ca"
    if d.endswith(".com"):
        return ".com"

    parts = d.split(".")
    if len(parts) >= 2:
        return f".{parts[-1]}"
    return "unknown"


def _parse_iso_date(value: str | None) -> datetime | None:
    if not value:
        return None
    text = value.strip()
    if not text:
        return None

    # Normalize common UTC suffix for fromisoformat compatibility.
    normalized = text[:-1] + "+00:00" if text.endswith("Z") else text

    candidates = []
    try:
        candidates.append(datetime.fromisoformat(normalized))
    except ValueError:
        pass

    for fmt in (
        "%Y%m%d%H%M%S",   # ARC archive-date style
        "%Y%m%d",         # date-only compact style
        "%Y-%m-%d %H:%M:%S",
        "%a, %d %b %Y %H:%M:%S %Z",  # RFC 1123-ish
    ):
        try:
            candidates.append(datetime.strptime(text, fmt))
        except ValueError:
            continue

    if not candidates:
        return None

    dt = candidates[0]
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _date_bucket(dt: datetime | None, raw_value: str | None, granularity: str) -> str:
    if dt:
        if granularity == "day":
            return dt.strftime("%Y-%m-%d")
        if granularity == "year":
            return dt.strftime("%Y")
        return dt.strftime("%Y-%m")

    text = (raw_value or "").strip()
    if len(text) >= 10 and text[4:5] == "-" and text[7:8] == "-":
        if granularity == "day":
            return text[:10]
        if granularity == "year":
            return text[:4]
        return text[:7]
    return "unknown"


def _near_duplicate_signature(text: str) -> str | None:
    words = re.findall(r"[a-zA-Z\u00C0-\u017F]{2,}", text.lower())
    if len(words) < 40:
        return None

    limited = words[:600]
    shingles = [" ".join(limited[i:i + 5]) for i in range(max(len(limited) - 4, 1))]
    seeds = (11, 29, 47)
    mins = []
    for seed in seeds:
        values = [
            int(hashlib.md5(f"{seed}:{shingle}".encode("utf-8")).hexdigest(), 16)
            for shingle in shingles
        ]
        mins.append(min(values))
    return "-".join(f"{value:x}" for value in mins)


def _normalize_mime(mime: str) -> str:
    # Normalize whitespace around ';' so 'text/html; charset=utf-8' == 'text/html;charset=utf-8'
    return re.sub(r"\s*;\s*", ";", mime.strip().strip('"').lower())


def _http_content_type(record) -> str | None:
    """Extract Content-Type from inner HTTP response headers (warcio parses these automatically)."""
    try:
        if record.http_headers:
            ct = record.http_headers.get_header("Content-Type")
            if ct:
                return ct
    except Exception:
        pass
    return None


def _detect_content_type(record, content_bytes: bytes) -> tuple[str, str | None]:
    # 1) WARC-Identified-Payload-Type, 2) HTTP Content-Type, 3) ARC content-type.
    mime_candidates = [
        record.rec_headers.get("WARC-Identified-Payload-Type", None),
        _http_content_type(record),
        record.rec_headers.get("content-type", None),
    ]

    selected_mime = None
    for candidate in mime_candidates:
        if not candidate:
            continue
        selected_mime = candidate
        classified = _classify_mime(candidate)
        if classified:
            return classified, None

    # 4) URL extension fallback.
    url = record.rec_headers.get("WARC-Target-URI", "")
    url_path = url.split("?")[0].split("#")[0]
    _, ext = os.path.splitext(url_path)
    ext = ext.lower()
    if ext in EXT_TO_CONTENT_TYPE:
        return EXT_TO_CONTENT_TYPE[ext], None

    # 5) python-magic fallback.
    try:
        import magic

        if content_bytes:
            detected_mime = _normalize_mime(magic.from_buffer(content_bytes, mime=True))
            classified = _classify_mime(detected_mime)
            if classified:
                return classified, None
            if not selected_mime:
                selected_mime = detected_mime
    except Exception:
        pass

    # Return the raw normalized MIME so callers can log what ended up as 'other'
    raw = _normalize_mime(selected_mime) if selected_mime else "unknown"
    return "Other", raw


def _extract_record(record, record_index: int) -> tuple[dict | None, str | None]:
    if record.rec_type not in ("response", "conversion"):
        return None, "skip_non_response"

    url = record.rec_headers.get("WARC-Target-URI", None)
    if not url:
        try:
            url = dict(record.rec_headers.headers)["uri"]
        except KeyError:
            return None, "missing_url"

    content_bytes = record.content_stream().read()
    if not content_bytes:
        return None, "empty_content"

    content_type, other_mime = _detect_content_type(record, content_bytes)

    id_ = record.rec_headers.get("WARC-Record-ID", None)
    if not id_:
        # ARC records do not carry WARC-Record-ID, so synthesize a stable id.
        date_for_id = record.rec_headers.get("archive-date", "")
        id_ = f"arc:{url}:{date_for_id}:{record_index}"

    date = record.rec_headers.get("WARC-Date", None)
    if not date:
        try:
            date = dict(record.rec_headers.headers)["archive-date"]
        except KeyError:
            date = None

    # Use inner HTTP Content-Type as the canonical mime_type stored in output.
    mime_type = record.rec_headers.get("WARC-Identified-Payload-Type", None)
    if not mime_type:
        mime_type = _http_content_type(record)
    if not mime_type:
        mime_type = record.rec_headers.get("content-type", "unknown")
    mime_type = _normalize_mime(mime_type)

    decoded_text = None
    if content_type in ("HTML", "Plain Text"):
        try:
            decoded_text = content_bytes.decode("utf-8", errors="ignore")
        except Exception:
            decoded_text = None

    content_hash = hashlib.sha1(content_bytes).hexdigest()
    near_sig = _near_duplicate_signature(decoded_text) if decoded_text else None
    language = _guess_language(decoded_text) if decoded_text else "Unknown"
    normalized_text = _normalize_text(decoded_text) if decoded_text else ""
    is_empty_text = decoded_text is not None and len(normalized_text) == 0
    is_error = _is_error_page(url, decoded_text or "") if decoded_text else False

    return {
        "id": id_,
        "url": url,
        "date": date,
        "content_type": content_type,
        "mime_type": mime_type,
        "other_mime": other_mime,
        "content_size_bytes": len(content_bytes),
        "content_hash": content_hash,
        "near_signature": near_sig,
        "language": language,
        "is_empty_text": is_empty_text,
        "is_error_page": is_error,
    }, None


def _open_archive(path: str):
    if path.endswith(".gz"):
        return gzip.open(path, "rb")
    return open(path, "rb")


def _atomic_write_json(path: str, payload: dict):
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    os.replace(tmp, path)


def _atomic_write_domains(path: str, domains: set[str]):
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        for domain in sorted(domains):
            f.write(domain + "\n")
    os.replace(tmp, path)


def _iter_archive_paths(input_path: str, recursive: bool = True, include_wat: bool = False) -> Iterable[str]:
    path = Path(input_path)
    if path.is_file():
        yield str(path)
        return

    if not path.is_dir():
        raise FileNotFoundError(f"Path not found: {input_path}")

    patterns = ["*.warc", "*.warc.gz", "*.arc", "*.arc.gz"]
    if include_wat:
        patterns.extend(["*.wat", "*.wat.gz"])
    globber = path.rglob if recursive else path.glob
    for pattern in patterns:
        for p in globber(pattern):
            if p.is_file():
                yield str(p)


def _audit_file(
    archive_path: str,
    progress_every_records: int = 0,
    on_progress=None,
    capture_domain_date_content: bool = False,
    date_granularity: str = "month",
):
    from warcio.archiveiterator import ArchiveIterator

    total_records = 0
    parsed_records = 0
    content_types = Counter({k: 0 for k in CANONICAL_CONTENT_TYPES})
    mime_types = Counter()
    other_mime_types = Counter()  # raw MIME strings that resolved to 'other'
    domains = Counter()
    tlds = Counter()
    years = Counter()
    languages = Counter({k: 0 for k in LANGUAGE_BUCKETS})
    quality = Counter({k: 0 for k in QUALITY_BUCKETS})
    domain_date_content_counts = Counter()

    unique_urls = set()
    unique_url_hashes = set()
    unique_domains = set()
    seen_hashes = set()
    seen_near_signatures = set()
    min_date = None
    max_date = None

    with _open_archive(archive_path) as stream:
        for record_index, record in enumerate(ArchiveIterator(stream)):
            total_records += 1
            if on_progress and progress_every_records > 0 and total_records % progress_every_records == 0:
                on_progress(total_records, parsed_records)
            try:
                extracted, reason = _extract_record(record, record_index)
            except Exception:
                quality["extraction_failures"] += 1
                continue

            if not extracted:
                if reason and not reason.startswith("skip_"):
                    quality["corrupted_documents"] += 1
                continue

            parsed_records += 1
            content_type = extracted.get("content_type", "Other")
            if content_type not in CANONICAL_CONTENT_TYPES:
                content_type = "Other"
            content_types[content_type] += 1
            mime_types[extracted.get("mime_type", "unknown")] += 1
            if content_type == "Other":
                other_mime = extracted.get("mime_type") or extracted.get("other_mime") or "unknown"
                other_mime_types[other_mime] += 1

            url = extracted.get("url", "")
            domain = ""
            if url:
                unique_urls.add(url)
                unique_url_hashes.add(hashlib.sha1(url.encode("utf-8")).hexdigest())
                parsed = urlparse(url)
                domain = parsed.netloc.lower().strip(".")
                if domain:
                    unique_domains.add(domain)
                    domains[domain] += 1
                    tlds[_extract_tld(domain)] += 1

            date = extracted.get("date", "")
            dt = _parse_iso_date(date)
            if dt:
                if min_date is None or dt < min_date:
                    min_date = dt
                if max_date is None or dt > max_date:
                    max_date = dt
                years[f"{dt.year:04d}"] += 1
            elif date:
                years[str(date)[:4]] += 1

            if capture_domain_date_content and domain:
                bucket = _date_bucket(dt, date, date_granularity)
                ctype = extracted.get("content_type", "Other")
                if ctype not in CANONICAL_CONTENT_TYPES:
                    ctype = "Other"
                domain_date_content_counts[(domain, bucket, ctype)] += 1

            languages[extracted.get("language", "Unknown")] += 1

            if extracted.get("is_empty_text", False):
                quality["empty_documents"] += 1

            content_hash = extracted.get("content_hash")
            if content_hash in seen_hashes:
                quality["duplicate_documents"] += 1
            else:
                seen_hashes.add(content_hash)

            near_signature = extracted.get("near_signature")
            if near_signature:
                if near_signature in seen_near_signatures:
                    quality["near_duplicates"] += 1
                else:
                    seen_near_signatures.add(near_signature)

            if extracted.get("is_error_page", False):
                quality["error_pages"] += 1

    classified_records = sum(content_types.values())
    if classified_records != parsed_records:
        raise RuntimeError(
            f"Canonical content type mismatch for {archive_path}: "
            f"classified={classified_records} parsed={parsed_records}"
        )

    return {
        "file": archive_path,
        "total_records_seen": total_records,
        "parsed_records": parsed_records,
        "content_types": dict(content_types),
        "mime_types": dict(mime_types),
        "other_mime_types": dict(other_mime_types),
        "domains": dict(domains),
        "tlds": dict(tlds),
        "years": dict(years),
        "languages": dict(languages),
        "quality": dict(quality),
        "unique_url_count": len(unique_urls),
        "unique_domain_count": len(unique_domains),
        "unique_domains": sorted(unique_domains),
        "_unique_url_hashes": unique_url_hashes,
        "_domain_date_content_counts": domain_date_content_counts,
        "min_crawl_date": min_date.isoformat() if min_date else None,
        "max_crawl_date": max_date.isoformat() if max_date else None,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Count archive records and summarize content types for WARC/ARC files."
    )
    parser.add_argument(
        "input_path",
        help="Path to one archive file or a directory containing archive files",
    )
    parser.add_argument(
        "--top-n",
        type=int,
        default=15,
        help="How many domains / MIME types to print (default: 15)",
    )
    parser.add_argument(
        "--no-recursive",
        action="store_true",
        help="When input_path is a directory, scan only one level (no recursion)",
    )
    parser.add_argument(
        "--max-files",
        type=int,
        default=0,
        help="Limit number of files to audit (0 = all)",
    )
    parser.add_argument(
        "--per-file",
        action="store_true",
        help="Print per-file summary lines in addition to aggregate output",
    )
    parser.add_argument(
        "--json-out",
        default=None,
        help="Optional output path for full JSON report",
    )
    parser.add_argument(
        "--csv-out",
        default=None,
        help="Optional output path for per-file CSV summary",
    )
    parser.add_argument(
        "--include-wat",
        action="store_true",
        help="Also include .wat and .wat.gz files in directory scans",
    )
    parser.add_argument(
        "--all-domains-out",
        default=None,
        help="Optional output path for complete unique domain list (one per line)",
    )
    parser.add_argument(
        "--domain-date-content-out",
        default=None,
        help="Optional CSV path for aggregated rows: domain,date_bucket,content_type,count",
    )
    parser.add_argument(
        "--date-granularity",
        choices=("day", "month", "year"),
        default="month",
        help="Date bucket granularity for --domain-date-content-out (default: month)",
    )
    parser.add_argument(
        "--progress-every-files",
        type=int,
        default=1,
        help="Print top-level progress every N examined files (default: 1)",
    )
    parser.add_argument(
        "--progress-every-records",
        type=int,
        default=250000,
        help="Print in-file heartbeat every N records (default: 250000, 0 to disable)",
    )
    parser.add_argument(
        "--checkpoint-every-files",
        type=int,
        default=1,
        help="Write intermediate JSON/domain outputs every N examined files (default: 1)",
    )
    args = parser.parse_args()

    input_path = os.path.abspath(args.input_path)
    if not os.path.exists(input_path):
        raise SystemExit(f"Path not found: {input_path}")

    file_paths = list(
        _iter_archive_paths(
            input_path,
            recursive=not args.no_recursive,
            include_wat=args.include_wat,
        )
    )
    if args.max_files and args.max_files > 0:
        file_paths = file_paths[:args.max_files]

    if not file_paths:
        print(f"No archive files found under: {input_path}", flush=True)

    total_files = len(file_paths)
    started_at = time.monotonic()

    csv_out = os.path.abspath(args.csv_out) if args.csv_out else None
    json_out = os.path.abspath(args.json_out) if args.json_out else None
    domains_out = os.path.abspath(args.all_domains_out) if args.all_domains_out else None
    domain_date_content_out = os.path.abspath(args.domain_date_content_out) if args.domain_date_content_out else None

    if csv_out:
        with open(csv_out, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "file",
                "total_records_seen",
                "parsed_records",
                "parse_rate",
                "unique_domains",
                "unique_urls",
                "min_crawl_date",
                "max_crawl_date",
            ])

    aggregate_total_records = 0
    aggregate_parsed_records = 0
    aggregate_content_types = Counter({k: 0 for k in CANONICAL_CONTENT_TYPES})
    aggregate_mime_types = Counter()
    aggregate_other_mime_types = Counter()
    aggregate_domains = Counter()
    aggregate_tlds = Counter()
    aggregate_years = Counter()
    aggregate_languages = Counter({k: 0 for k in LANGUAGE_BUCKETS})
    aggregate_quality = Counter({k: 0 for k in QUALITY_BUCKETS})
    all_unique_domains = set()
    all_unique_url_hashes = set()
    aggregate_domain_date_content = Counter()
    min_crawl_date = None
    max_crawl_date = None
    per_file_results = []
    files_examined = 0
    files_succeeded = 0
    files_failed = 0

    def _build_report(is_partial: bool) -> dict:
        elapsed_seconds = max(time.monotonic() - started_at, 1e-9)
        files_per_min = files_examined / (elapsed_seconds / 60.0)
        files_remaining = max(total_files - files_examined, 0)
        eta_minutes = (files_remaining / files_per_min) if files_per_min > 0 else None

        parse_rate = _safe_percent(aggregate_parsed_records, aggregate_total_records)
        return {
            "input_path": input_path,
            "files_total": total_files,
            "files_examined": files_examined,
            "files_succeeded": files_succeeded,
            "files_failed": files_failed,
            "files_remaining": files_remaining,
            "files_per_minute": files_per_min,
            "eta_minutes": eta_minutes,
            "is_partial": is_partial,
            "total_records_seen": aggregate_total_records,
            "parsed_records": aggregate_parsed_records,
            "parse_rate": parse_rate,
            "unique_domain_count": len(all_unique_domains),
            "unique_url_count": len(all_unique_url_hashes),
            "min_crawl_date": min_crawl_date.isoformat() if min_crawl_date else None,
            "max_crawl_date": max_crawl_date.isoformat() if max_crawl_date else None,
            "content_types": dict(aggregate_content_types),
            "mime_types": dict(aggregate_mime_types),
            "other_mime_types": dict(aggregate_other_mime_types),
            "domains": dict(aggregate_domains),
            "tlds": dict(aggregate_tlds),
            "years": dict(aggregate_years),
            "languages": dict(aggregate_languages),
            "quality": dict(aggregate_quality),
            "all_unique_domains": sorted(all_unique_domains),
            "per_file": per_file_results,
        }

    def _write_checkpoint(force: bool = False, final: bool = False):
        if not force and args.checkpoint_every_files > 0:
            if files_examined == 0 or files_examined % args.checkpoint_every_files != 0:
                return

        report = _build_report(is_partial=not final)
        if json_out:
            _atomic_write_json(json_out, report)
        if domains_out:
            _atomic_write_domains(domains_out, all_unique_domains)

    print(f"Input path: {input_path}", flush=True)
    print(f"Total files discovered: {total_files}", flush=True)

    for file_idx, archive_path in enumerate(file_paths, start=1):
        print(f"Starting file {file_idx}/{total_files}: {archive_path}", flush=True)

        def _on_file_progress(records_seen: int, parsed_seen: int):
            elapsed_seconds = max(time.monotonic() - started_at, 1e-9)
            files_per_min = files_examined / (elapsed_seconds / 60.0)
            files_remaining = max(total_files - files_examined, 0)
            eta_minutes = (files_remaining / files_per_min) if files_per_min > 0 else None
            eta_text = f"{eta_minutes:.1f}" if eta_minutes is not None else "unknown"
            print(
                f"Heartbeat | file={file_idx}/{total_files} | records_in_file={records_seen} "
                f"parsed_in_file={parsed_seen} | examined={files_examined}/{total_files} "
                f"remaining={files_remaining} | files_per_min={files_per_min:.2f} | eta_min={eta_text}",
                flush=True,
            )

        try:
            result = _audit_file(
                archive_path,
                progress_every_records=max(args.progress_every_records, 0),
                on_progress=_on_file_progress if args.progress_every_records > 0 else None,
                capture_domain_date_content=bool(domain_date_content_out),
                date_granularity=args.date_granularity,
            )
        except EOFError:
            # Continue on truncated archives while preserving audit progress.
            files_examined += 1
            files_failed += 1
            print(f"Warning: truncated/corrupt archive skipped tail: {archive_path}", flush=True)
            if args.progress_every_files > 0 and files_examined % args.progress_every_files == 0:
                elapsed_seconds = max(time.monotonic() - started_at, 1e-9)
                files_per_min = files_examined / (elapsed_seconds / 60.0)
                files_remaining = max(total_files - files_examined, 0)
                eta_minutes = (files_remaining / files_per_min) if files_per_min > 0 else None
                eta_text = f"{eta_minutes:.1f}" if eta_minutes is not None else "unknown"
                print(
                    f"Progress | examined={files_examined}/{total_files} succeeded={files_succeeded} "
                    f"failed={files_failed} remaining={files_remaining} files_per_min={files_per_min:.2f} "
                    f"eta_min={eta_text}",
                    flush=True,
                )
            _write_checkpoint(force=False, final=False)
            continue
        except Exception as e:
            files_examined += 1
            files_failed += 1
            print(f"Error: failed to audit {archive_path}: {e}", flush=True)
            _write_checkpoint(force=False, final=False)
            continue

        file_domain_date_content = result.pop("_domain_date_content_counts", Counter())
        aggregate_domain_date_content.update(file_domain_date_content)
        all_unique_url_hashes.update(result.pop("_unique_url_hashes", set()))

        per_file_results.append(result)
        files_examined += 1
        files_succeeded += 1
        aggregate_total_records += result["total_records_seen"]
        aggregate_parsed_records += result["parsed_records"]
        aggregate_content_types.update(result["content_types"])
        aggregate_mime_types.update(result["mime_types"])
        aggregate_other_mime_types.update(result.get("other_mime_types", {}))
        aggregate_domains.update(result["domains"])
        aggregate_tlds.update(result.get("tlds", {}))
        aggregate_years.update(result["years"])
        aggregate_languages.update(result.get("languages", {}))
        aggregate_quality.update(result.get("quality", {}))
        all_unique_domains.update(result.get("unique_domains", []))

        file_min = _parse_iso_date(result.get("min_crawl_date"))
        file_max = _parse_iso_date(result.get("max_crawl_date"))
        if file_min and (min_crawl_date is None or file_min < min_crawl_date):
            min_crawl_date = file_min
        if file_max and (max_crawl_date is None or file_max > max_crawl_date):
            max_crawl_date = file_max

        if csv_out:
            with open(csv_out, "a", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                total = result["total_records_seen"]
                parsed = result["parsed_records"]
                rate = (parsed / total) if total else 0.0
                writer.writerow([
                    result["file"],
                    total,
                    parsed,
                    f"{rate:.6f}",
                    result.get("unique_domain_count", 0),
                    result.get("unique_url_count", 0),
                    result.get("min_crawl_date"),
                    result.get("max_crawl_date"),
                ])

        if args.progress_every_files > 0 and files_examined % args.progress_every_files == 0:
            elapsed_seconds = max(time.monotonic() - started_at, 1e-9)
            files_per_min = files_examined / (elapsed_seconds / 60.0)
            files_remaining = max(total_files - files_examined, 0)
            eta_minutes = (files_remaining / files_per_min) if files_per_min > 0 else None
            eta_text = f"{eta_minutes:.1f}" if eta_minutes is not None else "unknown"
            print(
                f"Progress | examined={files_examined}/{total_files} succeeded={files_succeeded} "
                f"failed={files_failed} remaining={files_remaining} files_per_min={files_per_min:.2f} "
                f"eta_min={eta_text}",
                flush=True,
            )

        _write_checkpoint(force=False, final=False)

    _write_checkpoint(force=True, final=True)

    parse_rate = _safe_percent(aggregate_parsed_records, aggregate_total_records)
    classified_total = sum(aggregate_content_types.values())
    if classified_total != aggregate_parsed_records:
        raise RuntimeError(
            "Canonical content type mismatch in aggregate: "
            f"classified={classified_total} parsed={aggregate_parsed_records}"
        )

    print(f"Input path: {input_path}")
    print(f"Files examined: {files_examined}/{total_files}")
    print(f"Files succeeded: {files_succeeded}")
    print(f"Files failed: {files_failed}")
    print(f"Total archive records seen: {aggregate_total_records}")
    print(f"Records parsed by repo extraction logic: {aggregate_parsed_records}")
    print(f"Parse rate: {parse_rate:.2%}")
    print(f"Unique domains: {len(all_unique_domains)}")
    unique_urls_total = len(all_unique_url_hashes)
    print(f"Unique URLs: {unique_urls_total}")

    if min_crawl_date and max_crawl_date:
        print(f"Date range: {min_crawl_date.date().isoformat()} -> {max_crawl_date.date().isoformat()}")

    if args.per_file:
        print("\nPer-file summary:")
        for item in per_file_results:
            total = item["total_records_seen"]
            parsed = item["parsed_records"]
            rate = (parsed / total) if total else 0.0
            print(
                f"  {item['file']}: total={total} parsed={parsed} "
                f"rate={rate:.2%} unique_domains={item.get('unique_domain_count', 0)} "
                f"unique_urls={item.get('unique_url_count', 0)}"
            )

    print("\nContent types (canonical):")
    for key in CANONICAL_CONTENT_TYPES:
        value = aggregate_content_types.get(key, 0)
        print(f"  {key}: {value}")

    print("\nTop MIME types:")
    for key, value in aggregate_mime_types.most_common(args.top_n):
        print(f"  {key}: {value}")

    print("\nTop domains:")
    for key, value in aggregate_domains.most_common(args.top_n):
        print(f"  {key}: {value}")

    print("\nTop-level domains:")
    for key, value in aggregate_tlds.most_common(args.top_n):
        pct = _safe_percent(value, aggregate_parsed_records) * 100
        print(f"  {key}: {value} ({pct:.2f}%)")

    print("\nLanguage distribution:")
    for key in LANGUAGE_BUCKETS:
        value = aggregate_languages.get(key, 0)
        pct = _safe_percent(value, aggregate_parsed_records) * 100
        print(f"  {key}: {value} ({pct:.2f}%)")

    print("\nContent quality assessment:")
    for key in QUALITY_BUCKETS:
        value = aggregate_quality.get(key, 0)
        pct = _safe_percent(value, aggregate_parsed_records) * 100
        print(f"  {key}: {value} ({pct:.2f}%)")

    other_total = aggregate_content_types.get("Other", 0)
    if other_total > 0:
        print("\nTop MIME types classified as Other:")
        for key, value in aggregate_other_mime_types.most_common(args.top_n):
            print(f"  {key}: {value}")

    print("\nYears:")
    for key, value in aggregate_years.most_common():
        print(f"  {key}: {value}")

    if csv_out:
        print(f"\nWrote per-file CSV report: {csv_out}")

    if domains_out:
        print(f"Wrote all unique domains: {domains_out}")

    if domain_date_content_out:
        with open(domain_date_content_out, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["domain", "date_bucket", "content_type", "count"])
            for (domain, date_bucket, content_type), count in sorted(aggregate_domain_date_content.items()):
                writer.writerow([domain, date_bucket, content_type, count])
        print(f"Wrote domain+date+content_type CSV: {domain_date_content_out}")

    if json_out:
        print(f"Wrote JSON report: {json_out}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())