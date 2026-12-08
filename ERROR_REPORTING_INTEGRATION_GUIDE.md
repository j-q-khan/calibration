# Error Reporting System Integration Guide

## Overview

The Universal Error Reporter is an AWS Lambda-based error reporting system that allows applications to automatically send error reports via email notifications. The system is designed to be generic and reusable across multiple applications.

## Architecture

```
Your Application → Error Reporter Module → AWS Lambda Function URL → SNS Topic → Email
```

### Components

1. **Error Reporter Module** (`src/error_reporter.py`)
   - Python module that formats and sends error reports
   - Handles configuration loading and HTTP requests
   - Provides convenient wrapper functions

2. **AWS Lambda Function** (`universal-error-reporter`)
   - Receives error reports via HTTP POST
   - Validates payload structure
   - Publishes to SNS topic for email distribution

3. **SNS Topic** (`error-notifications`)
   - Distributes error notifications via email
   - Supports multiple subscribers

4. **Configuration File** (`lambda_config.json`)
   - Stores Lambda Function URL
   - Controls error reporting enable/disable
   - App-specific settings

## Quick Start

### Step 1: Copy the Error Reporter Module

Copy `src/error_reporter.py` to your application directory.

### Step 2: Create Configuration File

Create a `lambda_config.json` file in your project root:

```json
{
  "lambda_function_url": "https://nydzs27mlbzqqsxllslcvrfanu0qgwyl.lambda-url.us-east-1.on.aws/",
  "app_name": "Your Application Name",
  "error_reporting_enabled": true,
  "timeout_seconds": 30
}
```

### Step 3: Install Dependencies

```bash
pip install requests
```

### Step 4: Use in Your Application

```python
from error_reporter import report_error_with_context

try:
    # Your application code
    result = some_function()
except Exception as e:
    # Report error to Lambda
    report_error_with_context(
        error=e,
        user_action="Processing user request",
        additional_context={
            "user_id": "12345",
            "operation": "data_processing"
        }
    )
    # Handle error for user
    print(f"Error occurred: {str(e)}")
```

## API Reference

### `report_error_with_context()`

Convenience function that automatically detects application context.

**Signature:**
```python
report_error_with_context(
    error: Exception,
    user_action: str = "",
    additional_context: Optional[Dict[str, Any]] = None,
    silent: bool = False
) -> bool
```

**Parameters:**
- `error` (Exception): The exception that was raised
- `user_action` (str): Description of what the user was doing when the error occurred
- `additional_context` (dict, optional): Additional context to include in the report
- `silent` (bool): If True, don't print error messages to console (default: False)

**Returns:**
- `bool`: True if error was successfully reported, False otherwise

**Example:**
```python
try:
    process_data()
except ValueError as e:
    report_error_with_context(
        error=e,
        user_action="Processing data file",
        additional_context={
            "file_name": "data.csv",
            "file_size": "5.2MB",
            "operation": "data_import"
        }
    )
```

### `report_error()`

Core function with explicit configuration parameter.

**Signature:**
```python
report_error(
    error: Exception,
    user_action: str = "",
    context: Optional[Dict[str, Any]] = None,
    config: Optional[Dict] = None,
    silent: bool = False
) -> bool
```

**Parameters:**
- `error` (Exception): The exception that was raised
- `user_action` (str): Description of what the user was doing
- `context` (dict, optional): Additional context dictionary
- `config` (dict, optional): Application config dictionary (for getting app context)
- `silent` (bool): If True, don't print error messages (default: False)

**Returns:**
- `bool`: True if error was successfully reported, False otherwise

**Example:**
```python
from error_reporter import report_error

try:
    process_data()
except Exception as e:
    report_error(
        error=e,
        user_action="Processing data",
        context={
            "step": "data_validation",
            "record_count": 1000
        },
        config=my_app_config  # Optional: your app's config dict
    )
```

## Error Report Payload Format

The error reporter automatically creates a payload with the following structure:

```json
{
  "app_name": "Your Application Name",
  "error_type": "ValueError",
  "error_message": "Invalid input data",
  "stack_trace": "Traceback (most recent call last):\n  ...",
  "timestamp": "2025-11-04T10:30:45.123456",
  "file_name": "main.py",
  "line_number": 42,
  "function_name": "process_data",
  "user_action": "Processing data file",
  "system_info": {
    "python_version": "3.11.5",
    "platform": "Windows-10-10.0.26100",
    "streamlit_version": "1.28.0"
  },
  "context": {
    "current_step": "Step 3: Calibrate",
    "session_id": 123456789,
    "file_name": "data.csv",
    "num_rows": 3344,
    "num_columns": 14354,
    "btsc_columns_count": 12
  }
}
```

