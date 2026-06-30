import pytest
import zipfile
import io
from pathlib import Path
from src.transformer.detect import detect_sources

def test_detect_csv(tmp_path):
    csv_file = tmp_path / "test.csv"
    csv_file.write_text("name,email,phone\nJohn,john@example.com,123", encoding="utf-8")
    
    results, warnings = detect_sources([str(csv_file)])
    assert len(results) == 1
    assert results[0].source_type == "csv"
    assert results[0].status == "ok"
    assert not warnings

def test_detect_pdf_magic_bytes(tmp_path):
    pdf_file = tmp_path / "test.pdf"
    pdf_file.write_bytes(b"%PDF-1.4\nSome binary content...")
    
    results, warnings = detect_sources([str(pdf_file)])
    assert len(results) == 1
    assert results[0].source_type == "resume_pdf"
    assert results[0].status == "ok"
    assert not warnings

def test_detect_docx_magic_bytes(tmp_path):
    docx_file = tmp_path / "test.docx"
    
    # DOCX is a zip file containing word/
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as zf:
        zf.writestr("word/document.xml", "<xml></xml>")
    docx_file.write_bytes(buf.getvalue())
    
    results, warnings = detect_sources([str(docx_file)])
    assert len(results) == 1
    assert results[0].source_type == "resume_docx"
    assert results[0].status == "ok"
    assert not warnings

def test_detect_unreadable_file(tmp_path):
    # A text file that is neither CSV nor PDF/DOCX
    bad_file = tmp_path / "bad.txt"
    bad_file.write_bytes(b"\x00\x01\x02\x03\xffgarabage")
    
    results, warnings = detect_sources([str(bad_file)])
    assert len(results) == 1
    assert results[0].source_type == "unknown"
    assert results[0].status == "unreadable"
    assert len(warnings) == 1
    assert "Unrecognized file format" in warnings[0].message

def test_detect_non_existent_file():
    results, warnings = detect_sources(["/path/does/not/exist.csv"])
    assert len(results) == 1
    assert results[0].source_type == "unknown"
    assert results[0].status == "unreadable"
    assert len(warnings) == 1
    assert "File not found" in warnings[0].message
