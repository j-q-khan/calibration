import pandas as pd
import pyreadstat
import streamlit as st
import tempfile
import os
import io
from typing import Tuple, Dict, Any
# Alternative SPSS readers not available
SAV_READER_AVAILABLE = False

def load_spss_file(uploaded_file) -> Tuple[pd.DataFrame, Any]:
    """
    Load SPSS file and return DataFrame with metadata.
    
    Args:
        uploaded_file: Streamlit uploaded file object
        
    Returns:
        Tuple of (DataFrame, metadata)
    """
    tmp_path = None
    try:
        # Reset file pointer to beginning
        uploaded_file.seek(0)
        
        # Get file content as bytes (this handles encoding issues)
        file_bytes = uploaded_file.getvalue()
        
        # Create a temporary file to store the uploaded SPSS file
        with tempfile.NamedTemporaryFile(delete=False, suffix=".sav", mode='wb') as tmp_file:
            tmp_file.write(file_bytes)
            tmp_path = tmp_file.name

        # Read the SPSS file from the temporary path with encoding handling
        try:
            # Try reading with default settings first
            df, meta = pyreadstat.read_sav(tmp_path)
        except UnicodeDecodeError:
            # If UTF-8 fails, try with different encoding options
            try:
                # Try with latin-1 encoding (handles most Windows files)
                df, meta = pyreadstat.read_sav(tmp_path, encoding='latin-1')
            except Exception:
                # Try with cp1252 encoding (Windows-1252)
                try:
                    df, meta = pyreadstat.read_sav(tmp_path, encoding='cp1252')
                except Exception:
                    # Try with iso-8859-1 encoding
                    df, meta = pyreadstat.read_sav(tmp_path, encoding='iso-8859-1')
        
        # Clean up the temporary file
        os.unlink(tmp_path)
        tmp_path = None
        
        # Only convert object columns to string if they actually have mixed types
        # This is much faster than converting all object columns
        for col in df.columns:
            if df[col].dtype == 'object':
                # Check if the column actually has mixed types that need conversion
                try:
                    # Try to convert a sample to see if there are type issues
                    sample = df[col].dropna().head(100)
                    if len(sample) > 0:
                        # Only convert if there are actual type issues
                        pd.to_numeric(sample, errors='raise')
                except (ValueError, TypeError):
                    # Only convert columns that actually have mixed types
                    df[col] = df[col].astype(str)
        
        return df, meta
        
    except Exception as e:
        st.error(f"Error loading SPSS file: {str(e)}")
        # Clean up temporary file if it exists
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except:
                pass
        raise e

def display_column_info(metadata):
    """Display column information from SPSS metadata."""
    if metadata is None:
        return
    
    st.write("### Column Information")
    
    # Create a DataFrame with column information
    column_info = pd.DataFrame({
        'Column Name': metadata.column_names,
        'Label': metadata.column_labels,
        'Type': metadata.variable_measure
    })
    
    st.dataframe(column_info)

def create_label_df(metadata):
    """Create DataFrame with value labels."""
    if metadata is None or not hasattr(metadata, 'variable_value_labels'):
        return pd.DataFrame()
    
    label_data = []
    for col_name, labels in metadata.variable_value_labels.items():
        for value, label in labels.items():
            label_data.append({
                'Column': col_name,
                'Value': value,
                'Label': label
            })
    
    return pd.DataFrame(label_data)

def auto_mark_columns(df, metadata):
    """Automatically mark columns based on common patterns."""
    # This is a simplified version - you can expand this logic
    column_usage = {}
    
    for col in df.columns:
        col_lower = col.lower()
        if 'id' in col_lower or 'identifier' in col_lower:
            column_usage[col] = 'Unique identifier'
        elif 'desktop' in col_lower:
            column_usage[col] = 'isDesktop'
        elif 'mobile' in col_lower:
            column_usage[col] = 'isMobile'
        elif 'brand' in col_lower or 'btsc' in col_lower:
            column_usage[col] = 'Brand-to-self (BTSC) related'
    
    return column_usage

def rename_spss_column(df, old_name, new_name):
    """Rename a column in the DataFrame."""
    if old_name in df.columns:
        df.rename(columns={old_name: new_name}, inplace=True)
        return True
    return False

def add_column_to_spss_meta(metadata, column_name, label, measure_type):
    """Add a new column to SPSS metadata."""
    if metadata is None:
        return
    
    # Add to column names
    if hasattr(metadata, 'column_names'):
        metadata.column_names.append(column_name)
    
    # Add to column labels
    if hasattr(metadata, 'column_labels'):
        metadata.column_labels.append(label)
    
    # Add to variable measure
    if hasattr(metadata, 'variable_measure'):
        metadata.variable_measure.append(measure_type)

