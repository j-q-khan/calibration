#!/usr/bin/env python3
"""
Test script for BTSC Error Reporting Lambda function.
This script sends a test error report to the Lambda function and verifies the response.
"""

import requests
import json
import argparse
import sys
from datetime import datetime
import traceback

def create_test_payload():
    """Create a test error payload that mimics a real error from the Streamlit app."""
    
    # Simulate the KeyError from the terminal logs
    test_stack_trace = '''Traceback (most recent call last):
  File "C:\\Users\\jabran.khan\\OneDrive - Toluna Office 365\\Documents\\Repos\\forward_calibration_of_btsc\\Forward_calibration_of_btsc\\src\\calibrate_with_autodetect.py", line 1675, in <module>
    main()
  File "C:\\Users\\jabran.khan\\OneDrive - Toluna Office 365\\Documents\\Repos\\forward_calibration_of_btsc\\Forward_calibration_of_btsc\\src\\calibrate_with_autodetect.py", line 333, in main
    step2_mobile_page()
  File "C:\\Users\\jabran.khan\\OneDrive - Toluna Office 365\\Documents\\Repos\\forward_calibration_of_btsc\\Forward_calibration_of_btsc\\src\\calibrate_with_autodetect.py", line 1155, in step2_mobile_page
    config['original_df'], config['meta'] = add_column_to_spss_meta(
                                            ^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\\Users\\jabran.khan\\OneDrive - Toluna Office 365\\Documents\\Repos\\forward_calibration_of_btsc\\Forward_calibration_of_btsc\\src\\btsc_forward_calibration.py", line 39, in add_column_to_spss_meta
    return align_data_meta(data, meta)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\\Users\\jabran.khan\\OneDrive - Toluna Office 365\\Documents\\Repos\\forward_calibration_of_btsc\\Forward_calibration_of_btsc\\src\\btsc_forward_calibration.py", line 15, in align_data_meta
    return data[list(meta.column_names_to_labels.keys())], meta
           ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\\Users\\jabran.khan\\AppData\\Local\\anaconda3\\envs\\calibrate\\Lib\\site-packages\\pandas\\core\\frame.py", line 4119, in __getitem__
    indexer = self.columns._get_indexer_strict(key, "columns")[1]
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\\Users\\jabran.khan\\AppData\\Local\\anaconda3\\envs\\calibrate\\Lib\\site-packages\\pandas\\core\\indexes\\base.py", line 6212, in _get_indexer_strict
    self._raise_if_missing(keyarr, indexer, axis_name)
  File "C:\\Users\\jabran.khan\\AppData\\Local\\anaconda3\\envs\\calibrate\\Lib\\site-packages\\pandas\\core\\indexes\\base.py", line 6264, in _raise_if_missing
    raise KeyError(f"{not_found} not in index")
KeyError: "['q40_1_1_calibrated', 'q40_1_2_calibrated', 'q40_1_3_calibrated', 'q40_1_4_calibrated', 'q40_1_5_calibrated', 'q40_1_6_calibrated', 'q40_1_7_calibrated', 'q40_1_8_calibrated', 'q50_1_1_calibrated', 'q50_1_2_calibrated', 'q50_1_3_calibrated', 'q50_1_4_calibrated'] not in index"'''
    
    return {
        "app_name": "BTSC Calibration Tool",
        "error_type": "KeyError",
        "error_message": "['q40_1_1_calibrated', 'q40_1_2_calibrated', 'q40_1_3_calibrated', 'q40_1_4_calibrated', 'q40_1_5_calibrated', 'q40_1_6_calibrated', 'q40_1_7_calibrated', 'q40_1_8_calibrated', 'q50_1_1_calibrated', 'q50_1_2_calibrated', 'q50_1_3_calibrated', 'q50_1_4_calibrated'] not in index",
        "stack_trace": test_stack_trace,
        "timestamp": datetime.now().isoformat(),
        "file_name": "calibrate_with_autodetect.py",
        "line_number": 1155,
        "function_name": "step2_mobile_page",
        "user_action": "Navigating to Step 2: Select Mobile Records",
        "system_info": {
            "python_version": "3.11.5",
            "platform": "Windows-10-10.0.26100",
            "streamlit_version": "1.28.0",
            "pandas_version": "2.0.3",
            "numpy_version": "1.24.3"
        },
        "context": {
            "uploaded_file_size": "5.2MB",
            "num_columns": 14354,
            "num_rows": 3344,
            "btsc_columns_count": 12,
            "device_columns_count": 1,
            "current_step": "Step 2: Select Mobile Records",
            "config_file": "C:\\skunkworks\\Calibrate\\p510385235386_kaushik\\config.json",
            "session_id": "test_session_12345"
        }
    }

def test_lambda_function(function_url, test_payload):
    """Test the Lambda function with the provided payload."""
    
    print(f"🧪 Testing Lambda function at: {function_url}")
    print(f"📤 Sending test error report...")
    print()
    
    try:
        # Send POST request to Lambda function
        response = requests.post(
            function_url,
            json=test_payload,
            headers={
                'Content-Type': 'application/json'
            },
            timeout=30
        )
        
        print(f"📊 Response Status Code: {response.status_code}")
        print(f"📊 Response Headers: {dict(response.headers)}")
        print()
        
        # Parse response
        try:
            response_data = response.json()
            print(f"📋 Response Body:")
            print(json.dumps(response_data, indent=2))
        except json.JSONDecodeError:
            print(f"📋 Response Body (raw): {response.text}")
        
        print()
        
        # Check if successful
        if response.status_code == 200:
            print("✅ SUCCESS: Lambda function executed successfully!")
            if 'success' in response_data and response_data['success']:
                print("✅ Error report was sent to SNS topic")
                print("📧 Check your email for the error notification")
            else:
                print("⚠️  Lambda executed but error report may not have been sent")
        else:
            print(f"❌ FAILED: Lambda function returned error status {response.status_code}")
            return False
            
    except requests.exceptions.Timeout:
        print("❌ FAILED: Request timed out (30 seconds)")
        return False
    except requests.exceptions.ConnectionError:
        print("❌ FAILED: Could not connect to Lambda function URL")
        print("💡 Make sure the URL is correct and the Lambda function is deployed")
        return False
    except Exception as e:
        print(f"❌ FAILED: Unexpected error: {str(e)}")
        print(f"🔍 Traceback: {traceback.format_exc()}")
        return False
    
    return True

def main():
    parser = argparse.ArgumentParser(description='Test BTSC Error Reporting Lambda function')
    parser.add_argument('--url', required=True, help='Lambda Function URL')
    parser.add_argument('--verbose', '-v', action='store_true', help='Enable verbose output')
    
    args = parser.parse_args()
    
    print("🚀 BTSC Error Reporting Lambda Test")
    print("=" * 50)
    print()
    
    # Create test payload
    test_payload = create_test_payload()
    
    if args.verbose:
        print("📋 Test Payload:")
        print(json.dumps(test_payload, indent=2))
        print()
    
    # Test the Lambda function
    success = test_lambda_function(args.url, test_payload)
    
    print()
    if success:
        print("🎉 Test completed successfully!")
        print("📧 Check your email for the error notification")
        print("💡 If you don't receive an email, check your spam folder and confirm the SNS subscription")
    else:
        print("💥 Test failed!")
        print("🔧 Please check the Lambda function configuration and try again")
        sys.exit(1)

if __name__ == "__main__":
    main()





