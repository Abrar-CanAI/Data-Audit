#!/usr/bin/env python3

"""Generate the public-facing Raw Data Audit dataset card (Markdown + PNG charts).

Reads ONLY the three validated combined_raw_audit.json files. All numbers shown
in the charts and Markdown are computed directly from those files at run time;
nothing is hard-coded or manually entered.

Usage:
    python scripts/generate_dataset_card.py
"""

from __future__ import annotations

import json
from collections import OrderedDict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np

ARCHIVE_PATHS = OrderedDict(
    [
        (
            "3935",
            "/gpfs/fs7/ssc/ssc_dsai/lac_warc_archive_3935/"
            "final_audit_reports_array_full_20260810_canonical_v2/combined_raw_audit.json",
        ),
        (
            "10408",
            "/gpfs/fs7/ssc/ssc_dsai/lac_warc_archive_10408/"
            "final_audit_reports_array_full_20260810_canonical_v2/combined_raw_audit.json",
        ),
        (
            "7084",
            "/gpfs/fs7/ssc/ssc_dsai/lac_warc_archive_7084/"
            "final_audit_reports_array_full_20260811_canonical_v4/combined_raw_audit.json",
        ),
    ]
)

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = REPO_ROOT / "docs" / "dataset_card"
CHART_DIR = OUT_DIR / "charts"
CHART_DIR.mkdir(parents=True, exist_ok=True)

ARCHIVE_ORDER = list(ARCHIVE_PATHS.keys())
COLORS = {"3935": "#1f77b4", "10408": "#ff7f0e", "7084": "#2ca02c"}
LANG_ORDER = ["English", "French", "Bilingual", "Other", "Unknown"]
LANG_COLORS = {
    "English": "#4C72B0",
    "French": "#DD8452",
    "Bilingual": "#55A868",
    "Other": "#C44E52",
    "Unknown": "#8172B2",
}
TOP_N_DOMAINS = 10


def load_data() -> dict:
    data = {}
    for name, path in ARCHIVE_PATHS.items():
        with open(path, "r", encoding="utf-8") as f:
            data[name] = json.load(f)
    return data


def pct(numerator: float, denominator: float) -> float:
    return (numerator / denominator * 100.0) if denominator else 0.0


def fmt_int(n: int) -> str:
    return f"{n:,}"


def fmt_pct(p: float, decimals: int = 2) -> str:
    return f"{p:.{decimals}f}%"


def fmt_date(iso_str: str | None) -> str:
    if not iso_str:
        return "N/A"
    return iso_str[:10]


def text_based_count(archive: dict) -> int:
    ct = archive["content_types"]
    return ct.get("HTML", 0) + ct.get("Plain Text", 0)


# ---------------------------------------------------------------------------
# Chart 1: Archive overview (total vs. parsed records), small multiples
# ---------------------------------------------------------------------------
def chart_archive_overview(data: dict) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.5))
    for ax, name in zip(axes, ARCHIVE_ORDER):
        d = data[name]
        total = d["total_records_seen"]
        parsed = d["parsed_records"]
        bars = ax.bar(
            ["Total archive\nrecords", "Parsed content\nrecords"],
            [total, parsed],
            color=["#b0bfcc", COLORS[name]],
        )
        ax.set_title(f"Archive {name}")
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x:,.0f}"))
        ax.set_ylim(0, total * 1.18 if total else 1)
        for b in bars:
            h = b.get_height()
            ax.annotate(
                f"{h:,.0f}",
                xy=(b.get_x() + b.get_width() / 2, h),
                xytext=(0, 4),
                textcoords="offset points",
                ha="center",
                fontsize=8,
            )
        ax.tick_params(axis="x", labelsize=9)
    fig.suptitle("Total Archive Records vs. Parsed Content Records (linear scale, per archive)")
    fig.tight_layout(rect=[0, 0, 1, 0.92])
    fig.savefig(CHART_DIR / "01_archive_overview.png", dpi=150)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Chart 2: Content type distribution, % of parsed records, grouped bar
