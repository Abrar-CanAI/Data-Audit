# Raw Data Audit — Web Archive Collections

This page summarizes an independent, automated **raw data audit** of three historical web archive collections held by Library and Archives Canada. A raw data audit inspects the contents of an archive *before* any cleaning, filtering, or curation happens — it tells you what is actually inside the archive today, in plain terms.

## Raw Data Audit Overview

A web archive collection is a large snapshot of web pages, documents, and files gathered from the internet at different points in time. This audit looked at three such collections — referred to here as **Archive 3935**, **Archive 10408**, and **Archive 7084** — and measured, for each one:

- How much of the archive could actually be read and classified
- What kinds of files it contains (web pages, PDFs, images, etc.)
- When the content was collected (crawl dates)
- What language the content appears to be in
- Which websites (domains) contributed the most content
- Basic indicators of data quality, such as duplicate or empty content

All figures on this page are generated directly from the final, validated audit output files for these three archives. No values have been manually entered, estimated, or adjusted.

## Dataset / Archive Summary

**Total archive records** means every record found in the raw archive files, including internal/technical entries that carry no readable content. **Parsed content records** means the subset of those records that the audit could actually open and classify — this is the number used throughout the rest of this page.

| Archive | Total archive records | Parsed content records | % of archive parsed | Crawl date range | Unique domains |
|---|---|---|---|---|---|
| Archive 3935 | 275,944,463 | 37,558,593 | 13.61% | 2013-10-01 to 2016-01-13 | 24,540 |
| Archive 10408 | 210,806,735 | 183,434,619 | 87.02% | 2005-12-12 to 2015-06-09 | 39,606 |
| Archive 7084 | 2,161,878,885 | 291,510,602 | 13.48% | 2016-05-05 to 2026-06-22 | 1,016,668 |

![Total archive records vs. parsed content records](charts/01_archive_overview.png)

Note: the share of records that could be parsed varies a lot between archives (roughly 13–14% for two of the archives, versus 87% for the third). This reflects differences in how each archive was originally packaged, not a quality problem — many unparsed records are internal archive bookkeeping entries rather than missed content.

## Content Type Distribution

Every parsed content record was classified into a content type, such as a web page (HTML), a PDF document, an image, or a spreadsheet-style file. The chart below shows each content type as a percentage of that archive's parsed content records, so the three archives can be compared fairly despite their very different sizes.

![Content type distribution across the three archives](charts/02_content_type_distribution.png)

**Top content types by archive (counts):**

| Content type | Archive 3935 (count / %) | Archive 10408 (count / %) | Archive 7084 (count / %) |
|---|---|---|---|
| HTML | 33,802,133 (90.00%) | 158,701,217 (86.52%) | 251,449,821 (86.26%) |
| Images | 1,977,833 (5.27%) | 18,521,506 (10.10%) | 11,653,191 (4.00%) |
| XML | 435,149 (1.16%) | 194,109 (0.11%) | 7,250,842 (2.49%) |
| Other | 325,159 (0.87%) | 894,415 (0.49%) | 7,210,067 (2.47%) |
| PDF | 542,798 (1.45%) | 3,246,038 (1.77%) | 3,948,327 (1.35%) |
| JavaScript | 54,363 (0.14%) | 179,181 (0.10%) | 2,696,653 (0.93%) |
| JSON | 17,848 (0.05%) | 5,813 (0.00%) | 2,034,984 (0.70%) |
| CSV | 55,236 (0.15%) | 46,696 (0.03%) | 1,651,929 (0.57%) |
| Plain Text | 198,810 (0.53%) | 279,320 (0.15%) | 1,021,734 (0.35%) |
| CSS | 58,765 (0.16%) | 396,181 (0.22%) | 1,058,983 (0.36%) |

## Crawl Timeline

The "crawl date" is when a page or file was collected from the web — not when it was originally published. The chart below shows the number of parsed content records collected in each calendar year. The three archives cover different, mostly non-overlapping time periods.

![Parsed content records by crawl year](charts/03_crawl_timeline.png)

## Language Distribution

The audit estimates the language of each parsed text document using a lightweight keyword-based check for English and French — **it is not a comprehensive, general-purpose language-identification model**, and it does not attempt to detect languages other than English and French. Documents with too little text to assess are labelled "Unknown"; documents with a mix of English and French signals are labelled "Bilingual"; documents with readable text but no clear English/French signal are labelled "Other".

