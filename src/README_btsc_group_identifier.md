# BTSC and Device Group-Based Column Identifier

## Overview

This module identifies Brand-to-Self (BTSC) and Device columns from SPSS files using a three-tier strategy with strict quality gates and group-level sparsity control. If a BTSC group is validated, all of its members are included.

## Graphical Pipeline (BTSC)

```
┌───────────────────────────┐
│ Load data + metadata      │
└──────────────┬────────────┘
               │
               ▼
┌───────────────────────────┐
│ Screen numeric columns    │  (non-numeric dropped)
└──────────────┬────────────┘
               │
               ▼
┌───────────────────────────┐
│ 0–100 scale check         │  (≥80% in [0,100])
└──────────────┬────────────┘
               │
               ▼
┌───────────────────────────┐
│ Adaptive cardinality      │  (min unique by N rows)
└──────────────┬────────────┘
               │
               ▼
┌───────────────────────────┐
│ Integer-like ratio ≥0.95  │
│ & multiples-of-5 ≤0.9     │
└──────────────┬────────────┘
               │
               ▼
┌───────────────────────────┐
│ Numeric value-labels only │  (text labels excluded)
└──────────────┬────────────┘
               │
               ▼
┌───────────────────────────┐
│ Group by prefix           │  (e.g., q40_1_*, q50_1_*)
└──────────────┬────────────┘
               │
               ▼
      ┌───────────────────────────────┐
      │ Tier 1: Distribution          │
      │ Agglomerative clustering      │
      └──────────────┬────────────────┘
                     │ groups found?
      ┌──────────────┴───────────────┐
      │                              │
      ▼                              ▼
┌───────────────────────┐    ┌───────────────────────────────┐
│ Group sparsity check  │    │ Tier 2: Vector similarity      │
│ (<50% cols >75% miss) │    │ + clustering                   │
└──────────────┬────────┘    └──────────────┬────────────────┘
               │                             │ groups found?
               │                ┌────────────┴───────────────┐
               │                │                           │
               ▼                ▼                           │
     ┌──────────────────┐  ┌───────────────────────┐         │
     │ Keep valid group │  │ Group sparsity check  │         │
     │ include ALL cols │  │ (<50% cols >75% miss) │         │
     └─────────┬────────┘  └──────────────┬────────┘         │
               │                          │                  │
               └──────────────┬───────────┘                  │
                              ▼                              │
                     ┌──────────────────────┐                │
                     │ Tier 3: Rule-based   │ (fallback)     │
                     │ + group by prefix    │                │
                     └───────────┬──────────┘                │
                                 ▼                           │
                        ┌──────────────────┐                  │
                        │ Keep valid group │──────────────────┘
                        │ include ALL cols │
                        └───────────┬──────┘
                                    ▼
                          ┌──────────────────┐
                          │ Return BTSC set  │
                          └──────────────────┘
```

### Plain‑language guide (BTSC)

- Start with the file and its extra info (metadata from SPSS).
- Keep only number columns; drop text columns.
- Check that most values look like scores between 0 and 100.
- Make sure a column has enough different numbers to be useful (not just 0/1).
- Prefer columns that are mostly whole numbers and not only 0/5/10/… steps.
- If a column’s value labels contain words (e.g., "Strongly agree"), we reject it for BTSC. BTSC labels must be numbers only.
- Group columns that share the same beginning of the name (for example `q40_1_*`).
- Try the best method first: look at the distribution (statistics) of each column and cluster similar ones into groups.
- If that fails, try a backup: look at the meaning of the names/labels using language models and group similar ones.
- If that still fails, use simple rules to find likely BTSC columns and group them.
- Finally, remove a whole group only if most of its columns are almost empty; otherwise keep the group and include ALL its columns.

### Quality Gates (applied before grouping)
- Numeric dtype only
- 0-100 scale compliance: at least 80% of non-missing values in [0, 100]
- Adaptive cardinality: minimum unique values scaled by dataset size
- Integer-likeness: ≥ 95% integer values; multiples-of-5 ratio ≤ 0.9 to avoid 5-point artifacts
- Value-label check: only numeric labels permitted; any text label excludes the column

