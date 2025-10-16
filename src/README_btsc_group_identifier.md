# BTSC and Device Group-Based Column Identifier

## Overview

This proof-of-concept script identifies Brand-to-Self Connection (BTSC) and Device columns in SPSS files using a sophisticated multi-step approach that combines progressive filtering, column grouping, and semantic similarity matching.

## Algorithm Logic

### BTSC Column Identification

#### Step 1: Data Validation Filter
**Purpose**: Remove columns without meaningful data
- **Filter**: Keep only columns with at least one non-null value
- **Logic**: `df[col].notna().any()` for each column
- **Result**: Eliminates completely empty columns

#### Step 2: Numeric Type Filter
**Purpose**: Ensure we're working with numeric data
- **Filter**: Keep only columns with numeric data types
- **Logic**: `pd.api.types.is_numeric_dtype(df[col])` for each column
- **Result**: Eliminates text/categorical columns

#### Step 3: Cardinality Filter
**Purpose**: Ensure columns have sufficient variation (not binary/constant)
- **Filter**: Keep only columns with ≥40 unique values
- **Logic**: `df[col].nunique() >= 40` for each column
- **Result**: Eliminates binary columns, constants, and low-variance data

#### Step 4: Range Validation Filter
**Purpose**: Ensure columns match BTSC scale requirements
- **Filter**: Keep only columns where:
  - Minimum value ≥ 0
  - Maximum value = 100 (exactly)
- **Logic**: `col_min >= 0 and col_max == 100`
- **Result**: Eliminates columns outside 0-100 range or with different scales

#### Step 5: Single Column Detection
**Purpose**: Handle stacked data files
- **Condition**: If only 1 column remains after filtering
- **Action**: Mark as BTSC column (assumes stacked data structure)
- **Reasoning**: Single column likely contains all BTSC data in stacked format

#### Step 6: Column Grouping by Prefix
**Purpose**: Group related columns for batch processing
- **Method**: Extract distinct prefixes by finding first underscore
- **Logic**: 
  ```python
  for char in column_name:
      if char == '_':
          prefix = column_name[:position]
          break
  ```
- **Examples**:
  - `cq4000_1_12`, `cq4000_1_15` → prefix = `cq4000`
  - `cq9300_17`, `cq9300_30` → prefix = `cq9300`
  - `cq9400_2`, `cq9400_30` → prefix = `cq9400`
- **Result**: Separate groups for each distinct prefix

#### Step 7: Vector Embedding Creation
**Purpose**: Convert column metadata to semantic vectors
- **Model**: SentenceTransformer('all-MiniLM-L6-v2')
- **Input**: For each group's representative column:
  - Column name
  - Column label (from SPSS metadata)
  - Value labels (from SPSS metadata)
- **Process**: Combine all text → encode to vector
- **Result**: Semantic representation of each column group

#### Step 8: Reference Embedding Creation
**Purpose**: Create target vector for BTSC concept matching
- **Reference Text**: "Brand to self, btsc, emotional resonance, brand affinity, move circle"
- **Process**: Encode reference text to vector
- **Result**: Semantic target for similarity comparison

#### Step 9: Similarity Matching
**Purpose**: Find groups most similar to BTSC concepts
- **Method**: Cosine similarity between group embeddings and reference
- **Calculation**: `cosine_similarity(group_embeddings, reference_embedding)`
- **Selection**: Groups with highest similarity score
- **Result**: Best matching group(s) identified

#### Step 10: Group-Based Selection
**Purpose**: Mark all columns from best matching groups as BTSC
- **Logic**: If any column in a group has highest similarity → mark entire group
- **Action**: Return all columns from best matching groups
- **Result**: Complete BTSC column set identified

### Device Column Identification

#### Step 1: Device Candidate Filtering
**Purpose**: Identify columns that might contain device information
- **Filter**: Keep columns where:
  - Column name contains device keywords: `device`, `cell`, `phone`, `cellphone`, `mobile`, `tablet`, `desktop`, `laptop`
  - OR value labels contain device keywords
- **Logic**: Check both column names and SPSS value labels
- **Result**: Candidate device columns identified

#### Step 2: Device Embedding Creation
**Purpose**: Convert device column metadata to semantic vectors
- **Model**: SentenceTransformer('all-MiniLM-L6-v2')
- **Input**: For each candidate column:
  - Column name
  - Column label (from SPSS metadata)
  - Value labels (from SPSS metadata) - **Important for device columns**
