# Calibrate Analysis Tool

A comprehensive Streamlit-based application for data calibration and analysis, specifically designed for SPSS data processing with advanced calibration algorithms and mobile device detection.

## Features

- **Welcome Screen**: Upload SPSS (.sav) files with automatic metadata extraction and encoding handling
- **Step 1**: Intelligent column categorization with automatic detection:
  - **Auto-Detection**: Automatically identifies RespondentID, DeviceType, and BTS columns based on SPSS metadata
  - **Manual Override**: Review and adjust auto-detected assignments as needed
  - **Column Usage Types**:
    - `RespondentID column`: Unique identifier columns (auto-detected from "responseid" column names)
    - `DeviceType Column(s)`: Device type variables for mobile/desktop/tablet detection (auto-detected from column names containing "mobile", "desktop", "device", or "tablet")
    - `Brand-to-Self (BTS) column(s)`: Brand-to-self connection variables for calibration (auto-detected from column labels containing "btsc"/"brand to self connection" AND "circle")
- **Step 2**: Mobile user identification and detection
- **Step 3**: Variable recoding with value label preservation
- **Step 4**: Advanced calibration with progress tracking and multiple download formats

## Installation

### Option 1: Using Existing Environment
1. Install the required dependencies:
```bash
pip install -r requirements.txt
```

2. Run the application:
```bash
streamlit run calibrate.py
```

### Option 2: Using Dedicated Environment (Recommended)
1. Create a new conda environment:
```bash
conda create -n calibrate python=3.11 -y
conda activate calibrate
```

2. Install dependencies:
```bash
pip install streamlit pandas pyreadstat==1.2.0 numpy matplotlib seaborn streamlit-aggrid streamlit-tree-select pyjanitor
```

3. Run the application:
```bash
streamlit run calibrate.py
```

**Note**: We use pyreadstat 1.2.0 specifically to avoid encoding issues with certain SPSS files.

## Usage

### Step 1: Upload and Configure
1. Upload your SPSS (.sav) file on the Welcome page
2. **Automatic Column Detection**: The application automatically detects and assigns column usage based on:
   - **RespondentID column**: Auto-detected if column name is "responseid" (case-insensitive)
   - **DeviceType Column(s)**: Auto-detected if column name contains "mobile", "desktop", "device", or "tablet" (case-insensitive)
   - **Brand-to-Self (BTS) column(s)**: Auto-detected if column label contains ("btsc" OR "brand to self connection") AND "circle" (case-insensitive)
3. **Manual Review and Assignment**: Review the auto-assigned columns and manually assign any remaining columns:
   - **RespondentID column**: At least one unique identifier column required
   - **DeviceType Column(s)**: At least one device type column required (can be single categorical or multiple binary columns)
   - **Brand-to-Self (BTS) column(s)**: Select columns you want to calibrate
4. Optionally rename columns using the alias functionality
5. Save your configuration (automatically advances to Step 2)

### Step 2: Select Mobile Records
1. **Single Device Column**: Choose which value labels represent Mobile users
2. **Multiple Device Columns**: Select which columns represent Mobile users
3. The system automatically creates an `is_mobile_user` indicator column
4. Save mobile definition (automatically advances to Step 3)

### Step 3: Recode Variables
1. Review your data grouped by usage type
2. Apply recoding instructions with preserved value labels
3. Save recoding instructions with progress tracking
4. Preview recoded data with loading indicators

### Step 4: Calibrate Data
1. Review the recoded data preview with all columns in original order
2. Click "Calibrate" to run the advanced calibration algorithm
3. Monitor progress with detailed status updates
4. Download calibrated data in multiple formats:
   - **CSV**: Standard format for compatibility
   - **SPSS**: Full SPSS file with metadata and value labels

## Key Features

### Advanced SPSS File Handling
- **Encoding Support**: Handles various SPSS file encodings automatically
- **Metadata Preservation**: Maintains value labels, column names, and data types
- **Large File Support**: Optimized for files with thousands of columns
- **Error Recovery**: Robust error handling for corrupted or incompatible files

### Mobile Device Detection
- **Automatic Detection**: Identifies mobile users based on device type columns
- **Flexible Configuration**: Supports single or multiple device type columns
- **Value Label Recognition**: Uses SPSS value labels for user-friendly selection
- **Indicator Creation**: Automatically generates `is_mobile_user` column