### Payload Fields

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `app_name` | string | Yes | Name of your application |
| `error_type` | string | Yes | Type of exception (e.g., "ValueError", "KeyError") |
| `error_message` | string | Yes | Error message string |
| `stack_trace` | string | Yes | Full traceback |
| `timestamp` | string | Yes | ISO format timestamp |
| `file_name` | string | Yes | File where error occurred |
| `line_number` | int | Yes | Line number where error occurred |
| `function_name` | string | Yes | Function name where error occurred |
| `user_action` | string | Yes | What the user was doing |
| `system_info` | object | Yes | System information (auto-collected) |
| `context` | object | Yes | Application context (auto-collected + custom) |

## Integration Examples

### Example 1: Simple Error Reporting

```python
from error_reporter import report_error_with_context

def process_file(file_path):
    try:
        with open(file_path, 'r') as f:
            data = f.read()
        process(data)
    except FileNotFoundError as e:
        report_error_with_context(
            error=e,
            user_action=f"Reading file: {file_path}",
            additional_context={"file_path": file_path}
        )
        raise
```

### Example 2: Web Application (Flask)

```python
from flask import Flask, request
from error_reporter import report_error_with_context

app = Flask(__name__)

@app.route('/api/process', methods=['POST'])
def process_data():
    try:
        data = request.json
        result = process(data)
        return {"success": True, "result": result}
    except Exception as e:
        report_error_with_context(
            error=e,
            user_action="API request to /api/process",
            additional_context={
                "endpoint": "/api/process",
                "method": request.method,
                "user_ip": request.remote_addr,
                "request_data": str(request.json)
            }
        )
        return {"success": False, "error": str(e)}, 500
```

### Example 3: Background Job Processing

```python
from error_reporter import report_error_with_context

def process_job(job_id, job_data):
    try:
        # Process job
        result = complex_processing(job_data)
        return result
    except Exception as e:
        report_error_with_context(
            error=e,
            user_action=f"Processing background job {job_id}",
            additional_context={
                "job_id": job_id,
                "job_type": job_data.get("type"),
                "job_priority": job_data.get("priority"),
                "attempt_number": job_data.get("attempt", 1)
            }
        )
        raise
```

### Example 4: Data Processing Pipeline

```python
from error_reporter import report_error_with_context

def process_pipeline(data):
    steps = ["load", "validate", "transform", "save"]
    
    for step in steps:
        try:
            if step == "load":
                data = load_data()
            elif step == "validate":
                validate_data(data)
            elif step == "transform":
                data = transform_data(data)
            elif step == "save":
                save_data(data)
        except Exception as e:
            report_error_with_context(
                error=e,
                user_action=f"Running data pipeline - {step} step",
                additional_context={
                    "pipeline_step": step,
                    "completed_steps": steps[:steps.index(step)],
                    "data_shape": data.shape if hasattr(data, 'shape') else "unknown"
                }
            )
            raise
```

### Example 5: CLI Application

```python
import sys
from error_reporter import report_error_with_context

def main():
    try:
        args = parse_arguments()
        process(args)
    except KeyboardInterrupt:
        print("\nOperation cancelled by user")
        sys.exit(0)
    except Exception as e:
        report_error_with_context(
            error=e,
            user_action="Running CLI application",
            additional_context={
                "command_line_args": sys.argv,
                "python_version": sys.version
            }
        )
        print(f"Error: {str(e)}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
```

## Configuration

### lambda_config.json

The configuration file must be placed in the same directory as `error_reporter.py` or in the project root. The error reporter will search for it automatically.

```json
{
  "lambda_function_url": "https://your-lambda-url.lambda-url.region.on.aws/",
  "app_name": "Your Application Name",
  "error_reporting_enabled": true,
  "timeout_seconds": 30
}
```

**Configuration Fields:**
- `lambda_function_url` (string, required): The AWS Lambda Function URL endpoint
- `app_name` (string, required): Name of your application (appears in email subject)
- `error_reporting_enabled` (boolean, optional): Enable/disable error reporting (default: false)
- `timeout_seconds` (integer, optional): HTTP request timeout (default: 30)