![Estimated language distribution](charts/04_language_distribution.png)

| Language | Archive 3935 (% of parsed) | Archive 10408 (% of parsed) | Archive 7084 (% of parsed) |
|---|---|---|---|
| English | 44.12% | 49.55% | 47.49% |
| French | 29.61% | 23.41% | 26.39% |
| Bilingual | 15.39% | 11.24% | 9.95% |
| Other | 1.09% | 1.44% | 2.65% |
| Unknown | 9.78% | 14.36% | 13.51% |

## Domain Distribution

A "domain" is simply the website a page came from (for example, `canada.ca`). Because the three archives are very different in size, top domains are shown separately for each archive rather than in one combined ranking, so smaller archives are not overshadowed by the largest one.

![Top domains by archive](charts/05_top_domains.png)

**Archive 3935 — unique domains: 24,540**

| Rank | Domain | Parsed content records |
|---|---|---|
| 1 | www.parl.gc.ca | 542,834 |
| 2 | www.tbs-sct.gc.ca | 520,145 |
| 3 | weather.gc.ca | 401,902 |
| 4 | meteo.gc.ca | 396,338 |
| 5 | cas-ncr-nter03.cas-satj.gc.ca | 358,556 |
| 6 | paa-pac.acdi-cida.gc.ca | 339,372 |
| 7 | www.rcip-chin.gc.ca | 338,551 |
| 8 | www.tpsgc-pwgsc.gc.ca | 288,434 |
| 9 | laws-lois.justice.gc.ca | 285,883 |
| 10 | www.fcc-fac.ca | 284,358 |

**Archive 10408 — unique domains: 39,606**

| Rank | Domain | Parsed content records |
|---|---|---|
| 1 | www.hc-sc.gc.ca | 4,038,932 |
| 2 | www.canadabenefits.gc.ca | 2,396,656 |
| 3 | www.prestationsducanada.gc.ca | 2,231,643 |
| 4 | www.phac-aspc.gc.ca | 2,147,769 |
| 5 | pubx.dfait-maeci.gc.ca | 1,976,630 |
| 6 | www.collectionscanada.gc.ca | 1,867,622 |
| 7 | www.parl.gc.ca | 1,594,315 |
| 8 | salt.cose.gc.ca | 1,576,115 |
| 9 | cose.gc.ca | 1,565,607 |
| 10 | psjobs-emploisfp.psc-cfp.gc.ca | 1,485,264 |

**Archive 7084 — unique domains: 1,016,668**

| Rank | Domain | Parsed content records |
|---|---|---|
| 1 | www.canada.ca | 9,989,904 |
| 2 | www150.statcan.gc.ca | 8,767,527 |
| 3 | www.parl.ca | 8,082,944 |
| 4 | cmhg.gc.ca | 6,725,939 |
| 5 | sencanada.ca | 6,505,777 |
| 6 | apps.ourcommons.ca | 5,239,486 |
| 7 | publications.gc.ca | 4,934,587 |
| 8 | www.ourcommons.ca | 4,901,863 |
| 9 | climat.meteo.gc.ca | 4,805,970 |
| 10 | climate.weather.gc.ca | 4,690,391 |

**Domain attribution note:** a small percentage of parsed content records in each archive could not be attributed to a domain, because the web address (URL) associated with the record did not resolve to a usable domain (for example, an incomplete or non-standard address). This is a limitation of domain attribution, not a sign that the underlying URL is missing. See the table below.

| Archive | Parsed content records | Records attributed to a domain | Records not attributed to a domain | % not attributed |
|---|---|---|---|---|
| Archive 3935 | 37,558,593 | 37,366,355 | 192,238 | 0.51% |
| Archive 10408 | 183,434,619 | 183,239,215 | 195,404 | 0.11% |
| Archive 7084 | 291,510,602 | 287,994,961 | 3,515,641 | 1.21% |

## Data Quality

The audit measures several basic quality indicators. Because some indicators only make sense for certain kinds of records, they are compared against different totals — this is explained for each indicator below.

![Data quality indicators](charts/06_data_quality.png)

