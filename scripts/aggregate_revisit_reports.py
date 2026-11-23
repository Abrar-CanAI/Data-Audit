#!/usr/bin/env python3
"""
Merge per-directory revisit_sim_dir_*.json files into a single report.

Usage:
    python scripts/aggregate_revisit_reports.py \
        /path/to/final_audit_reports_array_full \
        [--domain-filter tbs-sct.gc.ca]
"""

import argparse
import glob
import json
import os


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("reports_dir", help="Directory containing revisit_sim_dir_*.json files")
    parser.add_argument("--domain-filter", default=None)
    args = parser.parse_args()

    pattern = os.path.join(args.reports_dir, "revisit_sim_dir_*.json")
    files = sorted(glob.glob(pattern))

    if not files:
        print(f"No revisit_sim_dir_*.json files found in {args.reports_dir}")
        return

    print(f"Found {len(files)} per-directory report(s)")

    total_response = total_revisit = total_resource = 0
    total_unchanged = total_changed = total_no_digest = total_no_original = 0
    all_changed_pages: list[dict] = []
    dirs_scanned: list[str] = []

    for fpath in files:
        with open(fpath) as f:
            data = json.load(f)

        dirs_scanned.extend(data.get("directories_scanned", []))
        total_response  += data.get("total_response_records", 0)
        total_revisit   += data.get("total_revisit_records", 0)
        total_resource  += data.get("total_resource_records", 0)

        analysis = data.get("analysis", {})
        total_unchanged   += analysis.get("truly_unchanged_count", 0)
        total_changed     += analysis.get("content_changed_count", 0)
        total_no_digest   += analysis.get("revisit_no_digest_count", 0)
        total_no_original += analysis.get("no_original_response_count", 0)
        all_changed_pages.extend(analysis.get("content_changed_pages", []))

    total_analysed = total_unchanged + total_changed + total_no_digest + total_no_original

    output = {
        "domain_filter": args.domain_filter or "none",
        "reports_merged": len(files),
        "directories_scanned": dirs_scanned,
        "total_response_records": total_response,
        "total_revisit_records": total_revisit,
        "total_resource_records": total_resource,
        "analysis": {
            "total_revisits_analysed": total_analysed,
            "truly_unchanged_count": total_unchanged,
            "content_changed_count": total_changed,
            "revisit_no_digest_count": total_no_digest,
            "no_original_response_count": total_no_original,
            "truly_unchanged_pct": round(total_unchanged / total_analysed * 100, 2) if total_analysed else 0,
            "content_changed_pct": round(total_changed / total_analysed * 100, 2) if total_analysed else 0,
            "content_changed_pages": sorted(all_changed_pages, key=lambda x: x["url"]),
        },
    }

    out_path = os.path.join(args.reports_dir, "combined_revisit_similarity.json")
    with open(out_path, "w") as f:
        json.dump(output, f, indent=2)

    print(f"\n✓ Combined report: {out_path}")
    print(f"  Revisits analysed : {total_analysed:,}")
    print(f"  Truly unchanged   : {total_unchanged:,} ({output['analysis']['truly_unchanged_pct']}%)")
    print(f"  Content CHANGED   : {total_changed:,} ({output['analysis']['content_changed_pct']}%)")
    print(f"  No digest         : {total_no_digest:,}")
    print(f"  No original found : {total_no_original:,}")
    if all_changed_pages:
        print(f"\n  Top changed URLs:")
        for item in sorted(all_changed_pages, key=lambda x: x["url"])[:10]:
            print(f"    {item['url']}")


if __name__ == "__main__":
    main()
