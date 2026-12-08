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
import base64
import streamlit.components.v1 as components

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

# Import auto-detection functions
from btsc_group_identifier import identify_columns

# Import error reporting
from error_reporter import report_error_with_context

# Usage tracking (shared with the other apps): AppUsage.dbo.usage_event on RWDEVSQL02.
# All tracking code lives in https://github.com/j-q-khan/app-usage-tracking
sys.path.insert(0, r"D:\application\application-management\usage_tracking")
import usage_log
USAGE_APP = "Calibrate"


def _usage_project():
    return st.session_state.get('project_folder_name')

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

def generate_exclusion_report(df, detection_results, metadata=None):
    """Generate a report of excluded columns and their reasons"""
    import pandas as pd
    from btsc_group_identifier import has_simple_numeric_labels
    
    # Find all potential BTSC columns (q40_1_* and q50_1_* patterns)
    potential_btsc = [col for col in df.columns if col.startswith(('q40_1_', 'q50_1_'))]
    detected_btsc = set(detection_results.get('btsc', []))
    
    excluded_columns = []
    
    for col in potential_btsc:
        if col not in detected_btsc:
            # Skip empty columns entirely
            if df[col].count() == 0:
                continue
                
            reasons = []
            
            # Check value labels (if metadata available)
            if metadata:
                try:
                    value_labels = metadata.variable_value_labels.get(col, {})
                    if not has_simple_numeric_labels(value_labels):
                        reasons.append("Non-numeric value labels")
                except:
                    pass  # Skip value label check if metadata not available
            
            if reasons:
                excluded_columns.append({
                    'column': col,
                    'reasons': '; '.join(reasons),
                    'missing_rate': f"{df[col].isnull().sum() / len(df):.1%}"
                })
    
    return excluded_columns

def auto_detect_respondent_id(df, meta):
    """Return best-guess RespondentID column name or None.

    Strategy:
    - Prefer well-known names: responseid, response_id, respid, respondentid, respondent_id
    - If multiple candidates, prefer exact 'responseid' match
    - Fallback: pick column with near-unique values (>= 0.98 unique ratio) and integer-like values
    """
    candidate_names = {
        'responseid', 'response_id', 'respid', 'respondentid', 'respondent_id'
    }

    # 1) Name-based detection (case-insensitive)
    lower_to_original = {str(c).lower(): c for c in df.columns}
    for preferred in ['responseid', 'response_id']:
        if preferred in lower_to_original:
            return lower_to_original[preferred]

    for name in candidate_names:
        if name in lower_to_original:
            return lower_to_original[name]

    # 2) Label-based hints
    try:
        labels = dict(zip(meta.column_names, meta.column_labels)) if meta else {}
    except Exception:
        labels = {}
    for col, label in labels.items():
        text = str(label).lower()
        if any(k in text for k in ['response id', 'respondent id', 'unique number for response']):
            return col

    # 3) Fallback: uniqueness + integer-like
    n = len(df)
    best_col = None
    best_ratio = 0.0
    for col in df.columns:
        s = df[col]
        try:
            nunique = s.nunique(dropna=True)
            unique_ratio = nunique / n if n else 0
            # integer-like if dropping NaNs, values equal to their integer cast for most rows
            non_null = s.dropna()
            if len(non_null) == 0:
                continue
            int_like_ratio = ((non_null.astype(float) == non_null.astype(float).round()).mean()
                              if pd.api.types.is_numeric_dtype(non_null) else 0.0)
            if unique_ratio >= 0.98 and int_like_ratio >= 0.95:
                if unique_ratio > best_ratio:
                    best_ratio = unique_ratio
                    best_col = col
        except Exception:
            continue

    return best_col

def run_column_autodetection(df, meta, progress_callback=None):
    """Run automatic column detection for BTSC and Device columns"""
    try:
        # Import the detection functions directly
        from btsc_group_identifier import identify_btsc_columns, identify_device_columns
        
        if progress_callback:
            progress_callback("Running automatic column detection...")
        
        # Run BTSC detection directly on DataFrame and metadata
        try:
            btsc_results = identify_btsc_columns(df, meta, verbose=False)
        except Exception as e:
            # Report error
            report_error_with_context(
                error=e,
                user_action="Auto-detecting BTSC columns",
                additional_context={
                    "step": "File loading",
                    "operation": "btsc_detection",
                    "num_columns": len(df.columns),
                    "num_rows": len(df)
                }
            )
            st.error(f"Error in BTSC detection: {str(e)}")
            import traceback
            st.error(f"Traceback: {traceback.format_exc()}")
            btsc_results = []
        
        if progress_callback:
            progress_callback("Detecting device columns...")
        
        # Run Device detection directly on DataFrame and metadata
        try:
            device_results = identify_device_columns(df, meta, verbose=False)
        except Exception as e:
            # Report error
            report_error_with_context(
                error=e,
                user_action="Auto-detecting Device columns",
                additional_context={
                    "step": "File loading",
                    "operation": "device_detection",
                    "num_columns": len(df.columns),
                    "num_rows": len(df)
                }
            )
            st.error(f"Error in Device detection: {str(e)}")
            import traceback
            st.error(f"Traceback: {traceback.format_exc()}")
            device_results = []
        
        # Debug output to understand what we're getting
        if progress_callback:
            progress_callback(f"BTSC detection found {len(btsc_results)} columns: {btsc_results}")
            progress_callback(f"Device detection found {len(device_results)} columns: {device_results}")
        
        return {
            'btsc': btsc_results,
            'device': device_results
        }
        
    except Exception as e:
        # Report error
        report_error_with_context(
            error=e,
            user_action="Running column auto-detection",
            additional_context={
                "step": "File loading",
                "operation": "column_autodetection",
                "num_columns": len(df.columns) if df is not None else 0,
                "num_rows": len(df) if df is not None else 0
            }
        )
        st.error(f"Error in auto-detection: {str(e)}")
        import traceback
        st.error(f"Traceback: {traceback.format_exc()}")
        return {'btsc': [], 'device': []}

