import pandas as pd
import numpy as np
import json
import os
from typing import Dict, Any
import streamlit as st

def initialize_configuration():
    """Initialize default configuration structure."""
    return {
        'config_path': None,              
        'notes_folder_path': None,
        'original_df': pd.DataFrame(),    # Original SPSS data
        'working_df': pd.DataFrame(),     # Working copy for transformations
        'meta': None,                     # SPSS metadata
        'uploaded_file': None,
        'project_folder_name': None,
        'recoding_state': {},             
        'fast_recoding': {},
        'column_rename_dict': {},
        'quality_issues': [],
        'options': {},
        'column_metadata': {},            # Structured metadata
        'mobile_selection': {             # Persist user mobile selection
            'device_columns': [],         # List of device-type columns used
            'value_labels_by_column': {}, # When single/multi column, which values mean Mobile
            'consolidated_column_name': 'is_mobile_user'
        }
    }

def metadata_to_df(column_metadata):
    """Convert column metadata dict to DataFrame for display."""
    def format_value_labels(value_labels):
        """Format value labels for display in the grid."""
        if not value_labels or len(value_labels) == 0:
            return "No labels"
        
        # Format as "key: value" pairs, separated by semicolons
        formatted_labels = []
        for key, value in value_labels.items():
            formatted_labels.append(f"{key}: {value}")
        
        # Join with semicolons and limit length for display
        result = "; ".join(formatted_labels)
        if len(result) > 100:  # Limit display length
            result = result[:97] + "..."
        return result
    
    df = pd.DataFrame([
        {
            'Column_Usage': info['usage'],
            'Column Name': col_name,
            'Alias Name': info['alias'],
            'Column Label': info['label'],
            'Column Type': info['measure'],
            'Value Labels': format_value_labels(info.get('value_labels', {}))
        }
        for col_name, info in column_metadata.items()
    ])
    
    # Ensure column order matches original layout
    column_order = [
        'Column_Usage',
        'Column Name',
        'Alias Name', 
        'Column Label',
        'Column Type',
        'Value Labels'
    ]
    
    return df[column_order]

def df_to_metadata(df):
    """Convert DataFrame back to metadata dict after editing."""
    def parse_value_labels(value_labels_str):
        """Parse value labels string back to dictionary."""
        if not value_labels_str or value_labels_str == "No labels":
            return {}
        
        try:
            # Try to parse as JSON first (for backward compatibility)
            return json.loads(value_labels_str)
        except:
            # Parse the formatted string "key: value; key: value"
            result = {}
            if value_labels_str and value_labels_str != "No labels":
                pairs = value_labels_str.split(";")
                for pair in pairs:
                    if ":" in pair:
                        key, value = pair.strip().split(":", 1)
                        result[key.strip()] = value.strip()
            return result
    
    return {
        row['Column Name']: {
            'alias': row['Alias Name'],
            'usage': row['Column_Usage'],
            'label': row['Column Label'],
            'measure': row['Column Type'],
            'value_labels': parse_value_labels(row['Value Labels'])
        }
        for _, row in df.iterrows()
    }

def get_config():
    """Load or initialize configuration."""
    if 'config' not in st.session_state:
        print('Initialising config')
        st.session_state['config'] = initialize_configuration()
        
    if st.session_state['config']['project_folder_name'] != st.session_state['project_folder_name']:
        print('Detected change in data file. Reinitialising config.')
        st.session_state['config'] = initialize_configuration()
    config = st.session_state['config']
    
    config['project_folder_name'] = st.session_state['project_folder_name']
    config['notes_folder_path'] = st.session_state['notes_folder_path']
    config['config_path'] = os.path.join(config['notes_folder_path'], "config.json")
        
    # Try to load project-specific config
    try:
        if os.path.exists(config['config_path']):
            print('Stored config found. Loading project-specific config')
            with open(config['config_path'], 'r') as f:
                disk_config = json.load(f)
                config.update(disk_config)
                
                # Ensure non-serializable objects are preserved
                config['original_df'] = st.session_state['config']['original_df']
                config['meta'] = st.session_state['config']['meta']
                config['working_df'] = st.session_state['config']['working_df']
                if 'uploaded_file' in st.session_state['config']:
                    config['uploaded_file'] = st.session_state['config']['uploaded_file']
                
                st.session_state['config'] = config
    except Exception as e:
        print(f"Error loading project config: {str(e)}")
            
    # Always use project-specific config path
    st.session_state['config'] = config
    return config

def set_config(config):
    """Save configuration after validation."""
    config = validate_config(config)
    
    # Ensure we're using the project directory path
    if st.session_state['project_folder_name']:
        config['project_folder_name'] = st.session_state['project_folder_name']
        config['notes_folder_path'] = st.session_state['notes_folder_path']
        config['config_path'] = os.path.join(config['notes_folder_path'], "config.json")
    
    st.session_state['config'] = config
    
    # Create copy for disk storage
    config_to_write = dict(config)
    
    # Remove large objects and non-serializable objects
    non_serializable = [
        'original_df',      # DataFrame
        'meta',            # SPSS metadata
        'working_df',      # DataFrame
        'uploaded_file'    # UploadedFile object
    ]
    
    for item in non_serializable:
        config_to_write.pop(item, None)
        
    # Store uploaded file name instead of object
    if config.get('uploaded_file'):
        config_to_write['uploaded_file_name'] = config['uploaded_file'].name
    
    # Create directory if needed
    os.makedirs(os.path.dirname(config['config_path']), exist_ok=True)
        
    with open(config['config_path'], 'w') as f:
        json.dump(config_to_write, f, indent=4)

