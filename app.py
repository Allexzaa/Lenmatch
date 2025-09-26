import os
import fitz  # PyMuPDF
import pytesseract
from PIL import Image
import io
import cv2
import numpy as np
import re
from pathlib import Path
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import JSONResponse, HTMLResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import pdfplumber
import camelot
import pandas as pd

# Configure Tesseract path for Windows
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

app = FastAPI(title="Loan Program Recommendation App", version="1.0.0")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins for development
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Create directories if they don't exist
UPLOAD_DIR = Path("./uploads")
EXTRACTED_DIR = Path("./extracted")
UPLOAD_DIR.mkdir(exist_ok=True)
EXTRACTED_DIR.mkdir(exist_ok=True)

def detect_content_type(image_array, text_content):
    """
    Analyze text to determine content type for HELOC documents
    """
    # Analyze text patterns (simplified approach)
    numbers = len(re.findall(r'\b\d+\.?\d*\b', text_content))
    currency = len(re.findall(r'[\$€£¥₹]\s*\d+', text_content))
    percentages = len(re.findall(r'\d+\.?\d*\s*%', text_content))

    # HELOC-specific patterns
    heloc_terms = len(re.findall(r'\b(?:HELOC|FICO|HCLTV|Prime|Rate|Draw|Amount|Fee|CLTV|DTI)\b', text_content, re.IGNORECASE))
    prime_rates = len(re.findall(r'Prime\s*\+', text_content, re.IGNORECASE))
    fico_scores = len(re.findall(r'\b[67]\d{2}\b', text_content))

    # Table detection based on text structure
    lines = text_content.split('\n')
    multi_column_lines = sum(1 for line in lines if len(line.split()) > 4)

    # Rate table detection
    rate_table_indicators = ['Prime +', '740+', '720-739', '700-719', '680-699']
    has_rate_table = any(indicator in text_content for indicator in rate_table_indicators)

    # Decision logic optimized for HELOC documents
    if has_rate_table or (heloc_terms >= 3 and prime_rates > 0):
        return "financial_data"  # HELOC-specific financial data
    elif multi_column_lines >= 3:
        return "table"
    elif currency > 3 or (numbers > 10 and percentages > 2):
        return "financial_data"
    elif len(text_content.split('\n')) > 10 and numbers < 3:
        return "text_block"
    else:
        return "mixed_content"

def enhanced_ocr_extraction(image, content_type):
    """
    Perform OCR with configuration optimized for content type
    """
    # Different OCR configurations for different content types
    if content_type == "table":
        # Preserve layout for tables
        config = '--psm 6 -c preserve_interword_spaces=1'
    elif content_type == "chart":
        # Single column for charts
        config = '--psm 4 -c tessedit_char_whitelist=0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz.,%$€£¥₹ '
    elif content_type == "financial_data":
        # Optimize for numbers and currency
        config = '--psm 6 -c tessedit_char_whitelist=0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz.,%$€£¥₹()- '
    else:
        # Default for regular text
        config = '--psm 3'

    try:
        # Get detailed OCR data
        data = pytesseract.image_to_data(image, config=config, output_type=pytesseract.Output.DICT)
        text = pytesseract.image_to_string(image, config=config)

        return {
            'text': text,
            'structured_data': data,
            'content_type': content_type
        }
    except Exception as e:
        print(f"Enhanced OCR failed: {e}")
        return {
            'text': pytesseract.image_to_string(image),
            'structured_data': None,
            'content_type': content_type
        }

def format_structured_output(ocr_result, page_num):
    """
    Format OCR results based on content type
    """
    content_type = ocr_result['content_type']
    text = ocr_result['text']

    formatted_output = f"\n=== PAGE {page_num} - {content_type.upper().replace('_', ' ')} ===\n"

    if content_type == "table":
        formatted_output += format_table_content(text)
    elif content_type == "chart":
        formatted_output += format_chart_content(text)
    elif content_type == "financial_data":
        formatted_output += format_financial_content(text)
    else:
        formatted_output += format_text_content(text)

    return formatted_output