def main():
    st.set_page_config(layout="wide", page_title="Calibrate Analysis Tool with Auto-Detection")
    local_css()
    usage_log.require_user(USAGE_APP)

    # Sidebar for navigation
    st.sidebar.title("Navigation")
    pages = [
        "Welcome",
        "Step 1: Select and Rename Columns",
        "Step 2: Select Mobile Records",
        "Step 3: Calibrate"
    ]
    # Use a different key for navigation to avoid conflicts
    if 'current_page' not in st.session_state:
        st.session_state.current_page = "Welcome"
    
    choice = st.sidebar.radio("Go to", pages, index=pages.index(st.session_state.current_page))
    usage_log.sidebar(USAGE_APP)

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
    elif choice == "Step 3: Calibrate":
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
        help="Upload your SPSS file. The tool will automatically detect BTSC and Device columns using advanced semantic analysis."
    )

    # Initialize loading state
    if 'file_loading_state' not in st.session_state:
        st.session_state.file_loading_state = "ready"

    # Create placeholders for loading status - positioned above the image
    status_container = st.container()
    progress_placeholder = st.empty()
    message_placeholder = st.empty()

    # Display the main title
    st.markdown("<h1>🔧 Calibrate Analysis Tool with Auto-Detection</h1>", unsafe_allow_html=True)
    
    # Rest of the welcome page
    st.markdown("""
    Welcome to the Calibrate Analysis Tool with Auto-Detection! This enhanced tool automatically identifies BTSC and Device columns using advanced semantic analysis.
    
    **What this tool does:**
    - Upload and process your SPSS data files
    - **Automatically detect** Brand-to-Self (BTSC) and Device columns using AI-powered semantic analysis
    - Pre-populate column usage assignments for faster setup
    - Apply calibration algorithms to your data
    
    **Getting Started:**
    1. Upload your SPSS (.sav) file using the file uploader above
    2. The tool will automatically detect BTSC and Device columns
    3. Verify and adjust column assignments in Step 1
    4. Follow the streamlined process to calibrate your data
    """)
    
    # Expandable section about auto-detection methods
    with st.expander("🔍 How Auto-Detection Works", expanded=False):
        st.markdown("""
        Our auto-detection system uses a multi-tier approach to identify the correct columns:
        
        ### 🎯 **BTSC (Brand-to-Self) Column Detection**
        
        **Primary Method - Distribution Clustering:**
        - Analyzes statistical properties of all numeric columns
        - Looks for columns with 80%+ values in the 0-100 range
        - Uses clustering to group similar columns together
        - Requires at least 2 columns per group to be considered BTSC
        
        **Fallback Method - Semantic Similarity:**
        - Creates vector embeddings from column names, labels, and value labels
        - Compares against BTSC reference patterns
        - Groups semantically similar columns together
        
        **Final Fallback - Rule-Based Detection:**
        - Identifies columns with numeric value labels only
        - Filters out columns with high missing rates (>10%)
        - Groups columns by common prefixes (e.g., q40_1_*, q50_1_*)
        
        ### 📱 **Device Type Column Detection**
        
        **Pattern Matching:**
        - Searches for columns with names containing: "device", "mobile", "desktop", "tablet"
        - Looks for value labels indicating device types
        - Prioritizes columns with clear device-related terminology
        
        ### 🆔 **Response ID Column Detection**
        
        **Name-Based Detection:**
        - Searches for columns with names like: "responseid", "respid", "respondentid", "response_id"
        - Checks for uniqueness (high cardinality)
        - Prioritizes columns that appear to be unique identifiers
        
        ### ⚙️ **Quality Filters Applied**
        
        - **Sparsity Filter:** Excludes columns with >75% missing data (extremely sparse)
        - **Value Label Filter:** Ensures BTSC columns have only numeric value labels
        - **Data Type Filter:** Focuses on numeric columns for BTSC detection
        - **Cardinality Filter:** Ensures sufficient unique values for meaningful analysis
        - **Range Filter:** Requires 80%+ of values to be in the 0-100 range
        - **Integer Filter:** Requires 95%+ of values to be integers
        
        ### 📊 **Detection Confidence**
        
        The system provides confidence scores and will show you:
        - Which columns were detected and why
        - Which potential columns were excluded and the reasons
        - Alternative suggestions if detection is uncertain
        
        You can always override the auto-detection results in Step 1 if needed.
        """)
    
    # Detailed BTSC detection process diagram
    with st.expander("📋 Detailed BTSC Detection Process", expanded=False):
        st.markdown("""
        ### Complete BTSC Auto-Detection Flow
        
        Here's the detailed step-by-step process our system uses to identify BTSC columns:
        """)
        
        st.markdown("""
        **INPUTS**
        - Data: SPSS table (rows = people, columns = questions)
        - Metadata: column labels, value labels, variable types from SPSS
        """)
        
        st.code("""
STEP 1 – Keep only numeric columns
  WHY: BTSC scores are numbers (0–100). Text columns can't be BTSC.
  DROPS: Free text, categorical strings, dates

      ┌───────────────────────────┐
DATA  │ 1) Numeric screen         │  → removes non-numeric
      └──────────────┬────────────┘
                     │
                     ▼
STEP 2 – Scores must look like 0–100
  RULE: At least ~80% of non-missing values are between 0 and 100.
  WHY: Real BTSC scales sit on 0–100; out-of-range suggests a different metric.

      ┌───────────────────────────┐
      │ 2) 0–100 scale check      │  → removes wrong-scale columns
      └──────────────┬────────────┘
                     │
                     ▼
STEP 3 – Must have "enough variety"
  RULE: Adaptive minimum unique values (depends on dataset size).
  WHY: Columns with only 2–3 values (e.g., 0/100) aren't usable as BTSC.

      ┌───────────────────────────┐
      │ 3) Adaptive cardinality    │  → removes near-constant / binary
      └──────────────┬────────────┘
                     │
                     ▼
STEP 4 – Should look like whole-number survey ticks
  RULES:
    • Integer-like ratio ≥ 0.95 (most values are whole numbers)
    • Multiples-of-5 ratio ≤ 0.9 (avoid pure 5‑point artifacts only)
  WHY: BTSC often has whole numbers but not only 5,10,15,…

      ┌───────────────────────────┐
      │ 4) Integer-form checks    │  → removes suspicious patterns
      └──────────────┬────────────┘
                     │
                     ▼
STEP 5 – Value labels must be numeric only
  RULE: Labels like "1: 1, 2: 2, …" are OK. Any text (e.g., "1: Strongly agree") is NOT OK.
  WHY: BTSC labels are purely numeric; text labels imply Likert/category, not BTSC.

      ┌───────────────────────────┐
      │ 5) Numeric labels only    │  → removes text-labeled scales
      └──────────────┬────────────┘
                     │
                     ▼
STEP 6 – Group by column family (prefix)
  HOW: Stable prefix from names (e.g., q40_1_*, q50_1_*).
  WHY: BTSC comes as sets (brands), not solo columns. We detect sets, not singles.

      ┌───────────────────────────┐
      │ 6) Group by prefix        │  → e.g., q40_1_*, q50_1_*
      └──────────────┬────────────┘
                     │
                     ▼
TIERED DETECTION (three chances to find valid BTSC sets)

TIER 1 – Distribution clustering (primary)
  WHAT: Build statistical fingerprints (mean, std, missing rate, hist bins, etc.),
        standardize, cluster similar columns (AgglomerativeClustering).
  KEEPS: Clusters with ≥ 2 cols → candidate BTSC groups.

      ┌───────────────────────────────┐
      │ 7) Distribution clustering    │
      └──────────────┬────────────────┘
                     │ yes (groups)
                     ▼
      ┌───────────────────────────┐
      │ 8) Group sparsity check   │  (exclude group only if ≥50% of its columns
      │                           │   are extremely sparse: >75% missing)
      └──────────────┬────────────┘
                     │ pass
                     ▼
      ┌───────────────────────────┐
      │ 9) Accept entire group    │  (ALL members marked BTSC)
      └───────────────────────────┘

                     │ no (none)
                     ▼
TIER 2 – Vector similarity + clustering (fallback)
  WHAT: Create text embeddings from name + label + value labels; filter by BTSC
        similarity; cluster embeddings; keep clusters with ≥ 2 columns.

      ┌───────────────────────────────┐
      │ 7b) Semantic + clustering     │
      └──────────────┬────────────────┘
                     │ yes → sparsity check → accept whole group(s)
                     │
                     │ no
                     ▼
TIER 3 – Rule-based fallback (final)
  WHAT: Score individual columns by simple rules; re-group by prefix; keep plausible sets.

      ┌───────────────────────────────┐
      │ 7c) Rule-based grouping       │ → sparsity check → accept whole group(s)
      └───────────────────────────────┘

OUTPUTS
  • BTSC columns: full lists per accepted group (every member kept once the group is valid)
  • Reasons: logs of what was kept/excluded, and why (e.g., text labels, wrong scale)
  • Device column(s): identified separately (see below)
        """, language="text")
        
        st.markdown("""
        ### Device Column Identification (Simple)
        """)
        
        st.code("""
1) Find candidates by keywords in names/value labels (device, mobile, desktop, tablet, etc.)
2) Build text embeddings and compare to a device reference list (cosine similarity)
3) Return the best matches (usually a single column like devicetype)
        """, language="text")
        
        st.markdown("""
        ### Why This Matters
        
        - **Numeric-only + 0–100**: Matches the score nature of BTSC
        - **Variety and integer-form checks**: Avoids "fake" scales and artifacts  
        - **Numeric labels only**: Enforces the "no text labels" rule for BTSC
        - **Group-first with group-level sparsity**: If a group is good, ALL its members count
        - **Three tiers**: If the best statistical method can't decide, semantic and rules backstop it
        """)
    
    # Additional information about the process
    with st.expander("ℹ️ About the Calibration Process", expanded=False):
        st.markdown("""
        ### What is BTSC Calibration?
        
        Brand-to-Self Calibration (BTSC) is a statistical method used to adjust survey responses for systematic biases, particularly in brand affinity measurements. It helps ensure that responses are comparable across different demographic groups and device types.
        
        ### Why is Device Type Important?
        
        Different devices (mobile, desktop, tablet) can influence how users respond to surveys. Mobile users might:
        - Give different response patterns due to screen size constraints
        - Have different attention spans or engagement levels
        - Use different interaction methods (touch vs. mouse)
        
        ### What Happens During Calibration?
        
        1. **Data Analysis:** The system analyzes your BTSC columns and device usage patterns
        2. **Bias Detection:** Identifies systematic differences between device types
        3. **Calibration Calculation:** Computes adjustment factors for each device type
        4. **Data Adjustment:** Creates calibrated versions of your BTSC columns
        5. **Quality Assurance:** Validates the calibration results
        
        ### Output Files
        
        After calibration, you'll receive:
        - **Original BTSC columns:** Your unmodified data
        - **Calibrated BTSC columns:** Adjusted for device bias (ending with _calibrated)
        - **Device indicator:** Shows which device each respondent used
        - **Metadata:** Preserves all original column information and labels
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
                progress_bar = progress_placeholder.progress(0)
                status_text = st.empty()
                warning_text = st.empty()
                
                # Funny messages that rotate every 5 seconds (randomized order)
                import random
                funny_messages = [
                    "🔢 Crunching numbers like it's performance review season…",
                    "⏳ Loading… please don't tell IT yet.",
                    "🤖 Our data intern (a.k.a. the CPU) is doing its best.",
                    "😅 Just pretending to be busy while we process this file…",
                    "🧠 SPSS is thinking… and thinking… and overthinking.",
                    "☕ Now's a great time to refill that coffee mug.",
                    "☕ Coffee break initiated. SPSS approves.",
                    "😄 If this takes too long, blame the intern (you).",
                    "⏰ Your data is loading… HR says patience is a soft skill.",
                    "🤔 Processing data… and your life choices.",
                    "📊 Converting your data into pure office gossip.",
                    "🎩 Running statistical magic… abracadabra, p-value!",
                    "🤝 Please wait while we convince SPSS to cooperate.",
                    "🔍 Your data is currently being interrogated.",
                    "⚔️ Fighting multicollinearity behind the scenes…",
                    "📈 Aligning KPIs with the loading bar.",
                    "🤝 In a meeting with your data — it'll get back to you shortly.",
                    "🎯 Calibrating synergy metrics… whatever that means.",
                    "✨ Loading… because miracles take time.",
                    "📋 Optimizing the workflow for maximum buzzword compliance."
                ]
                random.shuffle(funny_messages)
                
                try:
                    import time
                    import threading
                    
                    # Show initial warning
                    warning_text.warning("⚠️ **Heads up!** Large SPSS files can take up to 5 minutes to load. Feel free to step away!")
                    
                    # Show initial funny message
                    message_index = 0
                    status_text.text(f"🔄 {funny_messages[message_index]}")
                    
                    # Add a small delay to let users see the funny message
                    time.sleep(1)
                    
                    # Update progress incrementally
                    progress_bar.progress(10)
                    
                    # Setting uploaded file and initializing project paths
                    st.session_state['uploaded_file'] = uploaded_file
                    st.session_state['project_folder_name'] = uploaded_file.name.split('.')[0]
                    st.session_state['notes_folder_path'] = os.path.join(NOTES_DIRECTORY, st.session_state['project_folder_name'])
                    # Checked before get_config() so we know whether this project was used before
                    usage_new_project = not os.path.exists(os.path.join(st.session_state['notes_folder_path'], 'config.json'))
                    config = get_config()

                    progress_bar.progress(20)
                    
                    # Determine if this is the first-time upload (no project directory yet)
                    try:
                        notes_path = st.session_state.get('notes_folder_path')
                        first_time_upload = not os.path.exists(notes_path) if notes_path else True
                    except Exception:
                        first_time_upload = True

                    # Load SPSS data
                    try:
                        status_text.text("📊 Reading SPSS file and extracting metadata...")
                        data_frame, metadata = load_spss_file(uploaded_file)
                        progress_bar.progress(40)
                        
                        status_text.text("🔍 Processing column information and value labels...")
                        # Processing metadata information
                    except Exception as e:
                        st.session_state.file_loading_state = "error"
                        # Report error
                        report_error_with_context(
                            error=e,
                            user_action="Loading SPSS file",
                            additional_context={"file_name": uploaded_file.name if uploaded_file else "unknown"}
                        )
                        status_container.error(f"Error loading file: {str(e)}")
                        progress_placeholder.empty()
                        message_placeholder.empty()
                        return
                    
                    progress_bar.progress(50)
                    
                    status_text.text("💾 Storing data and metadata...")
                    config['original_df'] = data_frame
                    config['meta'] = metadata
                    
                    status_text.text("🏷️ Analyzing column labels and types...")
                    # Create lookup dictionaries for metadata (much faster with dict comprehension)
                    meta_labels = dict(zip(metadata.column_names, metadata.column_labels))
                    meta_measures = dict(zip(metadata.column_names, metadata.variable_measure))
                    
                    # Get existing metadata to preserve any settings
                    existing_metadata = config.get('column_metadata', {})
                    
                    # Initialize new metadata dictionary
                    new_metadata = {}
                    
                    progress_bar.progress(60)
                    
                    status_text.text("🤖 Auto-detecting BTSC and Device columns...")
                    
                    # Run automatic column detection
                    detection_results = run_column_autodetection(data_frame, metadata, status_text.text)
                    
                    # Process columns in batches for better performance
                    total_cols = len(data_frame.columns)
                    batch_size = 100  # Process 100 columns at a time
                    
                    for batch_start in range(0, total_cols, batch_size):
                        batch_end = min(batch_start + batch_size, total_cols)
                        batch_cols = data_frame.columns[batch_start:batch_end]
                        
                        for col_name in batch_cols:
                            if col_name in existing_metadata:
                                # Preserve existing metadata but reset usage; reapply from fresh detection only
                                preserved = dict(existing_metadata[col_name])
                                preserved['usage'] = ''
                                new_metadata[col_name] = preserved
                            else:
                                # Get value labels for this column (only if needed)
                                col_value_labels = metadata.variable_value_labels.get(col_name, {})
                                
                                # Convert value labels to string keys (optimized)
                                formatted_value_labels = {}
                                if col_value_labels:
                                    for k, v in col_value_labels.items():
                                        key = str(int(k)) if isinstance(k, float) and k.is_integer() else str(k)
                                        formatted_value_labels[key] = v
                                
                                # Initialize new column metadata
                                new_metadata[col_name] = {
                                    'alias': clean_alias_name(col_name),
                                    'usage': '',
                                    'label': meta_labels.get(col_name, col_name),
                                    'value_labels': formatted_value_labels,
                                    'measure': meta_measures.get(col_name, 'nominal')
                                }
                                
                                # Auto-select column usage based on metadata
                                try:
                                    label_lower = str(meta_labels.get(col_name, col_name)).lower()
                                except Exception:
                                    label_lower = str(meta_labels.get(col_name, col_name))
                                name_lower = str(col_name).lower()
                                
                                # RespondentID detection (enhanced logic)
                                if name_lower == 'responseid' or 'unique number for response' in label_lower:
                                    new_metadata[col_name]['usage'] = 'RespondentID column'
                                # Auto-detected BTSC columns
                                elif col_name in detection_results.get('btsc', []):
                                    new_metadata[col_name]['usage'] = 'Brand-to-Self (BTS) column(s)'
                                # Auto-detected Device columns
                                elif col_name in detection_results.get('device', []):
                                    new_metadata[col_name]['usage'] = 'DeviceType Column(s)'

                    
                    # Apply detection results to ALL columns after batch processing
                    # Also auto-detect RespondentID by name/structure
                    respondent_id_col = auto_detect_respondent_id(data_frame, metadata)
                    for col_name in data_frame.columns:
                        if col_name in detection_results.get('btsc', []):
                            new_metadata[col_name]['usage'] = 'Brand-to-Self (BTS) column(s)'
                        elif col_name in detection_results.get('device', []):
                            new_metadata[col_name]['usage'] = 'DeviceType Column(s)'
                        elif respondent_id_col and col_name == respondent_id_col:
                            new_metadata[col_name]['usage'] = 'RespondentID column'
                        else:
                            # Keep RespondentID if the name is responseid or label indicates it
                            name_lower = str(col_name).lower()
                            try:
                                label_lower = str(meta_labels.get(col_name, col_name)).lower()
                            except Exception:
                                label_lower = str(meta_labels.get(col_name, col_name))
                            if not (name_lower == 'responseid' or 'unique number for response' in label_lower):
                                # Clear non-detected usages
                                if new_metadata[col_name].get('usage') not in ['RespondentID column']:
                                    new_metadata[col_name]['usage'] = ''
                    
                    progress_bar.progress(90)
                    
                    status_text.text("💾 Saving configuration...")
                    # Update config with new metadata
                    config['column_metadata'] = new_metadata
                    set_config(config)
                    
                    # Debug: Check what was actually stored
                    stored_btsc = [col for col, info in new_metadata.items() if info.get('usage') == 'Brand-to-Self (BTS) column(s)']
                    print(f"DEBUG: Stored BTSC columns in metadata: {stored_btsc}")
                    print(f"DEBUG: q50_1 columns in metadata: {[col for col in stored_btsc if col.startswith('q50_1_')]}")
                    
                    # Generate exclusion report for user information
                    exclusion_report = generate_exclusion_report(data_frame, detection_results, metadata)
                    
                    # Continue with processing
                    
                    # Complete progress and update state
                    progress_bar.progress(100)
                    
                    # Count detected columns
                    btsc_count = len(detection_results.get('btsc', []))
                    device_count = len(detection_results.get('device', []))
                    respondentid_count = sum(1 for info in new_metadata.values() if info.get('usage') == 'RespondentID column')
                    
                    # Debug: Show what columns were detected
                    btsc_columns = detection_results.get('btsc', [])
                    device_columns = detection_results.get('device', [])
                    
                    # Debug output to console
                    print(f"DEBUG: Detection results: {detection_results}")
                    print(f"DEBUG: BTSC columns: {btsc_columns}")
                    print(f"DEBUG: Device columns: {device_columns}")
                    
                    status_text.text("✅ File processing complete!")
                    st.session_state.file_loading_state = "complete"
                    usage_log.track(USAGE_APP, "project_loaded", app_object=_usage_project(),
                                    detail={"file": uploaded_file.name, "new_project": usage_new_project,
                                            "rows": int(data_frame.shape[0]), "columns": int(data_frame.shape[1])})

                    # Clear progress UI and show success
                    progress_placeholder.empty()
                    
                    # Create exclusion report message
                    exclusion_msg = ""
                    if exclusion_report:
                        excluded_q50 = [item for item in exclusion_report if item['column'].startswith('q50_1_')]
                        excluded_q40 = [item for item in exclusion_report if item['column'].startswith('q40_1_')]
                        
                        if excluded_q50 or excluded_q40:
                            exclusion_msg = "<br><br><b>ℹ️ Excluded Columns:</b><br>"
                            if excluded_q50:
                                exclusion_msg += f"<b>q50_1 group:</b> {len(excluded_q50)} columns excluded due to high missing data<br>"
                            if excluded_q40:
                                exclusion_msg += f"<b>q40_1 group:</b> {len(excluded_q40)} columns excluded due to high missing data<br>"
                            exclusion_msg += "<i>These columns have insufficient data for reliable BTSC analysis.</i>"
                    
                    message_placeholder.markdown(f"""
                    <div class="loading-success">
                        <b>✅ File Loaded:</b> {uploaded_file.name}<br>
                        <b>Data dimensions:</b> {data_frame.shape[0]:,} rows × {data_frame.shape[1]:,} columns<br>
                        <b>Auto-detected:</b> {btsc_count} BTSC columns, {device_count} Device columns, {respondentid_count} RespondentID column<br>
                        <b>BTSC columns:</b> {', '.join(btsc_columns[:10])}{'...' if len(btsc_columns) > 10 else ''}<br>
                        <b>Device columns:</b> {', '.join(device_columns[:10])}{'...' if len(device_columns) > 10 else ''}<br>
                        {exclusion_msg}
                        <br>You can now proceed to Step 1 to verify the auto-detected assignments.
                    </div>
                    """, unsafe_allow_html=True)
                    
                    # Clear progress indicators after a short delay
                    time.sleep(2)
                    status_text.empty()
                    warning_text.empty()
                    
                except Exception as e:
                    # Handle any errors during the loading process
                    st.session_state.file_loading_state = "error"
                    # Report error
                    report_error_with_context(
                        error=e,
                        user_action="Processing uploaded SPSS file",
                        additional_context={
                            "file_name": uploaded_file.name if uploaded_file else "unknown",
                            "step": "File loading"
                        }
                    )
                    progress_placeholder.empty()
                    message_placeholder.empty()
                    status_text.empty()
                    warning_text.empty()
                    status_container.error(f"Error processing file: {str(e)}")
                    # Error details logged
    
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
    
    # Detailed instructions about column usage
    st.markdown("""
    <div class='grid-notice'>
    <h4>Column Usage Assignment Instructions</h4>
    <p>These are the columns from your uploaded SPSS file. Auto-detected columns are pre-selected based on semantic analysis. Please verify and adjust assignments if needed.</p>
    
    <p><strong>Required Column Usage Types:</strong></p>
    <ul>
    <li><strong>RespondentID column:</strong> We need at least one column assigned as RespondentID (typically your unique identifier column like 'responseid')</li>
    <li><strong>DeviceType Column(s):</strong> We need at least one DeviceType column. This could be:
        <ul>
        <li>A single categorical column (e.g., 1=Mobile, 2=Desktop, 3=Tablet)</li>
        <li>Multiple binary columns (e.g., isMobile, isDesktop, isTablet)</li>
        </ul>
    </li>
    <li><strong>Brand-to-Self (BTS) column(s):</strong> Select the columns you want to calibrate
        <ul>
        <li>Must be <strong>numeric</strong> (not text)</li>
        <li>Should contain values in the <strong>0-100 range</strong></li>
        <li>Typically represent brand affinity scores or ratings</li>
        <li>Examples: q40_1_1, q50_1_2, brand_rating_1, etc.</li>
        </ul>
    </li>
    </ul>
    
    <p><strong>Auto-Selection:</strong> The application has automatically detected and marked columns based on advanced semantic analysis. Please review the assigned column usage and correct if needed. You can also rename columns using the Alias field.</p>
    
    <p><strong>💡 BTSC Column Quality Tips:</strong></p>
    <ul>
    <li><strong>Good BTSC columns:</strong> Numeric scales (0-100), whole numbers, moderate missing data (&lt;30%), good variability (5+ unique values)</li>
    <li><strong>Avoid:</strong> Text columns, categorical variables, columns with only 1-2 unique values, columns with &gt;50% missing data</li>
    <li><strong>Examples:</strong> Brand affinity scores, rating scales, preference scores, satisfaction ratings</li>
    </ul>
    </div>
    """, unsafe_allow_html=True)
    
    config = get_config()

    # Check if file is uploaded in session state
    if not check_file_upload():
        return
    
    # BTSC Starting Points Configuration
    st.markdown("### BTSC Calibration Starting Points")
    st.markdown("Configure the starting points for BTSC calibration. These values determine the baseline for mobile and desktop device calibration.")
    
    col1, col2 = st.columns(2)
    with col1:
        # Initialize mobile_starting_point in config if not exists, default to 43
        if 'mobile_starting_point' not in config:
            config['mobile_starting_point'] = 43.0
        mobile_starting_point = st.number_input(
            "Mobile Starting Point",
            min_value=0.0,
            max_value=100.0,
            value=float(config.get('mobile_starting_point', 43.0)),
            step=1.0,
            help="The BTSC starting point for mobile device users (default: 43)"
        )
        config['mobile_starting_point'] = mobile_starting_point
    
    with col2:
        # Initialize desktop_starting_point in config if not exists, default to 25
        if 'desktop_starting_point' not in config:
            config['desktop_starting_point'] = 25.0
        desktop_starting_point = st.number_input(
            "Desktop Starting Point",
            min_value=0.0,
            max_value=100.0,
            value=float(config.get('desktop_starting_point', 25.0)),
            step=1.0,
            help="The BTSC starting point for desktop device users (default: 25)"
        )
        config['desktop_starting_point'] = desktop_starting_point
    
    # Save starting points to config immediately (so they persist even before Save button)
    set_config(config)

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
            
            # Determine if this is the first-time upload (no project directory yet)
            try:
                notes_path = st.session_state.get('notes_folder_path')
                first_time_upload = not os.path.exists(notes_path) if notes_path else True
            except Exception:
                first_time_upload = True

            # Add all columns from data_frame
            for col_name in data_frame.columns:
                # Get value labels for this column
                col_value_labels = metadata.variable_value_labels.get(col_name, {})
                # Convert value labels to string keys
                formatted_value_labels = {}
                for k, v in col_value_labels.items():
                    key = str(int(k)) if isinstance(k, float) and k.is_integer() else str(k)
                    formatted_value_labels[key] = v
                
                config['column_metadata'][col_name] = {
                    'alias': clean_alias_name(col_name),
                    'usage': '',
                    'label': meta_labels.get(col_name, col_name),
                    'value_labels': formatted_value_labels,
                    'measure': meta_measures.get(col_name, 'nominal')
                }
                
                # Auto-select column usage based on metadata (only first-time upload)
                if first_time_upload:
                    try:
                        label_lower = str(meta_labels.get(col_name, col_name)).lower()
                    except Exception:
                        label_lower = str(meta_labels.get(col_name, col_name))
                    name_lower = str(col_name).lower()
                    # RespondentID detection from column name
                    if name_lower == 'responseid':
                        config['column_metadata'][col_name]['usage'] = 'RespondentID column'
                    # NOTE: Do NOT auto-assign BTSC based on label heuristics here.
                    # BTSC assignment is handled by the robust auto-detection pipeline
                    # during the Welcome page and stored into config['column_metadata'].
                    # DeviceType detection from column name
                    elif any(k in name_lower for k in ['mobile', 'desktop', 'device', 'tablet']):
                        config['column_metadata'][col_name]['usage'] = 'DeviceType Column(s)'
        
        set_config(config)

    # Debug: Check what Step 1 is reading
    btsc_in_config = [col for col, info in config['column_metadata'].items() if info.get('usage') == 'Brand-to-Self (BTS) column(s)']
    print(f"DEBUG Step1: BTSC columns in config: {btsc_in_config}")
    print(f"DEBUG Step1: q50_1 columns in config: {[col for col in btsc_in_config if col.startswith('q50_1_')]}")
    
    # Convert metadata to DataFrame for display
    grid_df = metadata_to_df(config['column_metadata'])
    
    # Sort by Column_Usage descending to show auto-detected columns first
    grid_df = grid_df.sort_values('Column_Usage', ascending=False, na_position='last')
    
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
        usage_log.track(USAGE_APP, "columns_saved", app_object=_usage_project())
        try:
            # Update metadata from grid edits
            if grid_response is not None and 'data' in grid_response:
                config['column_metadata'] = df_to_metadata(grid_response['data'])
                
                # Validate required column usage selections
                # Count RespondentID columns - must be exactly one
                respondent_id_columns = [
                    col_name for col_name, info in config['column_metadata'].items()
                    if info.get('usage') == 'RespondentID column'
                ]
                respondent_id_count = len(respondent_id_columns)
                
                device_type_exists = any(
                    info['usage'] == 'DeviceType Column(s)'
                    for info in config['column_metadata'].values()
                )
                bts_exists = any(
                    info['usage'] == 'Brand-to-Self (BTS) column(s)'
                    for info in config['column_metadata'].values()
                )

                # Validate RespondentID column count
                if respondent_id_count == 0:
                    st.error("❌ **RespondentID Column Required:** No column is marked as 'RespondentID column'. Please select exactly one column as RespondentID.")
                    st.warning("You must select exactly one column as RespondentID before continuing to Step 2 (Select Mobile Records).")
                    return
                elif respondent_id_count > 1:
                    st.error(f"❌ **Too Many RespondentID Columns:** {respondent_id_count} columns are marked as 'RespondentID column'. Please select exactly one column as RespondentID.")
                    st.warning(f"The following columns are marked as RespondentID: {', '.join(respondent_id_columns)}")
                    st.warning("Only one column should be marked as RespondentID. Please unmark the extra column(s).")
                    return

                missing_usages = []
                if not device_type_exists:
                    missing_usages.append('DeviceType Column(s)')
                if not bts_exists:
                    missing_usages.append('Brand-to-Self (BTS) column(s)')

                if missing_usages:
                    # Special handling for BTSC columns not detected
                    if not bts_exists:
                        st.error("❌ **No Brand-to-Self (BTS) Columns Selected**")
                        st.info("""
                        **Auto-detection didn't find BTSC columns, or you need to assign them manually.**
                        
                        **How to assign BTSC columns manually:**
                        1. Look through the column grid above
                        2. Find columns that contain Brand-to-Self Connection (BTSC) scores
                        3. These are typically:
                           - Numeric columns with values in the 0-100 range
                           - Columns with names like "q40_1_1", "q50_1_1", etc. (usage-assigned columns)
                           - Columns measuring emotional connection to brands
                        4. In the **"Column_Usage"** dropdown for each BTSC column, select **"Brand-to-Self (BTS) column(s)"**
                        5. Click **"Save"** again when done
                        
                        **Tip:** BTSC columns are usually numeric scales where respondents rate their connection to brands (0-100 scale).
                        """)
                    else:
                        st.error("❌ Missing required Column Usage selections: " + ", ".join(missing_usages))
                        st.warning("You must select the missing Column Usage type(s) before continuing to Step 2 (Select Mobile Records).")
                    return
                
                # Validate BTSC columns are numeric and suitable
                btsc_validation_errors = []
                btsc_warnings = []
                
                for col_name, info in config['column_metadata'].items():
                    if info.get('usage') == 'Brand-to-Self (BTS) column(s)':
                        # Check if column exists in data
                        if col_name not in config['original_df'].columns:
                            btsc_validation_errors.append(f"Column '{col_name}' not found in data")
                            continue
                        
                        col_data = config['original_df'][col_name]
                        
                        # Check if column is numeric
                        if not pd.api.types.is_numeric_dtype(col_data):
                            btsc_validation_errors.append(f"Column '{col_name}' is not numeric (type: {col_data.dtype}). BTSC columns must be numeric.")
                            continue
                        
                        # Get non-null values for analysis
                        non_null_values = col_data.dropna()
                        if len(non_null_values) == 0:
                            btsc_warnings.append(f"Column '{col_name}' has no data (100% missing values)")
                            continue
                        
                        # Check data quality and range
                        min_val = non_null_values.min()
                        max_val = non_null_values.max()
                        missing_rate = col_data.isnull().sum() / len(col_data)
                        unique_count = non_null_values.nunique()
                        
                        # Range validation: error for extreme out-of-range, warning for slight out-of-range
                        if min_val < -10 or max_val > 110:
                            btsc_validation_errors.append(
                                f"Column '{col_name}' has extreme values outside acceptable range (min: {min_val}, max: {max_val})."
                            )
                        elif min_val < 0 or max_val > 100:
                            btsc_warnings.append(
                                f"Column '{col_name}' has values slightly outside 0-100 (min: {min_val}, max: {max_val}). Verify this is intended."
                            )
                        
                        # Missing data warnings
                        if missing_rate > 0.3:
                            btsc_warnings.append(f"Column '{col_name}' has {missing_rate:.1%} missing data. High missing rates may affect calibration quality.")
                        elif missing_rate > 0.1:
                            btsc_warnings.append(f"Column '{col_name}' has {missing_rate:.1%} missing data.")
                        
                        # Low variability warnings
                        if unique_count < 5:
                            btsc_warnings.append(f"Column '{col_name}' has only {unique_count} unique values. Low variability may indicate this isn't a proper BTSC scale.")
                        
                        # Check for suspicious patterns
                        if unique_count > 0:
                            # Check if all values are the same
                            if unique_count == 1:
                                btsc_warnings.append(f"Column '{col_name}' has only one unique value ({non_null_values.iloc[0]}). This may not be suitable for calibration.")
                            
                            # Check for integer-like values (good for BTSC)
                            if col_data.dtype in ['float64', 'float32']:
                                integer_like_ratio = (non_null_values == non_null_values.round()).sum() / len(non_null_values)
                                if integer_like_ratio < 0.8:
                                    btsc_warnings.append(f"Column '{col_name}' has many decimal values ({integer_like_ratio:.1%} are whole numbers). BTSC typically uses whole number scales.")
                
                # Display errors (blocking)
                if btsc_validation_errors:
                    st.error("❌ **BTSC Column Validation Errors:**")
                    for error in btsc_validation_errors:
                        st.error(f"• {error}")
                    st.warning("Please fix these issues before saving. BTSC columns must be numeric and contain values in the 0-100 range.")
                    return
                
                # Display warnings (non-blocking only)
                if btsc_warnings:
                    st.warning("⚠️ **BTSC Column Warnings:**")
                    for warning in btsc_warnings:
                        st.warning(f"• {warning}")
                
                # Update all config references to use new column names
                config = cleanup_config(config)
                
                set_config(config)
                
                # Show summary of what was saved
                btsc_count = len([info for info in config['column_metadata'].values() if info.get('usage') == 'Brand-to-Self (BTS) column(s)'])
                device_count = len([info for info in config['column_metadata'].values() if info.get('usage') == 'DeviceType Column(s)'])
                respondent_columns = [col_name for col_name, info in config['column_metadata'].items() if info.get('usage') == 'RespondentID column']
                respondent_count = len(respondent_columns)
                
                st.success("✅ **Column settings saved successfully!**")
                
                # Show summary
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("BTSC Columns", btsc_count)
                with col2:
                    st.metric("Device Columns", device_count)
                with col3:
                    st.metric("RespondentID Column", "✓" if respondent_count == 1 else "✗")
                    if respondent_count == 1:
                        st.caption(f"({respondent_columns[0]})")
                    else:
                        st.caption(f"({respondent_count} selected)")
                
                if btsc_warnings:
                    st.info(f"ℹ️ {len(btsc_warnings)} warning(s) were noted for your BTSC columns. These have been saved but you may want to review them.")
                
                st.info("You can proceed to Step 2: Select Mobile Records when ready.")
            else:
                st.warning("No changes detected in the grid.")
            
        except Exception as e:
            # Report error
            report_error_with_context(
                error=e,
                user_action="Saving column selections in Step 1",
                additional_context={
                    "step": "Step 1: Select and Rename Columns",
                    "operation": "save_column_selections"
                }
            )
            st.error(f"Error saving column selections: {str(e)}")
            st.error(traceback.format_exc())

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
        # Report configuration error
        try:
            from error_reporter import report_error_with_context
            class ConfigurationError(Exception):
                pass
            report_error_with_context(
                error=ConfigurationError("No DeviceType Column(s) selected in Step 1"),
                user_action="Accessing Step 2: Select Mobile Records",
                additional_context={
                    "step": "Step 2: Select Mobile Records",
                    "error_type": "configuration_error"
                },
                silent=True  # Don't show error to user, just log it
            )
        except Exception:
            pass  # Ignore errors in error reporting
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
            usage_log.track(USAGE_APP, "mobile_definition_saved", app_object=_usage_project(),
                            detail={"method": "device column"})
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
            
            # Processing mobile selection
            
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
            # Mobile indicator created successfully
            
            # Append to original_df with the same column name for consistency in later steps
            config['original_df'][consolidated_name] = indicator
            
            # Add the mobile column to SPSS metadata
            if 'meta' in config and config['meta']:
                from btsc_forward_calibration import add_column_to_spss_meta
                try:
                    config['original_df'], config['meta'] = add_column_to_spss_meta(
                        data=config['original_df'],
                        meta=config['meta'],
                        column_name=consolidated_name,
                        column_contents=indicator,
                        column_label='Mobile User Indicator',
                        value_labels={0: 'Non-Mobile', 1: 'Mobile'}
                    )
                except Exception as e:
                    # Report error
                    report_error_with_context(
                        error=e,
                        user_action="Saving mobile definition in Step 2",
                        additional_context={
                            "step": "Step 2: Select Mobile Records",
                            "operation": "add_mobile_column_to_spss",
                            "device_column": original_by_alias[device_alias] if device_alias in original_by_alias else "unknown"
                        }
                    )
                    raise  # Re-raise to show error to user
            
            set_config(config)
            
            # Auto-advance to Step 3 after successful save
            st.success("Mobile definition saved successfully! Redirecting to Step 3: Calibrate...")
            st.session_state.current_page = "Step 3: Calibrate"
            st.rerun()
    else:
        # Multiple device columns: show tree structure with checkboxes
        st.write("**Multiple Device Columns Detected**")
        st.write("Select which column values represent Mobile users by checking the boxes below:")
        
        # Build tree structure for device columns and their values
        tree_data = []
        value_labels_by_column = {}
        
        for col_name, info in device_columns_meta:
            alias = info['alias']
            original_name = col_name
            
            # Get unique values and their labels
            if alias in data_frame.columns:
                unique_vals = data_frame[alias].dropna().unique()
                
                # Build label map from metadata
                label_map = {}
                if 'meta' in config and config['meta'] and hasattr(config['meta'], 'variable_value_labels'):
                    raw_map = config['meta'].variable_value_labels.get(original_name, {})
                    for k, v in raw_map.items():
                        key_str = str(int(k)) if isinstance(k, float) and k.is_integer() else str(k)
                        label_map[key_str] = str(v)
                
                # Create tree structure for this column
                children = []
                for val in unique_vals:
                    val_str = str(val)
                    # Try different key formats to find the label
                    display_name = None
                    
                    # Try exact string match first
                    if val_str in label_map:
                        display_name = label_map[val_str]
                    # Try converting float to int if it's a whole number
                    elif isinstance(val, float) and val.is_integer():
                        int_str = str(int(val))
                        if int_str in label_map:
                            display_name = label_map[int_str]
                    # Try the raw value as key
                    elif val in label_map:
                        display_name = label_map[val]
                    
                    if display_name:
                        # Show value label with raw value in parentheses
                        children.append({
                            "label": f"{display_name} ({val_str})",
                            "value": f"{alias}_{val_str}",
                            "column": original_name
                        })
                    else:
                        # No label available, just show the value
                        children.append({
                            "label": val_str,
                            "value": f"{alias}_{val_str}",
                            "column": original_name
                        })
                
                tree_data.append({
                    "label": alias,  # Show column name only, not the full label
                    "value": alias,
                    "children": children
                })
        
        # Display tree selector
        selected_items = tree_select(
            tree_data,
            key="mobile_device_tree",
            check_model="leaf",
            only_leaf_checkboxes=True
        )
        
        if st.button("Save Mobile Selection"):
            usage_log.track(USAGE_APP, "mobile_definition_saved", app_object=_usage_project(),
                            detail={"method": "value selection"})
            if selected_items:
                # Process selected items to extract column-value mappings
                for item in selected_items:
                    if '_' in item:  # Format: column_alias_value
                        parts = item.split('_', 1)
                        if len(parts) == 2:
                            column_alias = parts[0]
                            value = parts[1]
                            
                            # Find original column name
                            original_col = None
                            for orig_name, info in device_columns_meta:
                                if info['alias'] == column_alias:
                                    original_col = orig_name
                                    break
                            
                            if original_col:
                                if original_col not in value_labels_by_column:
                                    value_labels_by_column[original_col] = []
                                value_labels_by_column[original_col].append(value)
                
                # Save mobile selection
                mobile_selection['device_columns'] = [col for col, _ in device_columns_meta]
                mobile_selection['value_labels_by_column'] = value_labels_by_column
                config['mobile_selection'] = mobile_selection
                set_config(config)
                
                # Compute consolidated indicator
                consolidated_name = mobile_selection['consolidated_column_name']
                indicator = np.zeros(len(config['original_df']), dtype=int)
                
                # For each column with selected values, mark matching rows as mobile
                for col_name, selected_values in value_labels_by_column.items():
                    if col_name in config['original_df'].columns:
                        # Convert values to appropriate types for comparison
                        col_data = config['original_df'][col_name]
                        for val in selected_values:
                            # Try different type conversions for matching
                            try:
                                # Try as string first
                                mask = col_data.astype(str) == val
                                if mask.sum() > 0:
                                    indicator = np.logical_or(indicator, mask).astype(int)
                            except:
                                try:
                                    # Try as numeric
                                    numeric_val = float(val)
                                    mask = col_data == numeric_val
                                    if mask.sum() > 0:
                                        indicator = np.logical_or(indicator, mask).astype(int)
                                except:
                                    pass
                
                config['original_df'][consolidated_name] = indicator
                
                # Add the mobile column to SPSS metadata
                if 'meta' in config and config['meta']:
                    try:
                        from btsc_forward_calibration import add_column_to_spss_meta
                        config['original_df'], config['meta'] = add_column_to_spss_meta(
                            data=config['original_df'],
                            meta=config['meta'],
                            column_name=consolidated_name,
                            column_contents=indicator,
                            column_label='Mobile User Indicator',
                            value_labels={0: 'Non-Mobile', 1: 'Mobile'}
                        )
                    except Exception as e:
                        # Report error
                        report_error_with_context(
                            error=e,
                            user_action="Saving mobile selection with multiple device columns in Step 2",
                            additional_context={
                                "step": "Step 2: Select Mobile Records",
                                "operation": "add_mobile_column_to_spss_multiple",
                                "device_columns": list(value_labels_by_column.keys())
                            }
                        )
                        raise  # Re-raise to show error to user
                
                set_config(config)
                st.success(f"Saved Mobile selection and added '{consolidated_name}' column. Redirecting to Step 3: Calibrate…")
                # Auto-advance to Step 3
                st.session_state.current_page = "Step 3: Calibrate"
                st.rerun()
            else:
                st.warning("Please select at least one value that represents Mobile users.")

    # Preview consolidated column if definition exists
    mobile_selection = config.get('mobile_selection', {})
    device_cols = mobile_selection.get('device_columns', [])
    if device_cols:
        consolidated_name = mobile_selection.get('consolidated_column_name', 'is_mobile_user')
        # Normalize to standard name (convert old isMobileUser to is_mobile_user)
        if consolidated_name == 'isMobileUser':
            consolidated_name = 'is_mobile_user'
            mobile_selection['consolidated_column_name'] = 'is_mobile_user'
        # Migrate old column name if it exists
        if consolidated_name not in config['original_df'].columns and 'isMobileUser' in config['original_df'].columns:
            config['original_df'].rename(columns={'isMobileUser': 'is_mobile_user'}, inplace=True)
        df_preview = data_frame.copy()
        if consolidated_name in config['original_df'].columns:
            # Use existing indicator from original_df
            df_preview[consolidated_name] = config['original_df'][consolidated_name].values
            st.write("### Preview of Mobile Indicator")
            # Build show_cols list, avoiding duplicates
            show_cols = []
            # Add device columns first
            for alias in device_aliases:
                if alias in df_preview.columns and alias not in show_cols:
                    show_cols.append(alias)
            # Add consolidated column if not already present
            if consolidated_name not in show_cols:
                show_cols.append(consolidated_name)
            
            # Remove any duplicate columns from the DataFrame
            df_preview_clean = df_preview[show_cols].copy()
            st.dataframe(df_preview_clean.head(20))
        else:
            st.info("Mobile definition saved. Preview will appear after saving.")

def step3_page():
    if not check_file_upload():
        return
        
    st.markdown("## Step 3: Calibrate")
    
    config = get_config()
    
    if config['original_df'].empty:
        st.warning("Please complete previous steps first.")
        return

    # Get only columns with assigned usage + mobile indicator
    usage_assigned_columns = []
    for col_name, info in config['column_metadata'].items():
        if info.get('usage') and info.get('usage') != '':
            usage_assigned_columns.append(info['alias'])
    
    # Add mobile indicator if it exists
    mobile_selection = config.get('mobile_selection', {})
    mobile_col = mobile_selection.get('consolidated_column_name', 'is_mobile_user')
    # Normalize to standard name
    if mobile_col == 'isMobileUser':
        mobile_col = 'is_mobile_user'
        mobile_selection['consolidated_column_name'] = 'is_mobile_user'
    # Migrate old column name if it exists
    if mobile_col not in config['original_df'].columns and 'isMobileUser' in config['original_df'].columns:
        config['original_df'].rename(columns={'isMobileUser': 'is_mobile_user'}, inplace=True)
    if mobile_col in config['original_df'].columns:
        usage_assigned_columns.append(mobile_col)
    
    
    # Show summary of what will be calibrated
    st.write(f"### Calibration Summary")
    st.write(f"**Columns to be calibrated:** {len(usage_assigned_columns)}")
    
    # Show column breakdown
    bts_columns = [info['alias'] for col_name, info in config['column_metadata'].items() 
                   if info.get('usage') == 'Brand-to-Self (BTS) column(s)']
    device_columns = [info['alias'] for col_name, info in config['column_metadata'].items() 
                     if info.get('usage') == 'DeviceType Column(s)']
    respondentid_columns = [info['alias'] for col_name, info in config['column_metadata'].items() 
                           if info.get('usage') == 'RespondentID column']
    
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("BTSC Columns", len(bts_columns))
    with col2:
        st.metric("Device Columns", len(device_columns))
    with col3:
        st.metric("RespondentID Columns", len(respondentid_columns))
    
    # Calibrate button
    if st.button("Calibrate and Download SPSS", type="primary"):
        # Create progress bar and status text for calibration
        progress_bar = st.progress(0)
        status_text = st.empty()
        warning_text = st.empty()
        
        # Funny messages that rotate every 5 seconds (randomized order)
        import random
        funny_messages = [
            "🔢 Crunching numbers like it's performance review season…",
            "⏳ Loading… please don't tell IT yet.",
            "🤖 Our data intern (a.k.a. the CPU) is doing its best.",
            "😅 Just pretending to be busy while we process this file…",
            "🧠 SPSS is thinking… and thinking… and overthinking.",
            "☕ Now's a great time to refill that coffee mug.",
            "☕ Coffee break initiated. SPSS approves.",
            "😄 If this takes too long, blame the intern (you).",
            "⏰ Your data is loading… HR says patience is a soft skill.",
            "🤔 Processing data… and your life choices.",
            "📊 Converting your data into pure office gossip.",
            "🎩 Running statistical magic… abracadabra, p-value!",
            "🤝 Please wait while we convince SPSS to cooperate.",
            "🔍 Your data is currently being interrogated.",
            "⚔️ Fighting multicollinearity behind the scenes…",
            "📈 Aligning KPIs with the loading bar.",
            "🤝 In a meeting with your data — it'll get back to you shortly.",
            "🎯 Calibrating synergy metrics… whatever that means.",
            "✨ Loading… because miracles take time.",
            "📋 Optimizing the workflow for maximum buzzword compliance."
        ]
        random.shuffle(funny_messages)
        
        try:
            import time
            import threading
            
            # Show initial warning
            warning_text.warning("⚠️ **Heads up!** Calibration can take up to 5 minutes for large datasets. Feel free to step away!")
            
            # Show initial funny message
            message_index = 0
            status_text.text(f"🔄 {funny_messages[message_index]}")
            
            # Add a small delay to let users see the funny message
            time.sleep(1)
            
            # Prepare data for calibration
            status_text.text("Preparing data for calibration...")
            progress_bar.progress(10)
            
            # Use the same approach as the original calibrate.py
            # Get the processed data with recodings applied
            processed_data = prepare_data_for_analysis(config)
            
            # Import the calibration function
            status_text.text("Loading calibration functions...")
            progress_bar.progress(20)
            from btsc_forward_calibration import run_calibration, add_column_to_spss_meta
            
            # Get BTS columns (Brand-to-Self columns)
            status_text.text("Identifying BTS columns...")
            progress_bar.progress(30)
            
            if not bts_columns:
                st.error("No Brand-to-Self (BTS) columns found. Please assign BTS columns in Step 1.")
                # Report configuration error
                try:
                    from error_reporter import report_error_with_context
                    class ConfigurationError(Exception):
                        pass
                    report_error_with_context(
                        error=ConfigurationError("No Brand-to-Self (BTS) columns found for calibration"),
                        user_action="Starting calibration in Step 3",
                        additional_context={
                            "step": "Step 3: Calibrate",
                            "error_type": "configuration_error"
                        },
                        silent=True  # Don't show error to user, just log it
                    )
                except Exception:
                    pass  # Ignore errors in error reporting
                return
            
            # Skip re-validation in Step 3; Step 1 handles validation and warnings
            
            # Get mobile column
            mobile_col = mobile_selection.get('consolidated_column_name', 'is_mobile_user')
            # Normalize to standard name
            if mobile_col == 'isMobileUser':
                mobile_col = 'is_mobile_user'
                mobile_selection['consolidated_column_name'] = 'is_mobile_user'
            # Migrate old column name if it exists
            if mobile_col not in processed_data.columns and 'isMobileUser' in processed_data.columns:
                processed_data.rename(columns={'isMobileUser': 'is_mobile_user'}, inplace=True)
            if mobile_col not in processed_data.columns:
                st.error(f"Mobile column '{mobile_col}' not found in data. Please complete Step 2 to define mobile users.")
                # Report configuration error
                try:
                    from error_reporter import report_error_with_context
                    class ConfigurationError(Exception):
                        pass
                    report_error_with_context(
                        error=ConfigurationError(f"Mobile column '{mobile_col}' not found in data"),
                        user_action="Starting calibration in Step 3",
                        additional_context={
                            "step": "Step 3: Calibrate",
                            "error_type": "configuration_error",
                            "expected_mobile_column": mobile_col
                        },
                        silent=True  # Don't show error to user, just log it
                    )
                except Exception:
                    pass  # Ignore errors in error reporting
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
                
                # Get starting points from config (with defaults if not set)
                mobile_starting_point = config.get('mobile_starting_point', 43.0)
                desktop_starting_point = config.get('desktop_starting_point', 25.0)
                
                calibrated_data, calibrated_meta = run_calibration(
                    data=processed_data,
                    meta=original_meta,
                    btsc_cols=bts_columns,
                    is_mobile_col=mobile_col,
                    mobile_starting_point=mobile_starting_point,
                    desktop_starting_point=desktop_starting_point
                )
                
                # Continue with processing
                
                # Save the calibrated data
                status_text.text("Saving calibrated data...")
                progress_bar.progress(70)
                st.session_state['calibrated_data'] = calibrated_data
                st.session_state['calibrated_meta'] = calibrated_meta
                
                # Prepare download files
                status_text.text("Preparing download files...")
                progress_bar.progress(80)
                
                # Filter to only show relevant columns: usage-assigned + mobile + calibrated columns
                relevant_columns = []
                
                # Add columns with assigned usage (using aliases)
                for col_name, info in config['column_metadata'].items():
                    if info.get('usage') and info.get('usage') != '':
                        relevant_columns.append(info['alias'])
                
                # Add mobile indicator column
                mobile_col = mobile_selection.get('consolidated_column_name', 'is_mobile_user')
                # Normalize to standard name
                if mobile_col == 'isMobileUser':
                    mobile_col = 'is_mobile_user'
                    mobile_selection['consolidated_column_name'] = 'is_mobile_user'
                # Migrate old column name if it exists
                if mobile_col not in calibrated_data.columns and 'isMobileUser' in calibrated_data.columns:
                    calibrated_data.rename(columns={'isMobileUser': 'is_mobile_user'}, inplace=True)
                if mobile_col in calibrated_data.columns and mobile_col not in relevant_columns:
                    relevant_columns.append(mobile_col)
                
                # Add all calibrated columns (ending with _calibrated)
                calibrated_cols = [col for col in calibrated_data.columns if col.endswith('_calibrated')]
                for calib_col in calibrated_cols:
                    if calib_col not in relevant_columns:
                        relevant_columns.append(calib_col)
                
                # Filter the calibrated data to only show relevant columns
                filtered_calibrated_data = calibrated_data[relevant_columns].copy() if relevant_columns else calibrated_data.copy()
                
                # Convert numeric columns to integers where appropriate
                for col in filtered_calibrated_data.columns:
                    if filtered_calibrated_data[col].dtype in ['float64', 'float32']:
                        # Check if all non-null values are integers
                        non_null_values = filtered_calibrated_data[col].dropna()
                        if len(non_null_values) > 0 and (non_null_values == non_null_values.round()).all():
                            # Convert to integer, handling NaN values
                            filtered_calibrated_data[col] = filtered_calibrated_data[col].round().astype('Int64')
                
                # Create SPSS data if metadata is available
                spss_data = None
                if calibrated_meta:
                    try:
                        # Create filtered metadata that matches the filtered data
                        from copy import deepcopy
                        filtered_meta = deepcopy(calibrated_meta)
                        
                        # Filter metadata to only include columns present in filtered data
                        if hasattr(filtered_meta, 'column_names') and hasattr(filtered_meta, 'column_labels'):
                            # Create new lists with only relevant columns, maintaining order
                            new_column_names = []
                            new_column_labels = []
                            
                            # First, add columns that exist in both metadata and filtered data
                            for i, col_name in enumerate(filtered_meta.column_names):
                                if col_name in filtered_calibrated_data.columns:
                                    new_column_names.append(col_name)
                                    if i < len(filtered_meta.column_labels):
                                        new_column_labels.append(filtered_meta.column_labels[i])
                                    else:
                                        new_column_labels.append(col_name)  # fallback to column name
                            
                            # Then, add any columns in filtered data that might not be in metadata
                            for col_name in filtered_calibrated_data.columns:
                                if col_name not in new_column_names:
                                    new_column_names.append(col_name)
                                    # Try to get label from column_names_to_labels, otherwise use column name
                                    if hasattr(filtered_meta, 'column_names_to_labels') and col_name in filtered_meta.column_names_to_labels:
                                        new_column_labels.append(filtered_meta.column_names_to_labels[col_name])
                                    else:
                                        new_column_labels.append(col_name)
                            
                            # Update metadata
                            filtered_meta.column_names = new_column_names
                            filtered_meta.column_labels = new_column_labels
                            filtered_meta.number_columns = len(new_column_names)
                            
                            # Update column_names_to_labels mapping
                            if hasattr(filtered_meta, 'column_names_to_labels'):
                                filtered_meta.column_names_to_labels = {
                                    name: label for name, label in filtered_meta.column_names_to_labels.items()
                                    if name in filtered_calibrated_data.columns
                                }
                                # Ensure all columns in filtered data have entries in column_names_to_labels
                                for col_name in filtered_calibrated_data.columns:
                                    if col_name not in filtered_meta.column_names_to_labels:
                                        filtered_meta.column_names_to_labels[col_name] = col_name
                            
                            # Filter other metadata dictionaries to match filtered columns
                            metadata_dicts = [
                                'variable_value_labels', 'original_variable_types', 'readstat_variable_types',
                                'variable_alignment', 'variable_display_width', 'variable_measure', 'variable_storage_width'
                            ]
                            
                            for dict_name in metadata_dicts:
                                if hasattr(filtered_meta, dict_name):
                                    original_dict = getattr(filtered_meta, dict_name)
                                    if isinstance(original_dict, dict):
                                        filtered_dict = {
                                            name: value for name, value in original_dict.items()
                                            if name in filtered_calibrated_data.columns
                                        }
                                        setattr(filtered_meta, dict_name, filtered_dict)
                        
                        # Create temporary SPSS file
                        with tempfile.NamedTemporaryFile(suffix='.sav', delete=False) as tmp_file:
                            temp_spss_path = tmp_file.name
                        
                        # Convert numeric columns to integers for SPSS as well
                        spss_data_for_save = filtered_calibrated_data.copy()
                        for col in spss_data_for_save.columns:
                            if spss_data_for_save[col].dtype in ['float64', 'float32']:
                                # Check if all non-null values are integers
                                non_null_values = spss_data_for_save[col].dropna()
                                if len(non_null_values) > 0 and (non_null_values == non_null_values.round()).all():
                                    # Convert to integer, handling NaN values
                                    spss_data_for_save[col] = spss_data_for_save[col].round().astype('Int64')
                        
                        # Validate that metadata matches data before saving
                        if len(filtered_meta.column_names) != len(filtered_calibrated_data.columns):
                            st.warning(f"Metadata mismatch: {len(filtered_meta.column_names)} metadata columns vs {len(filtered_calibrated_data.columns)} data columns")
                            st.info(f"Data columns: {list(filtered_calibrated_data.columns)}")
                            st.info(f"Metadata columns: {filtered_meta.column_names}")
                            # Force alignment by recreating metadata from data
                            filtered_meta.column_names = list(filtered_calibrated_data.columns)
                            filtered_meta.column_labels = [filtered_meta.column_names_to_labels.get(col, col) for col in filtered_calibrated_data.columns]
                            filtered_meta.number_columns = len(filtered_calibrated_data.columns)
                        
                        # Save as SPSS file using filtered data and filtered metadata
                        from btsc_forward_calibration import save_data_to_spss
                        save_data_to_spss(temp_spss_path, spss_data_for_save, filtered_meta)
                        
                        # Read the file and create download
                        with open(temp_spss_path, 'rb') as f:
                            spss_data = f.read()
                        
                        # Clean up temporary file
                        os.unlink(temp_spss_path)
                        
                    except Exception as e:
                        # Report error
                        report_error_with_context(
                            error=e,
                            user_action="Creating SPSS file after calibration",
                            additional_context={
                                "step": "Step 3: Calibrate",
                                "operation": "create_spss_file",
                                "num_rows": len(filtered_calibrated_data),
                                "num_columns": len(filtered_calibrated_data.columns)
                            }
                        )
                        st.warning(f"Could not create SPSS file: {str(e)}")
                
                # Complete progress
                progress_bar.progress(100)
                status_text.text("Calibration completed successfully!")
                # Each successful run auto-downloads the calibrated .sav, so a run is also a download
                usage_log.track(USAGE_APP, "calibration_run", app_object=_usage_project(),
                                item_count=int(len(filtered_calibrated_data)),
                                detail={"rows": int(len(filtered_calibrated_data)),
                                        "columns": int(len(filtered_calibrated_data.columns)),
                                        "calibrated_columns": len([c for c in filtered_calibrated_data.columns
                                                                   if str(c).endswith('_calibrated')]),
                                        "spss_file_created": bool(spss_data)})
                
                st.success("✅ Calibration completed successfully!")
                
                # Clear status
                status_text.empty()
                progress_bar.empty()
                warning_text.empty()
                
                # Show summary information
                st.write("### Calibration Summary")
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("Total Rows", f"{len(filtered_calibrated_data):,}")
                with col2:
                    st.metric("Relevant Columns", len(filtered_calibrated_data.columns))
                with col3:
                    calibrated_cols_count = len([col for col in filtered_calibrated_data.columns if col.endswith('_calibrated')])
                    st.metric("Calibrated Columns", calibrated_cols_count)
                
                st.info(f"📊 **Data includes:** Usage-assigned columns, mobile indicator, and {calibrated_cols_count} calibrated columns added by the calibration process.")
                
                # Auto-trigger SPSS download (no second click required)
                if spss_data:
                    st.info("📥 Starting SPSS download…")
                    b64_data = base64.b64encode(spss_data).decode()
                    # Use components.html to execute JS (Streamlit allows JS inside components)
                    auto_dl_html = f"""
                    <html>
                    <body>
                      <a id=\"dl\" href=\"data:application/octet-stream;base64,{b64_data}\" download=\"calibrated_data.sav\"></a>
                      <script>
                        try {{
                          document.getElementById('dl').click();
                        }} catch (e) {{
                          console.error('Auto-download failed', e);
                        }}
                      </script>
                    </body>
                    </html>
                    """
                    try:
                        components.html(auto_dl_html, height=0)
                    except Exception:
                        # Fallback to visible download button if component fails
                        st.download_button(
                            label="📊 Download Calibrated Data (SPSS)",
                            data=spss_data,
                            file_name="calibrated_data.sav",
                            mime="application/octet-stream"
                        )
                else:
                    st.info("SPSS download not available.")
                
                
            except ValueError as e:
                # Report error
                error_category = "data_type_error" if ("could not convert" in str(e).lower() or "invalid literal" in str(e).lower()) else \
                                "mathematical_error" if "division by zero" in str(e).lower() else "validation_error"
                usage_log.track(USAGE_APP, "calibration_failed", app_object=_usage_project(),
                                detail={"error": type(e).__name__, "category": error_category})
                report_error_with_context(
                    error=e,
                    user_action="Running calibration in Step 3",
                    additional_context={
                        "step": "Step 3: Calibrate",
                        "operation": "calibration",
                        "error_category": error_category,
                        "btsc_columns_count": len(bts_columns),
                        "mobile_column": mobile_col
                    }
                )
                if "could not convert" in str(e).lower() or "invalid literal" in str(e).lower():
                    st.error("❌ **Data Type Error:**")
                    st.error("The calibration failed because some BTSC columns contain non-numeric data.")
                    st.error("Please check that all BTSC columns contain only numbers (0-100 range).")
                    st.error(f"Technical details: {str(e)}")
                elif "division by zero" in str(e).lower():
                    st.error("❌ **Mathematical Error:**")
                    st.error("The calibration failed due to a division by zero error.")
                    st.error("This usually happens when a column has no valid data or all values are the same.")
                    st.error(f"Technical details: {str(e)}")
                else:
                    st.error(f"❌ **Validation Error:** {str(e)}")
                progress_bar.empty()
                status_text.empty()
                warning_text.empty()
            except KeyError as e:
                # Report error
                report_error_with_context(
                    error=e,
                    user_action="Running calibration in Step 3",
                    additional_context={
                        "step": "Step 3: Calibrate",
                        "operation": "calibration",
                        "error_category": "column_error",
                        "btsc_columns_count": len(bts_columns),
                        "mobile_column": mobile_col
                    }
                )
                st.error("❌ **Column Error:**")
                st.error(f"Required column not found: {str(e)}")
                st.error("Please ensure all selected BTSC and mobile columns exist in the data.")
                progress_bar.empty()
                status_text.empty()
                warning_text.empty()
            except Exception as e:
                usage_log.track(USAGE_APP, "calibration_failed", app_object=_usage_project(),
                                detail={"error": type(e).__name__})
                # Report error
                report_error_with_context(
                    error=e,
                    user_action="Running calibration in Step 3",
                    additional_context={
                        "step": "Step 3: Calibrate",
                        "operation": "calibration",
                        "error_category": "unexpected_error",
                        "btsc_columns_count": len(bts_columns),
                        "mobile_column": mobile_col
                    }
                )
                st.error("❌ **Unexpected Error During Calibration:**")
                st.error(f"Error: {str(e)}")
                st.error("Please check your data and try again. If the problem persists, contact support.")
                with st.expander("Technical Details", expanded=False):
                    st.code(traceback.format_exc())
                progress_bar.empty()
                status_text.empty()
                warning_text.empty()

        except Exception as e:
            # Report error
            report_error_with_context(
                error=e,
                user_action="Calibration process in Step 3",
                additional_context={
                    "step": "Step 3: Calibrate",
                    "operation": "calibration_process",
                    "error_category": "process_error"
                }
            )
            st.error(f"Error during calibration process: {str(e)}")
            st.error(traceback.format_exc())
            progress_bar.empty()
            status_text.empty()
            warning_text.empty()

if __name__ == "__main__":
    main()
