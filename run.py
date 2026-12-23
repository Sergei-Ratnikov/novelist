import sys
from pathlib import Path

# Добавляем папку src в путь поиска модулей
_src = Path(__file__).resolve().parent / "src"
if _src.exists():
    sys.path.insert(0, str(_src))

from novelist.app import run

if __name__ == "__main__":
    raise SystemExit(run())