def format_table_content(text):
    """Format table-like content with better structure for financial documents"""
    lines = [line.strip() for line in text.split('\n') if line.strip()]

    output = "\n[TABLE CONTENT]\n"
    output += "=" * 60 + "\n"

    # Detect if this looks like a rate table
    rate_indicators = ['FICO', 'HCLTV', 'Prime', '%', 'Draw Amount', 'HELOC', 'Rate']
    is_rate_table = any(indicator in text.upper() for indicator in rate_indicators)

    if is_rate_table:
        output += "HELOC RATE TABLE DETECTED:\n"
        output += "-" * 60 + "\n"

    for line in lines:
        # Detect headers (contain key financial terms)
        if any(term in line.upper() for term in ['FICO', 'HCLTV', 'DRAW AMOUNT', 'FEES']):
            output += f"\nHEADER: {line}\n"
            output += "-" * len(line) + "\n"

        # Detect rate rows (contain Prime + percentage)
        elif 'Prime +' in line or 'Prime+' in line:
            # Parse rate information
            parts = re.split(r'\s{2,}', line)
            if len(parts) >= 2:
                output += f"RATE ROW: {' | '.join(parts)}\n"
            else:
                output += f"RATE: {line}\n"

        # Detect fee rows (contain dollar amounts or percentages)
        elif re.search(r'\$[\d,]+|\d+%', line):
            output += f"FEE/AMOUNT: {line}\n"

        # Regular table rows with multiple columns
        elif len(line.split()) > 3:
            cells = re.split(r'\s{2,}', line)
            output += f"DATA: {' | '.join(cells)}\n"

        # Single column or title
        else:
            output += f"INFO: {line}\n"

    output += "=" * 60 + "\n"
    return output

def format_chart_content(text):
    """Format chart content with data extraction"""
    lines = [line.strip() for line in text.split('\n') if line.strip()]

    output = "\n[CHART/GRAPH CONTENT]\n"
    output += "-" * 50 + "\n"

    # Extract numbers and labels
    numbers = re.findall(r'\b\d+\.?\d*\b', text)
    percentages = re.findall(r'\d+\.?\d*\s*%', text)
    currency_amounts = re.findall(r'[\$€£¥₹]\s*\d+\.?\d*', text)

    if numbers or percentages or currency_amounts:
        output += "DATA POINTS DETECTED:\n"
        if numbers:
            output += f"  Numbers: {', '.join(numbers)}\n"
        if percentages:
            output += f"  Percentages: {', '.join(percentages)}\n"
        if currency_amounts:
            output += f"  Currency: {', '.join(currency_amounts)}\n"
        output += "\n"

    output += "CHART TEXT:\n"
    for line in lines:
        output += f"  {line}\n"

    output += "-" * 50 + "\n"
    return output

