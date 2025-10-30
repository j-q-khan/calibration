# BTSC Error Reporting System

This document describes the AWS-based error reporting system for the BTSC Calibration Tool.

## Architecture

```
Streamlit App → Lambda Function URL → Lambda Handler → SNS Topic → Email
```

## Components

### 1. AWS Lambda Function
- **Name**: `universal-error-reporter`
- **File**: `lambda/error_reporter/handler.py`
- **Runtime**: Python 3.11
- **Purpose**: Receives error reports and forwards them to SNS
- **Timeout**: 30 seconds
- **Memory**: 128 MB

### 2. SNS Topic
- **Name**: `error-notifications`
- **Purpose**: Distributes error notifications via email
- **Subscribers**: Development team email addresses

### 3. IAM Role
- **Name**: `btsc-error-reporter-role`
- **Permissions**: 
  - Basic Lambda execution
  - SNS publish to error notifications topic

## Setup Instructions

### Prerequisites
1. AWS CLI installed and configured
2. PowerShell (for Windows) or Bash (for Linux/Mac)
3. Python 3.11+ for testing

### Step 1: Deploy AWS Infrastructure

Run the PowerShell setup script:

```powershell
.\aws_setup.ps1 -EmailAddress "your-email@company.com" -Region "us-east-1" -FunctionName "universal-error-reporter"
```

**Parameters:**
- `-EmailAddress`: Email address to receive error notifications
- `-Region`: AWS region (default: us-east-1)
- `-FunctionName`: Lambda function name (default: universal-error-reporter)

### Step 2: Confirm SNS Subscription

1. Check your email for a subscription confirmation
2. Click the confirmation link
3. You should see a success message

### Step 3: Test the Setup

Run the test script with the Lambda URL from the setup output:

```bash
python test_lambda.py --url "https://your-lambda-url.lambda-url.region.on.aws/"
```

### Step 4: Save Configuration

The setup script will output a Lambda Function URL. Save this URL in `lambda_config.json`:

```json
{
  "lambda_function_url": "https://your-lambda-url.lambda-url.region.on.aws/",
  "app_name": "BTSC Calibration Tool",
  "error_reporting_enabled": true,
  "timeout_seconds": 30
}
```

## Error Report Format

The system sends detailed error reports including:

- **Basic Info**: Error type, message, timestamp
- **Location**: File name, line number, function name
- **Context**: User action, current step, data dimensions
- **System Info**: Python version, platform, library versions
- **Stack Trace**: Full traceback for debugging

### Example Email Subject
```
🚨 BTSC Calibration Tool Error - KeyError
```

### Example Email Body
```
🚨 ERROR REPORT - BTSC Calibration Tool
==================================================

⏰ Timestamp: 2025-10-28T16:32:44.550
🔍 Error Type: KeyError
📝 Error Message: ['q40_1_1_calibrated', ...] not in index

📁 File: calibrate_with_autodetect.py
📍 Line: 1155
🔧 Function: step2_mobile_page
👤 User Action: Navigating to Step 2: Select Mobile Records

💻 SYSTEM INFORMATION
-------------------------
  python_version: 3.11.5
  platform: Windows-10-10.0.26100
  streamlit_version: 1.28.0

📊 APPLICATION CONTEXT
-------------------------
  uploaded_file_size: 5.2MB
  num_columns: 14354
  num_rows: 3344
  btsc_columns_count: 12

🔍 STACK TRACE
---------------
Traceback (most recent call last):
  File "calibrate_with_autodetect.py", line 1155, in step2_mobile_page
    config['original_df'], config['meta'] = add_column_to_spss_meta(
KeyError: "['q40_1_1_calibrated', ...] not in index"

==================================================
This error was automatically reported by the BTSC Calibration Tool.
Please investigate and fix the issue as soon as possible.
```

## Integration with Streamlit App

The error reporting will be integrated into the main Streamlit app using the `error_reporter.py` module:

```python
from error_reporter import report_error

try:
    # existing code
except Exception as e:
    # existing error handling
    st.error(f"Error: {str(e)}")
    
    # Report to dev team
    report_error(
        error=e,
        user_action="Description of what user was doing",
        context={"key": "value"}
    )
```

## Troubleshooting

### Lambda Function Not Working
1. Check CloudWatch logs for errors
2. Verify IAM role has correct permissions
3. Ensure SNS topic exists and is accessible

### No Email Notifications
1. Confirm SNS subscription in email
2. Check spam folder
3. Verify email address is correct

### Test Script Fails
1. Check Lambda URL is correct
2. Ensure Lambda function is deployed
3. Verify network connectivity

## Cost Estimate

- **Lambda**: ~$0.20/month (1M requests free tier)
- **SNS**: ~$0.50/month (1,000 email notifications)
- **Total**: < $1/month for typical error volume

## Security Considerations

- Lambda URL is public but only accepts POST requests
- No authentication required (error data is not sensitive)
- Rate limiting handled by Lambda throttling
- Email contains full technical details for developers

## Files

- `lambda/error_reporter/handler.py` - Lambda function code
- `lambda/error_reporter/requirements.txt` - Lambda dependencies
- `aws_setup.ps1` - Infrastructure setup script (creates `universal-error-reporter` and `error-notifications`)
- `test_lambda.py` - Test script
- `lambda_config.json` - Configuration file
- `README_ERROR_REPORTING.md` - This documentation

