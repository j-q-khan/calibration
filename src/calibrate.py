import streamlit as st
import pandas as pd
import numpy as np
from st_aggrid import AgGrid, GridOptionsBuilder, GridUpdateMode, DataReturnMode
import pyreadstat
from streamlit_tree_select import tree_select
from PIL import Image
import os
import sys
import json
import tempfile
import ctypes
from janitor import clean_names
import seaborn as sns
import matplotlib.pyplot as plt
import traceback
import warnings
from typing import Dict
from contextlib import nullcontext
from datetime import datetime
import matplotlib.ticker as mtick
import subprocess

# Suppress specific deprecation warnings
warnings.filterwarnings('ignore', category=DeprecationWarning, module='shap')
warnings.filterwarnings('ignore', message='fit_columns_on_grid_load is deprecated')
warnings.filterwarnings('ignore', message='.*temporary file.*')

# Add repository root to Python path
repo_path = os.path.dirname(os.path.abspath(__file__))
if repo_path not in sys.path:
    sys.path.append(repo_path)

# Import utility modules
from calibrate_utils import (
    initialize_configuration,
    get_config,
    set_config,
    validate_config,
    cleanup_config,
    check_file_upload,
    clean_alias_name,
    metadata_to_df,
    df_to_metadata,
    apply_recodings,
    prepare_data_for_analysis
)
from calibrate_spss_utils import (
    load_spss_file,
    display_column_info,
    create_label_df,
    auto_mark_columns,
    rename_spss_column,
    add_column_to_spss_meta
)

# Define the directory to save notes files
NOTES_DIRECTORY = r"C:\skunkworks\Calibrate"

# At the top with other constants
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")

# Custom CSS injection
def local_css():
    st.markdown("""
    <style>
    /* Whirlpool Spinner */
    .whirlpool {
        width: 100px;
        height: 100px;
        margin: 100px auto;
        position: relative;
    }

    .ring:before {
        content: '';
        border-radius: 50%;
        border: 1px solid #555;
        height: 30px;
        width: 100px;
        position: absolute;
    }

    .ring1:before {
        left: 40px;
        width: 20px;
        top: 12px;
        height: 6px;
        animation: 2.5s ease 0s infinite spinner;
    }

    .ring2:before {
        left: 35px;
        width: 30px;
        top: 10.5px;
        height: 9px;
        animation: 2.5s ease 0.1s infinite spinner;
    }

    .ring3:before {
        left: 30px;
        width: 40px;
        top: 9px;
        height: 12px;
        animation: 2.5s ease 0.2s infinite spinner;
    }

    .ring4:before {
        left: 25px;
        width: 50px;
        top: 7.5px;
        height: 15px;
        animation: 2.5s ease 0.3s infinite spinner;
    }

    .ring5:before {
        left: 20px;
        width: 60px;
        top: 6px;
        height: 18px;
        animation: 2.5s ease 0.4s infinite spinner;
    }

    .ring6:before {
        left: 15px;
        width: 70px;
        top: 4.5px;
        height: 21px;
        animation: 2.5s ease 0.5s infinite spinner;
    }

    .ring7:before {
        left: 10px;
        width: 80px;
        top: 3px;
        height: 24px;
        animation: 2.5s ease 0.6s infinite spinner;
    }

    .ring8:before {
        left: 5px;
        width: 90px;
        top: 1.5px;
        height: 27px;
        animation: 2.5s ease 0.7s infinite spinner;
    }

    .ring9:before {
        width: 100px;
        height: 30px;
        animation: 2.5s ease 0.8s infinite spinner;
    }

    @keyframes spinner {
        0% {
            transform: translateY(10px);
            animation-timing-function: cubic-bezier(0.455, 0.030, 0.515, 0.955);
        }
        50% {
            transform: translateY(60px);
            animation-timing-function: cubic-bezier(0.455, 0.030, 0.515, 0.955);
        }
        100% {
            transform: translateY(10px);
            animation-timing-function: cubic-bezier(0.455, 0.030, 0.515, 0.955);
        }
    }
    </style>
    """, unsafe_allow_html=True)

def main():
    st.set_page_config(layout="wide", page_title="Calibrate Analysis Tool")
    local_css()

    # Sidebar for navigation
    st.sidebar.title("Navigation")
    pages = [
        "Welcome",
        "Step 1: Select and Rename Columns",
        "Step 2: Select Mobile Records",
        "Step 3: Recode",
        "Step 4: Calibrate"
    ]
    # Use a different key for navigation to avoid conflicts
    if 'current_page' not in st.session_state:
        st.session_state.current_page = "Welcome"
    
    choice = st.sidebar.radio("Go to", pages, index=pages.index(st.session_state.current_page))

    # Initialize session state for project info if file is uploaded
    if 'uploaded_file' in st.session_state and st.session_state['uploaded_file']:
        project_folder_name = st.session_state['uploaded_file'].name.split('.')[0]
        notes_folder_path = os.path.join(NOTES_DIRECTORY, project_folder_name)
        
        st.session_state['project_folder_name'] = project_folder_name
        st.session_state['notes_folder_path'] = notes_folder_path

    # Route to appropriate page
    if choice == "Welcome":
        welcome_page()
    elif choice == "Step 1: Select and Rename Columns":
        if check_file_upload():
            step1_page()
    elif choice == "Step 2: Select Mobile Records":
        if check_file_upload():
            step2_mobile_page()
    elif choice == "Step 3: Recode":
        if check_file_upload():
            step2_page()
    elif choice == "Step 4: Calibrate":
        if check_file_upload():
            step3_page()

