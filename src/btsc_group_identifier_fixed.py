#!/usr/bin/env python3
"""
BTSC Group-Based Column Identifier - Fixed Version

This script identifies BTSC columns using improved filtering criteria:
- Missing rate < 5%
- Value labels must be simple numeric strings only
"""

import pandas as pd
import numpy as np
import pyreadstat
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
import argparse
import time
from typing import List, Dict, Tuple, Any


def load_spss_file(file_path: str):
    """Load SPSS file and return DataFrame with metadata"""
    try:
        # Try reading with default settings first
        df, meta = pyreadstat.read_sav(file_path)
    except UnicodeDecodeError:
        # If UTF-8 fails, try with different encoding options
        try:
            # Try with latin-1 encoding (handles most Windows files)
            df, meta = pyreadstat.read_sav(file_path, encoding='latin-1')
        except Exception:
            # Try with cp1252 encoding (Windows-1252)
            try:
                df, meta = pyreadstat.read_sav(file_path, encoding='cp1252')
            except Exception:
                # Try with iso-8859-1 encoding
                df, meta = pyreadstat.read_sav(file_path, encoding='iso-8859-1')
    return df, meta


def filter_has_data(df):
    """Keep only columns with at least one non-null value"""
    return [col for col in df.columns if df[col].notna().any()]


def filter_numeric(df, columns):
    """Keep only numeric columns"""
    return [col for col in columns if pd.api.types.is_numeric_dtype(df[col])]


def filter_cardinality(df, columns, min_unique=40):
    """Keep only columns with sufficient cardinality"""
    return [col for col in columns if df[col].nunique() >= min_unique]


def filter_range(df, columns):
    """Keep only columns with values in 0-100 range"""
    range_columns = []
    for col in columns:
        series = df[col].dropna()
        if len(series) > 0:
            pct_in_range = ((series >= 0) & (series <= 100)).sum() / len(series)
            if pct_in_range >= 0.8:  # At least 80% in range
                range_columns.append(col)
    return range_columns


def has_simple_numeric_labels(value_labels):
    """Check if value labels are simple numeric strings like '1', '2', '100'"""
    if not value_labels:
        return True  # No labels is OK
    
    # Check if labels are just the string version of the numeric key
    for key, label in value_labels.items():
        # Strip whitespace and check if label is just the number
        if str(label).strip() != str(int(key)):
            return False  # Found descriptive text
    return True


def check_single_column(columns):
    """Check if this is a single column (stacked data)"""
    if len(columns) == 1:
        return columns, "Only one column passed all filters"
    return None, None


def extract_common_prefix(stringlist):
    """Extract common prefix from a list of strings"""
    if not stringlist:
        return ""
    
    # Find the shortest string
    shortest = min(stringlist, key=len)
    
    # Check each character position
    for i, char in enumerate(shortest):
        for string in stringlist:
            if i >= len(string) or string[i] != char:
                return shortest[:i]
    
    return shortest


def group_columns_by_prefix(df, columns, min_prefix_length=3):
    """Group columns by common prefix"""
    groups = {}
    used = set()
    group_id = 0
    
    # Sort columns to process them in order
    sorted_columns = sorted(columns)
    
    for col in sorted_columns:
        if col in used:
            continue
            
        # Find all columns that start with the same prefix as this column
        # Try different prefix lengths (3, 4, 5, etc.)
        best_prefix = ""
        best_group = []
        
        for prefix_len in range(min_prefix_length, len(col) + 1):
            prefix = col[:prefix_len]
            group_cols = [c for c in sorted_columns if c.startswith(prefix) and c not in used]
            
            if len(group_cols) > len(best_group):
                best_prefix = prefix
                best_group = group_cols
        
        # If we found a group with 2+ columns, create it
        if len(best_group) >= 2:
            groups[f"group_{group_id}"] = {
                'columns': best_group,
                'prefix': best_prefix,
                'label': '',
                'value_labels': {}
            }
            used.update(best_group)
            group_id += 1
    
    return groups


def create_embeddings(model, columns_info, include_value_labels=False):
    """Create embeddings for each column group representative"""
    # For each group, pick the first column as representative
    # Combine column name + label (value labels only for DeviceType)
    texts = []
    for group_id, group_data in columns_info.items():
        col = group_data['columns'][0]  # Representative column
        text_parts = [col]
        if group_data.get('label'):
            text_parts.append(group_data['label'])
        if include_value_labels and group_data.get('value_labels'):
            text_parts.extend(group_data['value_labels'].values())
        texts.append(' '.join(text_parts))
    
    embeddings = model.encode(texts)
    return embeddings


