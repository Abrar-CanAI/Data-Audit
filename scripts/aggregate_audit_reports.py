#!/usr/bin/env python3

"""Combine per-directory audit JSON reports into archive-level totals.

This script merges outputs produced by scripts/audit_content_types.py
(e.g., raw_audit_dir_0001_*.json) and writes:
  - one combined JSON summary
  - one domain distribution CSV (domain + document count + percentage)
  - optional all-unique-domains text file
"""

from __future__ import annotations

import argparse
import csv
import glob
import json
import os
from collections import Counter
from pathlib import Path


def _latest_per_directory(paths: list[str], prefix: str) -> list[str]:
    latest = {}
    for path in paths:
        name = Path(path).name
        if not name.startswith(prefix):
            continue
        directory_name = name[len(prefix):].split("_20", 1)[0]
        current = latest.get(directory_name)
        if current is None or name > Path(current).name:
            latest[directory_name] = path
    return sorted(latest.values())


def _update_counter(target: Counter, payload: dict | None):
    if not payload:
        return
    for key, value in payload.items():
        try:
            target[key] += int(value)
        except (TypeError, ValueError):
            continue


def main() -> int:
    parser = argparse.ArgumentParser(description="Aggregate per-dir raw audit JSON reports.")
    parser.add_argument("reports_dir", help="Directory containing raw_audit_dir_*.json files")
    parser.add_argument(
        "--pattern",
        default="raw_audit_dir_*.json",
        help="Glob pattern for report files inside reports_dir (default: raw_audit_dir_*.json)",
    )
    parser.add_argument(
        "--json-out",
        required=True,
        help="Output path for combined JSON report",
    )
    parser.add_argument(
        "--domains-csv-out",
        required=True,
        help="Output path for combined domain distribution CSV",
    )
    parser.add_argument(
        "--all-domains-out",
        default=None,
        help="Optional output path for all unique domains list",
    )
    parser.add_argument(
        "--domain-date-content-csv-out",
        default=None,
        help="Optional output path for combined domain+date+content_type counts CSV",
    )
    parser.add_argument(
        "--include-partial",
        action="store_true",
        help="Include partial per-dir reports (is_partial=true)",
    )
    args = parser.parse_args()

    reports_dir = os.path.abspath(args.reports_dir)
    search_pattern = os.path.join(reports_dir, args.pattern)
    report_paths = _latest_per_directory(glob.glob(search_pattern), "raw_audit_")

    if not report_paths:
        raise SystemExit(f"No report files found: {search_pattern}")

    aggregate_total_records = 0
    aggregate_parsed_records = 0
    aggregate_unique_url_count = 0

    aggregate_content_types = Counter()
    aggregate_mime_types = Counter()
    aggregate_other_mime_types = Counter()
    aggregate_domains = Counter()
    aggregate_tlds = Counter()
    aggregate_years = Counter()
    aggregate_languages = Counter()
    aggregate_quality = Counter()

    unique_domains = set()
    min_crawl_date = None
    max_crawl_date = None

    reports_seen = 0
    reports_included = 0
    partial_skipped = 0
    files_examined_total = 0
    files_succeeded_total = 0
    files_failed_total = 0

    for report_path in report_paths:
        reports_seen += 1
        with open(report_path, "r", encoding="utf-8") as f:
            report = json.load(f)

        if report.get("is_partial") and not args.include_partial:
            partial_skipped += 1
            continue

        reports_included += 1

        aggregate_total_records += int(report.get("total_records_seen", 0) or 0)
        aggregate_parsed_records += int(report.get("parsed_records", 0) or 0)
        aggregate_unique_url_count += int(report.get("unique_url_count", 0) or 0)

        files_examined_total += int(report.get("files_examined", 0) or 0)
        files_succeeded_total += int(report.get("files_succeeded", 0) or 0)
        files_failed_total += int(report.get("files_failed", 0) or 0)

        _update_counter(aggregate_content_types, report.get("content_types"))
        _update_counter(aggregate_mime_types, report.get("mime_types"))
        _update_counter(aggregate_other_mime_types, report.get("other_mime_types"))
        _update_counter(aggregate_domains, report.get("domains"))
        _update_counter(aggregate_tlds, report.get("tlds"))
        _update_counter(aggregate_years, report.get("years"))
        _update_counter(aggregate_languages, report.get("languages"))
        _update_counter(aggregate_quality, report.get("quality"))

        for domain in report.get("all_unique_domains", []):
            unique_domains.add(domain)

        report_min = report.get("min_crawl_date")
        report_max = report.get("max_crawl_date")
        if report_min and (min_crawl_date is None or report_min < min_crawl_date):
            min_crawl_date = report_min
        if report_max and (max_crawl_date is None or report_max > max_crawl_date):
            max_crawl_date = report_max

    if reports_included == 0:
        raise SystemExit("No reports included after filtering (all reports were partial?)")

    parse_rate = (aggregate_parsed_records / aggregate_total_records) if aggregate_total_records else 0.0
    domain_total_docs = sum(aggregate_domains.values())

    domains_csv_out = os.path.abspath(args.domains_csv_out)
    with open(domains_csv_out, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["domain", "document_count", "percentage_of_domain_docs"])
        for domain, count in aggregate_domains.most_common():
            pct = (count / domain_total_docs * 100.0) if domain_total_docs else 0.0
            writer.writerow([domain, count, f"{pct:.6f}"])

    if args.all_domains_out:
        all_domains_out = os.path.abspath(args.all_domains_out)
        with open(all_domains_out, "w", encoding="utf-8") as f:
            for domain in sorted(unique_domains):
                f.write(domain + "\n")

    if args.domain_date_content_csv_out:
        ddc_counter = Counter()
        ddc_pattern = os.path.join(reports_dir, "raw_domain_date_content_dir_*.csv")
        ddc_paths = _latest_per_directory(glob.glob(ddc_pattern), "raw_domain_date_content_")
        for ddc_path in ddc_paths:
            with open(ddc_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    domain = (row.get("domain") or "").strip()
                    date_bucket = (row.get("date_bucket") or "").strip()
                    content_type = (row.get("content_type") or "").strip()
                    if not domain or not date_bucket or not content_type:
                        continue
                    try:
                        count = int(row.get("count") or 0)
                    except (TypeError, ValueError):
                        continue
                    if count <= 0:
                        continue
                    ddc_counter[(domain, date_bucket, content_type)] += count

        ddc_out = os.path.abspath(args.domain_date_content_csv_out)
        with open(ddc_out, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["domain", "date_bucket", "content_type", "count"])
            for (domain, date_bucket, content_type), count in sorted(ddc_counter.items()):
                writer.writerow([domain, date_bucket, content_type, count])

    combined = {
        "reports_dir": reports_dir,
        "reports_pattern": args.pattern,
        "reports_seen": reports_seen,
        "reports_included": reports_included,
        "reports_partial_skipped": partial_skipped,
        "files_examined_total": files_examined_total,
        "files_succeeded_total": files_succeeded_total,
        "files_failed_total": files_failed_total,
        "total_records_seen": aggregate_total_records,
        "parsed_records": aggregate_parsed_records,
        "parse_rate": parse_rate,
        "unique_domain_count": len(unique_domains),
        "unique_url_count_sum_per_dir": aggregate_unique_url_count,
        "min_crawl_date": min_crawl_date,
        "max_crawl_date": max_crawl_date,
        "domain_total_docs": domain_total_docs,
        "content_types": dict(aggregate_content_types),
        "mime_types": dict(aggregate_mime_types),
        "other_mime_types": dict(aggregate_other_mime_types),
        "domains": dict(aggregate_domains),
        "tlds": dict(aggregate_tlds),
        "years": dict(aggregate_years),
        "languages": dict(aggregate_languages),
        "quality": dict(aggregate_quality),
        "all_unique_domains": sorted(unique_domains),
    }

    json_out = os.path.abspath(args.json_out)
    with open(json_out, "w", encoding="utf-8") as f:
        json.dump(combined, f, indent=2)

    print(f"Reports seen: {reports_seen}")
    print(f"Reports included: {reports_included}")
    print(f"Unique domains: {len(unique_domains)}")
    print(f"Domain CSV: {domains_csv_out}")
    print(f"Combined JSON: {json_out}")
    if args.all_domains_out:
        print(f"All domains list: {os.path.abspath(args.all_domains_out)}")
    if args.domain_date_content_csv_out:
        print(f"Domain+date+content CSV: {os.path.abspath(args.domain_date_content_csv_out)}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