def welcome_page():
    st.markdown("""
    <style>
    .loading-status {
        margin: 10px 0;
        padding: 10px;
        border-radius: 4px;
    }
    .loading-warning {
        background-color: #fff3cd;
        border-left: 4px solid #ffc107;
        padding: 10px;
        margin-bottom: 10px;
        font-size: 14px;
    }
    .loading-success {
        background-color: #d4edda;
        border-left: 4px solid #28a745;
        padding: 10px;
        margin-top: 10px;
        font-size: 14px;
    }
    </style>
    """, unsafe_allow_html=True)
    
    # File upload at the top with clear instructions
    st.markdown("### Upload Your SPSS File")
    uploaded_file = st.file_uploader(
        "Choose your SPSS (.sav) file", 
        type="sav",
        accept_multiple_files=False,
        help="Upload your SPSS file. The tool will handle any encoding issues automatically."
    )

    # Initialize loading state
    if 'file_loading_state' not in st.session_state:
        st.session_state.file_loading_state = "ready"

    # Create placeholders for loading status - positioned above the image
    status_container = st.container()
    progress_placeholder = st.empty()
    message_placeholder = st.empty()

    # Display the main title
    st.markdown("<h1>🔧 Calibrate Analysis Tool</h1>", unsafe_allow_html=True)
    
    # Rest of the welcome page
    st.markdown("""
    Welcome to the Calibrate Analysis Tool! This tool helps you analyze and calibrate your data for better insights.
    
    **What this tool does:**
    - Upload and process your SPSS data files
    - Categorize columns by usage (RespondentID column, DeviceType Column(s), Brand-to-Self (BTS) column(s))
    - Recode variables for analysis
    - Apply calibration algorithms to your data
    
    **Getting Started:**
    1. Upload your SPSS (.sav) file using the file uploader above
    2. Follow the step-by-step process to configure your analysis
    3. Download your calibrated results
    """)

    if uploaded_file is not None:
        # Check if this is a new file (different from the one in session state)
        is_new_file = (
            'uploaded_file' not in st.session_state or 
            st.session_state.get('uploaded_file') is None or
            st.session_state.get('uploaded_file').name != uploaded_file.name
        )
        
        # Don't change state if already complete and it's the same file
        if st.session_state.file_loading_state != "complete" or is_new_file:
            # Reset state for new file
            if is_new_file:
                st.session_state.file_loading_state = "ready"
                # Clear old data
                if 'config' in st.session_state:
                    st.session_state['config'] = initialize_configuration()
            
            # Update loading state
            st.session_state.file_loading_state = "loading"
            
            # Show warning
            message_placeholder.markdown("""
            <div class="loading-warning">
                <b>⚠️ Important:</b> Do not navigate to Step 1 until loading completes.
            </div>
            """, unsafe_allow_html=True)
            
            # Show progress
            with status_container:
                with st.spinner("Loading SPSS File"):
                    progress_bar = progress_placeholder.progress(0)
                    
                    try:
                        # Update progress incrementally
                        progress_bar.progress(10)
                        
                        print('Setting uploaded file and initializing project paths')
                        st.session_state['uploaded_file'] = uploaded_file
                        st.session_state['project_folder_name'] = uploaded_file.name.split('.')[0]
                        st.session_state['notes_folder_path'] = os.path.join(NOTES_DIRECTORY, st.session_state['project_folder_name'])
                        config = get_config()
                        
                        progress_bar.progress(20)
                        
                        # Load SPSS data
                        try:
                            data_frame, metadata = load_spss_file(uploaded_file)
                            progress_bar.progress(60)
                            
                            # Debug: Print metadata information
                            print(f"Metadata type: {type(metadata)}")
                            print(f"Has variable_value_labels: {hasattr(metadata, 'variable_value_labels')}")
                            if hasattr(metadata, 'variable_value_labels'):
                                print(f"Variable value labels keys: {list(metadata.variable_value_labels.keys())}")
                                for col_name, labels in metadata.variable_value_labels.items():
                                    print(f"Column {col_name}: {labels}")
                        except Exception as e:
                            st.session_state.file_loading_state = "error"
                            status_container.error(f"Error loading file: {str(e)}")
                            progress_placeholder.empty()
                            message_placeholder.empty()
                            return
                        
                        progress_bar.progress(70)
                        
                        config['original_df'] = data_frame
                        config['meta'] = metadata
                        
                        # Create lookup dictionaries for metadata
                        meta_labels = dict(zip(metadata.column_names, metadata.column_labels))
                        meta_measures = dict(zip(metadata.column_names, metadata.variable_measure))
                        
                        # Get existing metadata to preserve any settings
                        existing_metadata = config.get('column_metadata', {})
                        
                        # Initialize new metadata dictionary
                        new_metadata = {}
                        
                        progress_bar.progress(80)
                        
                        # Add all columns, preserving existing metadata
                        for col_name in data_frame.columns:
                            if col_name in existing_metadata:
                                # Preserve existing metadata
                                new_metadata[col_name] = existing_metadata[col_name]
                            else:
                                # Get value labels for this column
                                col_value_labels = metadata.variable_value_labels.get(col_name, {})
                                print(f"Debug - Column {col_name}:")
                                print(f"  Raw value labels: {col_value_labels}")
                                print(f"  Type: {type(col_value_labels)}")
                                
                                # Convert value labels to string keys
                                formatted_value_labels = {}
                                for k, v in col_value_labels.items():
                                    key = str(int(k)) if isinstance(k, float) and k.is_integer() else str(k)
                                    formatted_value_labels[key] = v
                                
                                print(f"  Formatted value labels: {formatted_value_labels}")
                                
                                # Initialize new column metadata
                                new_metadata[col_name] = {
                                    'alias': clean_alias_name(col_name),
                                    'usage': '',
                                    'label': meta_labels.get(col_name, col_name),
                                    'value_labels': formatted_value_labels,
                                    'measure': meta_measures.get(col_name, 'nominal')
                                }
                        
                        progress_bar.progress(95)
                        
                        # Update config with new metadata
                        config['column_metadata'] = new_metadata
                        set_config(config)
                        
                        # Complete progress and update state
                        progress_bar.progress(100)
                        st.session_state.file_loading_state = "complete"
                        
                        # Clear progress UI and show success
                        progress_placeholder.empty()
                        message_placeholder.markdown(f"""
                        <div class="loading-success">
                            <b>✅ File Loaded:</b> {uploaded_file.name}<br>
                            <b>Data dimensions:</b> {data_frame.shape[0]:,} rows × {data_frame.shape[1]:,} columns<br>
                            You can now proceed to Step 1.
                        </div>
                        """, unsafe_allow_html=True)
                        
                    except Exception as e:
                        # Handle any errors during the loading process
                        st.session_state.file_loading_state = "error"
                        progress_placeholder.empty()
                        message_placeholder.empty()
                        status_container.error(f"Error processing file: {str(e)}")
                        print(f"Error details: {traceback.format_exc()}")
    
    # Only show ready state message when really in ready state
    elif 'uploaded_file' not in st.session_state and st.session_state.file_loading_state == "ready":
        # Use the message placeholder for the info message
        message_placeholder.info("👆 Please upload your SPSS (.sav) file to get started.")

