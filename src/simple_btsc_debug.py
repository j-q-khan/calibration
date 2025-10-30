#!/usr/bin/env python3
"""
Simple BTSC Debug Script - Works with existing calibrate environment
"""

import pandas as pd
import numpy as np
import pyreadstat
import sys
import os

# Add src to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def load_spss_file(file_path: str):
    """Load SPSS file and return DataFrame with metadata"""
    try:
        df, meta = pyreadstat.read_sav(file_path)
    except UnicodeDecodeError:
        try:
            df, meta = pyreadstat.read_sav(file_path, encoding='latin-1')
        except Exception:
            try:
                df, meta = pyreadstat.read_sav(file_path, encoding='cp1252')
            except Exception:
                df, meta = pyreadstat.read_sav(file_path, encoding='iso-8859-1')
    return df, meta

def debug_btsc_detection(df, verbose=True):
    """Debug BTSC detection with detailed criteria checking"""
    
    if verbose:
        print("=== BTSC DETECTION CRITERIA CHECKLIST ===")
        print("1. Column must be purely numeric (no text values)")
        print("2. At least 80% of values must be in range [0, 100]")
        print("3. At least 95% of values must be integers")
        print("4. Less than 90% of values must be multiples of 5")
        print("5. Cardinality must meet threshold (>= 40 for large files)")
        print("6. Must be part of a group with 2+ columns")
        print("==========================================\n")
    
    # Step 1: Get all columns with data
    columns = [col for col in df.columns if df[col].notna().any()]
    if verbose:
        print(f"Starting with {len(columns)} columns with data")
    
    # Step 2: Filter numeric columns
    numeric_columns = [col for col in columns if pd.api.types.is_numeric_dtype(df[col])]
    if verbose:
        print(f"After numeric filter: {len(numeric_columns)} columns")
    
    # Step 3: CRITICAL - Filter out columns with ANY text values
    numeric_only_columns = []
    for col in numeric_columns:
        try:
            # Try to convert to numeric - if any values fail, it contains text
            pd.to_numeric(df[col].dropna(), errors='raise')
            numeric_only_columns.append(col)
        except (ValueError, TypeError):
            if verbose:
                print(f"    EXCLUDED {col}: Contains text values")
            continue
    
    if verbose:
        print(f"After text filter (purely numeric): {len(numeric_only_columns)} columns")
    
    # Step 4: Check detailed criteria for each column
    btsc_candidates = []
    
    for col in numeric_only_columns:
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
            btsc_candidates.append(col)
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
    
    if verbose:
        print(f"\nAfter detailed criteria filter: {len(btsc_candidates)} columns")
    
    # Step 5: Group by prefix - improved algorithm
    def extract_common_prefix(stringlist):
        if not stringlist:
            return ""
        shortest = min(stringlist, key=len)
        for i, char in enumerate(shortest):
            for string in stringlist:
                if i >= len(string) or string[i] != char:
                    return shortest[:i]
        return shortest
    
    groups = {}
    used = set()
    group_id = 0
    
    # Sort columns to process them in order
    sorted_candidates = sorted(btsc_candidates)
    
    for col in sorted_candidates:
        if col in used:
            continue
            
        # Find all columns that start with the same prefix as this column
        # Try different prefix lengths (3, 4, 5, etc.)
        best_prefix = ""
        best_group = []
        
        for prefix_len in range(3, len(col) + 1):
            prefix = col[:prefix_len]
            group_cols = [c for c in sorted_candidates if c.startswith(prefix) and c not in used]
            
            if len(group_cols) > len(best_group):
                best_prefix = prefix
                best_group = group_cols
        
        # If we found a group with 2+ columns, create it
        if len(best_group) >= 2:
            groups[f"group_{group_id}"] = {
                'columns': best_group,
                'prefix': best_prefix
            }
            used.update(best_group)
            group_id += 1
    
    if verbose:
        print(f"Grouped into {len(groups)} groups:")
        for gid, gdata in groups.items():
            print(f"  {gid}: {gdata['columns']} (prefix: '{gdata['prefix']}')")
    
    # Collect all columns from groups
    btsc_columns = []
    for gid, gdata in groups.items():
        btsc_columns.extend(gdata['columns'])
        if verbose:
            print(f"  ✓ FINAL SELECTION - Group {gid} (prefix: '{gdata['prefix']}'): {gdata['columns']}")
    
    if verbose:
        print(f"\nTotal BTSC columns found: {len(btsc_columns)}")
    
    return btsc_columns

def main():
    if len(sys.argv) != 2:
        print("Usage: python simple_btsc_debug.py <file.sav>")
        sys.exit(1)
    
    file_path = sys.argv[1]
    
    print(f"Loading SPSS file: {file_path}")
    df, meta = load_spss_file(file_path)
    print(f"Total columns: {len(df.columns)}")
    
    print("\n" + "="*50)
    print("BTSC COLUMN IDENTIFICATION DEBUG")
    print("="*50)
    
    btsc_columns = debug_btsc_detection(df, verbose=True)
    
    print(f"\n" + "="*60)
    print("RESULTS SUMMARY")
    print("="*60)
    
    if btsc_columns:
        print(f"\n🎯 BTSC Columns Identified ({len(btsc_columns)}):")
        for col in btsc_columns:
            print(f"  - {col}")
    else:
        print(f"\n🎯 BTSC Columns: None found")

if __name__ == "__main__":
    main()
