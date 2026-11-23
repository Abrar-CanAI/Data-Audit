#!/usr/bin/env python3
"""
Analyse page change over time by comparing repeated response records for the
same URL across crawl dates.

This avoids relying only on revisit metadata. For each URL with multiple
response records, we compare SHA-1 content hashes computed from record bytes.

Usage:
    python scripts/audit_revisit_similarity.py \
        /path/to/dir_0001 /path/to/dir_0002 \
        --output-dir /path/to/final_audit_reports_array_full \
        --domain-filter tbs-sct.gc.ca

    # Scan all dirs without domain filter (all domains):
    python scripts/audit_revisit_similarity.py /path/to/dir_0001 \
        --output-dir /path/to/final_audit_reports_array_full

Output: revisit_similarity.json in --output-dir
"""

import argparse
import gzip
import hashlib
import json
import os
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse


def _open_archive(path: str):
    return gzip.open(path, "rb") if path.endswith(".gz") else open(path, "rb")


def _domain(url: str) -> str:
    try:
        return urlparse(url).netloc.lower().strip(".")
    except Exception:
        return ""


def _normalize_digest(digest: str | None) -> str | None:
    """Strip algorithm prefix, e.g. 'sha1:ABC123' → 'ABC123'."""
    if not digest:
        return None
    return digest.split(":", 1)[-1].strip() if ":" in digest else digest.strip()


def _parse_iso_date(value: str | None) -> datetime | None:
    if not value:
        return None
    text = value.strip()
    try:
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        return datetime.fromisoformat(text)
    except Exception:
        return None


def scan_directory(dir_path: str, domain_filter: str | None) -> dict:
    from warcio.archiveiterator import ArchiveIterator

    patterns = ["*.warc", "*.warc.gz", "*.arc", "*.arc.gz"]
    files = []
    for pat in patterns:
        files.extend(Path(dir_path).rglob(pat))

    # url -> list of response visits with computed content hash
    url_visits: dict[str, list[dict]] = defaultdict(list)

    files_scanned = 0
    total_response = 0
    total_revisit = 0
    total_resource = 0

    for fpath in sorted(files):
        files_scanned += 1
        try:
            with _open_archive(str(fpath)) as stream:
                for record in ArchiveIterator(stream):
                    rec_type = record.rec_type
                    if rec_type not in ("response", "revisit", "resource"):
                        continue

                    url = record.rec_headers.get("WARC-Target-URI", "")
                    if not url:
                        try:
                            url = dict(record.rec_headers.headers).get("uri", "")
                        except Exception:
                            continue

                    if domain_filter and domain_filter.lower() not in _domain(url):
                        continue

                    date = record.rec_headers.get("WARC-Date", "")

                    if rec_type == "response":
                        try:
                            content_bytes = record.content_stream().read()
                        except Exception:
                            content_bytes = b""

                        computed_hash = hashlib.sha1(content_bytes).hexdigest() if content_bytes else None
                        header_digest = _normalize_digest(
                            record.rec_headers.get("WARC-Payload-Digest")
                            or record.rec_headers.get("WARC-Block-Digest")
                        )

                        url_visits[url].append({
                            "date": date,
                            "content_hash": computed_hash,
                            "header_digest": header_digest,
                            "size_bytes": len(content_bytes),
                        })

                    if rec_type == "response":
                        total_response += 1
                    elif rec_type == "revisit":
                        total_revisit += 1
                    elif rec_type == "resource":
                        total_resource += 1

        except Exception as e:
            print(f"  Warning: skipped {fpath.name}: {e}", flush=True)

    return {
        "directory": str(dir_path),
        "files_scanned": files_scanned,
        "total_response": total_response,
        "total_revisit": total_revisit,
        "total_resource": total_resource,
        "url_visits": dict(url_visits),
    }


