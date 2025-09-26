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
- Text extraction using PyMuPDF
- OCR fallback with Tesseract for image-based PDFs
- Raw text storage in `.txt` files
- Comprehensive error handling

**Files:**
- `app.py` - Main FastAPI application
- `requirements.txt` - Python dependencies

**Endpoints:**
- `POST /upload-pdf` - Upload and process PDF files
- `GET /` - API information
- `GET /health` - Health check

**Key Capabilities:**
- Handles both text-based and image-based PDFs
- Automatic OCR when direct text extraction yields minimal content
- Stores both original PDFs and extracted text
- Returns extracted text in API response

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

## Notes

- Application creates necessary directories automatically on startup
- OCR threshold set to 50 characters for automatic fallback
- All files are processed and stored locally
- No external API calls in Phase 1

## Future Considerations

- File size limits for uploads
- Concurrent upload handling
- Enhanced logging and monitoring
- Configuration management
- Database integration for metadata storage