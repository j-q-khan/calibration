import json
import boto3
import traceback
from datetime import datetime
from typing import Dict, Any, Optional

def lambda_handler(event, context):
    """
    AWS Lambda function to handle error reports from Streamlit app.
    
    Expected payload structure:
    {
        "app_name": "BTSC Calibration Tool",
        "error_type": "KeyError",
        "error_message": "Column not found",
        "stack_trace": "full traceback",
        "timestamp": "2025-10-28T16:32:44",
        "file_name": "calibrate_with_autodetect.py",
        "line_number": 1155,
        "function_name": "step2_mobile_page",
        "user_action": "Navigating to Step 2",
        "system_info": {
            "python_version": "3.11.5",
            "platform": "Windows-10",
            "streamlit_version": "1.x.x"
        },
        "context": {
            "uploaded_file_size": "5.2MB",
            "num_columns": 14354,
            "num_rows": 3344,
            "btsc_columns_count": 12
        }
    }
    """
    
    # Handle CORS preflight requests
    if event.get('requestContext', {}).get('http', {}).get('method') == 'OPTIONS' or \
       event.get('httpMethod') == 'OPTIONS':
        return handle_options_request()
    
    try:
        # Parse the request body
        if isinstance(event.get('body'), str):
            payload = json.loads(event['body'])
        else:
            payload = event.get('body', {})
        
        # Validate required fields
        required_fields = ['app_name', 'error_type', 'error_message', 'timestamp']
        missing_fields = [field for field in required_fields if field not in payload]
        
        if missing_fields:
            return {
                'statusCode': 400,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*',
                    'Access-Control-Allow-Methods': 'POST, OPTIONS',
                    'Access-Control-Allow-Headers': 'Content-Type'
                },
                'body': json.dumps({
                    'error': 'Missing required fields',
                    'missing_fields': missing_fields
                })
            }
        
        # Get SNS topic ARN from environment variable
        import os
        sns_topic_arn = os.environ.get('SNS_TOPIC_ARN')
        
        if not sns_topic_arn:
            # Fallback: construct ARN from function ARN
            sns_topic_arn = f"arn:aws:sns:{context.invoked_function_arn.split(':')[3]}:{context.invoked_function_arn.split(':')[4]}:btsc-error-notifications"
        
        # Create SNS client
        sns_client = boto3.client('sns')
        
        # Format the error message for email
        email_subject = f"🚨 {payload['app_name']} Error - {payload['error_type']}"
        
        email_body = format_error_email(payload)
        
        # Publish to SNS
        response = sns_client.publish(
            TopicArn=sns_topic_arn,
            Subject=email_subject,
            Message=email_body,
            MessageAttributes={
                'error_type': {
                    'DataType': 'String',
                    'StringValue': payload['error_type']
                },
                'app_name': {
                    'DataType': 'String',
                    'StringValue': payload['app_name']
                },
                'severity': {
                    'DataType': 'String',
                    'StringValue': 'HIGH'
                }
            }
        )
        
        return {
            'statusCode': 200,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*',
                'Access-Control-Allow-Methods': 'POST, OPTIONS',
                'Access-Control-Allow-Headers': 'Content-Type'
            },
            'body': json.dumps({
                'success': True,
                'message_id': response['MessageId'],
                'message': 'Error report sent successfully'
            })
        }
        
    except Exception as e:
        print(f"Error in lambda_handler: {str(e)}")
        print(f"Traceback: {traceback.format_exc()}")
        
        return {
            'statusCode': 500,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*',
                'Access-Control-Allow-Methods': 'POST, OPTIONS',
                'Access-Control-Allow-Headers': 'Content-Type'
            },
            'body': json.dumps({
                'success': False,
                'error': 'Internal server error',
                'details': str(e)
            })
        }

def format_error_email(payload: Dict[str, Any]) -> str:
    """Format the error information into a readable email body."""
    
    # Basic error info
    email_lines = [
        f"🚨 ERROR REPORT - {payload['app_name']}",
        "=" * 50,
        "",
        f"⏰ Timestamp: {payload['timestamp']}",
        f"🔍 Error Type: {payload['error_type']}",
        f"📝 Error Message: {payload['error_message']}",
        ""
    ]
    
    # File and function info
    if 'file_name' in payload:
        email_lines.append(f"📁 File: {payload['file_name']}")
    if 'line_number' in payload:
        email_lines.append(f"📍 Line: {payload['line_number']}")
    if 'function_name' in payload:
        email_lines.append(f"🔧 Function: {payload['function_name']}")
    if 'user_action' in payload:
        email_lines.append(f"👤 User Action: {payload['user_action']}")
    
    email_lines.append("")
    
    # System information
    if 'system_info' in payload and payload['system_info']:
        email_lines.extend([
            "💻 SYSTEM INFORMATION",
            "-" * 25
        ])
        for key, value in payload['system_info'].items():
            email_lines.append(f"  {key}: {value}")
        email_lines.append("")
    
    # Context information
    if 'context' in payload and payload['context']:
        email_lines.extend([
            "📊 APPLICATION CONTEXT",
            "-" * 25
        ])
        for key, value in payload['context'].items():
            email_lines.append(f"  {key}: {value}")
        email_lines.append("")
    
    # Stack trace
    if 'stack_trace' in payload and payload['stack_trace']:
        email_lines.extend([
            "🔍 STACK TRACE",
            "-" * 15
        ])
        # Truncate very long stack traces
        stack_trace = payload['stack_trace']
        if len(stack_trace) > 2000:
            stack_trace = stack_trace[:2000] + "\n... (truncated)"
        email_lines.append(stack_trace)
        email_lines.append("")
    
    # Footer
    email_lines.extend([
        "=" * 50,
        "This error was automatically reported by the BTSC Calibration Tool.",
        "Please investigate and fix the issue as soon as possible.",
        ""
    ])
    
    return "\n".join(email_lines)

def handle_options_request():
    """Handle CORS preflight requests."""
    return {
        'statusCode': 200,
        'headers': {
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Methods': 'POST, OPTIONS',
            'Access-Control-Allow-Headers': 'Content-Type'
        },
        'body': ''
    }