def analyse_visits(all_url_visits: dict[str, list[dict]]) -> dict:
    """
    For each URL with 2+ response captures, compare consecutive content hashes
    over time and classify transitions as changed vs unchanged.
    """
    changed_pages = []
    unchanged_pages = []
    urls_with_multiple_responses = 0
    urls_with_any_change = 0
    total_response_comparisons = 0
    changed_comparisons = 0
    unchanged_comparisons = 0
    missing_hash_comparisons = 0

    for url, responses in all_url_visits.items():
        if len(responses) < 2:
            continue

        urls_with_multiple_responses += 1

        ordered = sorted(
            responses,
            key=lambda x: (_parse_iso_date(x.get("date")) is None, _parse_iso_date(x.get("date")) or datetime.min),
        )

        url_had_change = False
        for i in range(1, len(ordered)):
            prev = ordered[i - 1]
            curr = ordered[i]
            total_response_comparisons += 1

            prev_hash = prev.get("content_hash")
            curr_hash = curr.get("content_hash")

            if not prev_hash or not curr_hash:
                missing_hash_comparisons += 1
                continue

            if prev_hash == curr_hash:
                unchanged_comparisons += 1
                unchanged_pages.append({
                    "url": url,
                    "from_date": prev.get("date"),
                    "to_date": curr.get("date"),
                    "hash": curr_hash,
                })
            else:
                changed_comparisons += 1
                url_had_change = True
                changed_pages.append({
                    "url": url,
                    "from_date": prev.get("date"),
                    "to_date": curr.get("date"),
                    "from_hash": prev_hash,
                    "to_hash": curr_hash,
                    "from_size": prev.get("size_bytes"),
                    "to_size": curr.get("size_bytes"),
                })

        if url_had_change:
            urls_with_any_change += 1

    return {
        "total_response_comparisons": total_response_comparisons,
        "changed_comparisons": changed_comparisons,
        "unchanged_comparisons": unchanged_comparisons,
        "missing_hash_comparisons": missing_hash_comparisons,
        "changed_comparison_pct": round(changed_comparisons / total_response_comparisons * 100, 2)
        if total_response_comparisons
        else 0,
        "unchanged_comparison_pct": round(unchanged_comparisons / total_response_comparisons * 100, 2)
        if total_response_comparisons
        else 0,
        "urls_with_multiple_responses": urls_with_multiple_responses,
        "urls_with_any_change": urls_with_any_change,
        "content_changed_pages": sorted(changed_pages, key=lambda x: x["url"])[:200],
        "unchanged_sample": unchanged_pages[:50],
        # Backward-compatible fields consumed by aggregate_revisit_reports.py
        "total_revisits_analysed": total_response_comparisons,
        "truly_unchanged_count": unchanged_comparisons,
        "content_changed_count": changed_comparisons,
        "revisit_no_digest_count": missing_hash_comparisons,
        "no_original_response_count": 0,
        "truly_unchanged_pct": round(unchanged_comparisons / total_response_comparisons * 100, 2)
        if total_response_comparisons
        else 0,
        "content_changed_pct": round(changed_comparisons / total_response_comparisons * 100, 2)
        if total_response_comparisons
        else 0,
    }


def main():
    parser = argparse.ArgumentParser(description="Analyse page change over time using repeated response records.")
    parser.add_argument("directories", nargs="+", help="dir_* paths to scan")
    parser.add_argument("--output-dir", required=True, help="Where to write revisit_similarity.json")
    parser.add_argument(
        "--domain-filter",
        default=None,
        help="Only analyse URLs containing this domain (e.g. tbs-sct.gc.ca)",
    )
    args = parser.parse_args()

    merged_visits: dict[str, list[dict]] = defaultdict(list)
    summary_dirs = []
    total_response = total_revisit = total_resource = 0

    for d in args.directories:
        print(f"\nScanning: {d}", flush=True)
        result = scan_directory(d, args.domain_filter)
        summary_dirs.append({
            "directory": result["directory"],
            "files_scanned": result["files_scanned"],
            "response_records": result["total_response"],
            "revisit_records": result["total_revisit"],
            "resource_records": result["total_resource"],
        })
        total_response += result["total_response"]
        total_revisit  += result["total_revisit"]
        total_resource += result["total_resource"]
        for url, visits in result["url_visits"].items():
            merged_visits[url].extend(visits)
        print(
            f"  response={result['total_response']:,}  "
            f"revisit={result['total_revisit']:,}  "
            f"resource={result['total_resource']:,}",
            flush=True,
        )

    print("\nAnalysing response-hash changes over time...", flush=True)
    analysis = analyse_visits(merged_visits)

    output = {
        "domain_filter": args.domain_filter or "none (all domains)",
        "directories_scanned": args.directories,
        "total_response_records": total_response,
        "total_revisit_records": total_revisit,
        "total_resource_records": total_resource,
        "unique_urls_with_revisits": sum(1 for visits in merged_visits.values() if len(visits) > 1),
        "analysis": analysis,
        "per_directory": summary_dirs,
    }

    os.makedirs(args.output_dir, exist_ok=True)
    out_path = os.path.join(args.output_dir, "revisit_similarity.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)

    print(f"\n✓ Output written to: {out_path}")
    print(f"\n{'='*55}")
    print(f"  Domain filter      : {args.domain_filter or 'all'}")
    print(f"  Response compares  : {analysis['total_response_comparisons']:,}")
    print(f"  URLs with 2+ snaps : {analysis['urls_with_multiple_responses']:,}")
    print(f"  URLs with changes  : {analysis['urls_with_any_change']:,}")
    print(f"  Unchanged compares : {analysis['unchanged_comparisons']:,} ({analysis['unchanged_comparison_pct']}%)")
    print(f"  CHANGED compares   : {analysis['changed_comparisons']:,} ({analysis['changed_comparison_pct']}%)")
    print(f"  Missing-hash comps : {analysis['missing_hash_comparisons']:,}")
    print(f"{'='*55}")
    if analysis["content_changed_pages"]:
        print("\nTop changed URLs:")
        for item in analysis["content_changed_pages"][:10]:
            print(f"  {item['url']}")


if __name__ == "__main__":
    main()
