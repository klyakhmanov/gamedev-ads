"""Shared metadata for the offline archive and web mirror."""
import hashlib
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import yaml

# Ревизии выпускаются по московскому времени; локальная дата CI-раннера на UTC может отставать.
MSK = timezone(timedelta(hours=3))
WEB = ('platforms.md', 'norms.md', 'practice.md')
LOCAL = ('scenarios.md', 'templates.md')
SCRIPTS = ('estimate_fine.py', 'runes.py')
NAME = 'gamedev-ru-ad-compliance-audit'
PACKAGES = ('.skill', '.zip')
# Зеркало базы, которое читает скилл с доступом в сеть: копия dist/ на сайте (tools/sync_site.py).
MIRROR = 'https://lyakhmanov.ru/gamedev-ads/'
# Что лежит в dist/: зеркало базы, реестр источников и установочные архивы.
DIST = ('index.md', *WEB, 'sources.md', *(NAME + ext for ext in PACKAGES))


def package_files():
    return [Path('SKILL.md'), *(Path('references') / f for f in WEB + LOCAL),
            *(Path('scripts') / f for f in SCRIPTS)]


def metadata(src: Path):
    header = yaml.safe_load((src / 'SKILL.md').read_text(encoding='utf-8').split('---', 2)[1])
    if header['name'] != NAME:
        raise ValueError('Неверное имя скилла')
    meta = header['metadata']
    if not re.fullmatch(r'\d+\.\d+\.\d+', meta['version']):
        raise ValueError('Неверная версия скилла')
    stamp, serial = meta['revision'].split('.')
    released = date.fromisoformat(stamp)
    if not re.fullmatch(r'[1-9]\d*', serial) or released > datetime.now(MSK).date():
        raise ValueError('Неверная ревизия базы')
    records = {}
    for filename in WEB:
        raw = (src / 'references' / filename).read_bytes()
        stamp, = re.findall(r'^Проверено: (\S+)$', raw.decode(), re.M)
        if date.fromisoformat(stamp) > released:
            raise ValueError(f'{filename} новее ревизии базы')
        records[filename] = (stamp, hashlib.sha256(raw).hexdigest())
    if meta['base_checked'] != min(d for d, _ in records.values()):
        raise ValueError('base_checked должна совпадать с самой ранней проверкой P, N, D')
    return meta, records


def write_package(src: Path, out: Path):
    """Один и тот же архив: .skill для Claude, .zip для остальных агентов."""
    for suffix in PACKAGES:
        with ZipFile(out / (NAME + suffix), 'w') as archive:
            for path in package_files():
                entry = ZipInfo(f'{NAME}/{path.as_posix()}')
                entry.external_attr = 0o100644 << 16
                archive.writestr(entry, (src / path).read_bytes(), compress_type=ZIP_DEFLATED)


def check_revision(index: Path, meta, records):
    """Refuse a silent data change when rebuilding over a previous release."""
    if not index.exists():
        return
    old = index.read_text(encoding='utf-8')
    version = re.search(r'^Версия: (\d+)\.(\d+)\.(\d+)$', old, re.M)
    if version and tuple(map(int, meta['version'].split('.'))) < tuple(map(int, version.groups())):
        raise ValueError('Откат версии скилла')
    match = re.search(r'^Ревизия: (\d{4}-\d{2}-\d{2})\.(\d+)$', old, re.M)
    if not match:  # Индекс без строки ревизии: сравнивать не с чем.
        return
    day, number = meta['revision'].split('.')
    previous = (match[1], int(match[2]))
    current = (day, int(number))
    if current < previous:
        raise ValueError('Откат ревизии базы')
    if previous == current and any(digest not in old for _, digest in records.values()):
        raise ValueError('Данные изменились, увеличьте metadata.revision')
