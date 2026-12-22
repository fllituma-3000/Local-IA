from pathlib import Path


MAX_CHARS_PER_FILE = 12000


def read_document(file_path: str | Path) -> str:
    """Extrae texto legible de archivos TXT, código, PDF y DOCX."""
    path = Path(file_path)
    if not path.exists():
        return f"[Error: No se encontró el archivo {path.name}]"

    ext = path.suffix.lower()
    text = ""

    try:
        if ext == ".pdf":
            from pypdf import PdfReader
            reader = PdfReader(str(path))
            pages = []
            for i, page in enumerate(reader.pages, 1):
                content = (page.extract_text() or "").strip()
                if content:
                    pages.append(f"--- Página {i} ---\n{content}")
            text = "\n\n".join(pages)

        elif ext == ".docx":
            from docx import Document
            doc = Document(str(path))
            paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
            text = "\n".join(paragraphs)

        else:
            # Archivos de texto plano, Markdown o código fuente
            text = path.read_text(encoding="utf-8", errors="replace")

    except Exception as e:
        return f"[Error al leer {path.name}: {e}]"

    if not text.strip():
        return f"[El archivo {path.name} no contiene texto extraíble]"

    if len(text) > MAX_CHARS_PER_FILE:
        text = text[:MAX_CHARS_PER_FILE] + f"\n\n[...contenido truncado a {MAX_CHARS_PER_FILE} caracteres...]"

    return text
