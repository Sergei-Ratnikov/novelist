from __future__ import annotations
import re
from pathlib import Path
from docx import Document
from docx.shared import Pt
from sqlalchemy.orm import Session

from novelist.repositories import manuscript as ms_repo


def _safe_filename(name: str) -> str:
    """Убирает символы, запрещённые в именах файлов Windows."""
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip()
    name = name.rstrip(". ")
    return name or "volume"


def export_docx_by_volume(session: Session, folder: str | Path) -> dict:
    """
    Экспортирует каждый том в отдельный .docx в указанную папку.
    Возвращает статистику: сколько томов, файлов, сцен, абзацев.
    """
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)

    volumes = ms_repo.load_tree(session)
    stats = {
        "volumes": 0,
        "files": 0,
        "parts": 0,
        "chapters": 0,
        "scenes": 0,
        "paragraphs": 0,
        "files_list": [],
    }

    for v in volumes:
        doc = Document()
        doc.add_heading(v.title, level=1)
        stats["volumes"] += 1

        for p in v.parts:
            doc.add_heading(p.title, level=2)
            stats["parts"] += 1
            for c in p.chapters:
                doc.add_heading(c.title, level=3)
                stats["chapters"] += 1
                for s in c.scenes:
                    doc.add_heading(s.title, level=4)
                    stats["scenes"] += 1
                    text = s.text or ""
                    for para_text in text.split("\n\n"):
                        para_text = para_text.strip()
                        if not para_text:
                            continue
                        para = doc.add_paragraph(para_text)
                        para.style.font.size = Pt(12)
                        stats["paragraphs"] += 1

        filename = _safe_filename(v.title) + ".docx"
        filepath = folder / filename
        # если файл с таким именем уже есть — добавляем суффикс
        counter = 2
        while filepath.exists():
            filepath = folder / f"{_safe_filename(v.title)} ({counter}).docx"
            counter += 1
        doc.save(str(filepath))
        stats["files"] += 1
        stats["files_list"].append(str(filepath))

    return stats