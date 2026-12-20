"""Пересобирает dist/ из skills/. Запуск из корня репозитория: python3 tools/update_dist.py"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from release import DIST, NAME

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'skills' / NAME
OUT = ROOT / 'dist'


def main():
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        # Прежний индекс нужен сборке, чтобы не пропустить изменение данных без новой ревизии.
        if (OUT / 'index.md').exists():
            shutil.copy(OUT / 'index.md', stage / 'index.md')
        subprocess.run([sys.executable, Path(__file__).with_name('build_site.py'), SRC, stage], check=True)
        subprocess.run([sys.executable, Path(__file__).with_name('check.py'), stage], cwd=SRC, check=True)
        for name in DIST:
            shutil.copy(stage / name, OUT / name)
    print('dist/ обновлён:', ', '.join(DIST))


if __name__ == '__main__':
    main()