### Advanced Calibration Algorithm
- **BTS Forward Calibration**: Implements BTS forward calibration algorithm
- **Device-Specific Parameters**: Different starting points for mobile (43) and desktop (25)
- **Smoothing Functions**: Applies smoothing to prevent clustering at integer intervals
- **Metadata Integration**: Preserves all SPSS metadata in output files

### User Experience Enhancements
- **Intelligent Auto-Detection**: Automatically identifies column types based on SPSS metadata and column names
- **First-Time Upload Detection**: Auto-detection only occurs on initial file upload to preserve user customizations
- **Progress Tracking**: Real-time progress bars and status updates
- **Loading Indicators**: Visual feedback during long operations
- **Automatic Navigation**: Seamless flow between steps
- **Error Handling**: Clear error messages and recovery options

## File Structure

- `calibrate.py`: Main Streamlit application with enhanced UI
- `calibrate_utils.py`: Utility functions for configuration and data handling
- `calibrate_spss_utils.py`: Advanced SPSS file handling with encoding support
- `btsc_forward_calibration.py`: BTS forward calibration algorithm implementation
- `requirements.txt`: Python dependencies

## Data Persistence & Session Management

The application automatically saves and retains your work across multiple sessions through a comprehensive data persistence system.

### Configuration Storage
The application creates a configuration directory at `C:\skunkworks\Calibrate` to store:
- **Project metadata and column configurations**
- **Recoding instructions with value label preservation**
- **Mobile user detection settings**
- **Calibration parameters and results**

### Session State Management
Your progress is automatically saved at each step:

#### **Step 1: Column Configuration**
- **Column metadata**: Usage assignments, aliases, labels, value labels
- **Auto-save**: Configuration saved immediately when you click "Save"
- **Persistence**: Retained across browser sessions and app restarts
- **Auto-advance**: Automatically proceeds to Step 2 after successful save

#### **Step 2: Mobile User Detection**
- **Mobile selection**: Device columns and value labels for mobile detection
- **Indicator column**: `is_mobile_user` column automatically created and saved
- **SPSS metadata**: Mobile column added to SPSS metadata with proper labels
- **Auto-advance**: Automatically proceeds to Step 3 after successful save

#### **Step 3: Variable Recoding**
- **Recoding state**: All recoding instructions saved per column
- **Value label preservation**: Original SPSS value labels maintained
- **Preview data**: Recoded data preview with loading indicators
- **Session persistence**: Recoding instructions retained across sessions

#### **Step 4: Calibration Results**
- **Calibrated data**: Full dataset with calibrated columns
- **Metadata preservation**: All SPSS metadata maintained in output
- **Download files**: Both CSV and SPSS formats prepared
- **Progress tracking**: Real-time status updates during calibration

### Data Recovery
- **Automatic restoration**: All settings restored when you return to the application
- **File re-upload**: If you upload the same SPSS file, previous configurations are preserved
- **Cross-session continuity**: Work seamlessly across multiple browser sessions
- **Error recovery**: Robust error handling prevents data loss

### Storage Locations
```
C:\skunkworks\Calibrate\
├── [ProjectName]/
│   ├── column_metadata.json     # Column configurations
│   ├── mobile_selection.json    # Mobile detection settings
│   ├── recoding_state.json      # Recoding instructions
│   └── calibration_results/     # Calibration outputs
```

### Workflow Continuity
- **Resume anywhere**: Pick up exactly where you left off in any step
- **Multi-session work**: Start on one day, continue the next
- **Configuration reuse**: Apply same settings to similar datasets
- **Incremental progress**: Each step builds on previous work
- **Data integrity**: All changes are validated before saving

### Best Practices for Session Management
1. **Complete each step fully** before moving to the next
2. **Save frequently** - the application auto-saves, but manual saves ensure persistence
3. **Use descriptive project names** for easy identification
4. **Keep original SPSS files** - configurations are tied to specific files
5. **Download results** - save calibrated data for long-term storage

## Technical Specifications

### Calibration Algorithm
- **Starting Points**: Desktop (25), Mobile (43), Default (50)
- **Smoothing**: Random uniform distribution (-1 to +1) to prevent clustering
- **Mapping**: Linear interpolation between starting point and 100
- **Output**: Calibrated columns with `_calibrated` suffix

