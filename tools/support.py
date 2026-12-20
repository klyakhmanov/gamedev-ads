"""Generate a citation register and static inputs from the packaged references."""
import json
import re
from collections import defaultdict
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
URL = re.compile(r'https?://[^\s<>]+')
OFFICIAL = {'minjust.gov.ru', 'kremlin.ru', 'www.nalog.gov.ru', 'blocklist.rkn.gov.ru',
            '236-fz.rkn.gov.ru', 'fas.gov.ru'}
PLATFORM = {'partner.steamgames.com', 'developer.apple.com', 'developers.google.com',
            'www.kickstarter.com'}


def category(url):
    host = urlsplit(url).hostname
    if host in OFFICIAL:
        return 'Сайт ведомства или реестр'
    if host in PLATFORM:
        return 'Документация площадки'
    if host == 'www.consultant.ru' and '/document/' in url:
        return 'Текст документа в СПС'
    return 'Публикация или справочный ресурс'


def citations(ref):
    uses = defaultdict(set)
    for path in sorted(ref.glob('*.md')):
        section = path.stem
        for line in path.read_text(encoding='utf-8').splitlines():
            if line.startswith('#'):
                title = line.lstrip('# ')
                section = title.split('.')[0] if re.match(r'[NDST]-\d+\.', title) else path.stem+' / '+title
            label = line.split('|')[1].strip() if line.startswith('| P-') else section
            if label == 'platforms / Источники':
                label = 'platforms / ' + line.split(':', 1)[0].lstrip('- ')
            for link in URL.findall(line):
                uses[link.rstrip('.,;)')].add(label)
    return uses


def register(ref):
    uses = citations(ref)
    checks = json.loads((ROOT/'verified.json').read_text(encoding='utf-8'))
    if checks.keys() - uses.keys():
        raise ValueError(f'Нет ссылок в справочниках: {checks.keys() - uses.keys()}')
    lines = ['# Источники справочников', '',
             'Указаны прямые URL из пяти файлов. Название акта без URL сюда не попадает. '
             'Дата относится только к указанному вопросу. Сверяйте действующую редакцию на дату действия. '
             'Правила магазина описывают работу магазина. Квалификация по праву РФ требует отдельной проверки.',
             '', f'Всего ссылок {len(uses)}. Предметно сверено {len(checks)}.', '']
    for link in sorted(uses, key=lambda x: (x not in checks, x)):
        item = checks.get(link)
        if item:
            stamp = date.fromisoformat(item['checked'])
            note = f'{stamp} · {item["scope"]}'
        else:
            note = 'Без повторной сверки'
        labels = ', '.join(sorted(uses[link]))
        lines.extend([f'## {labels}', '', category(link)+' · '+note, '', link, ''])
    return '\n'.join(lines)


def inputs(ref, meta):
    platforms = []
    for line in (ref/'platforms.md').read_text(encoding='utf-8').splitlines():
        if line.startswith('## '):
            group = line[3:]
        if line.startswith('| P-'):
            code, name, basis, *rest = [c.strip() for c in line.strip('|').split('|')]
            if basis == 'То же':
                basis = platforms[-1]['basis']
            platforms.append(dict(code=code, name=name, group=group, basis=basis,
                                  confidence=rest[-1] if rest else 'Статус не установлен'))
    table = (ref/'norms.md').read_text(encoding='utf-8').split('## Суммы по статусу\n')[1].split('\n## ')[0]
    rows = [[c.strip() for c in line.strip('|').split('|')]
            for line in table.splitlines() if line.startswith('| ') and not line.startswith('| -')]
    if len(rows) < 2 or any(len(row) != 6 for row in rows):
        raise ValueError('Изменился формат таблицы санкций')
    values = dict(platforms=platforms, statuses=rows[0][1:5], fines=rows[1:],
                  checked=meta['base_checked'], revision=meta['revision'])
    return json.dumps(values, ensure_ascii=False).replace('<', r'\u003c')


def tools(ref, meta):
    return (ROOT/'tools_template.html').read_text(encoding='utf-8').replace('__DATA__', inputs(ref, meta))