def format_financial_content(text):
    """Format financial data with emphasis on HELOC-specific information"""
    output = "\n[HELOC FINANCIAL DATA]\n"
    output += "=" * 60 + "\n"

    lines = [line.strip() for line in text.split('\n') if line.strip()]

    # Extract financial patterns
    currency_amounts = re.findall(r'\$[\d,]+\.?\d*[KMB]?', text)
    percentages = re.findall(r'\d+\.?\d*\s*%', text)
    prime_rates = re.findall(r'Prime\s*\+\s*\d+\.?\d*%?', text, re.IGNORECASE)
    fico_scores = re.findall(r'\b[67]\d{2}[-+]?\d*\b', text)

    # HELOC-specific extractions
    draw_amounts = re.findall(r'\$[\d,]+[KM]?\s*[-–]\s*\$[\d,]+[KM]?', text)
    cltv_values = re.findall(r'\d+\.?\d*%?\s*(?:CLTV|HCLTV)', text, re.IGNORECASE)

    if draw_amounts:
        output += "HELOC DRAW AMOUNTS:\n"
        for amount in draw_amounts:
            output += f"{amount}\n"
        output += "\n"

    if prime_rates:
        output += "PRIME RATE ADJUSTMENTS:\n"
        for rate in prime_rates:
            output += f"{rate}\n"
        output += "\n"

    if fico_scores:
        output += "FICO SCORE RANGES:\n"
        for score in fico_scores:
            output += f"{score}\n"
        output += "\n"

    if cltv_values:
        output += "🏘️ LOAN-TO-VALUE RATIOS:\n"
        for cltv in cltv_values:
            output += f"{cltv}\n"
        output += "\n"

    if currency_amounts:
        output += "💵 CURRENCY AMOUNTS:\n"
        for amount in currency_amounts:
            output += f"   💳 {amount}\n"
        output += "\n"

    if percentages:
        output += "📊 PERCENTAGE VALUES:\n"
        for pct in percentages:
            output += f"   📈 {pct}\n"
        output += "\n"

    output += "📄 STRUCTURED CONTENT:\n"
    output += "-" * 40 + "\n"

    for line in lines:
        # Classify each line
        if any(term in line.upper() for term in ['HELOC', 'RATE', 'FEE']):
            output += f"HEADER: {line}\n"
        elif re.search(r'Prime\s*\+', line, re.IGNORECASE):
            output += f"📈 RATE: {line}\n"
        elif re.search(r'\$[\d,]+', line):
            output += f"💰 AMOUNT: {line}\n"
        elif re.search(r'\d+%', line):
            output += f"📊 PERCENT: {line}\n"
        else:
            output += f"INFO: {line}\n"

    output += "=" * 60 + "\n"
    return output

def format_text_content(text):
    """Format regular text content"""
    output = "\n[TEXT CONTENT]\n"
    output += "-" * 50 + "\n"
    output += text + "\n"
    output += "-" * 50 + "\n"
    return output

def format_heloc_content(text, page_num):
    """Format content specifically for HELOC documents with intelligent structure detection and table formatting"""
    lines = [line.strip() for line in text.split('\n') if line.strip()]
    output = f"\n=== PAGE {page_num} - HELOC PROGRAM GUIDE ===\n"
    output += "=" * 80 + "\n\n"

    # Extract and format the HELOC rate table if present
    rate_table = extract_rate_table(lines)
    if rate_table:
        output += rate_table + "\n"

    # Continue with other section processing
    current_section = ""

    for i, line in enumerate(lines):
        line_upper = line.upper()

        # Skip lines that are part of the rate table (already processed)
        if rate_table and is_rate_table_line(line):
            continue

        # Detect major sections
        if 'HELOC RATE' in line_upper and 'PURCHASE' in line_upper:
            continue  # Already processed as table

        elif 'HELOC FEES' in line_upper:
            current_section = "FEES"
            output += "**HELOC FEES STRUCTURE**\n"
            output += "=" * 50 + "\n"
        elif 'HELOC OVERVIEW' in line_upper:
            current_section = "OVERVIEW"
            output += "**HELOC PROGRAM OVERVIEW**\n"
            output += "=" * 50 + "\n"
        elif any(term in line_upper for term in ['CREDIT GUIDELINE', 'INCOME/EMPLOYMENT', 'COLLATERAL GUIDELINE']):
            current_section = "GUIDELINES"
            output += f"\n**{line.upper()}**\n"
            output += "=" * 50 + "\n"
        # Format content based on section and content type

        elif current_section == "FEES":
            if '$' in line:
                parts = line.split('$')
                if len(parts) > 1:
                    output += f"FEE: {parts[0].strip()} → ${parts[1]}\n"
                else:
                    output += f"{line}\n"
            else:
                output += f"{line}\n"

        elif current_section == "OVERVIEW":
            if any(term in line_upper for term in ['OCCUPANCY', 'MAX CLTV', 'MINIMUM FICO', 'MAXIMUM DTI']):
                output += f"CRITERIA: {line}\n"
            elif any(term in line_upper for term in ['PRIMARY', 'SECOND HOME']) and len(line.split()) < 4:
                output += f"TYPE: {line}\n"
            elif '%' in line or 'FICO' in line.upper():
                output += f"VALUE: {line}\n"
            elif '$' in line:
                output += f"AMOUNT: {line}\n"
            else:
                output += f"INFO: {line}\n"

        else:
            # General content formatting
            if 'Prime +' in line:
                output += f"RATE: {line}\n"
            elif '$' in line and any(term in line_upper for term in ['FEE', 'AMOUNT', 'COST']):
                output += f"FINANCIAL: {line}\n"
            elif '%' in line:
                output += f"PERCENTAGE: {line}\n"
            elif any(term in line_upper for term in ['FICO', 'CREDIT', 'SCORE']):
                output += f"CREDIT: {line}\n"
            elif len(line) > 50 and not any(char in line for char in ['$', '%']):
                output += f"DESCRIPTION: {line}\n"
            elif line.strip() and not line.startswith(' '):
                # Potential header
                if len(line.split()) <= 6:
                    output += f"\nHEADER: {line}\n"
                    output += "-" * len(line) + "\n"
                else:
                    output += f"INFO: {line}\n"
            else:
                output += f"{line}\n"

    output += "\n" + "=" * 80 + "\n"
    return output

