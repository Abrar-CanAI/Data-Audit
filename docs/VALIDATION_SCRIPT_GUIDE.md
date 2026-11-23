# Pre-Publication Validation Script for Audit JSON

## Overview

`scripts/validate_audit_json.py` is a **read-only** validation tool that comprehensively checks the integrity and consistency of `combined_raw_audit.json` files before publication.

**Key Properties:**
- ✅ Does **NOT** modify any JSON files
- ✅ Does **NOT** re-run any audit logic  
- ✅ Does **NOT** regenerate or correct any results
- ✅ Inspects only the final JSON outputs
- ✅ Runs independently; can be executed on pre-existing files

---

## Validation Checks

The script performs 10 categories of checks:

### 1. RECORD COUNTS
- ✓ Verify `parsed_records ≤ total_records_seen`
- ✓ Recalculate `parse_rate` from raw counts
- ✓ Compare recalculated rate with reported value
- ✓ Flag discrepancies (rounding errors vs. calculation errors)

**Expected Relationship:**
```
parse_rate = parsed_records / total_records_seen
```

---

### 2. CONTENT TYPE TOTALS
- ✓ Sum all values in `content_types` dict
- ✓ Verify sum equals `parsed_records`
- ✓ Flag mismatches (indicates incomplete extraction or aggregation errors)

**Expected Relationship:**
```
sum(content_types.values()) == parsed_records
```

Each parsed record is classified into exactly one content type category.

---

### 3. LANGUAGE TOTALS
- ✓ Sum English, French, Bilingual, Other, Unknown categories
- ✓ Compare with `parsed_records`
- ✓ Check for negative counts
- ✓ Validate internal consistency

**Expected Relationship:**
```
sum(languages.values()) == parsed_records
```

Each parsed record receives exactly one language classification.

**Note:** Language counts may NOT match `parsed_records` if the original audit skipped language detection for certain record types. The validation will flag this as a WARNING for user review.

---

### 4. DOMAIN CHECKS
- ✓ Count domains in `domains` dict
- ✓ Compare with `unique_domain_count` field
- ✓ Sum domain document counts
- ✓ Verify against `domain_total_docs`
- ✓ Cross-check with `parsed_records`

**Expected Relationships:**
```
len(domains) == unique_domain_count
sum(domains.values()) == domain_total_docs == parsed_records (ideally)
```

**Note:** Domain sum may differ from `parsed_records` if domain extraction failed for some records or if records had no URL. This is flagged as a WARNING.

---

### 5. DATE CHECKS
- ✓ Validate `min_crawl_date ≤ max_crawl_date`
- ✓ Verify date format (ISO 8601)
- ✓ Validate year distribution against `parsed_records`
- ✓ Flag impossible or malformed dates

**Format Expected:** ISO 8601 (e.g., `2020-01-15T12:30:00Z`)

---

### 6. MIME AND CONTENT CHECKS
- ✓ Validate totals in `mime_types`, `other_mime_types`
- ✓ Check for negative MIME counts
- ✓ Verify internal consistency

**Important Note:**  
These are **NOT** expected to sum to `parsed_records`:
- `mime_types` and `other_mime_types` are granular MIME breakdowns
- `content_types` are aggregated categories
- They represent different views of the same data with different groupings

---

### 7. QUALITY METRICS
- ✓ Check presence of expected metrics:
  - `empty_documents`
  - `duplicate_documents`
  - `near_duplicates`
  - `error_pages`
  - `corrupted_documents`
  - `extraction_failures`
- ✓ Check for negative counts
- ✓ Verify no metric exceeds `parsed_records`

**Important Note:**  
Quality categories are **NOT mutually exclusive**:
- A record can be both a duplicate AND an error page
- Summation will NOT equal `parsed_records`
- Each record can belong to multiple categories
- Validator notes this explicitly

---

### 8. FILE PROCESSING METADATA
- ✓ Verify `files_examined_total == files_succeeded_total + files_failed_total`
- ✓ Check for negative file counts

---

### 9. REPORTS METADATA
- ✓ Verify `reports_seen == reports_included + reports_partial_skipped`
- ✓ Validate report aggregation logic

---

### 10. GENERAL SANITY CHECKS
- ✓ No negative numeric values (where impossible)
- ✓ `parse_rate` bounded in [0.0, 1.0]
- ✓ No missing critical fields

---

## Output Format

The script produces three-level output:

### 1. Per-Archive Detailed Results
```
================================================================================
ARCHIVE: 3935
File: /path/to/combined_raw_audit.json
================================================================================

PASS
--------------------------------------------------------------------------------
  Parse rate calculation
    Reported: 0.135000
    Calculated: 0.135000

  Parsed records <= total records
    Reported: 37,500,000 / 2,769,000,000

WARNING
--------------------------------------------------------------------------------
  Domain sum vs. parsed_records
    Reported: 37,500,000
    Calculated: 37,450,000
    Difference: 50,000
    Indicates: Incomplete domain extraction for ~50K records

FAIL
  None
```

### 2. Per-Archive Summary
```
SUMMARY for 3935:
  PASS: 28
  WARNING: 2
  FAIL: 0
```