def step1_page():
    # Add styling for sliders and layout
    st.markdown("""
    <style>
    .slider-title {
        font-weight: 500;
        color: #333;
    }
    
    .image-wrapper {
        margin: 0.5rem 0;
        display: flex;
        justify-content: center;
    }
    
    .grid-notice {
        padding: 0.75rem;
        margin: 1.5rem 0;
        background-color: #f7f7f7;
        border-left: 3px solid #5c82a3;
        color: #333;
    }
    </style>
    """, unsafe_allow_html=True)
    
    # Standard page title format to match other steps
    st.markdown("## Step 1: Select and Rename Columns")
    
    # Simple notice about the grid
    st.markdown("<div class='grid-notice'>Configure your columns in the grid below by assigning usage categories and optionally renaming them.</div>", unsafe_allow_html=True)
    
    config = get_config()

    # Check if file is uploaded in session state
    if not check_file_upload():
        return

    # Reset recoding state when in Step 1
    if 'recoding_state' in st.session_state:
        st.session_state.recoding_state = {}
    if 'fast_recoding' in st.session_state:
        st.session_state.fast_recoding = {}
    
    # Clear recoding state in config too
    config['recoding_state'] = {}
    config['fast_recoding'] = {}

    # Only read the SPSS file once when loading the page
    if config['original_df'].empty:
        data_frame, metadata = load_spss_file(st.session_state['uploaded_file'])
        
        
        config['original_df'] = data_frame
        config['meta'] = metadata
        config['uploaded_file'] = st.session_state['uploaded_file']
        
        # Initialize column metadata if empty
        if not config['column_metadata']:
            # Create lookup dictionaries for metadata
            meta_labels = dict(zip(metadata.column_names, metadata.column_labels))
            meta_measures = dict(zip(metadata.column_names, metadata.variable_measure))
            
            # Add all columns from data_frame
            for col_name in data_frame.columns:
                # Get value labels for this column
                col_value_labels = metadata.variable_value_labels.get(col_name, {})
                print(f"Step1 Debug - Column {col_name}:")
                print(f"  Raw value labels: {col_value_labels}")
                
                # Convert value labels to string keys
                formatted_value_labels = {}
                for k, v in col_value_labels.items():
                    key = str(int(k)) if isinstance(k, float) and k.is_integer() else str(k)
                    formatted_value_labels[key] = v
                
                print(f"  Formatted value labels: {formatted_value_labels}")
                
                config['column_metadata'][col_name] = {
                    'alias': clean_alias_name(col_name),
                    'usage': '',
                    'label': meta_labels.get(col_name, col_name),
                    'value_labels': formatted_value_labels,
                    'measure': meta_measures.get(col_name, 'nominal')
                }
        
        set_config(config)

    # Convert metadata to DataFrame for display
    grid_df = metadata_to_df(config['column_metadata'])
    
    # Configure grid options
    gb = GridOptionsBuilder.from_dataframe(grid_df)
    
    # Configure default column settings first
    gb.configure_default_column(
        editable=True,
        groupable=True,
        value=True,
        enableRowGroup=True,
        aggFunc='sum',
        filter=True,  # Keep filtering enabled
        enablePaste=True  # Enable paste for all columns
    )
    
    # Define column usage options for Calibrate
    usage_options = [
        '',
        'RespondentID column',
        'DeviceType Column(s)',
        'Brand-to-Self (BTS) column(s)'
    ]
    
    # Configure specific columns exactly as in streamlit.py
    gb.configure_column(
        'Column_Usage',
        editable=True,
        cellEditor='agSelectCellEditor',
        cellEditorParams={'values': usage_options}
    )
    
    gb.configure_column('Alias Name', editable=True)
    
    # Configure grid features
    gb.configure_grid_options(
        singleClickEdit=True,
        enableRangeSelection=True,
        enableCellTextSelection=True,
        ensureDomOrder=True,
        suppressCopyRowsToClipboard=True,
        enableFillHandle=True,
        rowSelection='multiple',
        suppressRowClickSelection=True,
    )
    
    # Configure pagination and sidebar
    gb.configure_pagination(paginationAutoPageSize=True)
    gb.configure_side_bar()
    
    grid_options = gb.build()
    
    # Display grid
    grid_response = AgGrid(
        grid_df,
        gridOptions=grid_options,
        update_mode=GridUpdateMode.VALUE_CHANGED,
        data_return_mode=DataReturnMode.AS_INPUT,
        enable_enterprise_modules=True,
        height=500
    )

    # Save button
    if st.button("Save"):
        try:
            # Store debug info in session state
            st.session_state.debug_grid_response = grid_response
            st.write("Grid response:", st.session_state.debug_grid_response)
            
            # Update metadata from grid edits
            if grid_response is not None and 'data' in grid_response:
                config['column_metadata'] = df_to_metadata(grid_response['data'])
                
                # Validate required column usage selections
                unique_id_exists = any(
                    info['usage'] == 'RespondentID column'
                    for info in config['column_metadata'].values()
                )
                device_type_exists = any(
                    info['usage'] == 'DeviceType Column(s)'
                    for info in config['column_metadata'].values()
                )
                bts_exists = any(
                    info['usage'] == 'Brand-to-Self (BTS) column(s)'
                    for info in config['column_metadata'].values()
                )

                missing_usages = []
                if not unique_id_exists:
                    missing_usages.append('RespondentID column')
                if not device_type_exists:
                    missing_usages.append('DeviceType Column(s)')
                if not bts_exists:
                    missing_usages.append('Brand-to-Self (BTS) column(s)')

                if missing_usages:
                    st.error("❌ Missing required Column Usage selections: " + ", ".join(missing_usages))
                    st.warning("You must select the missing Column Usage type(s) before continuing to Step 2 (Select Mobile Records).")
                    return
                
                # Update all config references to use new column names
                config = cleanup_config(config)
                
                set_config(config)
                
                st.success("Column settings saved successfully! Redirecting to Step 2: Select Mobile Records…")
                # Auto-advance to Step 2
                st.session_state.current_page = "Step 2: Select Mobile Records"
                st.rerun()
            else:
                st.warning("No changes detected in the grid.")
            
        except Exception as e:
            st.error(f"Error saving column selections: {str(e)}")
            st.error(traceback.format_exc())

    # Show persisted debug info if it exists
    if hasattr(st.session_state, 'debug_grid_response'):
        st.write("Previous grid response:", st.session_state.debug_grid_response)

