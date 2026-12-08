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


def filter_missing_rate(df, columns, max_missing_rate=0.10):
    """Filter out columns with high missing data rate (>10% by default)"""
    filtered = []
    for col in columns:
        missing_rate = df[col].isna().sum() / len(df)
        if missing_rate < max_missing_rate:
            filtered.append(col)
    return filtered


def has_simple_numeric_labels(value_labels):
    """Check if value labels are simple numeric strings (no descriptive text)"""
    if not value_labels:
        return True
    
    for key, label in value_labels.items():
        # Check if the label is just the numeric key as a string
        if str(label).strip() != str(int(key)):
            return False
    return True


def filter_value_labels(df, columns, meta):
    """Filter out columns with descriptive text in value labels"""
    filtered = []
    for col in columns:
        value_labels = meta.variable_value_labels.get(col, {}) if hasattr(meta, 'variable_value_labels') else {}
        if has_simple_numeric_labels(value_labels):
            filtered.append(col)
    return filtered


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
            # Filter out None values and convert to strings
            value_labels_text = ' '.join(str(v).lower() for v in value_labels.values() if v is not None)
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
        if group_data.get('label') and group_data.get('label') is not None:
            text_parts.append(str(group_data['label']))
        if include_value_labels and group_data.get('value_labels'):
            # Filter out None values and convert to strings
            value_labels = [str(v) for v in group_data['value_labels'].values() if v is not None]
            text_parts.extend(value_labels)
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


def find_best_matching_groups(group_embeddings, reference_embedding, groups, similarity_threshold=0.05):
    """Find groups with similarity above threshold to BTSC reference"""
    # Handle empty embeddings gracefully
    if len(group_embeddings) == 0 or len(groups) == 0:
        return [], 0.0
    
    # Ensure group_embeddings is 2D array (required by cosine_similarity)
    if isinstance(group_embeddings, list):
        if len(group_embeddings) == 0:
            return [], 0.0
        # Convert to numpy array if needed
        group_embeddings = np.array(group_embeddings)
    
    # Ensure it's 2D (reshape if 1D)
    if group_embeddings.ndim == 1:
        group_embeddings = group_embeddings.reshape(1, -1)
    
    # Calculate similarities
    similarities = cosine_similarity(group_embeddings, [reference_embedding]).flatten()
    
    # Find groups above threshold
    group_ids = list(groups.keys())
    above_threshold_indices = [i for i, sim in enumerate(similarities) if sim >= similarity_threshold]
    
    if above_threshold_indices:
        # Return all groups above threshold
        best_groups = [group_ids[i] for i in above_threshold_indices]
        max_similarity = similarities[above_threshold_indices].max()
    else:
        # If no groups above threshold, return the highest scoring group
        max_similarity = similarities.max()
        best_indices = [i for i, sim in enumerate(similarities) if sim == max_similarity]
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
            label = meta.column_names_to_labels[col]
            if label is not None:
                text_parts.append(str(label))
        
        # Add value labels (important for device columns)
        if hasattr(meta, 'variable_value_labels') and col in meta.variable_value_labels:
            value_labels = meta.variable_value_labels[col]
            # Filter out None values and convert to strings
            text_parts.extend([f"{k}: {v}" for k, v in value_labels.items() if v is not None])
        
        texts.append(' '.join(text_parts))
    
    device_embeddings = model.encode(texts)
    device_reference_embedding = create_device_reference_embedding(model)
    step_time = time.time() - step_start
    
    if verbose:
        print(f"Created device embeddings (took {step_time:.2f}s)")
    
    # Safety check: ensure embeddings are not empty
    if len(device_embeddings) == 0:
        if verbose:
            print("No device embeddings created. No device columns detected.")
        return []
    
    # Ensure device_embeddings is 2D array (required by cosine_similarity)
    if isinstance(device_embeddings, list):
        device_embeddings = np.array(device_embeddings)
    if device_embeddings.ndim == 1:
        device_embeddings = device_embeddings.reshape(1, -1)
    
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
    
    # Step 5: Skip individual sparsity filter - will filter groups later
    step_start = time.time()
    step_time = time.time() - step_start
    if verbose:
        print(f"Skipping individual sparsity filter - will filter groups after grouping (took {step_time:.2f}s)")
    
    # Step 6: Filter by value labels (only simple numeric)
    step_start = time.time()
    columns_before_labels = columns.copy()
    columns = filter_value_labels(df, columns, meta)
    step_time = time.time() - step_start
    if verbose:
        print(f"After filter (simple numeric value labels): {len(columns)} columns (took {step_time:.2f}s)")
        if len(columns) < len(columns_before_labels):
            excluded_labels = set(columns_before_labels) - set(columns)
            print(f"  Excluded columns with descriptive value labels: {list(excluded_labels)[:10]}{'...' if len(excluded_labels) > 10 else ''}")
    
    if not columns:
        if verbose:
            print("No columns passed filters")
        return []
    
    if verbose:
        print(f"Columns proceeding to grouping: {columns[:10]}{'...' if len(columns) > 10 else ''}")
    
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
    
    # Step 8.5: Filter groups by average sparsity (exclude groups where >75% of columns are extremely sparse)
    step_start = time.time()
    filtered_groups = {}
    for gid, gdata in groups.items():
        group_columns = gdata['columns']
        # Calculate average missing rate for the group
        missing_rates = [df[col].isna().sum() / len(df) for col in group_columns]
        avg_missing_rate = sum(missing_rates) / len(missing_rates)
        
        # Count how many columns in the group are extremely sparse (>75% missing)
        extremely_sparse_count = sum(1 for rate in missing_rates if rate > 0.75)
        extremely_sparse_ratio = extremely_sparse_count / len(group_columns)
        
        # Include group if less than 50% of its columns are extremely sparse
        if extremely_sparse_ratio < 0.5:
            filtered_groups[gid] = gdata
        elif verbose:
            print(f"  Excluded group {gid}: {extremely_sparse_ratio:.1%} of columns extremely sparse (avg missing: {avg_missing_rate:.1%})")
    
    groups = filtered_groups
    step_time = time.time() - step_start
    if verbose:
        print(f"After group sparsity filter: {len(groups)} groups remain (took {step_time:.2f}s)")
    
    # Early return if no groups remain after filtering
    if not groups:
        if verbose:
            print("No column groups remain after filtering. No BTSC columns detected.")
        return []
    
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
    
    # Check if embeddings are empty (shouldn't happen if groups check passed, but safety check)
    if len(group_embeddings) == 0:
        if verbose:
            print("No embeddings created. No BTSC columns detected.")
        return []
    
    # Step 10-12: Find best matching groups
    step_start = time.time()
    best_groups, max_sim = find_best_matching_groups(group_embeddings, reference_embedding, groups)
    step_time = time.time() - step_start
    
    if verbose:
        # Show similarity scores for all groups
        # Ensure group_embeddings is 2D for cosine_similarity
        if isinstance(group_embeddings, list):
            group_embeddings = np.array(group_embeddings)
        if group_embeddings.ndim == 1:
            group_embeddings = group_embeddings.reshape(1, -1)
        
        similarities = cosine_similarity(group_embeddings, [reference_embedding]).flatten()
        group_ids = list(groups.keys())
        print("Similarity scores for all groups:")
        for i, (group_id, sim) in enumerate(zip(group_ids, similarities)):
            print(f"  {group_id}: {sim:.3f}")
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
