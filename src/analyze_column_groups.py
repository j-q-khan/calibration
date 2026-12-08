#!/usr/bin/env python3
"""
Analyze different column groups to identify BTSC characteristics
"""

import pandas as pd
import numpy as np
import pyreadstat
import sys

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

def analyze_column_group(df, meta, pattern, group_name):
    """Analyze a group of columns matching a pattern"""
    
    # Find columns matching pattern
    matching_cols = [col for col in df.columns if col.startswith(pattern)]
    
    if not matching_cols:
        print(f"\n{group_name}: NO COLUMNS FOUND")
        return
    
    print(f"\n{'='*60}")
    print(f"{group_name} (Pattern: {pattern})")
    print(f"{'='*60}")
    print(f"Found {len(matching_cols)} columns")
    print(f"Columns: {matching_cols[:10]}..." if len(matching_cols) > 10 else f"Columns: {matching_cols}")
    
    # Analyze first column in detail
    col = matching_cols[0]
    series = df[col].dropna()
    
    if len(series) == 0:
        print("  NO DATA")
        return
    
    # Check if purely numeric
    try:
        pd.to_numeric(series, errors='raise')
        is_pure_numeric = True
    except:
        is_pure_numeric = False
    
    # Statistical analysis
    pct_in_range = ((series >= 0) & (series <= 100)).sum() / len(series)
    pct_integers = (series == series.round()).sum() / len(series)
    pct_mult5 = (series % 5 == 0).sum() / len(series)
    cardinality = series.nunique()
    missing_rate = df[col].isna().sum() / len(df)
    
    print(f"\n  SAMPLE COLUMN: {col}")
    print(f"  Pure Numeric: {is_pure_numeric}")
    print(f"  Range [0-100]: {pct_in_range:.1%}")
    print(f"  Integers: {pct_integers:.1%}")
    print(f"  Multiples of 5: {pct_mult5:.1%}")
    print(f"  Cardinality: {cardinality}")
    print(f"  Missing Rate: {missing_rate:.1%}")
    print(f"  Min: {series.min():.1f}, Max: {series.max():.1f}")
    print(f"  Mean: {series.mean():.1f}, Std: {series.std():.1f}")
    
    # Show value distribution
    print(f"\n  VALUE DISTRIBUTION (sample):")
    value_counts = series.value_counts().sort_index().head(20)
    for val, count in value_counts.items():
        print(f"    {val:.0f}: {count} ({count/len(series)*100:.1f}%)")
    
    # Metadata
    label = meta.column_names_to_labels.get(col, '') if hasattr(meta, 'column_names_to_labels') else ''
    value_labels = meta.variable_value_labels.get(col, {}) if hasattr(meta, 'variable_value_labels') else {}
    
    print(f"\n  METADATA:")
    print(f"  Column Label: {label}")
    print(f"  Value Labels: {value_labels if value_labels else 'None'}")
    
    # Analyze consistency across all columns in group
    print(f"\n  GROUP CONSISTENCY (across all {len(matching_cols)} columns):")
    cardinalities = []
    means = []
    stds = []
    
    for c in matching_cols:
        s = df[c].dropna()
        if len(s) > 0:
            cardinalities.append(s.nunique())
            means.append(s.mean())
            stds.append(s.std())
    
    print(f"  Cardinality range: {min(cardinalities)} - {max(cardinalities)}")
    print(f"  Mean range: {min(means):.1f} - {max(means):.1f}")
    print(f"  Std range: {min(stds):.1f} - {max(stds):.1f}")

def main():
    if len(sys.argv) != 2:
        print("Usage: python analyze_column_groups.py <file.sav>")
        sys.exit(1)
    
    file_path = sys.argv[1]
    
    print(f"Loading SPSS file: {file_path}")
    df, meta = load_spss_file(file_path)
    print(f"Total columns: {len(df.columns)}, Total rows: {len(df)}")
    
    # Analyze the three groups
    analyze_column_group(df, meta, "q40_1_", "Q40_1 GROUP (Expected BTSC)")
    analyze_column_group(df, meta, "q50_1_", "Q50_1 GROUP (Expected BTSC)")
    analyze_column_group(df, meta, "q65_", "Q65 GROUP (NOT BTSC)")
    
    print(f"\n{'='*60}")
    print("ANALYSIS COMPLETE")
    print(f"{'='*60}")

if __name__ == "__main__":
    main()