- **Process**: Combine all text → encode to vector
- **Result**: Semantic representation of each device candidate

#### Step 3: Device Reference Embedding
**Purpose**: Create target vector for device concept matching
- **Reference Text**: "device, cell, phone, cellphone, mobile, tablet, desktop, laptop"
- **Process**: Encode reference text to vector
- **Result**: Semantic target for device similarity comparison

#### Step 4: Device Similarity Matching
**Purpose**: Find columns most similar to device concepts
- **Method**: Cosine similarity between device embeddings and reference
- **Calculation**: `cosine_similarity(device_embeddings, device_reference_embedding)`
- **Selection**: Columns with highest similarity score
- **Result**: Best matching device columns identified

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

### Verbose Mode (Both Column Types)
```
Loading SPSS file: survey_data.sav
Total columns: 150

==================================================
BTSC COLUMN IDENTIFICATION
==================================================
Identifying BTSC columns...
After filter (has data): 145 columns
After filter (numeric): 120 columns
After filter (cardinality >= 40): 45 columns
After filter (range 0-100, max=100): 12 columns
Grouped into 3 groups
  group_0: ['cq4000_1_12', 'cq4000_1_15', 'cq4000_1_17'] (prefix: 'cq4000')
  group_1: ['cq9300_17', 'cq9300_30', 'cq9300_38'] (prefix: 'cq9300')
  group_2: ['cq9400_2', 'cq9400_30', 'cq9400_38'] (prefix: 'cq9400')
Creating vector embeddings...
Best similarity score: 0.456
Best matching groups: ['group_1']
  Group group_1: ['cq9300_17', 'cq9300_30', 'cq9300_38']
Total BTSC processing time: 2.34s

==================================================
DEVICE COLUMN IDENTIFICATION
==================================================
Identifying device columns...
Device candidates found: 3 columns
  Candidates: ['device_type', 'mobile_device', 'device_usage']
Creating device embeddings...
Best device similarity score: 0.678
Device columns identified: ['device_type', 'mobile_device']
Total device identification time: 1.23s

Total processing time: 3.57s

============================================================
RESULTS SUMMARY
============================================================

🎯 BTSC Columns Identified (3):
  - cq9300_17
  - cq9300_30
  - cq9300_38

📱 Device Columns Identified (2):
  - device_type
  - mobile_device

Total columns identified: 5
```

### Quiet Mode
```
cq9300_17
cq9300_30
cq9300_38

device_type
mobile_device
```

## Key Advantages

1. **Progressive Filtering**: Eliminates irrelevant columns early, improving efficiency
2. **Group-Based Logic**: Handles related columns together (e.g., multiple BTSC questions)
3. **Semantic Matching**: Uses vector embeddings for flexible text matching
4. **Stacked Data Support**: Automatically detects single-column stacked data
5. **Prefix Grouping**: Intelligently groups columns by naming patterns
6. **Dual Column Detection**: Identifies both BTSC and device columns in one pass
7. **Value Label Awareness**: Leverages SPSS value labels for better device column detection
8. **Flexible Output**: Choose to identify specific column types or both

## Filtering Criteria Summary

### BTSC Columns
| Step | Filter | Criteria | Purpose |
|------|--------|----------|---------|
| 1 | Has Data | `notna().any()` | Remove empty columns |
| 2 | Numeric | `is_numeric_dtype()` | Ensure numeric data |
| 3 | Cardinality | `nunique() >= 40` | Ensure sufficient variation |
| 4 | Range | `min >= 0 and max == 100` | Match BTSC scale |
| 5 | Single Check | `len(columns) == 1` | Handle stacked data |
| 6 | Grouping | Prefix extraction | Group related columns |
| 7-10 | Semantic | Vector similarity | Find BTSC matches |

### Device Columns
| Step | Filter | Criteria | Purpose |
|------|--------|----------|---------|
| 1 | Device Keywords | Column name OR value labels contain device terms | Find device candidates |
| 2-4 | Semantic | Vector similarity with device reference | Match device concepts |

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

## Future Integration

This POC is designed for eventual integration into the main Streamlit application (`calibrate.py`) to replace or supplement the existing column identification logic. The enhanced version now supports both BTSC and device column detection, providing comprehensive column identification capabilities.