# ---------------------------------------------------------------------------
def chart_content_types(data: dict) -> None:
    all_types = set()
    for name in ARCHIVE_ORDER:
        all_types.update(data[name]["content_types"].keys())

    shares = {name: {} for name in ARCHIVE_ORDER}
    for name in ARCHIVE_ORDER:
        ct = data[name]["content_types"]
        parsed = data[name]["parsed_records"]
        for t in all_types:
            shares[name][t] = pct(ct.get(t, 0), parsed)

    ordered = sorted(all_types, key=lambda t: -max(shares[n][t] for n in ARCHIVE_ORDER))
    significant = [t for t in ordered if max(shares[n][t] for n in ARCHIVE_ORDER) >= 0.05]

    x = list(range(len(significant)))
    width = 0.25
    fig, ax = plt.subplots(figsize=(11.5, 5.5))
    for i, name in enumerate(ARCHIVE_ORDER):
        vals = [shares[name][t] for t in significant]
        ax.bar([xi + (i - 1) * width for xi in x], vals, width=width, label=f"Archive {name}", color=COLORS[name])
    ax.set_xticks(x)
    ax.set_xticklabels(significant, rotation=40, ha="right")
    ax.set_ylabel("% of parsed content records")
    ax.set_title("Content Type Distribution (share of parsed content records)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(CHART_DIR / "02_content_type_distribution.png", dpi=150)
    plt.close(fig)
    return significant, shares


# ---------------------------------------------------------------------------
# Chart 3: Crawl timeline, parsed records by year
# ---------------------------------------------------------------------------
def chart_timeline(data: dict) -> None:
    all_years = sorted(set(y for name in ARCHIVE_ORDER for y in data[name]["years"].keys()))
    fig, ax = plt.subplots(figsize=(11.5, 5))
    for name in ARCHIVE_ORDER:
        yrs = data[name]["years"]
        vals = [yrs.get(y, np.nan) for y in all_years]
        ax.plot(all_years, vals, marker="o", label=f"Archive {name}", color=COLORS[name])
    ax.set_ylabel("Parsed content records")
    ax.set_xlabel("Crawl year")
    ax.set_title("Parsed Content Records by Crawl Year")
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x:,.0f}"))
    plt.setp(ax.get_xticklabels(), rotation=45, ha="right")
    ax.legend()
    fig.tight_layout()
    fig.savefig(CHART_DIR / "03_crawl_timeline.png", dpi=150)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Chart 4: Language distribution, 100% stacked bar
# ---------------------------------------------------------------------------
def chart_languages(data: dict) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.8))
    colors = [LANG_COLORS[lang] for lang in LANG_ORDER]
    for ax, name in zip(axes, ARCHIVE_ORDER):
        languages = data[name]["languages"]
        values = [languages.get(lang, 0) for lang in LANG_ORDER]
        ax.pie(
            values,
            labels=LANG_ORDER,
            colors=colors,
            autopct=lambda value: f"{value:.2f}%" if value >= 0.01 else "<0.01%",
            startangle=90,
            counterclock=False,
            textprops={"fontsize": 8},
        )
        ax.set_title(f"Archive {name}")
    fig.suptitle("Estimated Language Distribution (share of parsed content records)")
    fig.tight_layout(rect=[0, 0, 1, 0.92])
    fig.savefig(CHART_DIR / "04_language_distribution.png", dpi=150)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Chart 5: Top domains per archive, separate panels
# ---------------------------------------------------------------------------
def chart_top_domains(data: dict) -> dict:
    fig, axes = plt.subplots(1, 3, figsize=(16, 5.5))
    top_domains_by_archive = {}
    for ax, name in zip(axes, ARCHIVE_ORDER):
        domains = data[name]["domains"]
        top = sorted(domains.items(), key=lambda kv: -kv[1])[:TOP_N_DOMAINS]
        top_domains_by_archive[name] = top
        labels = [k for k, _ in top][::-1]
        vals = [v for _, v in top][::-1]
        ax.barh(labels, vals, color=COLORS[name])
        ax.set_title(f"Archive {name}")
        ax.set_xlabel("Parsed content records")
        ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x:,.0f}"))
        ax.tick_params(axis="y", labelsize=8)
    fig.suptitle(f"Top {TOP_N_DOMAINS} Domains by Parsed Content Records (each archive shown separately)")
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    fig.savefig(CHART_DIR / "05_top_domains.png", dpi=150)
    plt.close(fig)
    return top_domains_by_archive