### Grouping and Sparsity
- Columns are grouped by stable prefix (e.g., `q40_1_*`, `q50_1_*`).
- Group-level sparsity filter: a group is excluded only if ≥ 50% of its columns have > 75% missing data.
- If a group is retained, all its members are marked as BTSC.

## Detection Tiers

### Tier 1 — Distribution-based clustering (primary)
- Compute statistical features per candidate: mean, std, missing rate, cardinality, integer/multiples-of-5 ratios, histogram bins.
- Standardize features and cluster with AgglomerativeClustering.
- Keep clusters with ≥ 2 columns; interpret as BTSC groups.

### Tier 2 — Vector similarity with grouping (fallback)
- Build text embeddings for columns using name + label + value labels.
- Filter by semantic similarity to a BTSC reference.
- Cluster embeddings; keep clusters with ≥ 2 columns.

### Tier 3 — Rule-based fallback (final)
- Individual scoring with the same quality gates.
- Group by prefix and keep plausible sets when tiers 1–2 fail.

## Device Column Identification (summary)

```
All columns
   │
   ├── Keyword screen (name OR value labels contain device terms)
   │
   └── Create embeddings → cosine similarity vs device reference → top matches
```

### Plain‑language guide (Device)

- Find columns whose names or value labels look like they describe the device (mobile/desktop/tablet, etc.).
- Compare their text to a short list of words about devices.
- Return the best matches (usually a single column like `devicetype`).

## Notes and Guarantees
- Text-valued BTSC labels are disallowed; only numeric strings are accepted.
- Empty columns are ignored.
- Missing-data filter at individual-column level is removed; sparsity is enforced at the group level only.
- Detailed debug prints show candidates kept/removed and final groups.

## Usage

### Basic Usage (Both BTSC and Device Columns)
```bash
conda run -n calibrate python src/btsc_group_identifier.py --file "path/to/file.sav"
```

### Identify Only BTSC Columns
```bash
conda run -n calibrate python src/btsc_group_identifier.py --file "path/to/file.sav" --column-type btsc
```

### Identify Only Device Columns
```bash
conda run -n calibrate python src/btsc_group_identifier.py --file "path/to/file.sav" --column-type device
```

### Quiet Mode
```bash
conda run -n calibrate python src/btsc_group_identifier.py --file "path/to/file.sav" --quiet
```

## Example Output
```
Loading SPSS file: survey_data.sav
Total columns: 150

==================================================
BTSC COLUMN IDENTIFICATION
==================================================
After numeric + range + cardinality + label filters: 42 columns
Grouped into 2 prefixes: q40_1_*, q50_1_*
Tier 1 clustering -> groups kept: ['q40_1', 'q50_1']
Group sparsity check passed (extremely sparse ratio < 50%)
Returning all members from kept groups

==================================================
DEVICE COLUMN IDENTIFICATION
==================================================
Candidates from keywords: 3
Top semantic match: devicetype (0.73)
```

## Key Advantages

1. **Three-tier detection**: Distribution → Semantic → Rules.
2. **Strict value-label policy**: BTSC labels must be numeric only.
3. **Group-level sparsity**: Valid groups include all members; very sparse groups are excluded.
4. **Robust to naming**: Prefix grouping and semantic fallback handle variations.
5. **Verbose diagnostics**: Clear reasons for inclusion/exclusion.

## Filtering Criteria Summary

### BTSC Columns (pre-grouping)
| Gate | Check | Criteria |
|------|-------|---------|
| Numeric | dtype | numeric only |
| Scale | range | ≥80% values in [0,100] |
| Cardinality | uniqueness | adaptive min by dataset size |
| Integer-like | ratios | integer ratio ≥ 0.95; multiples-of-5 ≤ 0.9 |
| Labels | value-labels | numeric strings only |

### Group-level
| Gate | Check | Criteria |
|------|-------|---------|
| Sparsity | missingness | exclude group if ≥50% cols have >75% missing |

## Dependencies

- pandas
- numpy
- pyreadstat
- sentence-transformers
- scikit-learn

## Installation

```bash
pip install -r src/requirements_identifier.txt
```

## Integration

This module powers the Streamlit app’s auto-detection in `calibrate_with_autodetect.py`. The three-tier pipeline and group-sparsity logic ensure consistent BTSC assignment across datasets.

