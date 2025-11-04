# Converting User Manual to PDF

The user manual has been created in Markdown format: `BTSC_Forward_Calibration_User_Manual.md`

## Option 1: Using Online Tools (Easiest)

1. **Markdown to PDF** (https://www.markdowntopdf.com/)
   - Upload `BTSC_Forward_Calibration_User_Manual.md`
   - Click "Convert"
   - Download the PDF

2. **Dillinger** (https://dillinger.io/)
   - Open the markdown file
   - Click "Export as" → "Styled HTML"
   - Open the HTML in a browser
   - Print to PDF (Ctrl+P → Save as PDF)

## Option 2: Using Pandoc (Recommended for Best Quality)

If you have Pandoc installed:

```bash
pandoc BTSC_Forward_Calibration_User_Manual.md -o BTSC_Forward_Calibration_User_Manual.pdf --pdf-engine=xelatex
```

Or with wkhtmltopdf:

```bash
pandoc BTSC_Forward_Calibration_User_Manual.md -o BTSC_Forward_Calibration_User_Manual.pdf
```

## Option 3: Using VS Code

1. Install the "Markdown PDF" extension in VS Code
2. Open `BTSC_Forward_Calibration_User_Manual.md`
3. Right-click → "Markdown PDF: Export (pdf)"

## Option 4: Using Chrome/Edge Browser

1. Install a Markdown preview extension or use online preview
2. View the markdown as HTML
3. Print the page (Ctrl+P)
4. Select "Save as PDF" as the destination

## Recommended

**For best results, use Option 1 (Markdown to PDF website) or Option 2 (Pandoc).**

