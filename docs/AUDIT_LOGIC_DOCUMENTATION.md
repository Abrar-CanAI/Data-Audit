# Audit Content Types Script - Logic Documentation

## Overview
This document explains all the analytical logic used in `scripts/audit_content_types.py` for auditing WARC/ARC web archives.

---

## 1. Content Type Detection Logic

### 1.1 MIME Type to Content Type Mapping
**Purpose**: Map MIME types and file extensions to standardized content categories.

**Mappings**:
```
MIME_TO_CONTENT_TYPE:
  - text/html → html
  - application/xhtml+xml → html
  - text/plain → text
  - application/pdf → pdf

EXT_TO_CONTENT_TYPE:
  - .html, .htm, .xhtml → html
  - .pdf → pdf
  - .txt → text
```

### 1.2 Content Type Detection Process (`_detect_content_type`)

**Steps**:
1. Extract MIME type from record headers (`WARC-Identified-Payload-Type` for WARC, `content-type` for ARC).
2. If MIME type is in `MIME_TO_CONTENT_TYPE`, return mapped type.
3. If not mapped, extract file extension from URL (strip query params and fragments).
4. If extension is in `EXT_TO_CONTENT_TYPE`, return mapped type.
5. If still unmapped, attempt binary magic detection using `python-magic` library.
6. If magic detection produces a mapped MIME, return the type.
7. Default: return `"other"`.

**Priority Order**: MIME header → URL extension → Binary magic detection → "other"

---

## 2. Domain Extraction and Selection Logic

### 2.1 Domain Extraction (`_extract_tld`)

**Purpose**: Extract top-level domain (TLD) from a full domain name.

**Algorithm**:
1. Normalize domain: lowercase and strip trailing dots.
2. Check for special Canadian/common TLDs:
   - If ends with `.gc.ca` → return `.gc.ca`
   - If ends with `.ca` → return `.ca`
   - If ends with `.com` → return `.com`
3. If no match, split by dots and return last part prefixed with dot.
4. If domain is empty or no parts: return `"unknown"`.

**Examples**:
- `www.example.gc.ca` → `.gc.ca`
- `example.ca` → `.ca`
- `example.com` → `.com`
- `example.co.uk` → `.uk`

### 2.2 Domain Selection from URL (`_extract_record`)

**Purpose**: Extract domain/netloc from URL in WARC record.

**Process**:
1. Get `WARC-Target-URI` or fallback to `uri` header.
2. Parse URL using `urllib.parse.urlparse`.
3. Extract `netloc` (domain).
4. Lowercase and strip dots.
5. Skip if domain is empty.

**Output**: Counts per unique domain and per unique TLD.

---

## 3. Duplicate Detection Logic

### 3.1 Exact Duplicate Detection

**Method**: SHA-1 hash of raw content bytes.

**Process**:
1. Read raw content bytes from WARC record.
2. Compute `SHA-1(content_bytes)` → `content_hash`.
3. Track all seen hashes in `seen_hashes` set.
4. If hash already seen: increment `duplicate_documents` counter.
5. Otherwise: add hash to set.

**Accuracy**: 100% for byte-exact duplicates; does not detect modified copies.

**False Negatives**: Duplicates with minor byte-level changes (encoding, whitespace, metadata) are not detected.

---

### 3.2 Near-Duplicate Detection (`_near_duplicate_signature`)

**Purpose**: Detect very similar documents using 5-word shingling + min-hash signatures.

**Algorithm**:

1. **Word Extraction**:
   - Extract all words (sequences of 2+ letters) from decoded text.
   - Minimum threshold: 40 words (skip short documents).

2. **Truncation**:
   - Keep only first 600 words (focus on opening content).

3. **Shingle Generation**:
   - Create all consecutive 5-word sequences (shingles).
   - Example: `["word1 word2 word3 word4 word5", "word2 word3 word4 word5 word6", ...]`

4. **Min-Hash Signature**:
   - For each of 3 fixed seeds (11, 29, 47):
     - Hash every shingle using MD5: `MD5(f"{seed}:{shingle}")`
     - Convert hash to integer.
     - Keep minimum hash value.
   - Combine 3 min values into signature: `"{min1:x}-{min2:x}-{min3:x}"` (hex format).

5. **Tracking**:
   - Store all unique signatures in `seen_near_signatures` set.
   - If signature already seen: increment `near_duplicates` counter.
   - Otherwise: add signature to set.