def step2_mobile_page():
    if not check_file_upload():
        return

    st.markdown("## Step 2: Select Mobile Records")

    config = get_config()

    # Build a DataFrame with aliases applied for user-friendly selection
    data_frame = config['original_df'].copy()
    rename_dict = {
        col_name: info['alias']
        for col_name, info in config['column_metadata'].items()
    }
    data_frame.rename(columns=rename_dict, inplace=True)

    # Find device-type columns from metadata (original names and info)
    device_columns_meta = [
        (col_name, info)
        for col_name, info in config['column_metadata'].items()
        if info.get('usage') == 'DeviceType Column(s)'
    ]

    if not device_columns_meta:
        st.error("No DeviceType Column(s) selected in Step 1. Please go back and assign at least one.")
        return

    alias_by_original = {k: v['alias'] for k, v in config['column_metadata'].items()}
    original_by_alias = {v['alias']: k for k, v in config['column_metadata'].items()}
    device_aliases = [alias_by_original[c] for c, _ in device_columns_meta]

    st.write("### Identify Mobile Users")
    st.write("Select which value(s) indicate Mobile users. For multiple device columns, select the column(s) that represent Mobile.")

    # Prepare mobile selection state
    mobile_selection = config.get('mobile_selection', {}) or {}
    if not mobile_selection.get('consolidated_column_name'):
        mobile_selection['consolidated_column_name'] = 'is_mobile_user'

    if len(device_aliases) == 1:
        # Single device column: let user pick value labels meaning Mobile
        device_alias = device_aliases[0]
        st.write(f"Device column: {device_alias}")
        # Build label options from SPSS metadata if available
        original_name = original_by_alias.get(device_alias)
        label_map = {}
        if original_name and 'meta' in config and hasattr(config['meta'], 'variable_value_labels'):
            raw_map = config['meta'].variable_value_labels.get(original_name, {}) or {}
            # Create mapping from data values to labels
            for k, v in raw_map.items():
                # Convert key to string for matching with data values
                key_str = str(int(k)) if isinstance(k, float) and k.is_integer() else str(k)
                label_map[key_str] = str(v)

        # Prepare options as "label (code)" if labels exist, else fall back to unique values
        if device_alias in data_frame.columns:
            # Get unique values and normalize them to match label keys
            raw_vals = data_frame[device_alias].dropna().unique()
            # Convert float values to int if they're whole numbers, otherwise keep as is
            normalized_vals = []
            for val in raw_vals:
                if isinstance(val, float) and val.is_integer():
                    normalized_vals.append(str(int(val)))
                else:
                    normalized_vals.append(str(val))
            unique_vals = sorted(normalized_vals)
        else:
            unique_vals = []

        if label_map:
            # Show labels as options, with codes in parentheses
            options_display = [f"{label_map.get(val, val)} ({val})" for val in unique_vals]
            display_to_code = {disp: val for disp, val in zip(options_display, unique_vals)}
            selected_display = st.multiselect(
                "Select value label(s) that correspond to Mobile",
                options=options_display
            )
            selected_values = [display_to_code[d] for d in selected_display]
        else:
            selected_values = st.multiselect(
                "Select value(s) that correspond to Mobile",
                options=unique_vals
            )

        if st.button("Save Mobile Definition"):
            mobile_selection['device_columns'] = [original_by_alias[device_alias]]
            mobile_selection['value_labels_by_column'] = {
                original_by_alias[device_alias]: selected_values
            }
            config['mobile_selection'] = mobile_selection
            set_config(config)

            # Compute consolidated indicator and append to original_df
            consolidated_name = mobile_selection['consolidated_column_name']
            # Use original column name from the original dataframe
            original_col = original_by_alias[device_alias]
            
            # Debug: Check what we're working with
            st.write(f"Debug - Original column: {original_col}")
            st.write(f"Debug - Selected values: {selected_values}")
            st.write(f"Debug - Sample values in original column: {config['original_df'][original_col].head(10).tolist()}")
            
            # Handle both string and numeric comparisons
            original_values = config['original_df'][original_col]
            selected_set = set(map(str, selected_values))
            
            # Try string comparison first
            indicator = original_values.astype(str).isin(selected_set)
            
            # If no matches found, try numeric comparison
            if indicator.sum() == 0:
                try:
                    selected_numeric = [float(v) for v in selected_values]
                    indicator = original_values.isin(selected_numeric)
                except ValueError:
                    pass  # Keep string comparison if conversion fails
            
            indicator = indicator.astype(int).values
            st.write(f"Debug - Indicator sum (should be > 0): {indicator.sum()}")
            st.write(f"Debug - Sample indicator values: {indicator[:10]}")
            
            # Append to original_df with the same column name for consistency in later steps
            config['original_df'][consolidated_name] = indicator
            
            # Add the mobile column to SPSS metadata
            if 'meta' in config and config['meta']:
                from btsc_forward_calibration import add_column_to_spss_meta
                config['original_df'], config['meta'] = add_column_to_spss_meta(
                    data=config['original_df'],
                    meta=config['meta'],
                    column_name=consolidated_name,
                    column_contents=indicator,
                    column_label='Mobile User Indicator',
                    value_labels={0: 'Non-Mobile', 1: 'Mobile'}
                )
            
            set_config(config)
            
            # Auto-advance to Step 3 after successful save
            st.success("Mobile definition saved successfully! Redirecting to Step 3: Recode...")
            st.session_state.current_page = "Step 3: Recode"
            st.rerun()
    else:
        # Multiple device columns: let user choose which columns represent Mobile
        chosen_device_aliases = st.multiselect(
            "Select column(s) that represent Mobile users",
            options=device_aliases,
            default=[]
        )

        if st.button("Save Mobile Columns"):
            chosen_originals = [original_by_alias[a] for a in chosen_device_aliases]
            mobile_selection['device_columns'] = chosen_originals
            # For multi-column selection, treat any non-zero/truthy value as Mobile (binary flags common)
            mobile_selection['value_labels_by_column'] = {}
            config['mobile_selection'] = mobile_selection
            set_config(config)

            # Compute consolidated indicator and append to original_df
            consolidated_name = mobile_selection['consolidated_column_name']
            selected_originals = [original_by_alias[a] for a in chosen_device_aliases if a in original_by_alias]
            if selected_originals:
                # Use original column names from the original dataframe
                indicator = (config['original_df'][selected_originals].fillna(0) != 0).any(axis=1).astype(int).values
            else:
                indicator = np.zeros(len(config['original_df']), dtype=int)
            config['original_df'][consolidated_name] = indicator
            
            # Add the mobile column to SPSS metadata
            if 'meta' in config and config['meta']:
                from btsc_forward_calibration import add_column_to_spss_meta
                config['original_df'], config['meta'] = add_column_to_spss_meta(
                    data=config['original_df'],
                    meta=config['meta'],
                    column_name=consolidated_name,
                    column_contents=indicator,
                    column_label='Mobile User Indicator',
                    value_labels={0: 'Non-Mobile', 1: 'Mobile'}
                )
            
            set_config(config)
            st.success(f"Saved Mobile columns and added '{consolidated_name}' column. Redirecting to Step 3: Recode…")
            # Auto-advance to Step 3
            st.session_state.current_page = "Step 3: Recode"
            st.rerun()

    # Preview consolidated column if definition exists
    mobile_selection = config.get('mobile_selection', {})
    device_cols = mobile_selection.get('device_columns', [])
    if device_cols:
        consolidated_name = mobile_selection.get('consolidated_column_name', 'is_mobile_user')
        df_preview = data_frame.copy()
        if consolidated_name in config['original_df'].columns:
            # Use existing indicator from original_df
            df_preview[consolidated_name] = config['original_df'][consolidated_name].values
            st.write("### Preview of Mobile Indicator")
            show_cols = [consolidated_name] + [a for a in device_aliases if a in df_preview.columns]
            st.dataframe(df_preview[show_cols].head(20))
        else:
            st.info("Mobile definition saved. Preview will appear after saving.")

