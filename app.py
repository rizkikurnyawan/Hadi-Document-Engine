# app.py
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import os
import shutil
from pathlib import Path
import subprocess
import tempfile
from pypdf import PdfReader, PdfWriter
from docx import Document
from pptx import Presentation
from openpyxl import Workbook, load_workbook
try:
    import pythoncom
except ImportError:
    pythoncom = None
import asyncio
from typing import List
import zipfile
import io
import uuid

app = FastAPI(title="Hadi Engine - File Converter")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Create upload directory
UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

# Helper functions
def cleanup_file(file_path):
    """Clean up temporary file"""
    try:
        if os.path.exists(file_path):
            os.remove(file_path)
    except:
        pass

# ==================== CONVERTER FUNCTIONS ====================

@app.post("/convert/pdf-to-word")
async def pdf_to_word(file: UploadFile = File(...)):
    """Convert PDF to Word"""
    temp_input = None
    temp_output = None
    try:
        # Save uploaded PDF
        temp_input = UPLOAD_DIR / f"temp_{uuid.uuid4().hex}.pdf"
        with open(temp_input, "wb") as f:
            shutil.copyfileobj(file.file, f)
        
        # Create output filename
        temp_output = UPLOAD_DIR / f"output_{uuid.uuid4().hex}.docx"
        
        # Use pdf2docx for conversion
        from pdf2docx import Converter
        cv = Converter(str(temp_input))
        cv.convert(str(temp_output), start=0, end=None)
        cv.close()
        
        if temp_output.exists():
            return FileResponse(
                temp_output,
                media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                filename="converted.docx"
            )
        else:
            raise HTTPException(400, "Conversion failed")
    except Exception as e:
        raise HTTPException(500, str(e))
    finally:
        if temp_input:
            cleanup_file(temp_input)
        if temp_output:
            cleanup_file(temp_output)

@app.post("/convert/word-to-pdf")
async def word_to_pdf(file: UploadFile = File(...)):
    """Convert Word to PDF"""
    temp_input = None
    temp_output = None
    try:
        temp_input = UPLOAD_DIR / f"temp_{uuid.uuid4().hex}.docx"
        with open(temp_input, "wb") as f:
            shutil.copyfileobj(file.file, f)
        
        temp_output = UPLOAD_DIR / f"output_{uuid.uuid4().hex}.pdf"
        
        # Convert using LibreOffice (must be installed)
        subprocess.run([
            'libreoffice',
            '--headless',
            '--convert-to', 'pdf',
            '--outdir', str(UPLOAD_DIR),
            str(temp_input)
        ], check=True, timeout=60)
        
        # Find the generated PDF
        pdf_files = list(UPLOAD_DIR.glob("*.pdf"))
        if pdf_files:
            latest_pdf = max(pdf_files, key=lambda x: x.stat().st_mtime)
            return FileResponse(
                latest_pdf,
                media_type="application/pdf",
                filename="converted.pdf"
            )
        else:
            raise HTTPException(400, "Conversion failed")
    except subprocess.TimeoutExpired:
        raise HTTPException(408, "Conversion timeout")
    except Exception as e:
        raise HTTPException(500, str(e))
    finally:
        if temp_input:
            cleanup_file(temp_input)

@app.post("/convert/ppt-to-pdf")
async def ppt_to_pdf(file: UploadFile = File(...)):
    """Convert PPT to PDF"""
    temp_input = None
    try:
        temp_input = UPLOAD_DIR / f"temp_{uuid.uuid4().hex}.pptx"
        with open(temp_input, "wb") as f:
            shutil.copyfileobj(file.file, f)
        
        subprocess.run([
            'libreoffice',
            '--headless',
            '--convert-to', 'pdf',
            '--outdir', str(UPLOAD_DIR),
            str(temp_input)
        ], check=True, timeout=120)
        
        pdf_files = list(UPLOAD_DIR.glob("*.pdf"))
        if pdf_files:
            latest_pdf = max(pdf_files, key=lambda x: x.stat().st_mtime)
            return FileResponse(
                latest_pdf,
                media_type="application/pdf",
                filename="converted.pdf"
            )
        else:
            raise HTTPException(400, "Conversion failed")
    except Exception as e:
        raise HTTPException(500, str(e))
    finally:
        if temp_input:
            cleanup_file(temp_input)

@app.post("/convert/pdf-to-ppt")
async def pdf_to_ppt(file: UploadFile = File(...)):
    """Convert PDF to PPT (extract as images then create PPT)"""
    temp_input = None
    temp_output = None
    try:
        temp_input = UPLOAD_DIR / f"temp_{uuid.uuid4().hex}.pdf"
        with open(temp_input, "wb") as f:
            shutil.copyfileobj(file.file, f)
        
        # Extract PDF pages as images
        from pdf2image import convert_from_path
        images = convert_from_path(str(temp_input))
        
        # Create PowerPoint
        from pptx import Presentation
        from pptx.util import Inches
        prs = Presentation()
        
        for img in images:
            slide = prs.slides.add_slide(prs.slide_layouts[6])  # Blank slide
            img_path = UPLOAD_DIR / f"page_{uuid.uuid4().hex}.jpg"
            img.save(str(img_path), 'JPEG')
            
            # Add image to slide
            slide.shapes.add_picture(
                str(img_path),
                Inches(0), Inches(0),
                width=prs.slide_width
            )
            os.remove(img_path)
        
        temp_output = UPLOAD_DIR / f"output_{uuid.uuid4().hex}.pptx"
        prs.save(str(temp_output))
        
        return FileResponse(
            temp_output,
            media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
            filename="converted.pptx"
        )
    except Exception as e:
        raise HTTPException(500, str(e))
    finally:
        if temp_input:
            cleanup_file(temp_input)
        if temp_output:
            cleanup_file(temp_output)

