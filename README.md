# Loan Program Recommendation App

A local application that integrates with Llama server to provide loan program recommendations through document analysis and processing.

## Project Overview

This application is built in phases to create a comprehensive loan recommendation system that can:
- Process and analyze loan documents
- Extract and understand loan requirements
- Provide intelligent recommendations using local Llama server
- Manage document workflows efficiently

## Installation

### Prerequisites
- Python 3.8+
- Tesseract OCR (for PDF text extraction)
- ghostscript (required for camelot-py table extraction)

### Install Tesseract OCR
**Windows:**
Download and install from: https://github.com/UB-Mannheim/tesseract/wiki

**macOS:**
```bash
brew install tesseract
```

**Ubuntu/Debian:**
```bash
sudo apt-get install tesseract-ocr
```

### Install Ghostscript (Required for camelot-py)
**Windows:**
Download and install from: https://www.ghostscript.com/download/gsdnld.html

**macOS:**
```bash
brew install ghostscript
```

**Ubuntu/Debian:**
```bash
sudo apt-get install ghostscript
```

### Install Python Dependencies
```bash
pip install -r requirements.txt
```

## Running the Application

```bash
uvicorn app:app --reload
```

The application will be available at `http://localhost:8000`

## API Documentation

Once running, visit `http://localhost:8000/docs` for interactive API documentation.

## Development Phases

### ✅ Phase 1: Document Ingestion & Storage (COMPLETED)

**Features:**
- PDF file upload endpoint (`/upload-pdf`)
- Automatic directory creation (`./uploads`, `./extracted`)
- Multi-library text extraction:
  - **PyMuPDF (fitz)** - Primary text extraction and image rendering
  - **pdfplumber** - Advanced table extraction with layout preservation
  - **camelot-py** - High-accuracy financial table detection
  - **Pytesseract** - OCR fallback for image-based content
- Enhanced financial document processing for HELOC programs
- Intelligent table structure detection and formatting
- Raw text storage in `.txt` files with structured output
- Comprehensive error handling with graceful fallbacks

**Files:**
- `app.py` - Main FastAPI application
- `requirements.txt` - Python dependencies

**Endpoints:**
- `POST /upload-pdf` - Upload and process PDF files
- `GET /` - API information
- `GET /health` - Health check

**Key Capabilities:**
- Handles both text-based and image-based PDFs
- Multi-tiered extraction approach:
  1. **Camelot** - Detects and extracts complex financial tables with high accuracy
  2. **PDFPlumber** - Preserves table structure and multi-column layouts
  3. **PyMuPDF** - Direct text extraction with spatial awareness
  4. **Tesseract OCR** - Fallback for scanned documents
- HELOC-specific formatting and data recognition
- Automatic financial table detection (FICO scores, Prime rates, fees)
- Stores both original PDFs and structured extracted text
- Returns comprehensive extraction results in API response

---

### 🔄 Phase 2: [Coming Next]
*To be documented when Phase 2 specifications are provided*

---

## Project Structure

```
Lenmatch-Claude/
├── app.py                 # Main FastAPI application
├── requirements.txt       # Python dependencies
├── README.md             # Project documentation
├── uploads/              # Original PDF storage (auto-created)
└── extracted/            # Extracted text files (auto-created)
```

## Technical Implementation

### PDF Processing Libraries

**pdfplumber** - Best for:
- Multi-column financial reports
- Preserving table layouts and structure
- Complex document formatting

**camelot-py** - Best for:
- High-accuracy table detection
- Financial charts and complex layouts
- Structured data extraction with confidence scores

**PyMuPDF (fitz)** - Best for:
- Direct text extraction
- Image rendering for OCR
- Spatial text positioning

**Pytesseract** - Best for:
- Scanned documents
- Image-based content
- Fallback extraction

## Notes

- Application creates necessary directories automatically on startup
- Multi-library approach ensures maximum extraction success
- All files are processed and stored locally
- No external API calls in Phase 1
- Camelot requires ghostscript for PDF processing

## Future Considerations

- File size limits for uploads
- Concurrent upload handling
- Enhanced logging and monitoring
- Configuration management
- Database integration for metadata storage