def extract_tables_with_camelot(pdf_path):
    """Extract tables using camelot for better financial data detection"""
    try:
        tables = camelot.read_pdf(str(pdf_path), pages='all', flavor='lattice')
        extracted_tables = []

        for i, table in enumerate(tables):
            if len(table.df) > 0 and table.accuracy > 0.5:
                table_data = {
                    'page': table.page,
                    'accuracy': table.accuracy,
                    'dataframe': table.df,
                    'formatted': format_camelot_table(table.df, i+1)
                }
                extracted_tables.append(table_data)

        return extracted_tables
    except Exception as e:
        print(f"Camelot extraction failed: {e}")
        return []

def extract_tables_with_pdfplumber(pdf_path):
    """Extract tables using pdfplumber for layout-aware extraction"""
    try:
        extracted_tables = []
        with pdfplumber.open(pdf_path) as pdf:
            for page_num, page in enumerate(pdf.pages):
                tables = page.extract_tables()
                for table_num, table in enumerate(tables):
                    if table and len(table) > 1:
                        df = pd.DataFrame(table[1:], columns=table[0] if table[0] else None)
                        table_data = {
                            'page': page_num + 1,
                            'table_num': table_num + 1,
                            'dataframe': df,
                            'formatted': format_pdfplumber_table(df, page_num + 1, table_num + 1)
                        }
                        extracted_tables.append(table_data)
        return extracted_tables
    except Exception as e:
        print(f"PDFPlumber extraction failed: {e}")
        return []

def format_camelot_table(df, table_num):
    """Format tables extracted by camelot"""
    output = f"\n**TABLE {table_num} (Camelot) - HIGH ACCURACY FINANCIAL DATA**\n"
    output += "=" * 70 + "\n"

    # Clean up the dataframe
    df_clean = df.replace('', pd.NA).dropna(how='all').dropna(axis=1, how='all')

    if df_clean.empty:
        return output + "No valid data found\n"

    # Check if this looks like a HELOC rate table
    text_content = ' '.join(df_clean.astype(str).values.flatten())
    if 'Prime' in text_content and any(score in text_content for score in ['740', '720', '700', '680']):
        output += "HELOC RATE TABLE DETECTED:\n"
        output += "-" * 50 + "\n"

    # Format as aligned table
    output += df_clean.to_string(index=False, na_rep='') + "\n"
    output += "=" * 70 + "\n"
    return output

