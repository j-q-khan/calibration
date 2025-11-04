"""
Script to convert the BTSC Forward Calibration User Manual from Markdown to PDF
"""

try:
    from markdown import markdown
    from weasyprint import HTML, CSS
    from weasyprint.text.fonts import FontConfiguration
except ImportError:
    print("Installing required packages...")
    import subprocess
    import sys
    subprocess.check_call([sys.executable, "-m", "pip", "install", "markdown", "weasyprint"])
    from markdown import markdown
    from weasyprint import HTML, CSS

def markdown_to_pdf(md_file, pdf_file):
    """Convert markdown file to PDF"""
    
    # Read markdown file
    with open(md_file, 'r', encoding='utf-8') as f:
        md_content = f.read()
    
    # Convert markdown to HTML
    html_content = markdown(md_content, extensions=['extra', 'tables', 'codehilite'])
    
    # Add CSS styling for better PDF formatting
    styled_html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <style>
            @page {{
                size: A4;
                margin: 2cm;
            }}
            body {{
                font-family: 'Arial', sans-serif;
                font-size: 11pt;
                line-height: 1.6;
                color: #333;
            }}
            h1 {{
                font-size: 24pt;
                color: #2c3e50;
                border-bottom: 3px solid #3498db;
                padding-bottom: 10px;
                margin-top: 30px;
                page-break-after: avoid;
            }}
            h2 {{
                font-size: 18pt;
                color: #34495e;
                border-bottom: 2px solid #ecf0f1;
                padding-bottom: 5px;
                margin-top: 25px;
                page-break-after: avoid;
            }}
            h3 {{
                font-size: 14pt;
                color: #555;
                margin-top: 20px;
                page-break-after: avoid;
            }}
            h4 {{
                font-size: 12pt;
                color: #666;
                margin-top: 15px;
                page-break-after: avoid;
            }}
            p {{
                margin-bottom: 10px;
                text-align: justify;
            }}
            ul, ol {{
                margin-bottom: 15px;
                padding-left: 30px;
            }}
            li {{
                margin-bottom: 5px;
            }}
            code {{
                background-color: #f4f4f4;
                padding: 2px 6px;
                border-radius: 3px;
                font-family: 'Courier New', monospace;
                font-size: 10pt;
            }}
            pre {{
                background-color: #f4f4f4;
                padding: 15px;
                border-radius: 5px;
                border-left: 4px solid #3498db;
                overflow-x: auto;
                page-break-inside: avoid;
            }}
            table {{
                width: 100%;
                border-collapse: collapse;
                margin: 15px 0;
                page-break-inside: avoid;
            }}
            th, td {{
                border: 1px solid #ddd;
                padding: 8px;
                text-align: left;
            }}
            th {{
                background-color: #3498db;
                color: white;
                font-weight: bold;
            }}
            tr:nth-child(even) {{
                background-color: #f9f9f9;
            }}
            blockquote {{
                border-left: 4px solid #3498db;
                margin: 15px 0;
                padding: 10px 20px;
                background-color: #ecf0f1;
                font-style: italic;
            }}
            .toc {{
                background-color: #f8f9fa;
                padding: 15px;
                border-radius: 5px;
                margin-bottom: 30px;
            }}
            .page-break {{
                page-break-before: always;
            }}
        </style>
    </head>
    <body>
        {html_content}
    </body>
    </html>
    """
    
    # Generate PDF
    HTML(string=styled_html).write_pdf(pdf_file)
    print(f"✓ PDF created successfully: {pdf_file}")

if __name__ == "__main__":
    md_file = "BTSC_Forward_Calibration_User_Manual.md"
    pdf_file = "BTSC_Forward_Calibration_User_Manual.pdf"
    
    try:
        markdown_to_pdf(md_file, pdf_file)
    except Exception as e:
        print(f"Error: {e}")
        print("\nAlternative: You can use online tools like:")
        print("1. https://www.markdowntopdf.com/")
        print("2. https://dillinger.io/ (export as PDF)")
        print("3. Use Pandoc: pandoc input.md -o output.pdf")

