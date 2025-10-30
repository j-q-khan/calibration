#!/usr/bin/env python3
"""
Simple test script to debug BTSC detection without ML dependencies
"""
import pandas as pd
import pyreadstat
import numpy as np
from typing import List

def filter_has_data(df):
    """Keep only columns with at least one non-null value"""
    return [col for col in df.columns if df[col].notna().any()]

def filter_numeric(df, columns):
    """Keep only numeric columns"""
    return [col for col in columns if pd.api.types.is_numeric_dtype(df[col])]

def filter_cardinality(df, columns, min_unique=30):
    """Keep columns with at least min_unique unique values"""
    return [col for col in columns if df[col].nunique() >= min_unique]

def extract_common_prefix(stringlist):
    """Find the longest common prefix shared by all strings in a list"""
    if not stringlist:
        return ""
    
    # Find position where strings start to differ
    common = next((i for i, (p, *r) in enumerate(zip(*stringlist)) 
                   if any(p != c for c in r)), 0)
    
    if common:
        return stringlist[0][:common]
    else:
        return ''

def group_columns_by_prefix(df, columns, min_prefix_length=3):
    """Group columns by common prefix"""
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

def test_fallback_detection(df):
    """Test the fallback BTSC detection logic"""
    print("=== Testing Fallback BTSC Detection ===")
    
    # Step 1: Get all columns with data
    columns = filter_has_data(df)
    print(f"Step 1 - Columns with data: {len(columns)}")
    
    # Step 2: Filter numeric columns
    numeric_columns = filter_numeric(df, columns)
    print(f"Step 2 - Numeric columns: {len(numeric_columns)}")
    
    # Step 3: Filter by cardinality (minimum 30)
    cardinality_columns = filter_cardinality(df, numeric_columns, min_unique=30)
    print(f"Step 3 - Cardinality >= 30: {len(cardinality_columns)}")
    
    # Step 4: Filter by range (0-100 inclusive)
    range_columns = []
    for col in cardinality_columns:
        try:
            # Check if all non-null values are between 0 and 100 inclusive
            col_data = df[col].dropna()
            if len(col_data) > 0 and col_data.between(0, 100, inclusive='both').all():
                range_columns.append(col)
        except Exception as e:
            print(f"    Error checking range for {col}: {e}")
            continue
    
    print(f"Step 4 - Range 0-100: {len(range_columns)}")
    
    # Show some examples
    if range_columns:
        print(f"Sample range columns: {range_columns[:10]}")
        
        # Check some sample data
        for col in range_columns[:3]:
            sample_data = df[col].dropna().head(10)
            print(f"  {col}: min={sample_data.min()}, max={sample_data.max()}, unique={df[col].nunique()}")
    
    # Step 5: Group by prefix
    if range_columns:
        groups = group_columns_by_prefix(df, range_columns, min_prefix_length=3)
        print(f"Step 5 - Groups found: {len(groups)}")
        
        # Show groups with multiple columns
        multi_col_groups = {gid: gdata for gid, gdata in groups.items() if len(gdata['columns']) > 1}
        print(f"Multi-column groups: {len(multi_col_groups)}")
        
        for gid, gdata in multi_col_groups.items():
            print(f"  {gid} (prefix: '{gdata['prefix']}'): {gdata['columns'][:5]}{'...' if len(gdata['columns']) > 5 else ''}")
    
    return range_columns

def main():
    print("Loading new SPSS file...")
    try:
        df, meta = pyreadstat.read_sav('../p510385235386_kaushik.gopalam_668076597.sav')
        print(f"Loaded: {df.shape[0]} rows, {df.shape[1]} columns")
        print(f"Data types: {df.dtypes.value_counts()}")
        
        # Test fallback detection
        btsc_candidates = test_fallback_detection(df)
        
        print(f"\n=== FINAL RESULT ===")
        print(f"BTSC candidates found: {len(btsc_candidates)}")
        
        if btsc_candidates:
            print("Sample candidates:", btsc_candidates[:20])
            
            # Show some sample data from detected columns
            print("\n=== SAMPLE DATA FROM DETECTED COLUMNS ===")
            for col in btsc_candidates[:5]:
                sample_data = df[col].dropna().head(10)
                print(f"{col}: min={sample_data.min()}, max={sample_data.max()}, unique={df[col].nunique()}")
                print(f"  Sample values: {sample_data.tolist()}")
        
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
