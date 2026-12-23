from __future__ import annotations
import re
import zipfile
from pathlib import Path

from novelist.db.engine import PROJECTS_DIR


def _safe_folder_name(name: str) -> str:
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip()
    name = name.rstrip(". ")
    return name or "project"


def export_archive(project_folder: Path, archive_path: Path) -> None:
    """Упаковывает папку проекта (novel.db + всё, что есть) в zip-архив."""
    with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for file in project_folder.rglob("*"):
            if file.is_file():
                zf.write(file, arcname=str(file.relative_to(project_folder)))


def import_archive(
    archive_path: Path,
    target_name: str | None = None,
    base_dir: Path | None = None,
) -> Path:
    """Распаковывает архив в новую папку внутри base_dir (по умолчанию PROJECTS_DIR).
    Возвращает путь к папке проекта."""
    with zipfile.ZipFile(archive_path, "r") as zf:
        names = zf.namelist()
        if "novel.db" not in names:
            raise ValueError("Архив не содержит novel.db — это не проект Novelist.")

        if target_name is None:
            target_name = archive_path.stem
        base = _safe_folder_name(target_name)
        parent = base_dir if base_dir is not None else PROJECTS_DIR
        parent.mkdir(parents=True, exist_ok=True)
        folder = parent / base
        counter = 2
        while folder.exists():
            folder = parent / f"{base}_{counter}"
            counter += 1

        folder.mkdir(parents=True)
        zf.extractall(folder)
    return folder