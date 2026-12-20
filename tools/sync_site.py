"""Копирует зеркало базы из dist/ в репозиторий сайта.
Запуск из корня репозитория: python3 tools/sync_site.py <путь к репозиторию lyakhmanov-site>

Скилл с доступом в сеть читает базу с lyakhmanov.ru/gamedev-ads/. После слияния
обновления базы сюда скопируйте файлы и откройте pull request в репозиторий сайта:
проверка сайта сверяет контрольные суммы с индексом."""
from pathlib import Path
import shutil
import sys

from release import WEB

ROOT = Path(__file__).resolve().parents[1]
MIRROR_FILES = ('index.md', *WEB)


def main(site):
    dest = Path(site) / 'gamedev-ads'
    if not dest.is_dir():
        sys.exit(f'Нет каталога {dest}: укажите корень репозитория сайта')
    for name in MIRROR_FILES:
        shutil.copy(ROOT / 'dist' / name, dest / name)
    print('Скопировано в', dest, ':', ', '.join(MIRROR_FILES))


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