def validate_config(config):
    """Validate configuration structure and content."""
    required_keys = [
        'config_path', 'notes_folder_path', 'original_df', 'meta', 'working_df',
        'uploaded_file', 'project_folder_name', 'recoding_state', 'fast_recoding',
        'column_rename_dict', 'quality_issues', 'options', 'column_metadata'
    ]
    
    for key in required_keys:
        if key not in config:
            print(f"Missing required key in config: {key}")
            config[key] = initialize_configuration()[key]
    
    # Validate dataframe objects
    df_keys = ['original_df', 'working_df']
    for key in df_keys:
        if key in config and not isinstance(config[key], pd.DataFrame):
            print(f"Invalid dataframe object for {key}")
            config[key] = pd.DataFrame()
    
    # Validate dictionary objects
    dict_keys = ['column_rename_dict', 'recoding_state', 'fast_recoding', 'options']
    for key in dict_keys:
        if key in config and not isinstance(config[key], dict):
            print(f"Invalid dictionary object for {key}")
            config[key] = {}
    
    # Validate list objects
    list_keys = ['quality_issues']
    for key in list_keys:
        if key in config and not isinstance(config[key], list):
            print(f"Invalid list object for {key}")
            config[key] = []
    
    # Check paths exist
    if config['config_path']:
        config_dir = os.path.dirname(config['config_path'])
        if not os.path.exists(config_dir):
            print(f"Creating config directory: {config_dir}")
            os.makedirs(config_dir)
    
    if config['notes_folder_path']:
        if not os.path.exists(config['notes_folder_path']):
            print(f"Creating notes directory: {config['notes_folder_path']}")
            os.makedirs(config['notes_folder_path'])
    
    return config

def cleanup_config(config: Dict) -> Dict:
    """Clean up config by removing unused columns and their references."""
    
    # Get current columns with usage
    active_columns = {
        col_name: info['alias']
        for col_name, info in config['column_metadata'].items()
        if info.get('usage')
    }
    
    # Clean up recoding states
    if 'recoding_state' in config:
        config['recoding_state'] = {
            col: mappings
            for col, mappings in config['recoding_state'].items()
            if col in active_columns.values()
        }
    
    if 'fast_recoding' in config:
        config['fast_recoding'] = {
            col: options
            for col, options in config['fast_recoding'].items()
            if col in active_columns.values()
        }
    
    return config

def check_file_upload():
    """Check if a file has been uploaded and return appropriate warning message."""
    if 'uploaded_file' not in st.session_state or not st.session_state.get('uploaded_file'):
        st.error("⚠️ No data file loaded!")
        st.warning("Please go to the Welcome page and upload an SPSS (.sav) file to begin.")
        st.info("ℹ️ Tip: Use the navigation menu in the sidebar to return to the Welcome page.")
        return False
    return True

def clean_alias_name(name: str) -> str:
    """Clean alias names using pyjanitor while preserving case."""
    from janitor import clean_names
    df = pd.DataFrame(columns=[name])
    cleaned = clean_names(df, case_type='preserve').columns[0]
    
    # Additional cleaning while preserving case
    cleaned = (cleaned
            .replace(' ', '_')
            .replace('-', '_')
            .replace('/', '_')
            .replace('\\', '_')
            .replace('(', '')
            .replace(')', '')
            .replace('[', '')
            .replace(']', '')
            .replace('?', '')
            .replace('!', '')
            .replace(':', '_')
            .replace(';', '_')
            .replace('.', '_')
            .replace('__', '_')
            .strip('_'))
    return cleaned

def apply_recodings(data_frame, config):
    """Apply recoding instructions to the data frame."""
    # This is a simplified version - you can expand this based on your recoding needs
    recoded_df = data_frame.copy()
    
    # Apply any recoding logic here based on config['recoding_state']
    # For now, just return the original data
    return recoded_df

def prepare_data_for_analysis(config, with_spinner=True):
    """
    Prepare data for analysis by applying recodings, renaming columns.
    """
    from contextlib import nullcontext
    
    context_manager = st.spinner("Processing data...") if with_spinner else nullcontext()
    
    with context_manager:
        if 'original_df' not in config or config['original_df'].empty:
            raise ValueError("No data loaded. Please complete Step 1 first.")
        
        # Start with original data
        data_frame = config['original_df'].copy()
        
        # Apply recodings from Step 2
        data_frame = apply_recodings(data_frame, config)
        
        # Rename columns based on alias names
        rename_dict = {
            col_name: info['alias'] 
            for col_name, info in config['column_metadata'].items()
        }
        data_frame.rename(columns=rename_dict, inplace=True)
        
        # Ensure mobile indicator column is preserved (not in column_metadata, so not renamed)
        mobile_selection = config.get('mobile_selection', {})
        mobile_col_name = mobile_selection.get('consolidated_column_name', 'is_mobile_user')
        # Normalize to standard name (convert old isMobileUser to is_mobile_user)
        if mobile_col_name == 'isMobileUser':
            mobile_col_name = 'is_mobile_user'
            mobile_selection['consolidated_column_name'] = 'is_mobile_user'
        
        # Check if column exists but wasn't renamed (expected behavior)
        if mobile_col_name not in data_frame.columns:
            # Try old name for backward compatibility (migrate to new name)
            if 'isMobileUser' in data_frame.columns:
                data_frame.rename(columns={'isMobileUser': 'is_mobile_user'}, inplace=True)
            elif mobile_col_name in config['original_df'].columns:
                # Column exists in original but somehow lost - restore it
                data_frame[mobile_col_name] = config['original_df'][mobile_col_name].values
        
        return data_frame