def display_recoding_interface(st, data_frame, column_info, config):
    """Display the recoding interface for all columns (no fast-recode toggles)."""
    all_edits = {}
    
    # Group columns by usage
    usage_groups = {}
    for _, row in column_info.iterrows():
        usage = row['Column_Usage']
        if usage and usage != 'Base Filter':  # Skip base filter for recoding
            if usage not in usage_groups:
                usage_groups[usage] = []
            usage_groups[usage].append({
                'original_name': row['Column Name'],
                'alias': row['Alias Name'],
                'label': row['Column Label'],
                'value_labels': row['Value Labels']
            })

    # Display recoding interface for each usage group
    for usage, columns in usage_groups.items():
        st.write(f"### {usage} Variables")
        
        for col_info in columns:
            col_name = col_info['alias']
            st.write(f"#### {col_info['label']} ({col_name})")
            
            # Create recoding grid
            recoding_df = create_recoding_grid(data_frame, col_name, config)
            
            # Display the grid
            edited_df = st.data_editor(
                recoding_df,
                key=f"recoding_{col_name}",
                num_rows="dynamic",
                use_container_width=True
            )
            
            all_edits[col_name] = edited_df
            
            # Reset button for this column
            if st.button(f"Reset {col_name}", key=f"reset_{col_name}"):
                if col_name in st.session_state.recoding_state:
                    del st.session_state.recoding_state[col_name]
                st.rerun()
    
    return all_edits

