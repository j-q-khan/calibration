#!/usr/bin/env python3
"""
BTSC Group-Based Column Identifier - Proof of Concept

This script identifies BTSC columns using a multi-step approach:
1. Progressive filtering (data, numeric, cardinality, range)
2. Single column detection for stacked data
3. Column grouping by common prefixes
4. Vector embedding similarity matching
5. Group-based selection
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
    """Keep columns with at least 40 unique values"""
    return [col for col in columns if df[col].nunique() >= min_unique]


def filter_range(df, columns):
    """Keep columns where min>=0, max=100"""
    valid = []
    for col in columns:
        col_min = df[col].min()
        col_max = df[col].max()
        if col_min >= 0 and col_max == 100:
            valid.append(col)
    return valid


def filter_device_candidates(df, meta, columns):
    """Filter columns that might be device-related based on value labels and column names"""
    device_keywords = ['device', 'cell', 'phone', 'cellphone', 'mobile', 'tablet', 'desktop', 'laptop']
    device_candidates = []
    
    for col in columns:
        col_lower = col.lower()
        is_candidate = False
        
        # Check column name for device keywords
        if any(keyword in col_lower for keyword in device_keywords):
            is_candidate = True
        
        # Check value labels for device keywords
        if hasattr(meta, 'variable_value_labels') and col in meta.variable_value_labels:
            value_labels = meta.variable_value_labels[col]
            value_labels_text = ' '.join(str(v).lower() for v in value_labels.values())
            if any(keyword in value_labels_text for keyword in device_keywords):
                is_candidate = True
        
        if is_candidate:
            device_candidates.append(col)
    
    return device_candidates


def check_single_column(columns):
    """If only 1 column left, return it as BTSC (stacked data)"""
    if len(columns) == 1:
        return columns, 'single_column_stacked_data'
    return None, None


def extract_common_prefix(stringlist):
    """Find the longest common prefix shared by all strings in a list
    
    Args:
        stringlist: List of strings to find common prefix
        
    Returns:
        String: prefix shared across all strings. Empty if no common factor exists
    """
    if not stringlist:
        return ""
    
    # Find position where strings start to differ
    common = next((i for i, (p, *r) in enumerate(zip(*stringlist)) 
                   if any(p != c for c in r)), 0)
    
    if common:
        return stringlist[0][:common]
    else:
        return ''


def group_columns_by_prefix(df, columns, min_prefix_length=4):
    """Group columns by common prefix (minimum 4 characters)
    
    Uses extract_common_prefix to find shared prefixes across columns,
    grouping together columns that share a prefix of at least min_prefix_length characters.
    
    Args:
        df: DataFrame containing the columns
        columns: List of column names to group
        min_prefix_length: Minimum prefix length required to group columns (default: 4)
        
    Returns:
        Dictionary of groups with column lists and metadata
    """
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
        sorted_cols = sorted(dtype_cols)
        used = set()
        
        for col in sorted_cols:
            if col in used:
                continue
            
            # Find all columns with common prefix
            group = [col]
            for other in sorted_cols:
                if other != col and other not in used:
                    common = extract_common_prefix([col, other])
                    if len(common) >= min_prefix_length:
                        group.append(other)
                        used.add(other)
            
            # Get final common prefix for the group
            if len(group) > 1:
                prefix = extract_common_prefix(group)
            else:
                prefix = col  # Individual column becomes its own group
            
            groups[f"group_{group_id}"] = {
                'columns': group,
                'prefix': prefix,
                'dtype': dtype
            }
            used.add(col)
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


def create_device_reference_embedding(model):
    """Create reference embedding for device concept"""
    reference_text = "device, cell, phone, cellphone, mobile, tablet, desktop, laptop"
    return model.encode([reference_text])[0]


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


def identify_device_columns(df, meta, verbose=True):
    """Identify device columns using value label filtering and semantic similarity"""
    start_time = time.time()
    
    if verbose:
        print("Identifying device columns...")
    
    # Step 1: Filter device candidates based on value labels and column names
    step_start = time.time()
    all_columns = list(df.columns)
    device_candidates = filter_device_candidates(df, meta, all_columns)
    step_time = time.time() - step_start
    
    if verbose:
        print(f"Device candidates found: {len(device_candidates)} columns (took {step_time:.2f}s)")
        if device_candidates:
            print(f"  Candidates: {device_candidates}")
    
    if not device_candidates:
        if verbose:
            print("No device candidates found")
        return []
    
    # Step 2: Create embeddings for device candidates
    step_start = time.time()
    if verbose:
        print("Creating device embeddings...")
    
    model = SentenceTransformer('all-MiniLM-L6-v2')
    
    # Create embeddings for each candidate column
    texts = []
    for col in device_candidates:
        text_parts = [col]
        
        # Add column label
        if hasattr(meta, 'column_names_to_labels') and col in meta.column_names_to_labels:
            text_parts.append(meta.column_names_to_labels[col])
        
        # Add value labels (important for device columns)
        if hasattr(meta, 'variable_value_labels') and col in meta.variable_value_labels:
            value_labels = meta.variable_value_labels[col]
            text_parts.extend([f"{k}: {v}" for k, v in value_labels.items()])
        
        texts.append(' '.join(text_parts))
    
    device_embeddings = model.encode(texts)
    device_reference_embedding = create_device_reference_embedding(model)
    step_time = time.time() - step_start
    
    if verbose:
        print(f"Created device embeddings (took {step_time:.2f}s)")
    
    # Step 3: Calculate similarity and find best matches
    step_start = time.time()
    similarities = cosine_similarity(device_embeddings, [device_reference_embedding]).flatten()
    max_similarity = similarities.max()
    
    # Get columns with highest similarity
    best_indices = [i for i, sim in enumerate(similarities) if sim == max_similarity]
    device_columns = [device_candidates[i] for i in best_indices]
    step_time = time.time() - step_start
    
    if verbose:
        print(f"Best device similarity score: {max_similarity:.3f}")
        print(f"Device columns identified: {device_columns} (took {step_time:.2f}s)")
    
    total_time = time.time() - start_time
    if verbose:
        print(f"Total device identification time: {total_time:.2f}s")
    
    return device_columns


def identify_btsc_columns(df, meta, verbose=True):
    """Main pipeline to identify BTSC columns"""
    
    start_time = time.time()
    
    if verbose:
        print("Identifying BTSC columns...")
    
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
    
    if not columns:
        if verbose:
            print("No columns passed filters")
        return []
    
    # Step 5: Check for single column (stacked data)
    step_start = time.time()
    single_col, reason = check_single_column(columns)
    step_time = time.time() - step_start
    if single_col:
        if verbose:
            print(f"Single column detected: {single_col[0]} (reason: {reason}) (took {step_time:.2f}s)")
        return single_col
    
    # Step 6: Group columns by prefix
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
        print(f"Best similarity score: {max_sim:.3f}")
        print(f"Best matching groups: {best_groups} (took {step_time:.2f}s)")
    
    # Collect all columns from best groups
    btsc_columns = []
    for gid in best_groups:
        btsc_columns.extend(groups[gid]['columns'])
        if verbose:
            print(f"  Group {gid}: {groups[gid]['columns']}")
    
    total_time = time.time() - start_time
    if verbose:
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
    
    # Identify device columns if requested
    if 'device' in column_types or 'both' in column_types:
        if verbose:
            print("\n" + "="*50)
            print("DEVICE COLUMN IDENTIFICATION")
            print("="*50)
        device_columns = identify_device_columns(df, meta, verbose)
        results['device'] = device_columns
    
    total_time = time.time() - start_time
    if verbose:
        print(f"\nTotal processing time: {total_time:.2f}s")
    
    return results


def main():
    parser = argparse.ArgumentParser(description='BTSC and Device Column Identifier (Group-Based POC)')
    parser.add_argument('--file', required=True, help='Path to SPSS (.sav) file')
    parser.add_argument('--column-type', choices=['btsc', 'device', 'both'], default='both', 
                       help='Type of columns to identify (default: both)')
    parser.add_argument('--quiet', action='store_true', help='Minimal output')
    args = parser.parse_args()
    
    # Map column type to list format
    column_types = ['btsc', 'device'] if args.column_type == 'both' else [args.column_type]
    
    results = identify_columns(args.file, column_types=column_types, verbose=not args.quiet)
    
    if not args.quiet:
        print(f"\n" + "="*60)
        print("RESULTS SUMMARY")
        print("="*60)
    
    # Display BTSC columns if identified
    if 'btsc' in results and results['btsc']:
        if args.quiet:
            print("\n".join(results['btsc']))
        else:
            print(f"\n🎯 BTSC Columns Identified ({len(results['btsc'])}):")
            for col in results['btsc']:
                print(f"  - {col}")
    elif 'btsc' in results and not args.quiet:
        print(f"\n🎯 BTSC Columns: None found")
    
    # Display device columns if identified
    if 'device' in results and results['device']:
        if args.quiet:
            if 'btsc' in results and results['btsc']:
                print()  # Add separator
            print("\n".join(results['device']))
        else:
            print(f"\n📱 Device Columns Identified ({len(results['device'])}):")
            for col in results['device']:
                print(f"  - {col}")
    elif 'device' in results and not args.quiet:
        print(f"\n📱 Device Columns: None found")
    
    if not args.quiet:
        total_columns = sum(len(cols) for cols in results.values())
        print(f"\nTotal columns identified: {total_columns}")


if __name__ == "__main__":
    main()