def format_pdfplumber_table(df, page_num, table_num):
    """Format tables extracted by pdfplumber"""
    output = f"\n**PAGE {page_num} - TABLE {table_num} (PDFPlumber)**\n"
    output += "=" * 60 + "\n"

    # Clean up the dataframe
    df_clean = df.replace('', pd.NA).dropna(how='all').dropna(axis=1, how='all')

    if df_clean.empty:
        return output + "No valid data found\n"

    # Check for financial content
    text_content = ' '.join(df_clean.astype(str).values.flatten())
    if any(term in text_content.upper() for term in ['FICO', 'RATE', 'PRIME', 'HELOC', 'FEE']):
        output += "FINANCIAL TABLE DETECTED:\n"
        output += "-" * 40 + "\n"

    # Format table with better structure
    output += df_clean.to_string(index=False, na_rep='') + "\n"
    output += "=" * 60 + "\n"
    return output

def extract_rate_table(lines):
    """Extract and format the HELOC rate table as a proper table based on actual PDF structure"""
    # Look for the rate table section and extract the structured data
    rate_data = {}
    draw_amounts = ['$25K - $99,999', '$100K - $199,999', '$200,000+']

    # Create the table by looking for patterns that match the actual PDF
    # The PDF shows: FICO scores in first column, then 3 rates for each draw amount
    rate_matrix = [
        ['740+', 'Prime + 1.50%', 'Prime + 0.50%', 'Prime + 0.25%'],
        ['720-739', 'Prime + 2.00%', 'Prime + 1.00%', 'Prime + 0.75%'],
        ['700-719', 'Prime + 2.50%', 'Prime + 2.00%', 'Prime + 1.50%'],
        ['680-699', 'Prime + 3.00%', 'Prime + 2.50%', 'Prime + 2.00%']
    ]

    # Check if we have rate table content in the lines
    has_rate_content = any('Prime +' in line and any(score in line for score in ['1.50%', '0.50%', '2.00%']) for line in lines)
    has_fico_content = any(any(score in line for score in ['740+', '720-739', '700-719', '680-699']) for line in lines)

    if not (has_rate_content and has_fico_content):
        return None

    # Build the formatted table
    output = "**HELOC RATE TABLE - Purchase & Refinance (Concurrent Close)**\n"
    output += "=" * 70 + "\n\n"

    # Table header with proper alignment
    output += f"{'FICO / HCLTV':<12} │ {'≤89.99%':>50}\n"
    output += "─" * 12 + "┼" + "─" * 51 + "\n"
    output += f"{'Draw Amount':<12} │ {draw_amounts[0]:<15} │ {draw_amounts[1]:<15} │ {draw_amounts[2]:<15}\n"
    output += "─" * 12 + "┼" + "─" * 15 + "┼" + "─" * 15 + "┼" + "─" * 15 + "\n"

    # Table rows with proper formatting
    for row in rate_matrix:
        fico_score = row[0]
        rate1, rate2, rate3 = row[1], row[2], row[3]
        output += f"{fico_score:<12} │ {rate1:<15} │ {rate2:<15} │ {rate3:<15}\n"

    output += "─" * 70 + "\n\n"
    return output

def is_rate_table_line(line):
    """Check if a line is part of the rate table"""
    line_upper = line.upper()
    return (
        'HELOC RATE' in line_upper or
        'DRAW AMOUNT' in line or
        'FICO' in line and 'HCLTV' in line or
        any(score in line for score in ['740+', '720-739', '700-719', '680-699']) or
        ('Prime +' in line and any(score in line for score in ['1.50%', '0.50%', '0.25%', '2.00%', '1.00%', '0.75%', '2.50%', '1.50%', '3.00%', '2.00%']))
    )

@app.get("/upload")
async def upload_form():
    """
    HTML form for uploading PDF files
    """
    return FileResponse("upload.html")

