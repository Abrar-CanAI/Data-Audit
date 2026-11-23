#!/usr/bin/env python3
"""
Scan WARC/ARC archives in a directory and report raw MIME strings that
fall into the 'other' content type bucket.

Usage:
    python scripts/audit_other_content_types.py /path/to/dir_XXXXX \
        --output-dir /path/to/final_audit_reports_array_full

Output: other_content_type.json in --output-dir
"""

import argparse
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

MIME_TO_CONTENT_TYPE = {
    "text/html": "html",
    "application/xhtml+xml": "html",
    "text/plain": "text",
    "application/pdf": "pdf",
}

EXT_TO_CONTENT_TYPE = {
    ".html": "html",
    ".htm": "html",
    ".xhtml": "html",
    ".pdf": "pdf",
    ".txt": "text",
}


def _normalize_mime(mime: str) -> str:
    return re.sub(r"\s*;\s*", ";", mime.strip().lower())


def _http_content_type(record) -> str | None:
    try:
        if record.http_headers:
            ct = record.http_headers.get_header("Content-Type")
            if ct:
                return ct
    except Exception:
        pass
    return None


def _is_other(record, url: str) -> tuple[bool, str]:
    """Return (is_other, normalized_mime). Mirrors _detect_content_type logic."""
    # Prefer WARC-Identified-Payload-Type, then inner HTTP Content-Type.
    mime_raw = (
        record.rec_headers.get("WARC-Identified-Payload-Type")
        or _http_content_type(record)
        or record.rec_headers.get("content-type")
    )
    if mime_raw:
        mime_norm = _normalize_mime(mime_raw)
        base = mime_norm.split(";")[0]
        if mime_norm in MIME_TO_CONTENT_TYPE or base in MIME_TO_CONTENT_TYPE:
            return False, mime_norm

    url_path = url.split("?")[0].split("#")[0]
    _, ext = os.path.splitext(url_path)
    if ext.lower() in EXT_TO_CONTENT_TYPE:
        return False, _normalize_mime(mime_raw) if mime_raw else "unknown"

    return True, _normalize_mime(mime_raw) if mime_raw else "unknown"


def _open_archive(path: str):
    import gzip
    return gzip.open(path, "rb") if path.endswith(".gz") else open(path, "rb")


def scan_directory(dir_path: str) -> dict:
    from warcio.archiveiterator import ArchiveIterator

    patterns = ["*.warc", "*.warc.gz", "*.arc", "*.arc.gz"]
    files = []
    p = Path(dir_path)
    for pat in patterns:
        files.extend(p.rglob(pat))

    other_mimes: Counter = Counter()
    total_records = 0
    other_count = 0
    files_scanned = 0

    for fpath in sorted(files):
        files_scanned += 1
        print(f"  Scanning: {fpath.name}", flush=True)
        try:
            with _open_archive(str(fpath)) as stream:
                for record in ArchiveIterator(stream):
                    if record.rec_type not in ("response", "conversion"):
                        continue
                    total_records += 1

                    url = record.rec_headers.get("WARC-Target-URI", "")

                    is_other, mime_norm = _is_other(record, url)
                    if is_other:
                        other_count += 1
                        other_mimes[mime_norm] += 1
        except Exception as e:
            print(f"  Warning: skipped {fpath.name}: {e}", flush=True)

    return {
        "directory": str(dir_path),
        "files_scanned": files_scanned,
        "total_response_records": total_records,
        "other_count": other_count,
        "other_percentage": round(other_count / total_records * 100, 2) if total_records else 0.0,
        "other_mime_types": dict(other_mimes.most_common()),
    }


def main():
    parser = argparse.ArgumentParser(description="Audit 'other' content types in WARC/ARC archives.")
    parser.add_argument("directories", nargs="+", help="One or more dir_* paths to scan")
    parser.add_argument("--output-dir", required=True, help="Directory to write other_content_type.json")
    args = parser.parse_args()

    results = []
    for d in args.directories:
        print(f"\nScanning: {d}", flush=True)
        results.append(scan_directory(d))

    # Merge counts across all scanned directories
    merged_mimes: Counter = Counter()
    total_records = 0
    total_other = 0
    for r in results:
        merged_mimes.update(r["other_mime_types"])
        total_records += r["total_response_records"]
        total_other += r["other_count"]

    output = {
        "directories_scanned": args.directories,
        "total_response_records": total_records,
        "total_other_count": total_other,
        "total_other_percentage": round(total_other / total_records * 100, 2) if total_records else 0.0,
        "other_mime_types_merged": dict(merged_mimes.most_common()),
        "per_directory": results,
    }

    os.makedirs(args.output_dir, exist_ok=True)
    out_path = os.path.join(args.output_dir, "other_content_type.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)

    print(f"\n✓ Output written to: {out_path}")
    print(f"  Total 'other' records: {total_other} / {total_records} ({output['total_other_percentage']}%)")
    print(f"  Distinct 'other' MIME types: {len(merged_mimes)}")
    print("\nTop 10 'other' MIME types:")
    for mime, count in merged_mimes.most_common(10):
        print(f"  {count:>8}  {mime}")


if __name__ == "__main__":
    main()