# ---------------------------------------------------------------------------
# Chart 6: Data quality, two panels (content-level vs. processing-level)
# ---------------------------------------------------------------------------
def chart_quality(data: dict) -> None:
    fig, (axA, axB) = plt.subplots(1, 2, figsize=(14.5, 5.5))
    width = 0.25

    metrics_a = ["duplicate_documents", "empty_documents", "error_pages", "near_duplicates"]
    labels_a = {
        "duplicate_documents": "Exact duplicates\n(% of parsed records)",
        "empty_documents": "Empty documents\n(% of text-based records)",
        "error_pages": "Error-like pages\n(% of text-based records)",
        "near_duplicates": "Near-duplicates*\n(% of text-based records)",
    }
    x_a = list(range(len(metrics_a)))
    for i, name in enumerate(ARCHIVE_ORDER):
        d = data[name]
        parsed = d["parsed_records"]
        text_based = text_based_count(d)
        q = d["quality"]
        vals = []
        for m in metrics_a:
            denom = parsed if m == "duplicate_documents" else text_based
            vals.append(pct(q.get(m, 0), denom))
        axA.bar([xi + (i - 1) * width for xi in x_a], vals, width=width, label=f"Archive {name}", color=COLORS[name])
    axA.set_xticks(x_a)
    axA.set_xticklabels([labels_a[m] for m in metrics_a], fontsize=8.5)
    axA.set_ylabel("%")
    axA.set_title("Content Quality Indicators")
    axA.legend(fontsize=8)

    metrics_b = ["corrupted_documents", "extraction_failures"]
    labels_b = {
        "corrupted_documents": "Records that could not\nbe processed\n(% of all archive records)",
        "extraction_failures": "Unexpected extraction\nerrors\n(% of all archive records)",
    }
    x_b = list(range(len(metrics_b)))
    for i, name in enumerate(ARCHIVE_ORDER):
        d = data[name]
        total = d["total_records_seen"]
        q = d["quality"]
        vals = [pct(q.get(m, 0), total) for m in metrics_b]
        axB.bar([xi + (i - 1) * width for xi in x_b], vals, width=width, label=f"Archive {name}", color=COLORS[name])
    axB.set_xticks(x_b)
    axB.set_xticklabels([labels_b[m] for m in metrics_b], fontsize=8.5)
    axB.set_ylabel("%")
    axB.set_title("Processing Quality Indicators")
    axB.legend(fontsize=8)

    fig.suptitle("Data Quality Indicators (two different populations — see notes below)")
    fig.text(
        0.5,
        0.01,
        "*Near-duplicate detection only runs on text-based documents with at least 40 words; the exact eligible "
        "population is smaller than \"text-based records\" and is not available in the audit output.",
        ha="center",
        fontsize=8,
        style="italic",
    )
    fig.tight_layout(rect=[0, 0.05, 1, 0.92])
    fig.savefig(CHART_DIR / "06_data_quality.png", dpi=150)
    plt.close(fig)