### Environment-Based Configuration

You can also override configuration using environment variables:

```python
import os
from error_reporter import report_error

# Override Lambda URL via environment variable
lambda_url = os.getenv('ERROR_REPORTING_LAMBDA_URL', '')
if lambda_url:
    # You can modify the config loading logic or pass directly
    pass
```

## Error Handling Best Practices

### 1. Don't Break Your App

The error reporter is designed to never break your application. It catches all exceptions internally and returns `False` if reporting fails.

```python
try:
    result = risky_operation()
except Exception as e:
    # Even if this fails, your app continues
    report_error_with_context(error=e, user_action="Risky operation")
    # Handle error for user
    handle_error(e)
```

### 2. Provide Meaningful Context

Include relevant information that helps debug the issue:

```python
report_error_with_context(
    error=e,
    user_action="Processing user registration",
    additional_context={
        "user_email": user.email,
        "registration_step": "email_verification",
        "user_agent": request.headers.get('User-Agent'),
        "timestamp": datetime.now().isoformat()
    }
)
```

### 3. Use Silent Mode for Expected Errors

Don't report expected errors that are part of normal operation:

```python
try:
    result = fetch_cached_data(key)
except CacheMiss:
    # This is expected, don't report
    result = fetch_from_database(key)
except Exception as e:
    # Unexpected error, report it
    report_error_with_context(
        error=e,
        user_action="Fetching cached data",
        additional_context={"cache_key": key}
    )
```

### 4. Report Configuration Errors

Report configuration issues that prevent the app from working:

```python
if not database_url:
    from error_reporter import report_error_with_context
    class ConfigurationError(Exception):
        pass
    report_error_with_context(
        error=ConfigurationError("Database URL not configured"),
        user_action="Starting application",
        additional_context={"error_type": "configuration_error"},
        silent=True  # Don't show to user, just log
    )
    raise ValueError("Database URL required")
```

## Email Notification Format

When an error is reported, you'll receive an email with:

**Subject:** `🚨 [App Name] Error - [Error Type]`

**Body includes:**
- Timestamp
- Error type and message
- File name, line number, and function name
- User action description
- System information (Python version, platform, etc.)
- Application context (custom data you provide)
- Full stack trace

## Troubleshooting

### Error Reporting Not Working

1. **Check Configuration:**
   - Verify `lambda_config.json` exists and has correct Lambda URL
   - Ensure `error_reporting_enabled` is `true`
   - Check that Lambda URL is accessible

2. **Check Network:**
   - Ensure your application can reach the Lambda Function URL
   - Check firewall/network restrictions
   - Verify timeout settings

3. **Check Lambda Function:**
   - Verify Lambda function is deployed and active
   - Check Lambda logs in AWS CloudWatch
   - Ensure SNS topic subscription is confirmed

4. **Silent Failures:**
   - Error reporting failures are silent by default
   - Set `silent=False` to see error messages in console
   - Check application logs for "Error reporting failed" messages

### Testing Error Reporting

Use the provided test script:

```bash
python test_lambda.py --url "https://your-lambda-url.lambda-url.region.on.aws/"
```

Or test programmatically:

```python
from error_reporter import report_error_with_context

# Test error reporting
try:
    raise ValueError("Test error")
except Exception as e:
    success = report_error_with_context(
        error=e,
        user_action="Testing error reporting",
        additional_context={"test": True}
    )
    if success:
        print("✅ Error reporting test successful!")
    else:
        print("❌ Error reporting test failed")
```

## Security Considerations

1. **Don't Include Sensitive Data:**
   - Never include passwords, API keys, or tokens in error reports
   - Sanitize user data before including in context
   - Consider what information is appropriate to log

2. **Lambda Function URL:**
   - The Lambda Function URL is public (auth-type: NONE)
   - This is intentional for easy integration
   - The Lambda validates payload structure before processing

3. **Rate Limiting:**
   - Consider implementing rate limiting in your application
   - The Lambda function has a 30-second timeout
   - SNS has message rate limits

## Support

For issues or questions about the error reporting system:
- Check AWS CloudWatch logs for Lambda function errors
- Verify SNS topic subscription is confirmed
- Review this documentation for integration examples

## License

This error reporting system is designed to be generic and reusable. The `error_reporter.py` module can be copied and used in any Python application.




