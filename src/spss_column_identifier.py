#!/usr/bin/env python3
"""
SPSS Column Identifier - Proof of Concept
=========================================

This script demonstrates intelligent column identification using vector embeddings.
It can read SPSS (.sav) files and use semantic similarity to identify:
- Brand-to-Self Connection (BTSC) columns
- Device Type columns

Usage:
    python spss_column_identifier.py --file path/to/file.sav --query "BTSC columns"
    python spss_column_identifier.py --file path/to/file.sav --query "Device columns"
"""

import argparse
import pandas as pd
import pyreadstat
import numpy as np
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
import json
from typing import Dict, List, Tuple, Any
import warnings

# Suppress warnings for cleaner output
warnings.filterwarnings('ignore')

class SPSSColumnIdentifier:
    """Intelligent SPSS column identifier using vector embeddings."""
    
    def __init__(self, model_name: str = "all-MiniLM-L6-v2", verbose: bool = True):
        """
        Initialize the column identifier with a sentence transformer model.
        
        Args:
            model_name: Name of the sentence transformer model to use
            verbose: If True, prints progress information
        """
        self.verbose = verbose
        if self.verbose:
            print(f"Loading embedding model: {model_name}")
        self.model = SentenceTransformer(model_name)
        
        # Define reference embeddings for different column types
        self.reference_embeddings = self._create_reference_embeddings()
        
    def _create_reference_embeddings(self) -> Dict[str, np.ndarray]:
        """Create reference embeddings for different column types."""
        
        # BTSC (Brand-to-Self Connection) reference texts
        btsc_references = [
            "brand to self connection",
            "brand self circle",
            "brand connection",
            "btsc",
            "brand relationship",
            "brand affinity",
            "brand attachment",
            "brand loyalty",
            "brand engagement",
            "brand experience",
            "brand perception",
            "brand sentiment",
            "brand attitude",
            "brand preference",
            "brand trust",
            "brand satisfaction",
            "brand commitment",
            "brand identification",
            "brand resonance",
            "emotional resonance",
            "brand equity",
            "brand value"
        ]
        
        # Device Type reference texts
        device_references = [
            "device type",
            "mobile device",
            "desktop device",
            "tablet device",
            "device category",
            "device classification",
            "device platform",
            "device usage",
            "device preference",
            "device choice",
            "device selection",
            "device access",
            "device ownership",
            "device capability",
            "device performance",
            "device specification",
            "device model",
            "device brand",
            "device operating system",
            "device screen size"
        ]
        
        # Create embeddings for reference texts
        btsc_embeddings = self.model.encode(btsc_references)
        device_embeddings = self.model.encode(device_references)
        
        # Average the embeddings for each category
        btsc_avg = np.mean(btsc_embeddings, axis=0)
        device_avg = np.mean(device_embeddings, axis=0)
        
        return {
            "btsc": btsc_avg,
            "device": device_avg
        }
    
    def load_spss_file(self, file_path: str) -> Tuple[pd.DataFrame, Any]:
        """
        Load SPSS file and extract metadata.
        
        Args:
            file_path: Path to the SPSS (.sav) file
            
        Returns:
            Tuple of (dataframe, metadata)
        """
        if self.verbose:
            print(f"Loading SPSS file: {file_path}")
        
        try:
            # Load the SPSS file
            df, meta = pyreadstat.read_sav(file_path)
            if self.verbose:
                print(f"Successfully loaded {len(df)} rows and {len(df.columns)} columns")
            return df, meta
        except Exception as e:
            print(f"Error loading SPSS file: {e}")
            raise
    
    def extract_column_info(self, df: pd.DataFrame, meta: Any) -> List[Dict[str, Any]]:
        """
        Extract column information including names, labels, and value labels.
        
        Args:
            df: DataFrame from SPSS file
            meta: Metadata from SPSS file
            
        Returns:
            List of dictionaries containing column information
        """
        if self.verbose:
            print("Extracting column information...")
        
        column_info = []

        # Build a safe mapping of column name -> label (pyreadstat can expose labels as a list)
        label_map: Dict[str, str] = {}
        if hasattr(meta, 'column_names_to_labels') and isinstance(meta.column_names_to_labels, dict):
            label_map = meta.column_names_to_labels
        elif hasattr(meta, 'column_labels') and hasattr(meta, 'column_names'):
            try:
                # Some versions provide parallel lists
                if isinstance(meta.column_names, list) and isinstance(meta.column_labels, list):
                    label_map = {name: (meta.column_labels[i] if i < len(meta.column_labels) else "")
                                 for i, name in enumerate(meta.column_names)}
            except Exception:
                label_map = {}
        
        for col_name in df.columns:
            # Get column label
            col_label = label_map.get(col_name, "")
            
            # Get value labels
            value_labels = {}
            # variable_value_labels may be a dict keyed by original names; handle gracefully
            try:
                if hasattr(meta, 'variable_value_labels'):
                    # Prefer exact name match
                    if isinstance(meta.variable_value_labels, dict) and col_name in meta.variable_value_labels:
                        value_labels = meta.variable_value_labels[col_name]
            except Exception:
                value_labels = {}
            
            # Get unique values (sample)
            unique_values = df[col_name].dropna().unique()[:10]  # First 10 unique values
            
            # Basic stats
            col_series = df[col_name]
            is_numeric = pd.api.types.is_numeric_dtype(col_series)
            col_min = float(col_series.min()) if is_numeric else None
            col_max = float(col_series.max()) if is_numeric else None
            
            # Aggregate lowercased text for keyword checks
            combined_text_lower = f"{col_name} {col_label}".lower()
            btsc_keywords = ["circle", "btsc", "self", "conn", "resonance"]
            keyword_hits = sum(1 for kw in btsc_keywords if kw in combined_text_lower)
            
            # Check if only "brand" keyword is present (too generic, exclude)
            has_brand_only = "brand" in combined_text_lower and keyword_hits == 0
            if has_brand_only:
                keyword_hits = 0  # Reset to 0 if only "brand" is present
            
            column_info.append({
                'name': col_name,
                'label': col_label,
                'value_labels': value_labels,
                'unique_values': unique_values.tolist(),
                'dtype': str(df[col_name].dtype),
                # Heuristic fields
                'is_numeric': bool(is_numeric),
                'min': col_min,
                'max': col_max,
                'btsc_keyword_hits': keyword_hits
            })
        
        return column_info
    
    def create_column_embeddings(self, column_info: List[Dict[str, Any]]) -> List[np.ndarray]:
        """
        Create embeddings for each column based on name, label, and value labels.
        
        Args:
            column_info: List of column information dictionaries
            
        Returns:
            List of embeddings for each column
        """
        if self.verbose:
            print("Creating column embeddings (this can take a moment)...")
        
        # Build combined texts first, then batch-encode with built-in progress bar
        texts = []
        for col in column_info:
            parts = [col['name']]
            if col['label']:
                parts.append(col['label'])
            if col['value_labels']:
                parts.append(" ".join([f"{k}: {v}" for k, v in col['value_labels'].items()]))
            texts.append(" ".join(parts))
        
        embeddings = self.model.encode(
            texts,
            show_progress_bar=True,
            batch_size=64,
            convert_to_numpy=True
        )
        return list(embeddings)
    
    def identify_columns(self, column_info: List[Dict[str, Any]], 
                        embeddings: List[np.ndarray], 
                        column_type: str, 
                        threshold: float = 0.3) -> List[str]:
        """
        Identify columns of a specific type using cosine similarity.
        
        Args:
            column_info: List of column information
            embeddings: List of column embeddings
            column_type: Type of columns to identify ('btsc' or 'device')
            threshold: Similarity threshold for identification
            
        Returns:
            List of column names that match the type
        """
        if self.verbose:
            print(f"Identifying {column_type.upper()} columns...")
        
        if column_type not in self.reference_embeddings:
            raise ValueError(f"Unknown column type: {column_type}")
        
        reference_embedding = self.reference_embeddings[column_type]
        identified_columns = []
        
        for i, (col_info, embedding) in enumerate(zip(column_info, embeddings)):
            col_name = col_info['name']
            col_label = col_info.get('label', '')
            reasons = []
            
            # HARD FILTER for BTSC: Must be numeric 0-100 with max=100
            if column_type == 'btsc':
                if not col_info.get('is_numeric', False):
                    if self.verbose:
                        print(f"    ✗ REJECT: {col_name} - Not numeric")
                    continue
                col_min = col_info.get('min')
                col_max = col_info.get('max')
                if col_min is None or col_max is None:
                    if self.verbose:
                        print(f"    ✗ REJECT: {col_name} - No min/max values")
                    continue
                if not (0 <= col_min <= 5 and col_max == 100):
                    if self.verbose:
                        print(f"    ✗ REJECT: {col_name} - Range {col_min}-{col_max} (need 0-100, max=100)")
                    continue
                reasons.append(f"Passes numeric filter (range: {col_min}-{col_max})")
            
            # Calculate cosine similarity
            similarity = cosine_similarity([embedding], [reference_embedding])[0][0]
            reasons.append(f"Base similarity: {similarity:.3f}")
            
            # Apply scoring boosts
            if column_type == 'btsc':
                # Small boost for keyword hits (not required, just helpful)
                keyword_hits = col_info.get('btsc_keyword_hits', 0)
                if keyword_hits > 0:
                    boost = 0.05 * min(3, keyword_hits)
                    similarity += boost
                    reasons.append(f"Keyword boost: +{boost:.3f} ({keyword_hits} hits)")
            elif column_type == 'device':
                # SCORING BOOST: Check value labels for device types
                value_labels = col_info.get('value_labels', {})
                if value_labels:
                    device_value_keywords = ['pc', 'mobile', 'desktop', 'tablet']
                    value_labels_text = ' '.join(str(v).lower() for v in value_labels.values())
                    
                    matching_keywords = [kw for kw in device_value_keywords if kw in value_labels_text]
                    if matching_keywords:
                        similarity += 0.15  # Significant boost for matching value labels
                        reasons.append(f"Value label boost: +0.150 (found: {', '.join(matching_keywords)})")
                    else:
                        reasons.append(f"No device value labels found in: {value_labels_text[:50]}...")
                else:
                    reasons.append("No value labels available")
            
            if self.verbose and i % 200 == 0:
                # Log every 200 columns to avoid flooding output
                print(f"  .. checked {i+1}/{len(column_info)}; last={col_name} sim={similarity:.3f}")
            
            if similarity >= threshold:
                identified_columns.append(col_name)
                if self.verbose:
                    print(f"    ✓ MATCH: {col_name} - {col_label}")
                    print(f"        Final similarity: {similarity:.3f} (threshold: {threshold})")
                    print(f"        Reasons: {'; '.join(reasons)}")
            else:
                if self.verbose:
                    print(f"    ✗ REJECT: {col_name} - {col_label} (similarity: {similarity:.3f})")
        
        return identified_columns
    
    def analyze_file(self, file_path: str, btsc_threshold: float = 0.3, 
                    device_threshold: float = 0.3) -> Dict[str, Any]:
        """
        Analyze an SPSS file and identify BTSC and Device columns.
        
        Args:
            file_path: Path to the SPSS file
            btsc_threshold: Similarity threshold for BTSC columns
            device_threshold: Similarity threshold for Device columns
            
        Returns:
            Dictionary containing analysis results
        """
        # Load the file
        df, meta = self.load_spss_file(file_path)
        
        # Extract column information
        column_info = self.extract_column_info(df, meta)
        
        # Create embeddings
        embeddings = self.create_column_embeddings(column_info)
        
        # Identify BTSC columns
        btsc_columns = self.identify_columns(column_info, embeddings, 'btsc', btsc_threshold)
        
        # Identify Device columns
        device_columns = self.identify_columns(column_info, embeddings, 'device', device_threshold)
        
        # Prepare results
        results = {
            'file_path': file_path,
            'total_columns': len(column_info),
            'btsc_columns': btsc_columns,
            'device_columns': device_columns,
            'all_columns': [col['name'] for col in column_info],
            'column_details': column_info
        }
        
        return results
    
    def query_columns(self, file_path: str, query: str, threshold: float = 0.3) -> List[str]:
        """
        Query for specific column types using natural language.
        
        Args:
            file_path: Path to the SPSS file
            query: Natural language query (e.g., "BTSC columns", "Device columns")
            threshold: Similarity threshold
            
        Returns:
            List of identified column names
        """
        # Map query to column type
        query_lower = query.lower()
        
        if any(term in query_lower for term in ['btsc', 'brand', 'connection', 'self']):
            column_type = 'btsc'
        elif any(term in query_lower for term in ['device', 'mobile', 'desktop', 'tablet']):
            column_type = 'device'
        else:
            raise ValueError(f"Unknown query type: {query}")
        
        # Load and analyze file
        df, meta = self.load_spss_file(file_path)
        column_info = self.extract_column_info(df, meta)
        embeddings = self.create_column_embeddings(column_info)
        
        # Identify columns
        identified_columns = self.identify_columns(column_info, embeddings, column_type, threshold)
        
        return identified_columns


