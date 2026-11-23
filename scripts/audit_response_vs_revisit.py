#!/usr/bin/env python3
"""
Count response vs revisit records in WARC/ARC archives.

Usage:
    python scripts/audit_response_vs_revisit.py \
        /path/to/dir_0001 /path/to/dir_0002 \
        --output-dir /path/to/final_audit_reports_array_full

Output: response_revisit_counts.json in --output-dir
"""

import argparse
import gzip
import json
import os
from pathlib import Path


def _open_archive(path: str):
    return gzip.open(path, "rb") if path.endswith(".gz") else open(path, "rb")


def scan_directory(dir_path: str) -> dict:
    from warcio.archiveiterator import ArchiveIterator

    patterns = ["*.warc", "*.warc.gz", "*.arc", "*.arc.gz"]
    files = []
    for pat in patterns:
        files.extend(Path(dir_path).rglob(pat))

    files_scanned = 0
    response_count = 0
    revisit_count = 0
    resource_count = 0
    other_record_types = 0

    for fpath in sorted(files):
        files_scanned += 1
        try:
            with _open_archive(str(fpath)) as stream:
                for record in ArchiveIterator(stream):
                    rec_type = record.rec_type
                    if rec_type == "response":
                        response_count += 1
                    elif rec_type == "revisit":
                        revisit_count += 1
                    elif rec_type == "resource":
                        resource_count += 1
                    else:
                        other_record_types += 1
        except Exception as exc:
            print(f"  Warning: skipped {fpath.name}: {exc}", flush=True)

    return {
        "directory": str(dir_path),
        "files_scanned": files_scanned,
        "response_records": response_count,
        "revisit_records": revisit_count,
        "resource_records": resource_count,
        "other_record_types": other_record_types,
    }


def main():
    parser = argparse.ArgumentParser(description="Count response vs revisit records by directory.")
    parser.add_argument("directories", nargs="+", help="dir_* paths to scan")
    parser.add_argument("--output-dir", required=True, help="Where to write response_revisit_counts.json")
    args = parser.parse_args()

    per_directory = []
    total_response = 0
    total_revisit = 0
    total_resource = 0
    total_other_types = 0

    for directory in args.directories:
        print(f"\nScanning: {directory}", flush=True)
        result = scan_directory(directory)
        per_directory.append(result)

        total_response += result["response_records"]
        total_revisit += result["revisit_records"]
        total_resource += result["resource_records"]
        total_other_types += result["other_record_types"]

        print(
            f"  response={result['response_records']:,}  "
            f"revisit={result['revisit_records']:,}  "
            f"resource={result['resource_records']:,}",
            flush=True,
        )

    delta = total_response - total_revisit
    ratio = round(total_revisit / total_response, 6) if total_response else None

    output = {
        "directories_scanned": args.directories,
        "totals": {
            "response_records": total_response,
            "revisit_records": total_revisit,
            "resource_records": total_resource,
            "other_record_types": total_other_types,
        },
        "derived": {
            "response_minus_revisit": delta,
            "revisit_to_response_ratio": ratio,
            "revisit_gt_response": total_revisit > total_response,
        },
        "per_directory": per_directory,
    }

    os.makedirs(args.output_dir, exist_ok=True)
    out_path = os.path.join(args.output_dir, "response_revisit_counts.json")
    with open(out_path, "w", encoding="utf-8") as handle:
        json.dump(output, handle, indent=2)

    print(f"\n✓ Output written to: {out_path}")
    print(f"\n{'='*55}")
    print(f"  Total response records : {total_response:,}")
    print(f"  Total revisit records  : {total_revisit:,}")
    print(f"  Response - Revisit     : {delta:,}")
    if ratio is None:
        print("  Revisit/Response ratio : n/a (no response records)")
    else:
        print(f"  Revisit/Response ratio : {ratio}")
    print(f"{'='*55}")


if __name__ == "__main__":
    main()
