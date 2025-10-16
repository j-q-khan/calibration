<!-- 990f9554-b519-48b9-8146-1f0ade44439b c28f3144-4e89-4ed6-9550-044e2cc8fc20 -->
# Create New BTSC Column Identifier POC

## Goal

Create `src/btsc_group_identifier.py` - a new proof-of-concept script that identifies BTSC columns using progressive filtering, column grouping, and semantic similarity matching.

## Implementation Steps

### Step 1: File Structure and Imports

**File**: `src/btsc_group_identifier.py`

Create new file with:

- Import pandas, numpy, pyreadstat
- Import sentence_transformers for embeddings
- Import sklearn for cosine_similarity
- Import difflib for longest common substring
- CLI argument parsing

### Step 2: Load SPSS File Function

```python
def load_spss_file(file_path: str):
    """Load SPSS file and return DataFrame with metadata"""
    df, meta = pyreadstat.read_sav(file_path)
    return df, meta
```

### Step 3: Progressive Filtering Pipeline

Create main filtering function with these steps:

**Filter 1 - Has Data**

```python
def filter_has_data(df):
    """Keep only columns with at least one non-null value"""
    return [col for col in df.columns if df[col].notna().any()]
```

**Filter 2 - Numeric Only**

```python
def filter_numeric(df, columns):
    """Keep only numeric columns"""
    return [col for col in columns if pd.api.types.is_numeric_dtype(df[col])]
```

**Filter 3 - Good Cardinality**

```python
def filter_cardinality(df, columns, min_unique=40):
    """Keep columns with at least 40 unique values"""
    return [col for col in columns if df[col].nunique() >= min_unique]
```

**Filter 4 - Range 0-100 with max=100**

```python
def filter_range(df, columns):
    """Keep columns where min>=0, max=100"""
    valid = []
    for col in columns:
        col_min = df[col].min()
        col_max = df[col].max()
        if col_min >= 0 and col_max == 100:
            valid.append(col)
    return valid
```

### Step 4: Single Column Detection

```python
def check_single_column(columns):
    """If only 1 column left, return it as BTSC (stacked data)"""
    if len(columns) == 1:
        return columns, 'single_column_stacked_data'
    return None, None
```

### Step 5: Column Grouping by Common Prefix

```python
def find_longest_common_prefix(strings):
    """Find longest common substring from the left"""
    if not strings:
        return ""
    # Use the first string as reference
    prefix = strings[0]
    for s in strings[1:]:
        # Find common prefix with this string
        i = 0
        while i < min(len(prefix), len(s)) and prefix[i] == s[i]:
            i += 1
        prefix = prefix[:i]
        if not prefix:
            break
    return prefix

def group_columns_by_prefix(df, columns):
    """Group columns by longest common prefix and same data type"""
    groups = {}
    
    # Get dtype for each column
    col_dtypes = {col: df[col].dtype for col in columns}
    
    # First pass: group by dtype
    dtype_groups = {}
    for col in columns:
        dtype = str(col_dtypes[col])
        if dtype not in dtype_groups:
            dtype_groups[dtype] = []
        dtype_groups[dtype].append(col)
    
    # Second pass: within each dtype group, find common prefixes
    group_id = 0
    for dtype, dtype_cols in dtype_groups.items():
        # Sort columns to help find prefixes
        sorted_cols = sorted(dtype_cols)
        
        # Try to group columns with common prefixes
        used = set()
        for i, col1 in enumerate(sorted_cols):
            if col1 in used:
                continue
            
            group = [col1]
            for col2 in sorted_cols[i+1:]:
                if col2 in used:
                    continue
                # Find common prefix
                prefix = find_longest_common_prefix([col1, col2])
                if len(prefix) >= 2:  # At least 2 chars common
                    group.append(col2)
                    used.add(col2)
            
            groups[f"group_{group_id}"] = {
                'columns': group,
                'prefix': find_longest_common_prefix(group),
                'dtype': dtype
            }
            used.add(col1)
            group_id += 1
    
    return groups
```

### Step 6: Vector Embedding Creation

```python
from sentence_transformers import SentenceTransformer

def create_embeddings(model, columns_info):
    """Create embeddings for each column group representative"""
    # For each group, pick the first column as representative
    # Combine column name + label + value labels
    texts = []
    for group_id, group_data in columns_info.items():
        col = group_data['columns'][0]  # Representative column
        text_parts = [col]
        if group_data.get('label'):
            text_parts.append(group_data['label'])
        if group_data.get('value_labels'):
            text_parts.extend(group_data['value_labels'].values())
        texts.append(' '.join(text_parts))
    
    embeddings = model.encode(texts)
    return embeddings

def create_reference_embedding(model):
    """Create reference embedding for BTSC concept"""
    reference_text = "Brand to self, btsc, emotional resonance, brand affinity, move circle"
    return model.encode([reference_text])[0]
```

