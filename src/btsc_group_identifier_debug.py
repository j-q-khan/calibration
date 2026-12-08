#!/usr/bin/env python3
"""
BTSC Group-Based Column Identifier - Debug Version

This script identifies BTSC columns using detailed criteria checking and debugging output.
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


def group_columns_by_prefix(df, columns, min_prefix_length=4):
    """Group columns by common prefix"""
    groups = {}
    used = set()
    group_id = 0
    
    for col in columns:
        if col in used:
            continue
            
        # Find all columns with same prefix
        prefix = extract_common_prefix([c for c in columns if c not in used])
        
        if len(prefix) >= min_prefix_length:
            # Find all columns that start with this prefix
            group_cols = [c for c in columns if c.startswith(prefix) and c not in used]
            
            if len(group_cols) > 1:  # Only create groups with multiple columns
                groups[f"group_{group_id}"] = {
                    'columns': group_cols,
                    'prefix': prefix,
                    'label': '',
                    'value_labels': {}
                }
                used.update(group_cols)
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


def identify_btsc_columns_debug(df, meta, verbose=True):
    """Main pipeline to identify BTSC columns with detailed debugging"""
    
    start_time = time.time()
    
    if verbose:
        print("Identifying BTSC columns...")
        print("\n=== BTSC DETECTION CRITERIA CHECKLIST ===")
        print("1. Column must be purely numeric (no text values)")
        print("2. At least 80% of values must be in range [0, 100]")
        print("3. At least 95% of values must be integers")
        print("4. Less than 90% of values must be multiples of 5")
        print("5. Cardinality must meet threshold (>= 40 for large files)")
        print("6. Must be part of a group with 2+ columns")
        print("==========================================\n")
    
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
    
    # Step 2.5: CRITICAL - Filter out columns with ANY text values
    # BTSC columns must be purely numeric
    numeric_only_columns = []
    for col in columns:
        try:
            # Try to convert to numeric - if any values fail, it contains text
            pd.to_numeric(df[col].dropna(), errors='raise')
            numeric_only_columns.append(col)
        except (ValueError, TypeError):
            # Column contains non-numeric values, skip it
            if verbose:
                print(f"    EXCLUDED {col}: Contains text values")
            continue
    
    columns = numeric_only_columns
    if verbose:
        print(f"After text filter (purely numeric): {len(columns)} columns")
    
    # Step 3: Filter by cardinality
    step_start = time.time()
    columns = filter_cardinality(df, columns, min_unique=40)
    step_time = time.time() - step_start
    if verbose:
        print(f"After filter (cardinality >= 40): {len(columns)} columns (took {step_time:.2f}s)")
    
    # Step 4: Filter by range and check detailed criteria
    step_start = time.time()
    range_columns = []
    for col in columns:
        series = df[col].dropna()
        if len(series) == 0:
            continue
            
        # Check BTSC criteria in detail
        pct_in_range = ((series >= 0) & (series <= 100)).sum() / len(series)
        pct_integers = (series == series.round()).sum() / len(series)
        pct_mult5 = (series % 5 == 0).sum() / len(series)
        cardinality = series.nunique()
        missing_rate = df[col].isna().sum() / len(df)
        
        criteria_met = []
        criteria_failed = []
        
        # Check each criterion
        if pct_in_range >= 0.8:
            criteria_met.append(f"Range [0,100]: {pct_in_range:.1%}")
        else:
            criteria_failed.append(f"Range [0,100]: {pct_in_range:.1%} (need >=80%)")
            
        if pct_integers >= 0.95:
            criteria_met.append(f"Integers: {pct_integers:.1%}")
        else:
            criteria_failed.append(f"Integers: {pct_integers:.1%} (need >=95%)")
            
        if pct_mult5 <= 0.9:
            criteria_met.append(f"Multiples of 5: {pct_mult5:.1%}")
        else:
            criteria_failed.append(f"Multiples of 5: {pct_mult5:.1%} (need <=90%)")
            
        if cardinality >= 40:
            criteria_met.append(f"Cardinality: {cardinality} (need >= 40)")
        else:
            criteria_failed.append(f"Cardinality: {cardinality} (need >= 40)")
        
        # Check if all criteria are met
        if (pct_in_range >= 0.8 and pct_integers >= 0.95 and 
            pct_mult5 <= 0.9 and cardinality >= 40):
            range_columns.append(col)
            if verbose:
                print(f"    ✓ SELECTED {col}:")
                for criterion in criteria_met:
                    print(f"      ✓ {criterion}")
        else:
            if verbose:
                print(f"    ✗ EXCLUDED {col}:")
                for criterion in criteria_failed:
                    print(f"      ✗ {criterion}")
                for criterion in criteria_met:
                    print(f"      ✓ {criterion}")
    
    step_time = time.time() - step_start
    if verbose:
        print(f"After detailed range/criteria filter: {len(range_columns)} columns (took {step_time:.2f}s)")
    
    if not range_columns:
        if verbose:
            print("No columns passed detailed criteria filters")
        return []
    
    # Step 5: Check for single column (stacked data)
    step_start = time.time()
    single_col, reason = check_single_column(range_columns)
    step_time = time.time() - step_start
    if single_col:
        if verbose:
            print(f"Single column detected: {single_col[0]} (reason: {reason}) (took {step_time:.2f}s)")
        return single_col
    
    # Step 6: Group columns by prefix
    step_start = time.time()
    groups = group_columns_by_prefix(df, range_columns)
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
    
    # Step 7: Create embeddings
    step_start = time.time()
    if verbose:
        print("Creating vector embeddings...")
    model = SentenceTransformer('all-MiniLM-L6-v2')
    group_embeddings = create_embeddings(model, groups, include_value_labels=False)  # BTSC doesn't use value labels
    reference_embedding = create_reference_embedding(model)
    step_time = time.time() - step_start
    if verbose:
        print(f"Created embeddings (took {step_time:.2f}s)")
    
    # Step 8-10: Find best matching groups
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


def main():
    parser = argparse.ArgumentParser(description='BTSC Column Identifier - Debug Version')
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
    btsc_columns = identify_btsc_columns_debug(df, meta, verbose=not args.quiet)
    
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






