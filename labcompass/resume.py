"""Extract searchable text from PDFs and résumé images with local tools."""

import re
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

MAX_UPLOAD_BYTES = 8 * 1024 * 1024
MAX_PAGES = 5
MAX_TEXT_LENGTH = 12_000


class ResumeError(ValueError):
    """A document could not be read as a résumé."""


def _run(tool: str, *args: str) -> str:
    executable = shutil.which(tool)
    if not executable:
        dependency = "Tesseract" if tool == "tesseract" else "Poppler"
        raise ResumeError(f"Install {dependency} on the server to read this file.")
    try:
        result = subprocess.run(
            [executable, *args], capture_output=True, check=True, timeout=15,
        )
    except subprocess.TimeoutExpired as error:
        raise ResumeError("Reading the résumé took too long.") from error
    except subprocess.CalledProcessError as error:
        raise ResumeError("Could not read the file. Check that it opens and is unlocked.") from error
    return result.stdout.decode("utf-8", errors="replace")


def _read_pdf(path: Path) -> str:
    info = _run("pdfinfo", str(path))
    pages_match = re.search(r"^Pages:\s+(\d+)", info, re.MULTILINE)
    if not pages_match:
        raise ResumeError("Could not determine the PDF's page count.")
    page_count = int(pages_match[1])
    if page_count > MAX_PAGES:
        raise ResumeError(f"Choose a PDF with at most {MAX_PAGES} pages.")

    text = _run("pdftotext", "-layout", str(path), "-")
    pages = text.split("\f")
    extracted = []
    for page in range(1, page_count + 1):
        page_text = pages[page - 1] if page <= len(pages) else ""
        if not any(character.isalnum() for character in page_text):
            image = path.parent / "page"
            _run("pdftoppm", "-f", str(page), "-l", str(page), "-scale-to", "2200",
                 "-singlefile", "-png", str(path), str(image))
            page_text = _run("tesseract", str(image.with_suffix(".png")), "stdout")
        extracted.append(page_text.strip())
    return "\n\n".join(extracted)


def resume_media_type(data: bytes) -> str:
    if len(data) > MAX_UPLOAD_BYTES:
        raise ResumeError("Choose a file of 8 MB or less.")

    if data.startswith(b"%PDF-"):
        return "application/pdf"
    elif data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    elif data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    raise ResumeError("Choose a PDF, PNG, or JPEG file.")


def extract_resume(data: bytes) -> str:
    media_type = resume_media_type(data)
    extension = {"application/pdf": ".pdf", "image/png": ".png", "image/jpeg": ".jpg"}[media_type]

    with TemporaryDirectory(prefix="labcompass-resume-") as directory:
        path = Path(directory) / f"resume{extension}"
        path.write_bytes(data)
        text = _read_pdf(path) if extension == ".pdf" else _run("tesseract", str(path), "stdout")
    lines = [" ".join(line.split()) for line in text.splitlines()]
    cleaned = "\n".join(line for line in lines if line).strip()
    if not any(character.isalnum() for character in cleaned):
        raise ResumeError("No readable text found. Try a clearer scan or paste your research interests.")
    if len(cleaned) > MAX_TEXT_LENGTH:
        raise ResumeError("The résumé contains too much text. Choose a shorter file or paste relevant sections.")
    return cleaned