@app.post("/convert/pdf-to-excel")
async def pdf_to_excel(file: UploadFile = File(...)):
    """Convert PDF to Excel (extract tables)"""
    temp_input = None
    temp_output = None
    try:
        temp_input = UPLOAD_DIR / f"temp_{uuid.uuid4().hex}.pdf"
        with open(temp_input, "wb") as f:
            shutil.copyfileobj(file.file, f)
        
        import pandas as pd
        import tabula
        
        # Extract tables
        tables = tabula.read_pdf(str(temp_input), pages='all', multiple_tables=True)
        
        temp_output = UPLOAD_DIR / f"output_{uuid.uuid4().hex}.xlsx"
        with pd.ExcelWriter(str(temp_output)) as writer:
            for i, table in enumerate(tables):
                if not table.empty:
                    table.to_excel(writer, sheet_name=f'Sheet_{i+1}', index=False)
        
        return FileResponse(
            temp_output,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            filename="converted.xlsx"
        )
    except Exception as e:
        raise HTTPException(500, str(e))
    finally:
        if temp_input:
            cleanup_file(temp_input)
        if temp_output:
            cleanup_file(temp_output)

@app.post("/convert/excel-to-pdf")
async def excel_to_pdf(file: UploadFile = File(...)):
    """Convert Excel to PDF"""
    temp_input = None
    try:
        temp_input = UPLOAD_DIR / f"temp_{uuid.uuid4().hex}.xlsx"
        with open(temp_input, "wb") as f:
            shutil.copyfileobj(file.file, f)
        
        subprocess.run([
            'libreoffice',
            '--headless',
            '--convert-to', 'pdf',
            '--outdir', str(UPLOAD_DIR),
            str(temp_input)
        ], check=True, timeout=60)
        
        pdf_files = list(UPLOAD_DIR.glob("*.pdf"))
        if pdf_files:
            latest_pdf = max(pdf_files, key=lambda x: x.stat().st_mtime)
            return FileResponse(
                latest_pdf,
                media_type="application/pdf",
                filename="converted.pdf"
            )
        else:
            raise HTTPException(400, "Conversion failed")
    except Exception as e:
        raise HTTPException(500, str(e))
    finally:
        if temp_input:
            cleanup_file(temp_input)

@app.post("/pdf/merge")
async def merge_pdf(files: List[UploadFile] = File(...)):
    """Merge multiple PDFs into one"""
    temp_files = []
    temp_output = None
    try:
        writer = PdfWriter()
        
        for file in files:
            temp_input = UPLOAD_DIR / f"temp_{uuid.uuid4().hex}.pdf"
            with open(temp_input, "wb") as f:
                shutil.copyfileobj(file.file, f)
            temp_files.append(temp_input)
            
            reader = PdfReader(str(temp_input))
            for page in reader.pages:
                writer.add_page(page)
        
        temp_output = UPLOAD_DIR / f"merged_{uuid.uuid4().hex}.pdf"
        with open(temp_output, "wb") as f:
            writer.write(f)
        
        return FileResponse(
            temp_output,
            media_type="application/pdf",
            filename="merged.pdf"
        )
    except Exception as e:
        raise HTTPException(500, str(e))
    finally:
        for temp_file in temp_files:
            cleanup_file(temp_file)
        if temp_output:
            cleanup_file(temp_output)

@app.post("/pdf/split")
async def split_pdf(file: UploadFile = File(...)):
    """Split PDF into separate pages"""
    temp_input = None
    temp_zip = None
    try:
        temp_input = UPLOAD_DIR / f"temp_{uuid.uuid4().hex}.pdf"
        with open(temp_input, "wb") as f:
            shutil.copyfileobj(file.file, f)
        
        reader = PdfReader(str(temp_input))
        split_files = []
        
        for i, page in enumerate(reader.pages):
            writer = PdfWriter()
            writer.add_page(page)
            
            output_path = UPLOAD_DIR / f"page_{i+1}_{uuid.uuid4().hex}.pdf"
            with open(output_path, "wb") as f:
                writer.write(f)
            split_files.append(output_path)
        
        # Create ZIP file
        temp_zip = UPLOAD_DIR / f"split_{uuid.uuid4().hex}.zip"
        with zipfile.ZipFile(temp_zip, 'w') as zipf:
            for file_path in split_files:
                zipf.write(file_path, file_path.name)
        
        return FileResponse(
            temp_zip,
            media_type="application/zip",
            filename="split_pages.zip"
        )
    except Exception as e:
        raise HTTPException(500, str(e))
    finally:
        if temp_input:
            cleanup_file(temp_input)

@app.get("/")
async def root():
    return {"message": "Hadi Engine API", "version": "1.0.0"}