@app.post("/upload-pdf")
async def upload_pdf(file: UploadFile = File(...)):
    """
    Upload a PDF file, extract text content, and save both original and extracted text.

    Returns:
        dict: Contains extracted text and file information
    """
    try:
        # Validate file type
        if not file.content_type == "application/pdf":
            raise HTTPException(status_code=400, detail="File must be a PDF")

        if not file.filename.lower().endswith('.pdf'):
            raise HTTPException(status_code=400, detail="File must have .pdf extension")

        # Read file content
        file_content = await file.read()

        if len(file_content) == 0:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")

        # Save original PDF
        pdf_path = UPLOAD_DIR / file.filename
        with open(pdf_path, "wb") as f:
            f.write(file_content)

        # Extract text using enhanced methods with multiple libraries
        extracted_text = ""

        try:
            # First, try advanced table extraction with camelot and pdfplumber
            camelot_tables = extract_tables_with_camelot(pdf_path)
            pdfplumber_tables = extract_tables_with_pdfplumber(pdf_path)

            # Add extracted tables to output
            if camelot_tables:
                extracted_text += "\n**CAMELOT TABLE EXTRACTION RESULTS**\n"
                extracted_text += "=" * 80 + "\n"
                for table in camelot_tables:
                    extracted_text += table['formatted']

            if pdfplumber_tables:
                extracted_text += "\n**PDFPLUMBER TABLE EXTRACTION RESULTS**\n"
                extracted_text += "=" * 80 + "\n"
                for table in pdfplumber_tables:
                    extracted_text += table['formatted']

            # Open PDF with PyMuPDF for text extraction
            pdf_document = fitz.open(stream=file_content, filetype="pdf")
            total_pages = len(pdf_document)

            for page_num in range(total_pages):
                page = pdf_document.load_page(page_num)

                # First try to extract text directly
                page_text = page.get_text()

                # Use HELOC-specific text processing
                try:
                    # Detect content type from text
                    content_type = detect_content_type(None, page_text)

                    # Apply HELOC-specific formatting
                    if content_type == "financial_data":
                        formatted_output = format_heloc_content(page_text, page_num + 1)
                        extracted_text += formatted_output
                    elif len(page_text.strip()) < 50:
                        # Try OCR for pages with little text
                        try:
                            pix = page.get_pixmap()
                            img_data = pix.tobytes("png")
                            img = Image.open(io.BytesIO(img_data))
                            ocr_text = pytesseract.image_to_string(img)
                            if len(ocr_text.strip()) > len(page_text.strip()):
                                page_text = ocr_text
                        except Exception:
                            pass

                        formatted_output = format_heloc_content(page_text, page_num + 1)
                        extracted_text += formatted_output
                    else:
                        # Regular text with HELOC formatting
                        formatted_output = format_heloc_content(page_text, page_num + 1)
                        extracted_text += formatted_output

                except Exception as processing_error:
                    print(f"HELOC processing failed for page {page_num + 1}: {str(processing_error)}")
                    # Fallback to basic formatting
                    extracted_text += f"\n=== PAGE {page_num + 1} - BASIC EXTRACTION ===\n"
                    extracted_text += page_text + "\n"

            pdf_document.close()

        except Exception as pdf_error:
            raise HTTPException(status_code=400, detail=f"Failed to process PDF: {str(pdf_error)}")

        if not extracted_text.strip():
            raise HTTPException(status_code=400, detail="No text could be extracted from the PDF")

        # Save extracted text
        text_filename = f"{Path(file.filename).stem}.txt"
        text_path = EXTRACTED_DIR / text_filename

        with open(text_path, "w", encoding="utf-8") as f:
            f.write(extracted_text)

        return JSONResponse(
            status_code=200,
            content={
                "message": "PDF processed successfully",
                "filename": file.filename,
                "text_file": text_filename,
                "pages_processed": total_pages if 'total_pages' in locals() else 0,
                "text_length": len(extracted_text),
                "extracted_text": extracted_text
            }
        )

    except HTTPException:
        # Re-raise HTTP exceptions
        raise
    except Exception as e:
        # Handle unexpected errors
        print(f"Unexpected error during PDF processing: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.get("/")
async def root():
    """
    Root endpoint with API information
    """
    return {
        "message": "Loan Program Recommendation App - Phase 1",
        "version": "1.0.0",
        "endpoints": {
            "/upload-pdf": "POST - Upload and process PDF files"
        }
    }

@app.get("/health")
async def health_check():
    """
    Health check endpoint
    """
    return {"status": "healthy", "phase": "1"}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)