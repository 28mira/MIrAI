# MIrAI – Local AI Document Processing System

MIrAI is a locally hosted AI-powered application for processing and summarizing documents without relying on external AI services.

## Features

- Multiple document upload
- Support for PDF, DOCX, XLSX, PPTX, CSV, TXT, Markdown, HTML and image files
- Automatic text extraction
- OCR-based text extraction
- Local AI-powered summarization
- Three configurable summary detail levels: 20%, 40% and 60%
- Token-based document splitting
- Markdown document preview
- Microsoft Word document export
- Local document processing

## Technologies

**Frontend**
- React
- Material UI
- React Markdown
- Vite

**Backend**
- Python
- Flask
- Ollama
- Hugging Face Transformers
- Python-docx

**AI Model**
- Ornith 9B
- 8192-token context window

## Architecture

The application extracts text from uploaded documents, converts the extracted content into a unified representation, and generates summaries using a locally running language model.

The generated summary can be previewed in the browser and exported as a Microsoft Word document.

## Installation

### Prerequisites

- Python
- Node.js
- Ollama

### AI Model

```bash
ollama pull ornith:9b
```

### Backend

```bash
cd backend
python -m venv venv
```

Activate the virtual environment and install the dependencies:

```bash
pip install -r requirements.txt
python app.py
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

## Data Privacy

AI inference and document processing are performed locally. Uploaded documents and generated summaries are excluded from version control.

## Development Status

The project is currently under active development.