**Effective Threshold**:
- Two documents are "near duplicates" if they produce the **exact same 3-part min-hash signature**.
- This is stricter than a loose similarity score (e.g., 80%), but looser than exact duplicates.
- Captures documents with very similar opening content.

**False Positives/Negatives**:
- False positives: Rare; very different documents could theoretically collide on rare seeds.
- False negatives: Common; documents must share significant opening text to match.

---

## 4. Language Detection Logic (`_guess_language`)

**Purpose**: Classify text as English, French, Bilingual, Other, or Unknown.

**Language Hints**:
- English: "the", "and", "for", "with", "this", "that", "from", "have", "not", "you", "your", "about", "can", "will", "was", "were", "are", "is", "on", "in"
- French: "le", "la", "les", "des", "pour", "avec", "dans", "est", "sont", "une", "un", "vous", "nous", "que", "qui", "pas", "sur", "au", "aux", "et"

**Algorithm**:
1. Extract all words (2+ letters) from text; lowercase.
2. If fewer than 20 words: return `"Unknown"`.
3. Count matches in EN_HINTS and FR_HINTS.
4. Calculate total signal = en_count + fr_count.
5. If signal is 0: return `"Other"`.
6. Calculate ratios: en_ratio = en_count / signal, fr_ratio = fr_count / signal.
7. If en_ratio ≥ 0.7: return `"English"`.
8. If fr_ratio ≥ 0.7: return `"French"`.
9. Otherwise: return `"Bilingual"`.

**Limitations**:
- Heuristic-based; depends on presence of common words.
- Does not detect languages other than English/French.
- Can misclassify short texts or specialized terminology.

---

## 5. Error Page Detection Logic (`_is_error_page`)

**Purpose**: Identify HTTP error/redirect pages.

**Method**: Pattern matching in combined URL + first 2000 chars of text.

**Error Patterns**:
- Status codes: `"404"`, `"403"`, `"500"`
- Error keywords: `"error"`, `"not found"`, `"forbidden"`, `"access denied"`, `"service unavailable"`, `"bad request"`

**Algorithm**:
1. Concatenate URL + first 2000 chars of decoded text.
2. Lowercase combined string.
3. Check if any error pattern appears.
4. If match: increment `error_pages` counter.

**False Positives**: Text containing error patterns but not actual error pages.

**False Negatives**: Error pages without standard patterns.

---

## 6. Empty Document Detection

**Purpose**: Identify documents with no text content.

**Algorithm**:
1. Attempt to decode content bytes as UTF-8 (with error handling).
2. Normalize text: collapse whitespace, lowercase, strip.
3. If normalized text is empty string: increment `empty_documents` counter.

**Limitation**: Only applies to HTML/text types (binary formats like PDF are not decoded for this check).

---

## 7. MIME Bucket Classification (`_mime_bucket`)

**Purpose**: Categorize content into broad MIME buckets for reporting.

**Classification Priority**:
1. If MIME starts with `"image/"` → `"Images"`.
2. If MIME is `"application/pdf"` or content_type is `"pdf"` → `"PDF"`.
3. If MIME is `"text/html"`, `"application/xhtml+xml"`, or content_type is `"html"` → `"HTML"`.
4. If MIME contains `"xml"` → `"XML"`.
5. If MIME contains `"json"` → `"JSON"`.
6. If MIME starts with `"text/"` or content_type is `"text"` → `"Plain Text"`.
7. Otherwise → `"Other"`.

**Buckets**:
- HTML (web pages)
- PDF (documents)
- XML (structured markup)
- JSON (structured data)
- Plain Text (unformatted text)
- Images (photos, graphics)
- Other (everything else)

---

## 8. Record Extraction Logic (`_extract_record`)

**Purpose**: Extract metadata and content from a single WARC/ARC record.

**Filtering**:
1. Only process records with `rec_type` in `("response", "conversion")`.
2. Skip metadata-only records (e.g., `request`, `metadata`, `revisit`).

