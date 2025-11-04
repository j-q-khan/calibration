# BTSC Forward Calibration Tool - User Manual

**Version:** 1.0  
**Date:** January 2025  
**Tool:** Calibrate Analysis Tool with Auto-Detection

---

## Table of Contents

1. [Introduction](#introduction)
2. [Background and Purpose](#background-and-purpose)
3. [Requirements](#requirements)
4. [Getting Started](#getting-started)
5. [Step-by-Step Instructions](#step-by-step-instructions)
6. [Technical Details](#technical-details)
7. [Troubleshooting](#troubleshooting)
8. [FAQs](#faqs)

---

## Introduction

The **BTSC Forward Calibration Tool** is a comprehensive web-based application designed to calibrate Brand-to-Self Connection (BTSC) survey data from Web Survey Builder (WSB) to the ConfirmIt standard. This tool automatically detects relevant columns in your SPSS files, applies calibration transformations, and outputs standardized data ready for analysis.

### Key Features

- **Automatic Column Detection**: AI-powered semantic analysis identifies BTSC, Device, and Respondent ID columns
- **One-Click Calibration**: Streamlined workflow from upload to calibrated output
- **Metadata Preservation**: Maintains all SPSS value labels, column names, and data types
- **Large File Support**: Handles datasets with thousands of columns efficiently
- **Auto-Download**: Calibrated SPSS file downloads automatically upon completion

---

## Background and Purpose

### Why Calibration is Needed

The Brand-to-Self Connection (BTSC) question type uses a visual "brand circle" and "self circle" interface where respondents drag and overlap circles to indicate their emotional connection to brands. Behind this visual interface, a hidden 0-100 scale translates circle positions to numerical scores.

**The Problem:**
- In **ConfirmIt**, the starting position (circles just touching) correctly maps to **50%** (the middle of the scale)
- In **Web Survey Builder (WSB)**, the starting position was incorrectly mapped:
  - **Desktop users**: Starting position = 25% (instead of 50%)
  - **Mobile users**: Starting position = 43% (instead of 50%)

**The Impact:**
- Desktop users had their low-end scale values compressed (25→0 in same distance) and high-end values stretched (25→100 in same distance)
- Mobile users also had distorted scale distributions
- This created systematic biases that cannot be ignored when comparing WSB data to ConfirmIt data

**The Solution:**
Forward calibration creates a one-to-one lookup table that translates WSB scale values to the ConfirmIt standard. This ensures:
- Historical WSB data can be compared directly with ConfirmIt data
- All data follows the same scale standard (50% = middle position)
- Device-specific biases are corrected during calibration

---

## Requirements

Before using the tool, ensure you have:

### Data Requirements

1. **SPSS File Format**: Your data must be in SPSS (.sav) format
2. **BTSC Columns**: Variables containing Brand-to-Self Connection scores (0-100 scale)
3. **Respondent ID Column**: A unique identifier column for each respondent (recommended: "responseid")
4. **Device Type Indicator**: A column indicating device type (mobile/desktop/tablet)

### Technical Requirements

- Modern web browser (Chrome, Firefox, Edge, or Safari)
- Internet connection (for accessing the web application)
- No installation required - the tool runs in your browser

### Data Quality Requirements

- BTSC columns must be numeric
- Values should be in the 0-100 range
- Missing data is acceptable (will be preserved in output)
- Value labels should be numeric only (no descriptive text for BTSC columns)

---

## Getting Started

### Accessing the Tool

1. Open the application URL in your web browser
2. You'll see the **Welcome** page with the file upload interface
3. The interface provides clear navigation through three main steps

### First Time Setup

1. Prepare your SPSS file with:
   - All BTSC columns you want to calibrate
   - A respondent ID column
   - A device type column (or multiple device columns)

2. Ensure your SPSS file is saved in .sav format

3. Note the project name - it will be derived from your file name

---

## Step-by-Step Instructions

### Step 1: Upload and Configure Columns

#### 1.1 Upload Your SPSS File

1. On the **Welcome** page, click **"Choose your SPSS (.sav) file"**
2. Select your SPSS file from your computer
3. Wait for the file to load (this may take up to 5 minutes for large files)

**What Happens During Upload:**
- The tool automatically reads your SPSS file
- Extracts all metadata (column labels, value labels, data types)
- Runs automatic column detection algorithms
- Identifies potential BTSC, Device, and Respondent ID columns

#### 1.2 Review Auto-Detection Results

After upload completes, you'll see:
- **File loaded successfully** message
- Number of BTSC columns detected
- Number of Device columns detected
- Number of Respondent ID columns detected
- List of detected columns

**Example Output:**
```
✅ File Loaded: survey_data.sav
Data dimensions: 3,344 rows × 14,354 columns
Auto-detected: 12 BTSC columns, 1 Device column, 1 RespondentID column
BTSC columns: q40_1_1, q40_1_2, q40_1_3, ...
Device columns: devicetype
```

#### 1.3 Configure Column Usage (Step 1 Page)

Navigate to **"Step 1: Select and Rename Columns"** in the sidebar.

**Required Column Types:**

1. **RespondentID Column** (at least 1 required)
   - Your unique identifier for each respondent
   - Typically named: "responseid", "respid", "respondentid", or similar
   - Auto-detected if column name matches common patterns

2. **DeviceType Column(s)** (at least 1 required)
   - Indicates whether respondent used mobile, desktop, or tablet
   - Can be a single categorical column (e.g., 1=Mobile, 2=Desktop, 3=Tablet)
   - Or multiple binary columns (e.g., isMobile, isDesktop, isTablet)
   - Auto-detected from column names containing: "device", "mobile", "desktop", "tablet"

3. **Brand-to-Self (BTS) Column(s)** (at least 1 required)
   - Columns containing BTSC scores you want to calibrate
   - Must be numeric with values in 0-100 range
   - Auto-detected using advanced semantic analysis

**Using the Column Grid:**

1. **Review Auto-Detections**: Auto-detected columns are pre-selected and appear at the top
2. **Verify Assignments**: Check that auto-detected columns are correct
3. **Manual Adjustments**: 
   - Change column usage using the dropdown in "Column_Usage" column
   - Rename columns using "Alias Name" if needed (optional)
4. **Required Selections**: Ensure all three column types are assigned

**Column Usage Options:**
- Empty (no usage assigned)
- `RespondentID column`
- `DeviceType Column(s)`
- `Brand-to-Self (BTS) column(s)`

**Validation Warnings:**
The tool will show warnings for BTSC columns that have:
- High missing data rates (>30%)
- Values slightly outside 0-100 range
- Low variability (few unique values)
- Decimal values instead of whole numbers

**These are warnings only** - you can proceed if the data quality is acceptable for your use case.

#### 1.4 Save Configuration

1. Click the **"Save"** button at the bottom of the grid
2. Review any validation warnings displayed
3. The tool will show a success message with summary:
   - Number of BTSC columns
   - Number of Device columns
   - Number of RespondentID columns
4. You can now proceed to Step 2

---

### Step 2: Select Mobile Records

#### 2.1 Navigate to Step 2

Go to **"Step 2: Select Mobile Records"** from the sidebar.

**Purpose**: Identify which respondents used mobile devices so the calibration algorithm can apply the correct transformation (mobile starting point = 43%).

#### 2.2 Single Device Column

If you have one device type column:

1. **Column Name**: The detected device column is displayed
2. **Select Mobile Values**: 
   - If value labels exist: Select from dropdown showing "Label (code)" format
   - If no labels: Select from dropdown showing numeric values
3. **Examples**: 
   - "Mobile (1)" means value 1 represents mobile users
   - "Desktop (2)" means value 2 represents desktop users
4. Click **"Save Mobile Definition"**

**Example:**
```
Device column: devicetype

Select value label(s) that correspond to Mobile:
☐ Desktop (1)
☑ Mobile (2)
☐ Tablet (3)
```

#### 2.3 Multiple Device Columns

If you have multiple device columns:

1. **Tree Structure**: Columns are displayed in an expandable tree
2. **Select Values**: Check boxes next to values that represent mobile
3. **Multiple Columns**: You can select values from different columns
4. Click **"Save Mobile Selection"**

**Example:**
```
Select which column values represent Mobile users:

☐ device_type
  ☐ Desktop (1)
  ☑ Mobile (2)
  ☐ Tablet (3)
☐ device_category
  ☑ Mobile Device (1)
  ☐ Desktop Computer (2)
```

#### 2.4 Verify Mobile Indicator

After saving:

1. **Preview Table**: A preview shows your device columns and the new `is_mobile_user` indicator
2. **Indicator Values**: 
   - `1` = Mobile user
   - `0` = Non-mobile user (desktop/tablet)
3. The indicator is automatically added to your data and SPSS metadata
4. You can proceed to Step 3

---

### Step 3: Calibrate and Download

#### 3.1 Navigate to Step 3

Go to **"Step 3: Calibrate"** from the sidebar.

**What You'll See:**
- Summary of columns to be calibrated
- Counts of BTSC, Device, and RespondentID columns
- Calibration button

#### 3.2 Review Calibration Summary

Before calibrating, review:
- **Total Rows**: Number of respondents in your dataset
- **BTSC Columns**: Number of columns that will be calibrated
- **Device Columns**: Number of device indicator columns
- **RespondentID Columns**: Number of identifier columns

#### 3.3 Run Calibration

1. Click **"Calibrate and Download SPSS"** button
2. **Progress Tracking**: 
   - Progress bar shows calibration progress (0-100%)
   - Status messages update in real-time
   - Estimated time: Up to 5 minutes for large datasets
3. **Calibration Process**:
   - Data preparation
   - Column validation
   - Calibration algorithm execution
   - Metadata preservation
   - File generation

#### 3.4 Automatic Download

Upon completion:

1. **Success Message**: "✅ Calibration completed successfully!"
2. **Automatic Download**: Your calibrated SPSS file downloads automatically
3. **File Name**: `calibrated_data.sav`
4. **If download doesn't start**: Check your browser's download settings

#### 3.5 What's in the Output File

Your calibrated SPSS file contains:

- **All original columns** from your input file
- **All calibrated columns** with `_calibrated` suffix (e.g., `q40_1_1_calibrated`)
- **Mobile indicator** (`is_mobile_user`)
- **Original SPSS metadata**: Value labels, column labels, data types preserved
- **New metadata**: Calibrated columns have descriptive labels

**Example Column Names in Output:**
```
Original:        Calibrated:
q40_1_1    →    q40_1_1_calibrated
q40_1_2    →    q40_1_2_calibrated
q50_1_1    →    q50_1_1_calibrated
is_mobile_user  (new indicator column)
```

---

## Technical Details

### Calibration Algorithm

The forward calibration uses device-specific starting points:

- **Desktop Starting Point**: 25 (WSB original)
- **Mobile Starting Point**: 43 (WSB original)
- **Target Standard**: 50 (ConfirmIt standard)

**Transformation Logic:**
1. Identify device type for each respondent
2. Apply device-specific calibration curve
3. Map WSB values (0-100) to ConfirmIt values (0-100)
4. Preserve data distribution while correcting scale bias

### Auto-Detection Methods

The tool uses three-tier detection for BTSC columns:

**Tier 1: Distribution Clustering (Primary)**
- Analyzes statistical properties (mean, std, histogram)
- Groups similar columns using clustering algorithms
- Requires 80%+ values in 0-100 range
- Filters for numeric value labels only

**Tier 2: Semantic Similarity (Fallback)**
- Creates vector embeddings from column names and labels
- Compares to BTSC reference patterns
- Groups semantically similar columns

**Tier 3: Rule-Based (Final Fallback)**
- Simple pattern matching
- Prefix grouping (e.g., q40_1_*, q50_1_*)
- Quality filters applied

### Quality Gates

Columns must pass these checks to be considered BTSC:

1. **Numeric Type**: Only numeric columns are considered
2. **Scale Range**: ≥80% of values must be in 0-100 range
3. **Cardinality**: Sufficient unique values (adaptive based on dataset size)
4. **Integer-Like**: ≥95% whole numbers
5. **Numeric Labels Only**: Value labels must be numeric (no descriptive text)
6. **Group-Level Sparsity**: Groups are excluded only if ≥50% of columns have >75% missing data

---

## Troubleshooting

### Common Issues and Solutions

#### File Won't Upload

**Problem**: Upload button doesn't work or file doesn't load

**Solutions:**
- Check file is in .sav format (not .csv or other formats)
- Verify file isn't corrupted (try opening in SPSS first)
- Clear browser cache and try again
- Check file size (very large files may take 5+ minutes)

#### Auto-Detection Missed Columns

**Problem**: Expected BTSC/Device columns weren't auto-detected

**Solutions:**
- Manually assign in Step 1 using the dropdown menus
- Check column names match expected patterns
- Verify columns are numeric (for BTSC)
- Ensure columns have appropriate value labels

#### Calibration Button Doesn't Work

**Problem**: "Calibrate and Download SPSS" button doesn't respond

**Solutions:**
- Ensure Step 1 and Step 2 are completed
- Check that at least one BTSC column is assigned
- Verify mobile definition is saved in Step 2
- Refresh the page and try again

#### Download Doesn't Start

**Problem**: Calibration completes but file doesn't download

**Solutions:**
- Check browser download settings (may be blocking downloads)
- Look in browser's download folder
- Check if pop-up blocker is preventing download
- Try a different browser
- Check available disk space

#### Mobile Column Not Found Error

**Problem**: Error message "Mobile column 'is_mobile_user' not found in data"

**Solutions:**
- Ensure you completed Step 2 and saved mobile definition
- Return to Step 2 and verify mobile selection is saved
- Check preview table in Step 2 shows the indicator column
- Try re-saving mobile definition in Step 2

#### Validation Warnings in Step 1

**Problem**: Warnings about data quality (missing data, out of range, etc.)

**Solutions:**
- These are **warnings only** - you can proceed if data quality is acceptable
- Review warnings to understand data issues
- Consider excluding very problematic columns
- High missing rates may affect calibration quality

#### Slow Performance

**Problem**: Tool is slow or freezes during processing

**Solutions:**
- Large files (10,000+ columns) may take 5-10 minutes
- Progress indicators show the tool is working
- Don't close browser during processing
- Be patient during file upload and calibration steps

---

## FAQs

### Q: Do I need to install anything?

**A:** No. The tool runs in your web browser. No installation required.

### Q: What if I have multiple device columns?

**A:** The tool supports multiple device columns. In Step 2, you'll see a tree structure where you can select values from different columns that represent mobile users.

### Q: Can I calibrate only some BTSC columns?

**A:** Yes. In Step 1, only assign "Brand-to-Self (BTS) column(s)" to columns you want to calibrate. Unassigned columns won't be calibrated.

### Q: What happens to columns I don't assign?

**A:** Unassigned columns are preserved in the output file but won't be calibrated. Only columns assigned as BTSC will have calibrated versions created.

### Q: Can I rename columns?

**A:** Yes. In Step 1, you can edit the "Alias Name" column to rename columns. Aliases are used in the output file.

### Q: What if my BTSC columns have missing data?

**A:** Missing data is preserved. Calibration only transforms non-missing values. You'll see warnings if missing rates are high (>30%), but you can still proceed.

### Q: How long does calibration take?

**A:** Typically 1-5 minutes depending on:
- File size (number of rows and columns)
- Number of BTSC columns to calibrate
- Server load

### Q: Can I undo calibration?

**A:** Original columns are preserved in the output file. Calibrated columns have a `_calibrated` suffix, so you can use either original or calibrated versions.

### Q: What's the difference between original and calibrated columns?

**A:** 
- **Original**: WSB scale values (starting points: desktop=25, mobile=43)
- **Calibrated**: ConfirmIt standard values (starting point: 50 for all devices)

### Q: Do I need to merge the output back?

**A:** The output file contains all original columns plus calibrated columns. If you have other data sources, use the RespondentID column to merge.

### Q: What if auto-detection gets it wrong?

**A:** You can manually override any auto-detections in Step 1. Simply change the "Column_Usage" dropdown for any column.

### Q: Can I use this for non-BTSC calibration?

**A:** This tool is specifically designed for BTSC forward calibration with device-specific transformations. For other calibration needs, different tools may be required.

---

## Support and Contact

For technical support or questions about the calibration tool:

- Check this manual first for common issues
- Review the troubleshooting section
- Contact your data analytics team lead

---

## Version History

**Version 1.0** (January 2025)
- Initial release
- Auto-detection functionality
- Three-step calibration workflow
- Automatic SPSS download

---

**End of User Manual**

