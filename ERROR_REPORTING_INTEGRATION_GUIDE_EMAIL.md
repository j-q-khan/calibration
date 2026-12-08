# Universal Error Reporter - Integration Guide

## Quick Overview

The Universal Error Reporter is a reusable AWS Lambda-based error reporting system that sends error notifications via email. It's designed to be integrated into any Python application with minimal setup.

**Architecture:** Your App → Error Reporter Module → AWS Lambda → SNS → Email

## Lambda Function URL

```
https://nydzs27mlbzqqsxllslcvrfanu0qgwyl.lambda-url.us-east-1.on.aws/
```

## Quick Start (3 Steps)

### 1. Copy the Module

Copy `src/error_reporter.py` to your application directory.

### 2. Create Configuration

Create `lambda_config.json` in your project root:

```json
{
  "lambda_function_url": "https://nydzs27mlbzqqsxllslcvrfanu0qgwyl.lambda-url.us-east-1.on.aws/",
  "app_name": "Your Application Name",
  "error_reporting_enabled": true,
  "timeout_seconds": 30
}
```

### 3. Use in Your Code

```python
from error_reporter import report_error_with_context

try:
    # Your code here
    process_data()
except Exception as e:
    report_error_with_context(
        error=e,
        user_action="Processing user request",
        additional_context={"user_id": "12345"}
    )
    # Handle error for user
    raise
```

## API Reference

### `report_error_with_context()`

**Function:**
```python
report_error_with_context(
    error: Exception,
    user_action: str = "",
    additional_context: Optional[Dict[str, Any]] = None,
    silent: bool = False
) -> bool
```

**Parameters:**
- `error`: The exception that was raised
- `user_action`: Description of what the user was doing
- `additional_context`: Optional dict with extra context
- `silent`: If True, don't print to console (default: False)

**Returns:** True if successfully reported, False otherwise

## Integration Examples

### Web Application (Flask)

```python
from flask import Flask, request
from error_reporter import report_error_with_context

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
                "user_ip": request.remote_addr
            }
        )
        return {"success": False, "error": str(e)}, 500
```

### Background Job Processing

```python
from error_reporter import report_error_with_context

def process_job(job_id, job_data):
    try:
        result = complex_processing(job_data)
        return result
    except Exception as e:
        report_error_with_context(
            error=e,
            user_action=f"Processing background job {job_id}",
            additional_context={
                "job_id": job_id,
                "job_type": job_data.get("type")
            }
        )
        raise
```

### Data Processing Pipeline

```python
from error_reporter import report_error_with_context

def process_pipeline(data):
    steps = ["load", "validate", "transform", "save"]
    
    for step in steps:
        try:
            if step == "load":
                data = load_data()
            # ... other steps
        except Exception as e:
            report_error_with_context(
                error=e,
                user_action=f"Running data pipeline - {step} step",
                additional_context={
                    "pipeline_step": step,
                    "data_shape": data.shape if hasattr(data, 'shape') else "unknown"
                }
            )
            raise
```

## What Gets Sent

The error reporter automatically collects:
- Error type, message, and full stack trace
- File name, line number, and function name
- System info (Python version, platform, library versions)
- User action description
- Custom context you provide

**Email Subject Format:** `🚨 [App Name] Error - [Error Type]`

## Error Report Payload

The system automatically creates a payload with:
- Error details (type, message, stack trace)
- Location (file, line, function)
- Timestamp
- System information
- Application context (custom data)

## Configuration

The `lambda_config.json` file controls:
- **lambda_function_url**: AWS Lambda Function URL (required)
- **app_name**: Your application name (appears in email subject)
- **error_reporting_enabled**: Enable/disable reporting (default: false)
- **timeout_seconds**: HTTP timeout (default: 30)

## Best Practices

1. **Never breaks your app** - All errors in reporting are caught internally
2. **Provide meaningful context** - Include relevant data for debugging
3. **Use silent mode for expected errors** - Don't report expected exceptions
4. **Don't include sensitive data** - Sanitize passwords, tokens, API keys

## Dependencies

```bash
pip install requests
```

That's it! The `error_reporter.py` module only requires the `requests` library.

## Testing

Test error reporting with:

```python
from error_reporter import report_error_with_context

try:
    raise ValueError("Test error")
except Exception as e:
    success = report_error_with_context(
        error=e,
        user_action="Testing error reporting",
        additional_context={"test": True}
    )
    print("✅ Success!" if success else "❌ Failed")
```

Or use the provided test script:
```bash
python test_lambda.py --url "https://nydzs27mlbzqqsxllslcvrfanu0qgwyl.lambda-url.us-east-1.on.aws/"
```

## Troubleshooting

**Not receiving emails?**
1. Check `lambda_config.json` has correct URL and `error_reporting_enabled: true`
2. Verify SNS subscription is confirmed (check email for confirmation link)
3. Check AWS CloudWatch logs for Lambda function errors

**Silent failures?**
- Set `silent=False` to see error messages in console
- Check application logs for "Error reporting failed" messages

## Security Notes

- Lambda Function URL is public (auth-type: NONE) - this is intentional
- Don't include sensitive data (passwords, tokens) in error reports
- The Lambda validates payload structure before processing

## Support

For issues:
- Check AWS CloudWatch logs for Lambda function
- Verify SNS topic subscription is confirmed
- Review this guide for integration examples

---

**The error reporter is designed to be generic and reusable. Simply copy `error_reporter.py` to your application and configure it with your Lambda URL.**