def create_recoding_grid(data_frame, col_name, config):
    """Create a grid for recoding a specific column, including a leftmost Label column."""
    if col_name not in data_frame.columns:
        return pd.DataFrame(columns=['Label', 'Old Value', 'New Value'])

    # Build label map from metadata using the column's alias
    label_map = {}
    for orig_name, info in config.get('column_metadata', {}).items():
        if info.get('alias') == col_name:
            # Get value labels and convert keys to strings for matching
            value_labels = info.get('value_labels', {})
            label_map = {str(k): str(v) for k, v in value_labels.items()}
            print(f"Debug - Found labels for {col_name}: {label_map}")
            break

    # Get unique values
    unique_vals = data_frame[col_name].value_counts().head(20)

    # Prepare rows with labels
    old_values = list(unique_vals.index)
    labels = []
    for v in old_values:
        # Try both string and numeric keys
        str_v = str(v)
        if str_v in label_map:
            labels.append(label_map[str_v])
        elif v in label_map:
            labels.append(label_map[v])
        else:
            # Try converting float to int if it's a whole number
            if isinstance(v, float) and v.is_integer():
                int_v = int(v)
                if str(int_v) in label_map:
                    labels.append(label_map[str(int_v)])
                elif int_v in label_map:
                    labels.append(label_map[int_v])
                else:
                    labels.append('')
            else:
                labels.append('')

    # Create DataFrame for editing with Label on the left
    recoding_df = pd.DataFrame({
        'Label': labels,
        'Old Value': old_values,
        'New Value': [None] * len(old_values)
    })

    # Load existing recoding if it exists
    if col_name in config.get('recoding_state', {}):
        existing_mappings = config['recoding_state'][col_name]
        for idx, row in recoding_df.iterrows():
            old_val = str(row['Old Value'])
            if old_val in existing_mappings:
                recoding_df.at[idx, 'New Value'] = existing_mappings[old_val]

    return recoding_df