### Step 7: Similarity Matching and Group Selection

```python
from sklearn.metrics.pairwise import cosine_similarity

def find_best_matching_groups(group_embeddings, reference_embedding, groups):
    """Find groups with highest similarity to BTSC reference"""
    # Calculate similarities
    similarities = cosine_similarity(group_embeddings, [reference_embedding]).flatten()
    
    # Find the highest similarity score
    max_similarity = similarities.max()
    
    # Get all groups with the highest score
    best_indices = [i for i, sim in enumerate(similarities) if sim == max_similarity]
    
    # Get group IDs
    group_ids = list(groups.keys())
    best_groups = [group_ids[i] for i in best_indices]
    
    return best_groups, max_similarity
```

### Step 8: Main Pipeline Function

```python
def identify_btsc_columns(file_path: str, verbose=True):
    """Main pipeline to identify BTSC columns"""
    
    if verbose:
        print(f"Loading SPSS file: {file_path}")
    
    # Load file
    df, meta = load_spss_file(file_path)
    
    if verbose:
        print(f"Total columns: {len(df.columns)}")
    
    # Step 1: Filter columns with data
    columns = filter_has_data(df)
    if verbose:
        print(f"After filter (has data): {len(columns)} columns")
    
    # Step 2: Filter numeric columns
    columns = filter_numeric(df, columns)
    if verbose:
        print(f"After filter (numeric): {len(columns)} columns")
    
    # Step 3: Filter by cardinality
    columns = filter_cardinality(df, columns, min_unique=40)
    if verbose:
        print(f"After filter (cardinality >= 40): {len(columns)} columns")
    
    # Step 4: Filter by range
    columns = filter_range(df, columns)
    if verbose:
        print(f"After filter (range 0-100, max=100): {len(columns)} columns")
    
    if not columns:
        if verbose:
            print("No columns passed filters")
        return []
    
    # Step 5: Check for single column (stacked data)
    single_col, reason = check_single_column(columns)
    if single_col:
        if verbose:
            print(f"Single column detected: {single_col[0]} (reason: {reason})")
        return single_col
    
    # Step 6: Group columns by prefix
    groups = group_columns_by_prefix(df, columns)
    if verbose:
        print(f"Grouped into {len(groups)} groups")
        for gid, gdata in groups.items():
            print(f"  {gid}: {gdata['columns']} (prefix: '{gdata['prefix']}')")
    
    # Enhance groups with metadata
    for gid, gdata in groups.items():
        col = gdata['columns'][0]
        gdata['label'] = meta.column_names_to_labels.get(col, '') if hasattr(meta, 'column_names_to_labels') else ''
        gdata['value_labels'] = meta.variable_value_labels.get(col, {}) if hasattr(meta, 'variable_value_labels') else {}
    
    # Step 7: Create embeddings
    model = SentenceTransformer('all-MiniLM-L6-v2')
    group_embeddings = create_embeddings(model, groups)
    reference_embedding = create_reference_embedding(model)
    
    # Step 8-10: Find best matching groups
    best_groups, max_sim = find_best_matching_groups(group_embeddings, reference_embedding, groups)
    
    if verbose:
        print(f"Best similarity score: {max_sim:.3f}")
        print(f"Best matching groups: {best_groups}")
    
    # Collect all columns from best groups
    btsc_columns = []
    for gid in best_groups:
        btsc_columns.extend(groups[gid]['columns'])
        if verbose:
            print(f"  Group {gid}: {groups[gid]['columns']}")
    
    return btsc_columns
```

### Step 9: CLI Interface

```python
def main():
    import argparse
    parser = argparse.ArgumentParser(description='BTSC Column Identifier (Group-Based POC)')
    parser.add_argument('--file', required=True, help='Path to SPSS (.sav) file')
    parser.add_argument('--quiet', action='store_true', help='Minimal output')
    args = parser.parse_args()
    
    btsc_cols = identify_btsc_columns(args.file, verbose=not args.quiet)
    
    print(f"\nBTSC Columns Identified:")
    for col in btsc_cols:
        print(f"  - {col}")
    print(f"\nTotal: {len(btsc_cols)} columns")

if __name__ == "__main__":
    main()
```

## Testing

Run with:

```bash
conda run -n calibrate python src/btsc_group_identifier.py --file "path/to/file.sav"
```

Quiet mode:

```bash
conda run -n calibrate python src/btsc_group_identifier.py --file "path/to/file.sav" --quiet
```

## Expected Output

Shows step-by-step filtering, grouping logic, similarity scores, and final BTSC column list with reasoning.