### 3. Overall Summary
```
================================================================================
OVERALL VALIDATION SUMMARY
================================================================================

Archive 3935:
  PASS: 28
  WARNING: 2
  FAIL: 0

Archive 7084:
  PASS: 28
  WARNING: 1
  FAIL: 0

Archive 10408:
  PASS: 28
  WARNING: 0
  FAIL: 0

================================================================================
TOTALS ACROSS ALL ARCHIVES:
  PASS: 84
  WARNING: 3
  FAIL: 0
================================================================================

✓ PUBLICATION READINESS: READY
   All validation checks passed.
```

---

## Result Interpretation

### PASS
- Check succeeded
- Reported and calculated values match
- No issues detected

### WARNING
- Potential issue detected
- Likely explainable (e.g., intentional filtering, domain extraction gaps)
- **Review required** but usually acceptable for publication
- Examples:
  - Domain sum ≠ parsed_records (if expected due to missing URLs)
  - Language sum ≠ parsed_records (if language detection was skipped for some records)
  - Date format parsing issue (non-critical if dates are informational)

### FAIL
- **Critical issue** detected
- Data integrity concern
- **Must be resolved** before publication
- Examples:
  - `parsed_records > total_records_seen` (impossible)
  - Negative counts
  - `parse_rate` outside [0, 1]
  - Content type sum ≠ parsed_records (indicates aggregation error)

---

## Usage

### Basic Usage
```bash
python scripts/validate_audit_json.py \
  --archive "3935=/gpfs/fs7/ssc/ssc_dsai/lac_warc_archive_3935/final_audit_reports_array_full/combined_raw_audit.json" \
  --archive "7084=/gpfs/fs7/ssc/ssc_dsai/lac_warc_archive_7084/final_audit_reports_array_full_20260811_canonical_v4/combined_raw_audit.json" \
  --archive "10408=/gpfs/fs7/ssc/ssc_dsai/lac_warc_archive_10408/final_audit_reports_array_full_20260810_canonical_v2/combined_raw_audit.json"
```

### Exit Codes
- **0**: All checks passed OR only WARNINGs (publication conditional)
- **1**: At least one FAIL (publication blocked)

---

## JSON File Structure Reference

The script validates against this expected JSON structure:

```json
{
  "reports_dir": "string",
  "reports_pattern": "string",
  "reports_seen": 12,
  "reports_included": 12,
  "reports_partial_skipped": 0,
  "files_examined_total": 150,
  "files_succeeded_total": 145,
  "files_failed_total": 5,
  
  "total_records_seen": 2769000000,
  "parsed_records": 375000000,
  "parse_rate": 0.135,
  "unique_domain_count": 24540,
  "unique_url_count_sum_per_dir": 500000,
  "domain_total_docs": 375000000,
  
  "min_crawl_date": "2005-01-01T00:00:00Z",
  "max_crawl_date": "2023-12-31T23:59:59Z",
  
  "content_types": {
    "HTML": 150000000,
    "PDF": 50000000,
    "JSON": 20000000,
    ...
  },
  
  "mime_types": {
    "text/html": 150000000,
    "application/pdf": 50000000,
    ...
  },
  
  "other_mime_types": {
    "application/custom-type": 1000,
    ...
  },
  
  "domains": {
    "example.com": 50000,
    "example.ca": 45000,
    ...
  },
  
  "tlds": {
    ".com": 100000,
    ".ca": 95000,
    ...
  },
  
  "years": {
    "2005": 10000,
    "2006": 15000,
    ...
  },
  
  "languages": {
    "English": 140000000,
    "French": 100000000,
    "Bilingual": 60000000,
    "Other": 50000000,
    "Unknown": 25000000
  },
  
  "quality": {
    "empty_documents": 5000,
    "duplicate_documents": 2000,
    "near_duplicates": 120000000,
    "error_pages": 30000000,
    "corrupted_documents": 50000000,
    "extraction_failures": 100
  },
  
  "all_unique_domains": ["example.com", "example.ca", ...]
}
```

---

## Notes for Publication

1. **Do not modify JSON files before validation**
   - Run validation on final outputs as-is
   - Any corrections should be in the audit script, not post-hoc

2. **WARNINGs are informational**
   - Review explanation text for each WARNING
   - Document known discrepancies in publication notes
   - Most WARNINGs are expected and acceptable

3. **FAILs require investigation**
   - Indicates potential data corruption or aggregation errors
   - May require re-running audit or fixing aggregator logic
   - Must be resolved before publication

4. **Domain/URL gaps are normal**
   - Some records may lack valid URLs
   - Domain extraction gaps of 1-5% are acceptable
   - Validate count reflects this in explanation

5. **Metadata is informational**
   - Fields like `reports_dir`, `reports_pattern` are metadata
   - Not critical to data validity
   - Included for reproducibility

---

## Future Enhancements

Possible additions (not implemented in current version):
- Cross-archive comparisons
- Time-series validation (comparing incremental runs)
- Outlier detection in per-domain statistics
- Heuristic quality scoring
- CSV export of validation results