def step2_page():
    if not check_file_upload():
        return
        
    # Display title
    st.markdown("## Step 3: Review and Recode Variables")
    
    config = get_config()
    
    # Check if required column usages have been assigned
    unique_id_exists = any(
        info['usage'] == 'RespondentID column'
        for info in config['column_metadata'].values()
    )
    device_type_exists = any(
        info['usage'] == 'DeviceType Column(s)'
        for info in config['column_metadata'].values()
    )
    bts_exists = any(
        info['usage'] == 'Brand-to-Self (BTS) column(s)'
        for info in config['column_metadata'].values()
    )

    missing_usages = []
    if not unique_id_exists:
        missing_usages.append('RespondentID column')
    if not device_type_exists:
        missing_usages.append('DeviceType Column(s)')
    if not bts_exists:
        missing_usages.append('Brand-to-Self (BTS) column(s)')

    if missing_usages:
        st.warning("⚠️ Missing required Column Usage selections: " + ", ".join(missing_usages) + ". Please complete these in Step 1 to proceed.")
    
    # Initialize session state if needed
    if 'recoding_state' not in st.session_state:
        st.session_state.recoding_state = config.get('recoding_state', {}).copy()
    if 'fast_recoding' not in st.session_state:
        st.session_state.fast_recoding = config.get('fast_recoding', {}).copy()

    if 'original_df' in config:
        # Show loading indicator for data preparation
        with st.spinner("Preparing data for recoding..."):
            data_frame = config['original_df'].copy()
            
            # Create rename dictionary from column_metadata
            rename_dict = {
                col_name: info['alias'] 
                for col_name, info in config['column_metadata'].items()
            }
            
            # Rename columns in the DataFrame to match aliases
            data_frame.rename(columns=rename_dict, inplace=True)

            # Create column info DataFrame for display
            column_info = pd.DataFrame([{
                'Column Name': col,
                'Alias Name': info['alias'],
                'Column_Usage': info['usage'],
                'Column Label': info.get('label', col),
                'Value Labels': info.get('value_labels', {})
            } for col, info in config['column_metadata'].items()])

        # Display recoding interface and capture return values
        all_edits = display_recoding_interface(st, data_frame, column_info, config)

        # Reset button
        if st.button("🔄 Reset All Recoding"):
            # Clear all recoding configurations
            config['recoding_state'] = {}
            config['fast_recoding'] = {}
            
            # Save the cleared config
            set_config(config)
            
            # Clear session state
            st.session_state.recoding_state = {}
            st.session_state.fast_recoding = {}
            
            st.success("All recoding instructions have been cleared!")
            st.rerun()  # Force a rerun to refresh the interface

        # Save button and its logic
        if st.button("Save Recode Instructions"):
            try:
                # Show loading indicator
                with st.spinner("Saving recoding instructions..."):
                    changes_made = False
                    
                    # Update recoding state
                    for column, edited_df in all_edits.items():
                        print(f"\nProcessing column: {column}")
                        print("Edited DataFrame:")
                        print(edited_df)
                        
                        # Reset the column's mappings
                        st.session_state.recoding_state[column] = {}
                        
                        # Add all current mappings
                        for _, row in edited_df.iterrows():
                            old_val = str(int(row["Old Value"]) if isinstance(row["Old Value"], (int, float)) else row["Old Value"])
                            new_val = row["New Value"]
                            print(f"Processing mapping: {old_val} -> {new_val}")
                            
                            if pd.notna(new_val):  # Save any non-null value
                                print(f"Saving mapping: {old_val} -> {new_val}")
                                st.session_state.recoding_state[column][old_val] = new_val
                                changes_made = True

                    print("\nFinal recoding state:", st.session_state.recoding_state)
                    
                    if changes_made:
                        print("\nSaving to config...")
                        config['recoding_state'] = st.session_state.recoding_state.copy()
                        config['fast_recoding'] = {}
                        
                        print("Config before save:", config['recoding_state'])
                        set_config(config)
                        
                        # Verify save
                        saved_config = get_config()
                        print("Config after save:", saved_config['recoding_state'])
                    
                    st.success("Recoding instructions saved successfully!")
                    
                    # Generate preview after saving with loading indicator
                    with st.spinner("Generating preview of recoded data..."):
                        st.write("### Preview of Recoded Data")
                        preview_df = apply_recodings(config['original_df'], config)
                        
                        # Display the actual recoded data grid
                        gb = GridOptionsBuilder.from_dataframe(preview_df)
                        gb.configure_pagination(enabled=True, paginationAutoPageSize=False, paginationPageSize=7)
                        gb.configure_default_column(
                            groupable=True, 
                            value=True, 
                            enableRowGroup=True, 
                            aggFunc='sum', 
                            editable=False
                        )
                        
                        grid_options = gb.build()
                        
                        AgGrid(
                            preview_df,
                            gridOptions=grid_options,
                            update_mode=GridUpdateMode.SELECTION_CHANGED,
                            allow_unsafe_jscode=True,
                            theme='streamlit'
                        )
                        
                        st.write(f"Showing {len(preview_df):,} rows")

            except Exception as e:
                st.error(f"Error saving recoding instructions: {str(e)}")
                st.error(traceback.format_exc())
    else:
        st.error("Please complete Step 1 first to load data.")