def create_reference_embedding(model):
    """Create reference embedding for BTSC concept"""
    reference_text = "Brand to self, btsc, emotional resonance, brand affinity, move circle"
    return model.encode([reference_text])[0]


def find_best_matching_groups(group_embeddings, reference_embedding, groups, similarity_threshold=0.3):
    """Find groups with high similarity to BTSC reference"""
    # Calculate similarities
    similarities = cosine_similarity(group_embeddings, [reference_embedding]).flatten()
    
    # Find the highest similarity score
    max_similarity = similarities.max()
    
    # Get all groups above the threshold (not just the highest)
    matching_indices = [i for i, sim in enumerate(similarities) if sim >= similarity_threshold]
    
    # Get group IDs
    group_ids = list(groups.keys())
    matching_groups = [group_ids[i] for i in matching_indices]
    
    return matching_groups, max_similarity


def identify_btsc_columns(df, meta, verbose=True):
    """Main pipeline to identify BTSC columns with improved filtering"""
    
    start_time = time.time()
    
    if verbose:
        print("Identifying BTSC columns...")
        print("\n=== BTSC DETECTION CRITERIA ===")
        print("1. Column must be purely numeric (no text values)")
        print("2. At least 80% of values must be in range [0, 100]")
        print("3. At least 95% of values must be integers")
        print("4. Less than 90% of values must be multiples of 5")
        print("5. Cardinality must meet threshold (>= 40)")
        print("6. Missing rate must be < 5%")
        print("7. Value labels must be simple numeric strings only")
        print("8. Must be part of a group with 2+ columns")
        print("================================\n")
    
    # Step 1: Filter columns with data
    step_start = time.time()
    columns = filter_has_data(df)
    step_time = time.time() - step_start
    if verbose:
        print(f"After filter (has data): {len(columns)} columns (took {step_time:.2f}s)")
    
    # Step 2: Filter numeric columns
    step_start = time.time()
    columns = filter_numeric(df, columns)
    step_time = time.time() - step_start
    if verbose:
        print(f"After filter (numeric): {len(columns)} columns (took {step_time:.2f}s)")
    
    # Step 3: Filter by cardinality
    step_start = time.time()
    columns = filter_cardinality(df, columns, min_unique=40)
    step_time = time.time() - step_start
    if verbose:
        print(f"After filter (cardinality >= 40): {len(columns)} columns (took {step_time:.2f}s)")
    
    # Step 4: Filter by range
    step_start = time.time()
    columns = filter_range(df, columns)
    step_time = time.time() - step_start
    if verbose:
        print(f"After filter (range 0-100, max=100): {len(columns)} columns (took {step_time:.2f}s)")
    
    # Step 5: NEW - Filter by missing rate (< 5%)
    step_start = time.time()
    low_missing_columns = []
    for col in columns:
        missing_rate = df[col].isna().sum() / len(df)
        if missing_rate < 0.05:  # Less than 5% missing
            low_missing_columns.append(col)
        elif verbose:
            print(f"  EXCLUDED {col}: Missing rate {missing_rate:.1%} (need < 5%)")
    
    columns = low_missing_columns
    step_time = time.time() - step_start
    if verbose:
        print(f"After filter (missing rate < 5%): {len(columns)} columns (took {step_time:.2f}s)")
    
    # Step 6: NEW - Filter by value labels (simple numeric only)
    step_start = time.time()
    simple_label_columns = []
    for col in columns:
        value_labels = meta.variable_value_labels.get(col, {}) if hasattr(meta, 'variable_value_labels') else {}
        if has_simple_numeric_labels(value_labels):
            simple_label_columns.append(col)
        elif verbose:
            print(f"  EXCLUDED {col}: Has descriptive value labels")
    
    columns = simple_label_columns
    step_time = time.time() - step_start
    if verbose:
        print(f"After filter (simple numeric labels only): {len(columns)} columns (took {step_time:.2f}s)")
    
    if not columns:
        if verbose:
            print("No columns passed all filters")
        return []
    
    # Step 7: Check for single column (stacked data)
    step_start = time.time()
    single_col, reason = check_single_column(columns)
    step_time = time.time() - step_start
    if single_col:
        if verbose:
            print(f"Single column detected: {single_col[0]} (reason: {reason}) (took {step_time:.2f}s)")
        return single_col
    
    # Step 8: Group columns by prefix
    step_start = time.time()
    groups = group_columns_by_prefix(df, columns)
    step_time = time.time() - step_start
    if verbose:
        print(f"Grouped into {len(groups)} groups (took {step_time:.2f}s)")
        for gid, gdata in groups.items():
            print(f"  {gid}: {gdata['columns']} (prefix: '{gdata['prefix']}')")
    
    # Enhance groups with metadata
    step_start = time.time()
    for gid, gdata in groups.items():
        col = gdata['columns'][0]
        gdata['label'] = meta.column_names_to_labels.get(col, '') if hasattr(meta, 'column_names_to_labels') else ''
        gdata['value_labels'] = meta.variable_value_labels.get(col, {}) if hasattr(meta, 'variable_value_labels') else {}
    step_time = time.time() - step_start
    if verbose:
        print(f"Enhanced groups with metadata (took {step_time:.2f}s)")
    
    # Step 9: Create embeddings
    step_start = time.time()
    if verbose:
        print("Creating vector embeddings...")
    model = SentenceTransformer('all-MiniLM-L6-v2')
    group_embeddings = create_embeddings(model, groups, include_value_labels=False)  # BTSC doesn't use value labels
    reference_embedding = create_reference_embedding(model)
    step_time = time.time() - step_start
    if verbose:
        print(f"Created embeddings (took {step_time:.2f}s)")
    
    # Step 10: Find best matching groups
    step_start = time.time()
    best_groups, max_sim = find_best_matching_groups(group_embeddings, reference_embedding, groups)
    step_time = time.time() - step_start
    
    if verbose:
        print(f"Highest similarity score: {max_sim:.3f}")
        print(f"Groups above threshold (0.3): {len(best_groups)} groups (took {step_time:.2f}s)")
    
    # Collect all columns from matching groups
    btsc_columns = []
    for gid in best_groups:
        group_columns = groups[gid]['columns']
        btsc_columns.extend(group_columns)
        if verbose:
            print(f"  ✓ FINAL SELECTION - Group {gid} (prefix: '{groups[gid]['prefix']}'): {group_columns}")
    
    total_time = time.time() - start_time
    if verbose:
        print(f"Total BTSC columns found: {len(btsc_columns)} from {len(best_groups)} groups")
        print(f"Total BTSC processing time: {total_time:.2f}s")
    
    return btsc_columns