### Supported File Formats
- **Input**: SPSS (.sav) files with any encoding
- **Output**: CSV and SPSS formats with full metadata preservation
- **Size Limits**: Tested with files up to 7.6MB with 3,352 columns

## Dependencies

- **Streamlit 1.50.0**: Web application framework
- **Pandas 2.3.3**: Data manipulation and analysis
- **NumPy 2.3.3**: Numerical computing
- **PyReadStat 1.2.0**: SPSS file reading (specific version for compatibility)
- **st-aggrid**: Advanced interactive data grids
- **Matplotlib & Seaborn**: Data visualization
- **PyJanitor**: Data cleaning utilities

## Troubleshooting

### Common Issues
1. **UTF-8 Encoding Errors**: Use the dedicated conda environment with pyreadstat 1.2.0
2. **Large File Loading**: The application includes progress indicators for long operations
3. **Memory Issues**: The application is optimized for large datasets with efficient data handling

### Performance Optimization
- **Lazy Loading**: Data is processed only when needed
- **Progress Tracking**: Visual feedback for operations taking 30+ seconds
- **Memory Management**: Efficient handling of large SPSS files
- **Caching**: Session state management for improved performance


## How it runs on RWDEVSQL02 (DS Portal, port 8662)

| What | Value |
|---|---|
| URL | http://10.170.62.52:8662 |
| App | `src/calibrate_with_autodetect.py` |
| Launcher | `C:\DSPortal\Start_apps\Calibration.bat` (conda env `calibrate`: Python 3.11, Streamlit 1.50) |
| Started by | Scheduled Task **`DSPortal - Calibration`** (at boot, runs as `jabran.khan`) |
| Project files | `C:\skunkworks\Calibrate\<project>\config.json`. The project name is the uploaded `.sav` file name |
| Repo | https://github.com/j-q-khan/calibration. Moved from Azure DevOps on 2026-12-08; the old remote is kept as `azure` |

Survey data files (`*.sav`) are never committed. A sample respondent file that
was in the Azure history was removed from every commit before the move to GitHub.

## Usage tracking

Since 2026-12-08 the app asks users to sign in and records what they do, for the
AA/DS App Usage dashboard (http://10.170.62.52:8740).

**All tracking is handled from the tracking repo,
[j-q-khan/app-usage-tracking](https://github.com/j-q-khan/app-usage-tracking),**
deployed at `D:\application\application-management\usage_tracking`. That repo
owns the sign-in form, the email rule (any `@toluna.com` address), the
database connection and the `AppUsage.dbo.usage_event` table. This repo only
decides which actions to log. The `calibrate` conda env needs `pyodbc`
(installed 2026-12-08).

Users enter their Toluna email and, optionally, a Project ID. The sidebar shows
who is signed in, lets them change the Project ID, and has **Sign out**. If the
usage database is unreachable, the app carries on and nothing is recorded.

All events have `app_name = 'Calibrate'`. `app_object` is the project name.

| Event | When | Detail |
|---|---|---|
| `login`, `logout`, `project_id_changed` | sign-in form, Sign out, sidebar Project ID | |
| `project_loaded` | SPSS file loaded on the Welcome page | file, `new_project`, rows, columns |
| `columns_saved` | Step 1 **Save** | |
| `mobile_definition_saved` | Step 2 **Save Mobile Definition** / **Save Mobile Selection** | method |
| `calibration_run` | Step 3 **Calibrate and Download SPSS** succeeded. The calibrated `.sav` downloads automatically, so each run is also a download | `item_count` = rows; columns, calibrated columns |
| `calibration_failed` | Step 3 calibration raised an error | error type |

The calls are the `usage_log.` lines in `calibrate_with_autodetect.py`. To log a
new action, add `usage_log.track(USAGE_APP, "<snake_case_event>", app_object=_usage_project())`,
then list it here and in the tracking repo's README.

**History before tracking.** 61 `project_loaded` events (42 projects, Oct 2025 to
Nov 2026) were rebuilt from the project folders (folder created; config last
saved) and credited to `kaushik.gopalam@toluna.com`
(`session_id = 'backfill-20261208'`). Past calibration runs left no record, so
runs and rows calibrated count from 2026-12-08.