def step3_page():
    if not check_file_upload():
        return
        
    st.markdown("## Step 4: Calibrate")
    
    config = get_config()
    
    if config['original_df'].empty:
        st.warning("Please complete previous steps first.")
        return

    # Use the new function to prepare data with progress indicator
    with st.spinner("Preparing data for analysis..."):
        data_frame = prepare_data_for_analysis(config)
    
    st.success("✅ Data preparation completed, rendering recoded data preview in grid...")
    
    # Show all columns in original order, with is_mobile_user as the last column
    mobile_selection = config.get('mobile_selection', {})
    mobile_col = mobile_selection.get('consolidated_column_name', 'is_mobile_user')
    
    # Get all original columns in their original order
    original_columns = list(config['original_df'].columns)
    
    # Create rename dictionary from column_metadata
    rename_dict = {
        col_name: info['alias'] 
        for col_name, info in config['column_metadata'].items()
    }
    
    # Get the aliased column names in original order
    ordered_columns = []
    for orig_col in original_columns:
        if orig_col in rename_dict:
            ordered_columns.append(rename_dict[orig_col])
        else:
            # Keep original name if no alias exists
            ordered_columns.append(orig_col)
    
    # Add mobile indicator column if it exists (as the last column)
    if mobile_col in data_frame.columns:
        if mobile_col not in ordered_columns:
            ordered_columns.append(mobile_col)
    else:
        # Check if mobile column exists in original_df but not in processed data_frame
        if mobile_col in config['original_df'].columns:
            # Add the mobile column to the processed dataframe
            data_frame[mobile_col] = config['original_df'][mobile_col]
            if mobile_col not in ordered_columns:
                ordered_columns.append(mobile_col)
    
    # Show mobile selection summary if available
    if mobile_selection:
        st.info(f"Mobile Selection: {mobile_selection}")
        if 'value_labels_by_column' in mobile_selection:
            for col, values in mobile_selection['value_labels_by_column'].items():
                st.write(f"Column {col} mobile values: {values}")
        if 'device_columns' in mobile_selection:
            st.write(f"Mobile device columns: {mobile_selection['device_columns']}")
    
    # Filter the dataframe to show columns in the specified order
    available_columns = [col for col in ordered_columns if col in data_frame.columns]
    filtered_df = data_frame[available_columns]
    
    # Display the recoded data in an AgGrid
    st.write("### Recoded Data Preview")
    st.write(f"Showing {len(filtered_df.columns)} columns with assigned usage plus mobile indicator")
    
    gb = GridOptionsBuilder.from_dataframe(filtered_df)
    gb.configure_default_column(
        groupable=True,
        value=True,
        enableRowGroup=True,
        aggFunc='sum',
        editable=False
    )
    gb.configure_grid_options(domLayout='normal')
    gb.configure_pagination(paginationAutoPageSize=True)
    gb.configure_side_bar()
    
    grid_response = AgGrid(
        filtered_df,
        gridOptions=gb.build(),
        height=300,
        enable_enterprise_modules=True,
        update_mode=GridUpdateMode.MODEL_CHANGED,
        data_return_mode=DataReturnMode.FILTERED_AND_SORTED
    )

    # Calibrate button
    if st.button("Calibrate", type="primary"):
        try:
            # Create progress bar
            progress_bar = st.progress(0)
            status_text = st.empty()
            
            # Get the processed data
            status_text.text("Preparing data for calibration...")
            progress_bar.progress(10)
            processed_data = grid_response['data'].copy()
            
            # Import the calibration function
            status_text.text("Loading calibration functions...")
            progress_bar.progress(20)
            from btsc_forward_calibration import run_calibration, add_column_to_spss_meta
            
            # Get BTS columns (Brand-to-Self columns)
            status_text.text("Identifying BTS columns...")
            progress_bar.progress(30)
            bts_columns = []
            for col_name, info in config['column_metadata'].items():
                if info.get('usage') == 'Brand-to-Self (BTS) column(s)':
                    bts_columns.append(info['alias'])
            
            if not bts_columns:
                st.error("No Brand-to-Self (BTS) columns found. Please assign BTS columns in Step 1.")
                return
            
            # Get mobile column
            mobile_col = mobile_selection.get('consolidated_column_name', 'is_mobile_user')
            
            if mobile_col not in processed_data.columns:
                st.error(f"Mobile column '{mobile_col}' not found in data.")
                return
            
            # Run calibration using the btsc_forward_calibration function
            try:
                # Get the original metadata
                status_text.text("Preparing metadata...")
                progress_bar.progress(40)
                original_meta = config.get('meta')
                
                # Run calibration
                status_text.text("Running calibration algorithm...")
                progress_bar.progress(50)
                calibrated_data, calibrated_meta = run_calibration(
                    data=processed_data,
                    meta=original_meta,
                    btsc_cols=bts_columns,
                    is_mobile_col=mobile_col,
                    mobile_starting_point=43,  # Default mobile starting point
                    desktop_starting_point=25   # Default desktop starting point
                )
                
                # Save the calibrated data
                status_text.text("Saving calibrated data...")
                progress_bar.progress(70)
                st.session_state['calibrated_data'] = calibrated_data
                st.session_state['calibrated_meta'] = calibrated_meta
                
                # Prepare download files
                status_text.text("Preparing download files...")
                progress_bar.progress(80)
                
                # Create CSV data
                csv_data = calibrated_data.to_csv(index=False).encode('utf-8')
                
                # Create SPSS data if metadata is available
                spss_data = None
                if calibrated_meta:
                    try:
                        # Create temporary SPSS file
                        with tempfile.NamedTemporaryFile(suffix='.sav', delete=False) as tmp_file:
                            temp_spss_path = tmp_file.name
                        
                        # Save as SPSS file
                        from btsc_forward_calibration import save_data_to_spss
                        save_data_to_spss(temp_spss_path, calibrated_data, calibrated_meta)
                        
                        # Read the file and create download
                        with open(temp_spss_path, 'rb') as f:
                            spss_data = f.read()
                        
                        # Clean up temporary file
                        os.unlink(temp_spss_path)
                        
                    except Exception as e:
                        st.warning(f"Could not create SPSS file: {str(e)}")
                
                # Complete progress
                progress_bar.progress(100)
                status_text.text("Calibration completed successfully!")
                
                st.success("✅ Calibration completed successfully!")
                
                # Display the calibrated data
                st.write("### Calibrated Data Preview")
                gb_calibrated = GridOptionsBuilder.from_dataframe(calibrated_data)
                gb_calibrated.configure_default_column(
                    groupable=True,
                    value=True,
                    enableRowGroup=True,
                    aggFunc='sum',
                    editable=False
                )
                gb_calibrated.configure_grid_options(domLayout='normal')
                gb_calibrated.configure_pagination(paginationAutoPageSize=True)
                gb_calibrated.configure_side_bar()
                
                AgGrid(
                    calibrated_data,
                    gridOptions=gb_calibrated.build(),
                    height=300,
                    enable_enterprise_modules=True,
                    update_mode=GridUpdateMode.MODEL_CHANGED,
                    data_return_mode=DataReturnMode.FILTERED_AND_SORTED
                )
                
                # Download buttons
                st.write("### Download Calibrated Data")
                col1, col2 = st.columns(2)
                
                with col1:
                    # CSV download
                    st.download_button(
                        label="💾 Download Calibrated Data (CSV)",
                        data=csv_data,
                        file_name="calibrated_data.csv",
                        mime="text/csv",
                        help="Download your calibrated dataset as CSV"
                    )
                
                with col2:
                    # SPSS download (if available)
                    if spss_data:
                        st.download_button(
                            label="📊 Download Calibrated Data (SPSS)",
                            data=spss_data,
                            file_name="calibrated_data.sav",
                            mime="application/octet-stream",
                            help="Download your calibrated dataset as SPSS file with all metadata"
                        )
                    else:
                        st.info("SPSS download not available. CSV download is ready.")
                
                # Clear progress indicators
                progress_bar.empty()
                status_text.empty()
                
            except Exception as e:
                st.error(f"Error during calibration: {str(e)}")
                st.error(traceback.format_exc())
                progress_bar.empty()
                status_text.empty()

        except Exception as e:
            st.error(f"Error during calibration process: {str(e)}")
            st.error(traceback.format_exc())
            progress_bar.empty()
            status_text.empty()

if __name__ == "__main__":
    main()