def main():
    """Main function for command-line usage."""
    parser = argparse.ArgumentParser(description='SPSS Column Identifier - Proof of Concept')
    parser.add_argument('--file', required=True, help='Path to SPSS (.sav) file')
    parser.add_argument('--query', help='Query for specific column types (e.g., "BTSC columns", "Device columns")')
    parser.add_argument('--threshold', type=float, default=0.3, help='Similarity threshold (0.0-1.0)')
    parser.add_argument('--quiet', action='store_true', help='Minimal output; print only results')
    parser.add_argument('--output', help='Output file for results (JSON)')
    parser.add_argument('--analyze', action='store_true', help='Perform full analysis of the file')
    
    args = parser.parse_args()
    
    # Initialize the identifier
    identifier = SPSSColumnIdentifier(verbose=not args.quiet)
    
    try:
        if args.query:
            # Query for specific columns
            if not args.quiet:
                print(f"\n🔍 Querying for: {args.query}")
            columns = identifier.query_columns(args.file, args.query, args.threshold)
            
            if args.quiet:
                # Minimal: print comma-separated list, or nothing
                if columns:
                    print("\n".join(columns))
                return 0
            else:
                print(f"\n📋 Results for '{args.query}':")
                if columns:
                    for col in columns:
                        print(f"  • {col}")
                else:
                    print("  No columns found matching the criteria.")
        
        elif args.analyze:
            # Perform full analysis
            if not args.quiet:
                print(f"\n🔍 Analyzing file: {args.file}")
            results = identifier.analyze_file(args.file, args.threshold, args.threshold)
            
            if args.quiet:
                # Minimal: print two sections
                if results['btsc_columns']:
                    print("\n".join(results['btsc_columns']))
                if results['device_columns']:
                    print("\n".join(results['device_columns']))
            else:
                print(f"\n📊 Analysis Results:")
                print(f"  Total columns: {results['total_columns']}")
                print(f"  BTSC columns: {len(results['btsc_columns'])}")
                print(f"  Device columns: {len(results['device_columns'])}")
            
            if results['btsc_columns']:
                print(f"\n🎯 BTSC Columns:")
                for col in results['btsc_columns']:
                    print(f"  • {col}")
            
            if results['device_columns']:
                print(f"\n📱 Device Columns:")
                for col in results['device_columns']:
                    print(f"  • {col}")
            
            # Save results if output file specified
            if args.output:
                with open(args.output, 'w') as f:
                    json.dump(results, f, indent=2, default=str)
                print(f"\n💾 Results saved to: {args.output}")
        
        else:
            print("Please specify either --query or --analyze")
            return
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return 1
    
    return 0


if __name__ == "__main__":
    exit(main())