**Content quality indicators** (measured against parsed content records, or against text-based records such as web pages and plain text where noted):

| Indicator | Archive 3935 | Archive 10408 | Archive 7084 | Measured against |
|---|---|---|---|---|
| Exact duplicates | 356,178 (0.95%) | 25,649,215 (13.98%) | 2,610,543 (0.90%) | Parsed content records |
| Empty documents | 3,858 (0.01%) | 95,102 (0.06%) | 6,178 (0.00%) | Text-based records (web pages, plain text) |
| Error-like pages | 3,063,519 (9.01%) | 19,705,920 (12.40%) | 32,698,061 (12.95%) | Text-based records (web pages, plain text) |
| Near-duplicates* | 30,605,866 (90.01%) | 132,449,287 (83.31%) | 229,342,072 (90.84%) | Text-based records (web pages, plain text) |

\*Near-duplicate detection is an **estimate of highly similar documents**, not an exact similarity measurement. It only runs on text documents with at least 40 words of extractable text, so the true eligible population is smaller than the "text-based records" figure used above; the exact eligible count is not available in the audit output, so the percentage above should be read as an upper-bound estimate, not a precise rate.

**Processing quality indicators** (measured against all archive records, including ones that were never parsed):

| Indicator | Archive 3935 | Archive 10408 | Archive 7084 |
|---|---|---|---|
| Records that could not be processed | 2,816,958 (1.02%) | 4,753,282 (2.25%) | 39,897,990 (1.85%) |
| Unexpected extraction errors | 0 (0.00%) | 0 (0.00%) | 0 (0.00%) |

"Records that could not be processed" refers to archive entries that the audit attempted to read but could not extract usable content from — for example, an entry with no readable web address or no content at all. This does **not** necessarily mean the underlying archive file is damaged; see the Audit Methodology section for the precise definition.

## Audit Methodology

- **Total archive records** counts every entry found in the raw archive files.
- **Parsed content records** counts only the entries that represent actual web responses (pages, files, etc.) with readable content and a usable web address string; internal/technical archive entries are excluded from this count.
- **Content type** is determined from each record's declared file type and, where needed, its web address structure.
- **Language** is estimated using a lightweight keyword-matching check for English and French common words; it is not a full language-identification model and does not cover other languages.
- **Exact duplicates** are identified by comparing a cryptographic fingerprint of each record's raw content.
- **Near-duplicates** are identified using a lightweight similarity fingerprint over the first portion of a document's text; two documents are flagged as near-duplicates only if this fingerprint matches exactly, and only documents with at least 40 words of extractable text are checked. This is an approximate similarity estimate, not an exact or exhaustive comparison.
- **Error-like pages** are flagged using simple keyword and status-code patterns (such as "404" or "not found") found in the web address or document text.
- **Empty documents** are text-based records where no readable text content remained after basic cleanup.
- **"Records that could not be processed"** refers to archive entries of a response type that the audit attempted to read, but for which no usable web address string or no content bytes were found. This label describes a processing outcome, not a claim about file-level corruption of the archive itself.
- **Unexpected extraction errors** are cases where reading a record raised an unanticipated software error during processing.
- **Domain** is derived from the network location portion of a record's web address string. Records whose web address did not resolve to a usable network location are not attributed to any domain.

## Limitations

- **Total archive records vs. parsed content records are not the same thing.** Only parsed content records are used for the content type, language, domain, and content-quality figures on this page; the dataset summary table shows both.
- **Language classification is an estimate, not a comprehensive language-identification model.** It checks for common English and French words only, and can misclassify short or specialized text.
- **Near-duplicate detection is an estimate of highly similar documents, not an exact similarity measurement.** It relies on a fingerprint over a limited portion of each document's text and only considers documents with at least 40 words; the reported figures should be read as approximate.
- **A small percentage of parsed content records could not be attributed to a domain** because the web address associated with the record did not resolve to a usable domain — this is a domain-attribution limitation, not evidence that the URL was missing.
- **Error-like page detection is pattern-based** and may miss non-standard error pages or, less often, flag ordinary pages that happen to mention a matching keyword.
- **"Records that could not be processed" and "unexpected extraction errors" are measured against all archive records, not just parsed content records**, because these records were never successfully parsed in the first place.