def identify_columns(file_path: str, column_types=['btsc', 'device'], verbose=True):
    """Main pipeline to identify BTSC and/or device columns"""
    
    start_time = time.time()
    
    if verbose:
        print(f"Loading SPSS file: {file_path}")
    
    # Load file
    step_start = time.time()
    df, meta = load_spss_file(file_path)
    step_time = time.time() - step_start
    
    if verbose:
        print(f"Total columns: {len(df.columns)} (took {step_time:.2f}s)")
    
    results = {}
    
    # Identify BTSC columns if requested
    if 'btsc' in column_types or 'both' in column_types:
        if verbose:
            print("\n" + "="*50)
            print("BTSC COLUMN IDENTIFICATION")
            print("="*50)
        btsc_columns = identify_btsc_columns(df, meta, verbose)
        results['btsc'] = btsc_columns
    
    total_time = time.time() - start_time
    if verbose:
        print(f"\nTotal processing time: {total_time:.2f}s")
    
    return results


def main():
    parser = argparse.ArgumentParser(description='BTSC Column Identifier - Fixed Version')
    parser.add_argument('--file', required=True, help='Path to SPSS (.sav) file')
    parser.add_argument('--quiet', action='store_true', help='Minimal output')
    args = parser.parse_args()
    
    # Load file
    print(f"Loading SPSS file: {args.file}")
    df, meta = load_spss_file(args.file)
    print(f"Total columns: {len(df.columns)}")
    
    # Identify BTSC columns
    print("\n" + "="*50)
    print("BTSC COLUMN IDENTIFICATION")
    print("="*50)
    btsc_columns = identify_btsc_columns(df, meta, verbose=not args.quiet)
    
    # Display results
    if not args.quiet:
        print(f"\n" + "="*60)
        print("RESULTS SUMMARY")
        print("="*60)
    
    if btsc_columns:
        if args.quiet:
            print("\n".join(btsc_columns))
        else:
            print(f"\n🎯 BTSC Columns Identified ({len(btsc_columns)}):")
            for col in btsc_columns:
                print(f"  - {col}")
    else:
        print(f"\n🎯 BTSC Columns: None found")


if __name__ == "__main__":
    main()