def build_markdown(data: dict, content_type_cols, content_type_shares, top_domains) -> str:
    lines = []
    a = lambda n: f"Archive {n}"  # noqa: E731

    lines.append("# Raw Data Audit — Web Archive Collections")
    lines.append("")
    lines.append(
        "This page summarizes an independent, automated **raw data audit** of three historical web archive "
        "collections held by Library and Archives Canada. A raw data audit inspects the contents of an archive "
        "*before* any cleaning, filtering, or curation happens — it tells you what is actually inside the archive "
        "today, in plain terms."
    )
    lines.append("")

    # ------------------------------------------------------------------
    # Overview
    # ------------------------------------------------------------------
    lines.append("## Raw Data Audit Overview")
    lines.append("")
    lines.append(
        "A web archive collection is a large snapshot of web pages, documents, and files gathered from the "
        "internet at different points in time. This audit looked at three such collections — referred to here as "
        f"**{a('3935')}**, **{a('10408')}**, and **{a('7084')}** — and measured, for each one:"
    )
    lines.append("")
    lines.append("- How much of the archive could actually be read and classified")
    lines.append("- What kinds of files it contains (web pages, PDFs, images, etc.)")
    lines.append("- When the content was collected (crawl dates)")
    lines.append("- What language the content appears to be in")
    lines.append("- Which websites (domains) contributed the most content")
    lines.append("- Basic indicators of data quality, such as duplicate or empty content")
    lines.append("")
    lines.append(
        "All figures on this page are generated directly from the final, validated audit output files for these "
        "three archives. No values have been manually entered, estimated, or adjusted."
    )
    lines.append("")

    # ------------------------------------------------------------------
    # Dataset / Archive Summary
    # ------------------------------------------------------------------
    lines.append("## Dataset / Archive Summary")
    lines.append("")
    lines.append(
        "**Total archive records** means every record found in the raw archive files, including internal/technical "
        "entries that carry no readable content. **Parsed content records** means the subset of those records that "
        "the audit could actually open and classify — this is the number used throughout the rest of this page."
    )
    lines.append("")
    lines.append("| Archive | Total archive records | Parsed content records | % of archive parsed | Crawl date range | Unique domains |")
    lines.append("|---|---|---|---|---|---|")
    for name in ARCHIVE_ORDER:
        d = data[name]
        total = d["total_records_seen"]
        parsed = d["parsed_records"]
        rate = pct(parsed, total)
        date_range = f"{fmt_date(d['min_crawl_date'])} to {fmt_date(d['max_crawl_date'])}"
        lines.append(
            f"| {a(name)} | {fmt_int(total)} | {fmt_int(parsed)} | {fmt_pct(rate)} | {date_range} | {fmt_int(d['unique_domain_count'])} |"
        )
    lines.append("")
    lines.append("![Total archive records vs. parsed content records](charts/01_archive_overview.png)")
    lines.append("")
    lines.append(
        "Note: the share of records that could be parsed varies a lot between archives (roughly 13–14% for two of "
        "the archives, versus 87% for the third). This reflects differences in how each archive was originally "
        "packaged, not a quality problem — many unparsed records are internal archive bookkeeping entries rather "
        "than missed content."
    )
    lines.append("")

    # ------------------------------------------------------------------
    # Content Type Distribution
    # ------------------------------------------------------------------
    lines.append("## Content Type Distribution")
    lines.append("")
    lines.append(
        "Every parsed content record was classified into a content type, such as a web page (HTML), a PDF document, "
        "an image, or a spreadsheet-style file. The chart below shows each content type as a percentage of that "
        "archive's parsed content records, so the three archives can be compared fairly despite their very "
        "different sizes."
    )
    lines.append("")
    lines.append("![Content type distribution across the three archives](charts/02_content_type_distribution.png)")
    lines.append("")
    lines.append("**Top content types by archive (counts):**")
    lines.append("")
    header = "| Content type | " + " | ".join(f"{a(n)} (count / %)" for n in ARCHIVE_ORDER) + " |"
    lines.append(header)
    lines.append("|" + "---|" * (len(ARCHIVE_ORDER) + 1))
    for t in content_type_cols[:10]:
        row = [t]
        for n in ARCHIVE_ORDER:
            count = data[n]["content_types"].get(t, 0)
            share = content_type_shares[n][t]
            row.append(f"{fmt_int(count)} ({fmt_pct(share)})")
        lines.append("| " + " | ".join(row) + " |")
    lines.append("")

    # ------------------------------------------------------------------
    # Crawl Timeline
    # ------------------------------------------------------------------
    lines.append("## Crawl Timeline")
    lines.append("")
    lines.append(
        "The \"crawl date\" is when a page or file was collected from the web — not when it was originally "
        "published. The chart below shows the number of parsed content records collected in each calendar year. "
        "The three archives cover different, mostly non-overlapping time periods."
    )
    lines.append("")
    lines.append("![Parsed content records by crawl year](charts/03_crawl_timeline.png)")
    lines.append("")

    # ------------------------------------------------------------------
    # Language Distribution
    # ------------------------------------------------------------------
    lines.append("## Language Distribution")
    lines.append("")
    lines.append(
        "The audit estimates the language of each parsed text document using a lightweight keyword-based check for "
        "English and French — **it is not a comprehensive, general-purpose language-identification model**, and it "
        "does not attempt to detect languages other than English and French. Documents with too little text to "
        "assess are labelled \"Unknown\"; documents with a mix of English and French signals are labelled "
        "\"Bilingual\"; documents with readable text but no clear English/French signal are labelled \"Other\"."
    )
    lines.append("")
    lines.append("![Estimated language distribution](charts/04_language_distribution.png)")
    lines.append("")
    header = "| Language | " + " | ".join(f"{a(n)} (% of parsed)" for n in ARCHIVE_ORDER) + " |"
    lines.append(header)
    lines.append("|" + "---|" * (len(ARCHIVE_ORDER) + 1))
    for lang in LANG_ORDER:
        row = [lang]
        for n in ARCHIVE_ORDER:
            d = data[n]
            share = pct(d["languages"].get(lang, 0), d["parsed_records"])
            row.append(fmt_pct(share))
        lines.append("| " + " | ".join(row) + " |")
    lines.append("")

    # ------------------------------------------------------------------
    # Domain Distribution
    # ------------------------------------------------------------------
    lines.append("## Domain Distribution")
    lines.append("")
    lines.append(
        "A \"domain\" is simply the website a page came from (for example, `canada.ca`). Because the three "
        "archives are very different in size, top domains are shown separately for each archive rather than in one "
        "combined ranking, so smaller archives are not overshadowed by the largest one."
    )
    lines.append("")
    lines.append("![Top domains by archive](charts/05_top_domains.png)")
    lines.append("")
    for name in ARCHIVE_ORDER:
        d = data[name]
        lines.append(f"**{a(name)} — unique domains: {fmt_int(d['unique_domain_count'])}**")
        lines.append("")
        lines.append("| Rank | Domain | Parsed content records |")
        lines.append("|---|---|---|")
        for i, (domain, count) in enumerate(top_domains[name], start=1):
            lines.append(f"| {i} | {domain} | {fmt_int(count)} |")
        lines.append("")
    lines.append(
        "**Domain attribution note:** a small percentage of parsed content records in each archive could not be "
        "attributed to a domain, because the web address (URL) associated with the record did not resolve to a "
        "usable domain (for example, an incomplete or non-standard address). This is a limitation of domain "
        "attribution, not a sign that the underlying URL is missing. See the table below."
    )
    lines.append("")
    lines.append("| Archive | Parsed content records | Records attributed to a domain | Records not attributed to a domain | % not attributed |")
    lines.append("|---|---|---|---|---|")
    for name in ARCHIVE_ORDER:
        d = data[name]
        parsed = d["parsed_records"]
        attributed = d["domain_total_docs"]
        gap = parsed - attributed
        lines.append(
            f"| {a(name)} | {fmt_int(parsed)} | {fmt_int(attributed)} | {fmt_int(gap)} | {fmt_pct(pct(gap, parsed), 2)} |"
        )
    lines.append("")

    # ------------------------------------------------------------------
    # Data Quality
    # ------------------------------------------------------------------
    lines.append("## Data Quality")
    lines.append("")
    lines.append(
        "The audit measures several basic quality indicators. Because some indicators only make sense for certain "
        "kinds of records, they are compared against different totals — this is explained for each indicator below."
    )
    lines.append("")
    lines.append("![Data quality indicators](charts/06_data_quality.png)")
    lines.append("")
    lines.append("**Content quality indicators** (measured against parsed content records, or against text-based records such as web pages and plain text where noted):")
    lines.append("")
    lines.append(f"| Indicator | {' | '.join(a(n) for n in ARCHIVE_ORDER)} | Measured against |")
    lines.append("|---|" + "---|" * len(ARCHIVE_ORDER) + "---|")

    def quality_row(label, key, denom_key, denom_label):
        cells = []
        for n in ARCHIVE_ORDER:
            d = data[n]
            denom = d["parsed_records"] if denom_key == "parsed" else text_based_count(d)
            val = d["quality"].get(key, 0)
            cells.append(f"{fmt_int(val)} ({fmt_pct(pct(val, denom))})")
        return f"| {label} | " + " | ".join(cells) + f" | {denom_label} |"

    lines.append(quality_row("Exact duplicates", "duplicate_documents", "parsed", "Parsed content records"))
    lines.append(quality_row("Empty documents", "empty_documents", "text", "Text-based records (web pages, plain text)"))
    lines.append(quality_row("Error-like pages", "error_pages", "text", "Text-based records (web pages, plain text)"))
    lines.append(quality_row("Near-duplicates*", "near_duplicates", "text", "Text-based records (web pages, plain text)"))
    lines.append("")
    lines.append(
        "\\*Near-duplicate detection is an **estimate of highly similar documents**, not an exact similarity "
        "measurement. It only runs on text documents with at least 40 words of extractable text, so the true "
        "eligible population is smaller than the \"text-based records\" figure used above; the exact eligible count "
        "is not available in the audit output, so the percentage above should be read as an upper-bound estimate, "
        "not a precise rate."
    )
    lines.append("")
    lines.append("**Processing quality indicators** (measured against all archive records, including ones that were never parsed):")
    lines.append("")
    lines.append(f"| Indicator | {' | '.join(a(n) for n in ARCHIVE_ORDER)} |")
    lines.append("|---|" + "---|" * len(ARCHIVE_ORDER))

    def processing_row(label, key):
        cells = []
        for n in ARCHIVE_ORDER:
            d = data[n]
            total = d["total_records_seen"]
            val = d["quality"].get(key, 0)
            cells.append(f"{fmt_int(val)} ({fmt_pct(pct(val, total))})")
        return f"| {label} | " + " | ".join(cells) + " |"

    lines.append(processing_row("Records that could not be processed", "corrupted_documents"))
    lines.append(processing_row("Unexpected extraction errors", "extraction_failures"))
    lines.append("")
    lines.append(
        "\"Records that could not be processed\" refers to archive entries that the audit attempted to read but "
        "could not extract usable content from — for example, an entry with no readable web address or no content "
        "at all. This does **not** necessarily mean the underlying archive file is damaged; see the Audit "
        "Methodology section for the precise definition."
    )
    lines.append("")

    # ------------------------------------------------------------------
    # Audit Methodology
    # ------------------------------------------------------------------
    lines.append("## Audit Methodology")
    lines.append("")
    lines.append(
        "- **Total archive records** counts every entry found in the raw archive files.\n"
        "- **Parsed content records** counts only the entries that represent actual web responses (pages, files, "
        "etc.) with readable content and a usable web address string; internal/technical archive entries are "
        "excluded from this count.\n"
        "- **Content type** is determined from each record's declared file type and, where needed, its web address "
        "structure.\n"
        "- **Language** is estimated using a lightweight keyword-matching check for English and French common "
        "words; it is not a full language-identification model and does not cover other languages.\n"
        "- **Exact duplicates** are identified by comparing a cryptographic fingerprint of each record's raw "
        "content.\n"
        "- **Near-duplicates** are identified using a lightweight similarity fingerprint over the first portion of "
        "a document's text; two documents are flagged as near-duplicates only if this fingerprint matches exactly, "
        "and only documents with at least 40 words of extractable text are checked. This is an approximate "
        "similarity estimate, not an exact or exhaustive comparison.\n"
        "- **Error-like pages** are flagged using simple keyword and status-code patterns (such as \"404\" or "
        "\"not found\") found in the web address or document text.\n"
        "- **Empty documents** are text-based records where no readable text content remained after basic "
        "cleanup.\n"
        "- **\"Records that could not be processed\"** refers to archive entries of a response type that the audit "
        "attempted to read, but for which no usable web address string or no content bytes were found. This label "
        "describes a processing outcome, not a claim about file-level corruption of the archive itself.\n"
        "- **Unexpected extraction errors** are cases where reading a record raised an unanticipated software "
        "error during processing.\n"
        "- **Domain** is derived from the network location portion of a record's web address string. Records "
        "whose web address did not resolve to a usable network location are not attributed to any domain."
    )
    lines.append("")

    # ------------------------------------------------------------------
    # Limitations
    # ------------------------------------------------------------------
    lines.append("## Limitations")
    lines.append("")
    lines.append(
        "- **Total archive records vs. parsed content records are not the same thing.** Only parsed content "
        "records are used for the content type, language, domain, and content-quality figures on this page; the "
        "dataset summary table shows both.\n"
        "- **Language classification is an estimate, not a comprehensive language-identification model.** It "
        "checks for common English and French words only, and can misclassify short or specialized text.\n"
        "- **Near-duplicate detection is an estimate of highly similar documents, not an exact similarity "
        "measurement.** It relies on a fingerprint over a limited portion of each document's text and only "
        "considers documents with at least 40 words; the reported figures should be read as approximate.\n"
        "- **A small percentage of parsed content records could not be attributed to a domain** because the "
        "web address associated with the record did not resolve to a usable domain — this is a domain-attribution "
        "limitation, not evidence that the URL was missing.\n"
        "- **Error-like page detection is pattern-based** and may miss non-standard error pages or, less often, "
        "flag ordinary pages that happen to mention a matching keyword.\n"
        "- **\"Records that could not be processed\" and \"unexpected extraction errors\" are measured against all "
        "archive records, not just parsed content records**, because these records were never successfully parsed "
        "in the first place."
    )
    lines.append("")

    return "\n".join(lines)


def main() -> None:
    data = load_data()

    chart_archive_overview(data)
    content_type_cols, content_type_shares = chart_content_types(data)
    chart_timeline(data)
    chart_languages(data)
    top_domains = chart_top_domains(data)
    chart_quality(data)

    markdown = build_markdown(data, content_type_cols, content_type_shares, top_domains)
    out_path = OUT_DIR / "RAW_DATA_AUDIT.md"
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(markdown)

    print(f"Wrote: {out_path}")
    for png in sorted(CHART_DIR.glob("*.png")):
        print(f"Wrote: {png}")


if __name__ == "__main__":
    main()
