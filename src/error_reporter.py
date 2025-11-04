"""
Error reporting utility for BTSC Calibration Tool.
Sends error reports to AWS Lambda function for notification via SNS.
"""

import json
import requests
import traceback
import sys
import os
from datetime import datetime
from typing import Dict, Any, Optional
import streamlit as st

# Load configuration
def load_error_config():
    """Load error reporting configuration from lambda_config.json"""
    config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'lambda_config.json')
    try:
        with open(config_path, 'r') as f:
            config = json.load(f)
            return config
    except Exception:
        # Return default config if file doesn't exist
        return {
            "lambda_function_url": "",
            "app_name": "BTSC Calibration Tool",
            "error_reporting_enabled": False,
            "timeout_seconds": 30
        }

def get_system_info() -> Dict[str, str]:
    """Get system information for error reports"""
    try:
        import platform
        import streamlit as st
        
        return {
            "python_version": sys.version.split()[0],
            "platform": platform.platform(),
            "streamlit_version": st.__version__ if hasattr(st, '__version__') else "unknown"
        }
    except Exception:
        return {
            "python_version": "unknown",
            "platform": "unknown",
            "streamlit_version": "unknown"
        }

def get_app_context(config=None) -> Dict[str, Any]:
    """Get application context for error reports"""
    context = {
        "current_step": "Unknown",
        "session_id": id(st.session_state) if hasattr(st, 'session_state') else None
    }
    
    # Try to get current page from session state
    if hasattr(st, 'session_state') and 'current_page' in st.session_state:
        context["current_step"] = st.session_state.get('current_page', 'Unknown')
    
    # Get file information if available
    if config:
        try:
            if 'original_df' in config and not config['original_df'].empty:
                context["num_rows"] = len(config['original_df'])
                context["num_columns"] = len(config['original_df'].columns)
            
            if 'column_metadata' in config:
                btsc_count = sum(1 for info in config['column_metadata'].values() 
                               if info.get('usage') == 'Brand-to-Self (BTS) column(s)')
                context["btsc_columns_count"] = btsc_count
            
            if 'uploaded_file' in st.session_state:
                file = st.session_state['uploaded_file']
                if file:
                    size_mb = file.size / (1024 * 1024)
                    context["uploaded_file_size"] = f"{size_mb:.1f}MB"
                    context["uploaded_file_name"] = file.name
        except Exception:
            pass  # Silently fail if context gathering fails
    
    return context

def report_error(
    error: Exception,
    user_action: str = "",
    context: Optional[Dict[str, Any]] = None,
    config: Optional[Dict] = None,
    silent: bool = False
) -> bool:
    """
    Report an error to the Lambda function.
    
    Args:
        error: The exception that was raised
        user_action: Description of what the user was doing when the error occurred
        context: Additional context dictionary
        config: Application config dictionary (for getting app context)
        silent: If True, don't show error message to user (default: False)
    
    Returns:
        True if error was successfully reported, False otherwise
    """
    try:
        # Load error reporting configuration
        error_config = load_error_config()
        
        # Check if error reporting is enabled
        if not error_config.get('error_reporting_enabled', False):
            return False
        
        # Check if Lambda URL is configured
        lambda_url = error_config.get('lambda_function_url', '')
        if not lambda_url:
            return False
        
        # Get error information
        error_type = type(error).__name__
        error_message = str(error)
        stack_trace = traceback.format_exc()
        
        # Get file, line, and function from traceback
        tb = traceback.extract_tb(error.__traceback__)
        if tb:
            last_frame = tb[-1]
            file_name = os.path.basename(last_frame.filename)
            line_number = last_frame.lineno
            function_name = last_frame.name
        else:
            file_name = "unknown"
            line_number = 0
            function_name = "unknown"
        
        # Get system info
        system_info = get_system_info()
        
        # Get app context
        app_context = get_app_context(config)
        if context:
            app_context.update(context)
        
        # Build error payload
        payload = {
            "app_name": error_config.get('app_name', 'BTSC Calibration Tool'),
            "error_type": error_type,
            "error_message": error_message,
            "stack_trace": stack_trace,
            "timestamp": datetime.now().isoformat(),
            "file_name": file_name,
            "line_number": line_number,
            "function_name": function_name,
            "user_action": user_action or "Unknown action",
            "system_info": system_info,
            "context": app_context
        }
        
        # Send to Lambda function
        timeout = error_config.get('timeout_seconds', 30)
        response = requests.post(
            lambda_url,
            json=payload,
            headers={'Content-Type': 'application/json'},
            timeout=timeout
        )
        
        # Check response
        if response.status_code == 200:
            response_data = response.json()
            if response_data.get('success', False):
                return True
            else:
                if not silent:
                    print(f"Error reporting failed: {response_data.get('error', 'Unknown error')}")
                return False
        else:
            if not silent:
                print(f"Error reporting failed with status {response.status_code}")
            return False
            
    except Exception as e:
        # Don't let error reporting itself break the app
        if not silent:
            print(f"Failed to report error: {str(e)}")
        return False

def report_error_with_context(
    error: Exception,
    user_action: str = "",
    additional_context: Optional[Dict[str, Any]] = None,
    silent: bool = False
) -> bool:
    """
    Convenience wrapper that automatically gets config from session state.
    
    Args:
        error: The exception that was raised
        user_action: Description of what the user was doing when the error occurred
        additional_context: Additional context to include in the report
        silent: If True, don't show error message to user (default: False)
    
    Returns:
        True if error was successfully reported, False otherwise
    """
    try:
        # Try to get config from session state
        config = None
        if hasattr(st, 'session_state'):
            try:
                from calibrate_utils import get_config
                config = get_config()
            except Exception:
                pass  # Config might not be available
        
        # Merge additional context
        context = additional_context or {}
        
        return report_error(
            error=error,
            user_action=user_action,
            context=context,
            config=config,
            silent=silent
        )
    except Exception:
        # Fallback to basic reporting
        return report_error(
            error=error,
            user_action=user_action,
            context=additional_context or {},
            config=None,
            silent=silent
        )