**Extraction Steps**:
1. **URL**: Get from `WARC-Target-URI` or fallback `uri` header.
2. **Content**: Read entire payload from record stream.
3. **Content Type**: Detect using `_detect_content_type()`.
4. **Record ID**: Use `WARC-Record-ID` or synthesize from URL + date.
5. **Date**: Parse from `WARC-Date` or `archive-date`.
6. **MIME Type**: Get from `WARC-Identified-Payload-Type` or `content-type` header.
7. **Text Decoding**: If content_type is HTML/text, decode bytes as UTF-8 (ignore errors).
8. **Hashing**: Compute SHA-1 of raw bytes.
9. **Near-Duplicate Signature**: Compute min-hash signature if decoded text exists.
10. **Language**: Guess language from decoded text.
11. **Empty Text**: Check if normalized text is empty.
12. **Error Page**: Check for error patterns.
13. **MIME Bucket**: Classify into bucket.

**Skip Conditions**:
- Record type not response/conversion → skip.
- No URL found → skip.
- Empty content → skip.

---

## 9. Quality Assessment Metrics

**Quality Buckets**:
1. **empty_documents**: Records with no text content after UTF-8 decoding and whitespace normalization.
2. **duplicate_documents**: Records whose SHA-1 content hash matches a previously seen record.
3. **near_duplicates**: Records whose min-hash signature matches a previously seen signature.
4. **error_pages**: Records matching HTTP error/redirect patterns.
5. **corrupted_documents**: Records that fail extraction (exceptions during parsing).
6. **extraction_failures**: Records that begin extraction but fail at parse stage (separate from corrupted).

**Calculation**:
- Each quality metric counts # of records in that category.
- Percentage = (count / total_parsed_records) × 100.

---

## 10. Date Parsing Logic (`_parse_iso_date`)

**Purpose**: Parse ISO 8601 date strings from archive headers.

**Algorithm**:
1. Strip whitespace from input string.
2. If ends with `"Z"` (UTC indicator): convert to `"+00:00"` format.
3. Use Python `datetime.fromisoformat()` for parsing.
4. Return `datetime` object or `None` if parsing fails.

**Supported Formats**:
- `2023-01-15T12:34:56+00:00`
- `2023-01-15T12:34:56Z`
- `2023-01-15T12:34:56`

---

## 11. Text Normalization Logic (`_normalize_text`)

**Purpose**: Standardize text for comparison and analysis.

**Algorithm**:
1. Replace all sequences of whitespace (spaces, tabs, newlines) with single space.
2. Strip leading/trailing whitespace.
3. Convert to lowercase.

**Output**: Normalized string for empty/error detection and language analysis.

---

## 12. Safe Percentage Calculation (`_safe_percent`)

**Purpose**: Safely divide without zero-division errors.

**Algorithm**:
```
if denominator <= 0:
    return 0.0
else:
    return numerator / denominator
```

---

## 13. Aggregate Logic Across Multiple Files

**Process**:
1. Iterate over all discovered archive files (WARC, ARC, optionally WAT).
2. For each file:
   - Audit using `_audit_file()`.
   - Aggregate counters from `_audit_file()` result.
   - Merge unique domain/URL sets.
   - Track min/max crawl dates.
3. After all files:
   - Calculate final parse_rate = parsed_records / total_records_seen.
   - Sort/rank domains, TLDs, MIME types by frequency.
   - Write combined JSON, per-file CSV, unique domain list.

---

## Summary Table: Logic Metrics and Methods

| Metric | Detection Method | False Positive Risk | False Negative Risk |
|--------|------------------|-------------------|-------------------|
| Exact Duplicates | SHA-1 hash match | Very low | None |
| Near Duplicates | Min-hash signature match | Low (rare collisions) | Moderate (miss similar docs) |
| Error Pages | Keyword/pattern matching | Moderate | High |
| Language | Word hint frequency | Moderate | Moderate |
| Empty Docs | Text normalization | Very low | Very low |
| Content Type | MIME + extension + magic | Low | Low |
| Domains | URL parsing | Very low | Very low |

---

## Recommended Improvements for Future Versions

1. **Near-Duplicate Sensitivity**: Use Jaccard similarity threshold (e.g., ≥0.8) instead of exact min-hash match.
2. **Language Detection**: Integrate a proper NLP library (e.g., `langdetect`, `textblob`) for more languages.
3. **Error Page Detection**: Use HTTP status codes from WARC headers instead of content matching.
4. **Content Type**: Improve magic library fallback; handle edge cases.
5. **Duplicate Strategy**: Consider alternative hashing (e.g., fuzzy hashing for structural similarity).
