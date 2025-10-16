#!/usr/bin/env python3
"""
Example usage of the SPSS Column Identifier
==========================================

This script demonstrates how to use the SPSS Column Identifier
to automatically detect BTSC and Device columns from SPSS files.
"""

from spss_column_identifier import SPSSColumnIdentifier
import json

def example_usage():
    """Demonstrate the SPSS Column Identifier functionality."""
    
    # Initialize the identifier
    print("🚀 Initializing SPSS Column Identifier...")
    identifier = SPSSColumnIdentifier()
    
    # Example file path (replace with your actual file)
    file_path = "C:/Users/jabran.khan/Downloads/Parallel_Confirmit.sav"
    
    try:
        # Method 1: Query for specific column types
        print("\n" + "="*50)
        print("🔍 METHOD 1: Query for specific columns")
        print("="*50)
        
        # Query for BTSC columns
        print("\n🎯 Searching for BTSC columns...")
        btsc_columns = identifier.query_columns(file_path, "BTSC columns", threshold=0.3)
        print(f"Found {len(btsc_columns)} BTSC columns: {btsc_columns}")
        
        # Query for Device columns
        print("\n📱 Searching for Device columns...")
        device_columns = identifier.query_columns(file_path, "Device columns", threshold=0.3)
        print(f"Found {len(device_columns)} Device columns: {device_columns}")
        
        # Method 2: Full analysis
        print("\n" + "="*50)
        print("🔍 METHOD 2: Full analysis")
        print("="*50)
        
        results = identifier.analyze_file(file_path, btsc_threshold=0.3, device_threshold=0.3)
        
        print(f"\n📊 Analysis Results:")
        print(f"  File: {results['file_path']}")
        print(f"  Total columns: {results['total_columns']}")
        print(f"  BTSC columns: {len(results['btsc_columns'])}")
        print(f"  Device columns: {len(results['device_columns'])}")
        
        if results['btsc_columns']:
            print(f"\n🎯 BTSC Columns:")
            for col in results['btsc_columns']:
                print(f"  • {col}")
        
        if results['device_columns']:
            print(f"\n📱 Device Columns:")
            for col in results['device_columns']:
                print(f"  • {col}")
        
        # Save results to JSON
        with open("analysis_results.json", "w") as f:
            json.dump(results, f, indent=2, default=str)
        print(f"\n💾 Results saved to: analysis_results.json")
        
        # Method 3: Interactive exploration
        print("\n" + "="*50)
        print("🔍 METHOD 3: Interactive exploration")
        print("="*50)
        
        # Show all columns with their details
        print(f"\n📋 All columns in the file:")
        for i, col in enumerate(results['column_details'], 1):
            print(f"  {i:2d}. {col['name']}")
            if col['label']:
                print(f"      Label: {col['label']}")
            if col['value_labels']:
                print(f"      Values: {list(col['value_labels'].items())[:3]}...")  # Show first 3
            print()
        
    except FileNotFoundError:
        print(f"❌ File not found: {file_path}")
        print("Please update the file_path variable with the correct path to your SPSS file.")
    except Exception as e:
        print(f"❌ Error: {e}")

def command_line_examples():
    """Show command-line usage examples."""
    
    print("\n" + "="*60)
    print("💻 COMMAND LINE USAGE EXAMPLES")
    print("="*60)
    
    examples = [
        {
            "description": "Query for BTSC columns",
            "command": "python spss_column_identifier.py --file data.sav --query 'BTSC columns'"
        },
        {
            "description": "Query for Device columns",
            "command": "python spss_column_identifier.py --file data.sav --query 'Device columns'"
        },
        {
            "description": "Full analysis with custom threshold",
            "command": "python spss_column_identifier.py --file data.sav --analyze --threshold 0.4"
        },
        {
            "description": "Save results to JSON file",
            "command": "python spss_column_identifier.py --file data.sav --analyze --output results.json"
        }
    ]
    
    for example in examples:
        print(f"\n📝 {example['description']}:")
        print(f"   {example['command']}")

if __name__ == "__main__":
    print("🎯 SPSS Column Identifier - Example Usage")
    print("="*50)
    
    # Show command line examples
    command_line_examples()
    
    # Run example (uncomment to test with actual file)
    example_usage()
    
    print("\n✨ To test with your own file:")
    print("   1. Update the file_path in example_usage()")
    print("   2. Uncomment the example_usage() call")
    print("   3. Run: python example_usage.py")

