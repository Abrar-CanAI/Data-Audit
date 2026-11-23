#!/usr/bin/env python3

"""
Pre-publication validation script for combined_raw_audit.json files.

This script performs comprehensive, read-only validation of audit JSON outputs.
It does NOT modify the JSON files or re-run any audit logic.

Usage:
    python scripts/validate_audit_json.py \\
        --archive "3935=/path/to/combined_raw_audit.json" \\
        --archive "7084=/path/to/combined_raw_audit.json" \\
        --archive "10408=/path/to/combined_raw_audit.json"

Output:
    - Per-archive validation results (PASS / WARNING / FAIL for each check)
    - Summary statistics for each archive
    - Overall publication readiness assessment
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, NamedTuple


class ValidationResult(NamedTuple):
    """Result of a single validation check."""
    status: str  # "PASS", "WARNING", "FAIL"
    check_name: str
    reported_value: str | int | float | None
    calculated_value: str | int | float | None
    difference: str | int | float | None
    explanation: str


class ArchiveValidator:
    """Validates a single combined_raw_audit.json file."""

    def __init__(self, archive_name: str, json_path: str):
        self.archive_name = archive_name
        self.json_path = Path(json_path)
        self.results: list[ValidationResult] = []
        self.data: dict[str, Any] = {}
        self.load_json()

    def load_json(self) -> None:
        """Load JSON file."""
        try:
            with open(self.json_path, 'r', encoding='utf-8') as f:
                self.data = json.load(f)
        except Exception as e:
            raise SystemExit(f"Failed to load {self.json_path}: {e}")

    def add_result(
        self,
        status: str,
        check_name: str,
        reported_value: Any = None,
        calculated_value: Any = None,
        difference: Any = None,
        explanation: str = "",
    ) -> None:
        """Add a validation result."""
        self.results.append(
            ValidationResult(
                status=status,
                check_name=check_name,
                reported_value=reported_value,
                calculated_value=calculated_value,
                difference=difference,
                explanation=explanation,
            )
        )

    # ========== CHECK 1: Record Counts ==========

    def check_record_counts(self) -> None:
        """Validate total_records_seen and parsed_records."""
        total_seen = self.data.get("total_records_seen")
        parsed = self.data.get("parsed_records")
        parse_rate_reported = self.data.get("parse_rate")

        # Check 1.1: parsed_records <= total_records_seen
        if total_seen is not None and parsed is not None:
            if parsed <= total_seen:
                self.add_result(
                    "PASS",
                    "Parsed records <= total records",
                    reported_value=f"{parsed:,} / {total_seen:,}",
                )
            else:
                self.add_result(
                    "FAIL",
                    "Parsed records > total records (impossible)",
                    reported_value=f"{parsed:,} > {total_seen:,}",
                    explanation="Parsed records exceed total records seen.",
                )

        # Check 1.2: Parse rate recalculation
        if total_seen and total_seen > 0 and parsed is not None:
            calculated_rate = parsed / total_seen
            if parse_rate_reported is not None:
                diff = abs(calculated_rate - parse_rate_reported)
                if diff < 1e-6:
                    self.add_result(
                        "PASS",
                        "Parse rate calculation",
                        reported_value=f"{parse_rate_reported:.6f}",
                        calculated_value=f"{calculated_rate:.6f}",
                    )
                else:
                    self.add_result(
                        "WARNING",
                        "Parse rate mismatch",
                        reported_value=f"{parse_rate_reported:.6f}",
                        calculated_value=f"{calculated_rate:.6f}",
                        difference=f"{diff:.6e}",
                        explanation=f"Parse rate differs by {diff:.6f}",
                    )
        elif total_seen == 0:
            self.add_result(
                "PASS",
                "Parse rate (zero total records)",
                explanation="Total records is 0; parse rate is undefined.",
            )

    # ========== CHECK 2: Content Type Totals ==========

    def check_content_types(self) -> None:
        """Validate content_types sum."""
        content_types = self.data.get("content_types") or {}
        parsed_records = self.data.get("parsed_records")

        ct_sum = sum(content_types.values())
        
        if parsed_records is not None:
            if ct_sum == parsed_records:
                self.add_result(
                    "PASS",
                    "Content types sum equals parsed_records",
                    reported_value=f"{ct_sum:,}",
                    calculated_value=f"{parsed_records:,}",
                )
            else:
                diff = ct_sum - parsed_records
                self.add_result(
                    "FAIL",
                    "Content types sum mismatch",
                    reported_value=f"{parsed_records:,}",
                    calculated_value=f"{ct_sum:,}",
                    difference=f"{diff:,}",
                    explanation=f"Content type counts sum to {ct_sum:,} but parsed_records is {parsed_records:,}.",
                )
        else:
            self.add_result(
                "WARNING",
                "Content types (no parsed_records to compare)",
                reported_value=f"{ct_sum:,}",
                explanation="No parsed_records field to validate against.",
            )

    # ========== CHECK 3: Language Totals ==========

    def check_language_totals(self) -> None:
        """Validate language distribution."""
        languages = self.data.get("languages") or {}
        parsed_records = self.data.get("parsed_records")

        lang_sum = sum(languages.values())

        # Language counts should sum to parsed_records (each record is classified once)
        if parsed_records is not None:
            if lang_sum == parsed_records:
                self.add_result(
                    "PASS",
                    "Language counts sum to parsed_records",
                    reported_value=f"{lang_sum:,}",
                    calculated_value=f"{parsed_records:,}",
                )
            else:
                diff = lang_sum - parsed_records
                self.add_result(
                    "WARNING",
                    "Language sum mismatch with parsed_records",
                    reported_value=f"{parsed_records:,}",
                    calculated_value=f"{lang_sum:,}",
                    difference=f"{diff:,}",
                    explanation=f"Language totals sum to {lang_sum:,} vs. {parsed_records:,} parsed_records.",
                )
        else:
            self.add_result(
                "WARNING",
                "Language totals (no parsed_records to compare)",
                reported_value=f"{lang_sum:,}",
            )

        # Check for negative or zero language counts
        for lang, count in languages.items():
            if count < 0:
                self.add_result(
                    "FAIL",
                    f"Negative language count: {lang}",
                    reported_value=count,
                    explanation=f"Language '{lang}' has negative count: {count}",
                )

    # ========== CHECK 4: Domain Checks ==========

    def check_domains(self) -> None:
        """Validate domain counts and uniqueness."""
        domains = self.data.get("domains") or {}
        unique_domain_count = self.data.get("unique_domain_count")
        domain_total_docs = self.data.get("domain_total_docs")
        parsed_records = self.data.get("parsed_records")

        # Check 4.1: Unique domain count matches dictionary size
        domain_dict_size = len(domains)
        if unique_domain_count is not None:
            if domain_dict_size == unique_domain_count:
                self.add_result(
                    "PASS",
                    "Unique domain count matches dictionary size",
                    reported_value=unique_domain_count,
                    calculated_value=domain_dict_size,
                )
            else:
                self.add_result(
                    "WARNING",
                    "Unique domain count mismatch",
                    reported_value=unique_domain_count,
                    calculated_value=domain_dict_size,
                    difference=unique_domain_count - domain_dict_size,
                    explanation=f"Field unique_domain_count={unique_domain_count} but dict has {domain_dict_size} entries.",
                )

        # Check 4.2: Domain totals sum
        domain_sum = sum(domains.values())
        if domain_total_docs is not None:
            if domain_sum == domain_total_docs:
                self.add_result(
                    "PASS",
                    "Domain counts sum to domain_total_docs",
                    reported_value=f"{domain_total_docs:,}",
                    calculated_value=f"{domain_sum:,}",
                )
            else:
                diff = domain_sum - domain_total_docs
                self.add_result(
                    "FAIL",
                    "Domain sum mismatch",
                    reported_value=f"{domain_total_docs:,}",
                    calculated_value=f"{domain_sum:,}",
                    difference=f"{diff:,}",
                    explanation=f"Domain counts sum to {domain_sum:,} but domain_total_docs={domain_total_docs}.",
                )

        # Check 4.3: Domain sum should match parsed_records (each doc has one domain)
        if parsed_records is not None and domain_sum != parsed_records:
            self.add_result(
                "WARNING",
                "Domain sum vs. parsed_records",
                reported_value=f"{parsed_records:,}",
                calculated_value=f"{domain_sum:,}",
                difference=f"{parsed_records - domain_sum:,}",
                explanation=f"Domain counts sum to {domain_sum:,} but parsed_records={parsed_records}. "
                           f"This may indicate incomplete domain extraction.",
            )

    # ========== CHECK 5: Date Checks ==========

    def check_dates(self) -> None:
        """Validate crawl date range."""
        min_date = self.data.get("min_crawl_date")
        max_date = self.data.get("max_crawl_date")
        years = self.data.get("years") or {}

        # Check 5.1: min <= max
        if min_date is not None and max_date is not None:
            if min_date <= max_date:
                self.add_result(
                    "PASS",
                    "Date range validity (min <= max)",
                    reported_value=f"{min_date} to {max_date}",
                )
            else:
                self.add_result(
                    "FAIL",
                    "Invalid date range (min > max)",
                    reported_value=f"{min_date} > {max_date}",
                    explanation="Minimum crawl date is after maximum crawl date.",
                )
        elif min_date is None and max_date is None:
            self.add_result(
                "PASS",
                "Date range (no dates found in data)",
                explanation="Both min and max dates are None.",
            )

        # Check 5.2: Validate date format
        if min_date is not None:
            try:
                datetime.fromisoformat(min_date.replace('Z', '+00:00'))
                self.add_result("PASS", f"Min date format valid: {min_date}")
            except Exception as e:
                self.add_result(
                    "WARNING",
                    f"Min date format invalid",
                    reported_value=min_date,
                    explanation=f"Could not parse as ISO format: {e}",
                )

        if max_date is not None:
            try:
                datetime.fromisoformat(max_date.replace('Z', '+00:00'))
                self.add_result("PASS", f"Max date format valid: {max_date}")
            except Exception as e:
                self.add_result(
                    "WARNING",
                    f"Max date format invalid",
                    reported_value=max_date,
                    explanation=f"Could not parse as ISO format: {e}",
                )

        # Check 5.3: Years distribution consistency
        if years:
            years_sum = sum(years.values())
            parsed_records = self.data.get("parsed_records")
            if parsed_records is not None:
                if years_sum == parsed_records:
                    self.add_result(
                        "PASS",
                        "Year distribution sum equals parsed_records",
                        reported_value=f"{years_sum:,}",
                    )
                else:
                    self.add_result(
                        "WARNING",
                        "Year distribution sum mismatch",
                        reported_value=f"{parsed_records:,}",
                        calculated_value=f"{years_sum:,}",
                        difference=f"{years_sum - parsed_records:,}",
                    )

    # ========== CHECK 6: MIME and Content Checks ==========

    def check_mime_totals(self) -> None:
        """Validate MIME-related totals."""
        mime_types = self.data.get("mime_types") or {}
        other_mime_types = self.data.get("other_mime_types") or {}
        content_types = self.data.get("content_types") or {}

        mime_sum = sum(mime_types.values())
        other_sum = sum(other_mime_types.values())
        content_sum = sum(content_types.values())

        # Note: mime_types and other_mime_types are MIME-level breakdowns.
        # content_types are aggregated categories.
        # They need NOT sum to the same total or to parsed_records,
        # as they represent different granularities.

        self.add_result(
            "PASS",
            "MIME types sum",
            reported_value=f"mime_types: {mime_sum:,}, other_mime_types: {other_sum:,}",
            explanation="MIME counts are granular breakdowns; they need not equal content_type totals.",
        )

        # Check for negative MIME counts
        for mime, count in mime_types.items():
            if count < 0:
                self.add_result(
                    "FAIL",
                    f"Negative MIME count: {mime}",
                    reported_value=count,
                )

        for mime, count in other_mime_types.items():
            if count < 0:
                self.add_result(
                    "FAIL",
                    f"Negative other MIME count: {mime}",
                    reported_value=count,
                )

    # ========== CHECK 7: Quality Metrics ==========

    def check_quality_metrics(self) -> None:
        """Validate quality metrics."""
        quality = self.data.get("quality") or {}
        parsed_records = self.data.get("parsed_records")

        expected_metrics = {
            "empty_documents",
            "duplicate_documents",
            "near_duplicates",
            "error_pages",
            "corrupted_documents",
            "extraction_failures",
        }

        # Check 7.1: All expected metrics present
        present_metrics = set(quality.keys())
        missing = expected_metrics - present_metrics
        if missing:
            self.add_result(
                "WARNING",
                "Missing quality metrics",
                reported_value=str(missing),
                explanation=f"Expected metrics {missing} not found in quality object.",
            )

        # Check 7.2: No negative quality counts
        for metric, count in quality.items():
            if isinstance(count, (int, float)) and count < 0:
                self.add_result(
                    "FAIL",
                    f"Negative quality metric: {metric}",
                    reported_value=count,
                    explanation=f"Quality metric '{metric}' is negative: {count}",
                )

        # Check 7.3: Quality metrics should not exceed parsed_records
        if parsed_records is not None:
            for metric, count in quality.items():
                if isinstance(count, (int, float)) and count > parsed_records:
                    self.add_result(
                        "FAIL",
                        f"Quality metric exceeds parsed_records: {metric}",
                        reported_value=f"{metric}={count}, parsed_records={parsed_records}",
                        explanation=f"Quality metric '{metric}' ({count}) exceeds parsed_records ({parsed_records}).",
                    )

        # Check 7.4: Note: Quality categories are NOT mutually exclusive
        # (a record can be both a duplicate and an error page)
        self.add_result(
            "PASS",
            "Quality metrics non-exclusivity (noted)",
            explanation="Quality metrics are not mutually exclusive; individual records can belong to multiple categories.",
        )

    # ========== CHECK 8: File Processing Metadata ==========

    def check_file_processing(self) -> None:
        """Validate file processing metadata."""
        files_examined = self.data.get("files_examined_total")
        files_succeeded = self.data.get("files_succeeded_total")
        files_failed = self.data.get("files_failed_total")

        if files_examined is not None and files_succeeded is not None and files_failed is not None:
            expected_total = files_succeeded + files_failed
            if files_examined == expected_total:
                self.add_result(
                    "PASS",
                    "File processing totals consistency",
                    reported_value=f"{files_examined} = {files_succeeded} + {files_failed}",
                )
            else:
                self.add_result(
                    "WARNING",
                    "File processing totals mismatch",
                    reported_value=f"examined={files_examined}, succeeded={files_succeeded}, failed={files_failed}",
                    explanation=f"Sum of succeeded ({files_succeeded}) + failed ({files_failed}) = {expected_total}, "
                               f"but files_examined_total = {files_examined}",
                )

        # Check for negative file counts
        for field, value in [
            ("files_examined_total", files_examined),
            ("files_succeeded_total", files_succeeded),
            ("files_failed_total", files_failed),
        ]:
            if value is not None and value < 0:
                self.add_result(
                    "FAIL",
                    f"Negative file count: {field}",
                    reported_value=value,
                )

    # ========== CHECK 9: Reports Metadata ==========

    def check_reports_metadata(self) -> None:
        """Validate report aggregation metadata."""
        reports_seen = self.data.get("reports_seen")
        reports_included = self.data.get("reports_included")
        reports_partial_skipped = self.data.get("reports_partial_skipped")

        if (reports_seen is not None and reports_included is not None 
                and reports_partial_skipped is not None):
            expected = reports_included + reports_partial_skipped
            if reports_seen == expected:
                self.add_result(
                    "PASS",
                    "Reports count consistency",
                    reported_value=f"{reports_seen} = {reports_included} + {reports_partial_skipped}",
                )
            else:
                self.add_result(
                    "WARNING",
                    "Reports count mismatch",
                    reported_value=f"seen={reports_seen}, included={reports_included}, skipped={reports_partial_skipped}",
                    difference=reports_seen - expected,
                    explanation=f"Included ({reports_included}) + skipped ({reports_partial_skipped}) = {expected}, "
                               f"but reports_seen = {reports_seen}",
                )

    # ========== CHECK 10: General Sanity Checks ==========

    def check_sanity(self) -> None:
        """General sanity checks across all numeric fields."""
        numeric_fields = [
            "total_records_seen",
            "parsed_records",
            "parse_rate",
            "unique_domain_count",
            "domain_total_docs",
            "reports_seen",
            "reports_included",
            "files_examined_total",
            "files_succeeded_total",
            "files_failed_total",
        ]

        for field in numeric_fields:
            value = self.data.get(field)
            if value is not None:
                if isinstance(value, (int, float)):
                    if value < 0:
                        self.add_result(
                            "FAIL",
                            f"Negative value: {field}",
                            reported_value=value,
                        )

        # Check parse_rate bounds
        parse_rate = self.data.get("parse_rate")
        if parse_rate is not None:
            if not (0.0 <= parse_rate <= 1.0):
                self.add_result(
                    "FAIL",
                    "Parse rate out of bounds",
                    reported_value=parse_rate,
                    explanation="Parse rate should be between 0.0 and 1.0",
                )
            else:
                self.add_result(
                    "PASS",
                    "Parse rate in valid range [0.0, 1.0]",
                    reported_value=f"{parse_rate:.6f}",
                )

    def run_all_checks(self) -> None:
        """Execute all validation checks."""
        self.check_record_counts()
        self.check_content_types()
        self.check_language_totals()
        self.check_domains()
        self.check_dates()
        self.check_mime_totals()
        self.check_quality_metrics()
        self.check_file_processing()
        self.check_reports_metadata()
        self.check_sanity()

    def summarize_results(self) -> dict[str, int]:
        """Summarize result counts."""
        summary = {"PASS": 0, "WARNING": 0, "FAIL": 0}
        for result in self.results:
            summary[result.status] += 1
        return summary

    def print_results(self) -> None:
        """Print validation results."""
        print(f"\n{'=' * 80}")
        print(f"ARCHIVE: {self.archive_name}")
        print(f"File: {self.json_path}")
        print(f"{'=' * 80}\n")

        current_status = None
        for result in self.results:
            if result.status != current_status:
                current_status = result.status
                print(f"\n{result.status}")
                print("-" * 80)

            print(f"  {result.check_name}")
            if result.reported_value is not None:
                print(f"    Reported: {result.reported_value}")
            if result.calculated_value is not None:
                print(f"    Calculated: {result.calculated_value}")
            if result.difference is not None:
                print(f"    Difference: {result.difference}")
            if result.explanation:
                print(f"    {result.explanation}")
            print()

        summary = self.summarize_results()
        print(f"\n{'-' * 80}")
        print(f"SUMMARY for {self.archive_name}:")
        print(f"  PASS: {summary['PASS']}")
        print(f"  WARNING: {summary['WARNING']}")
        print(f"  FAIL: {summary['FAIL']}")
        print(f"{'=' * 80}\n")


def main() -> int:
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Validate combined_raw_audit.json files for publication readiness.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python scripts/validate_audit_json.py \\
    --archive "3935=/path/to/combined_raw_audit.json" \\
    --archive "7084=/path/to/combined_raw_audit.json" \\
    --archive "10408=/path/to/combined_raw_audit.json"
""",
    )
    parser.add_argument(
        "--archive",
        action="append",
        required=True,
        help="Archive to validate in format NAME=PATH (can be used multiple times)",
    )

    args = parser.parse_args()

    if not args.archive:
        parser.print_help()
        return 1

    archives = {}
    for archive_spec in args.archive:
        try:
            name, path = archive_spec.split("=", 1)
            archives[name] = path
        except ValueError:
            print(f"Error: Invalid archive specification: {archive_spec}")
            print("Expected format: NAME=PATH")
            return 1

    # Validate all archives
    validators = []
    for name, path in sorted(archives.items()):
        try:
            validator = ArchiveValidator(name, path)
            validator.run_all_checks()
            validator.print_results()
            validators.append(validator)
        except Exception as e:
            print(f"ERROR processing archive {name}: {e}")
            return 1

    # Overall summary
    print(f"\n{'=' * 80}")
    print("OVERALL VALIDATION SUMMARY")
    print(f"{'=' * 80}\n")

    total_pass = 0
    total_warning = 0
    total_fail = 0

    for validator in validators:
        summary = validator.summarize_results()
        print(f"Archive {validator.archive_name}:")
        print(f"  PASS: {summary['PASS']}")
        print(f"  WARNING: {summary['WARNING']}")
        print(f"  FAIL: {summary['FAIL']}")
        print()

        total_pass += summary['PASS']
        total_warning += summary['WARNING']
        total_fail += summary['FAIL']

    print(f"{'=' * 80}")
    print(f"TOTALS ACROSS ALL ARCHIVES:")
    print(f"  PASS: {total_pass}")
    print(f"  WARNING: {total_warning}")
    print(f"  FAIL: {total_fail}")
    print(f"{'=' * 80}\n")

    if total_fail > 0:
        print("⚠️  PUBLICATION READINESS: NOT READY")
        print("   Critical issues must be resolved before publication.\n")
        return 1
    elif total_warning > 0:
        print("⚠️  PUBLICATION READINESS: CONDITIONAL")
        print("   Warnings should be reviewed. Most are likely acceptable.\n")
        return 0
    else:
        print("✓ PUBLICATION READINESS: READY")
        print("   All validation checks passed.\n")
        return 0


if __name__ == "__main__":
    sys.exit(main())
