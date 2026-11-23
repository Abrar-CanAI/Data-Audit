#!/usr/bin/env python3

"""Convert final combined raw audit JSON reports into Power BI-friendly CSVs.

Reads one combined_raw_audit.json per archive and writes one CSV per audit
section, with all archives combined and an ``Archive`` column added.

Example:
    python scripts/export_audit_json_to_csv.py \
        --archive 3935=/path/3935/combined_raw_audit.json \
        --archive 7084=/path/7084/combined_raw_audit.json \
        --out-dir /path/powerbi_csv
"""

from __future__ import annotations

import argparse
import csv
import json
import os


# Section name -> (output CSV, key column header)
DICT_SECTIONS = {
    "content_types": ("content_types.csv", "Content Type"),
    "mime_types": ("mime_types.csv", "MIME Type"),
    "other_mime_types": ("other_mime_types.csv", "MIME Type"),
    "domains": ("domains.csv", "Domain"),
    "tlds": ("tlds.csv", "TLD"),
    "years": ("years.csv", "Year"),
    "languages": ("languages.csv", "Language"),
    "quality": ("quality.csv", "Quality Metric"),
}

SUMMARY_FIELDS = (
    "reports_dir",
    "reports_seen",
    "reports_included",
    "reports_partial_skipped",
    "files_examined_total",
    "files_succeeded_total",
    "files_failed_total",
    "total_records_seen",
    "parsed_records",
    "parse_rate",
    "unique_domain_count",
    "unique_url_count_sum_per_dir",
    "min_crawl_date",
    "max_crawl_date",
    "domain_total_docs",
)


def _parse_archive_arg(value: str) -> tuple[str, str]:
    if "=" not in value:
        raise argparse.ArgumentTypeError(
            f"Expected NAME=PATH for --archive, got: {value}"
        )
    name, path = value.split("=", 1)
    name = name.strip()
    path = os.path.abspath(path.strip())
    if not name:
        raise argparse.ArgumentTypeError(f"Empty archive name in: {value}")
    if not os.path.isfile(path):
        raise argparse.ArgumentTypeError(f"JSON not found: {path}")
    return name, path


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Export combined raw audit JSON reports to combined CSVs."
    )
    parser.add_argument(
        "--archive",
        action="append",
        required=True,
        type=_parse_archive_arg,
        metavar="NAME=PATH",
        help="Archive label and path to its combined_raw_audit.json (repeatable)",
    )
    parser.add_argument(
        "--out-dir",
        required=True,
        help="Directory to write CSV files into (created if missing)",
    )
    args = parser.parse_args()

    out_dir = os.path.abspath(args.out_dir)
    os.makedirs(out_dir, exist_ok=True)

    summary_path = os.path.join(out_dir, "audit_summary.csv")
    summary_file = open(summary_path, "w", newline="", encoding="utf-8")
    summary_writer = csv.writer(summary_file)
    summary_writer.writerow(["Archive", *SUMMARY_FIELDS])

    # Keep every section writer open so archives stream out one at a time.
    section_files = {}
    section_writers = {}
    for section, (filename, key_header) in DICT_SECTIONS.items():
        handle = open(os.path.join(out_dir, filename), "w", newline="", encoding="utf-8")
        writer = csv.writer(handle)
        writer.writerow(["Archive", key_header, "Count"])
        section_files[section] = handle
        section_writers[section] = writer

    row_counts = {section: 0 for section in DICT_SECTIONS}

    try:
        for archive_name, json_path in args.archive:
            print(f"Reading {archive_name}: {json_path}", flush=True)
            with open(json_path, "r", encoding="utf-8") as f:
                report = json.load(f)

            # Domain names/counts already live in `domains`.
            report.pop("all_unique_domains", None)

            summary_writer.writerow(
                [archive_name, *(report.get(field, "") for field in SUMMARY_FIELDS)]
            )

            for section, writer in section_writers.items():
                payload = report.get(section) or {}
                for key, count in payload.items():
                    writer.writerow([archive_name, key, count])
                row_counts[section] += len(payload)
                print(f"  {section}: {len(payload)} rows", flush=True)

            del report
    finally:
        summary_file.close()
        for handle in section_files.values():
            handle.close()

    print(f"\nWrote CSVs to: {out_dir}")
    print(f"  audit_summary.csv: {len(args.archive)} rows")
    for section, (filename, _) in DICT_SECTIONS.items():
        print(f"  {filename}: {row_counts[section]} rows")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
