"""Проверка скилла на расхождения. Запуск из папки скилла: python3 ../../tools/check.py <папка сборки>"""
import collections
import pathlib
import re
import subprocess
import sys
import tempfile
import zipfile

import yaml
from release import metadata, NAME, WEB, LOCAL, PACKAGES, package_files

HERE = pathlib.Path(__file__).resolve().parent
src = pathlib.Path.cwd()
site=pathlib.Path(sys.argv[1]) if len(sys.argv)>1 else None
f={p.name:p.read_text(encoding='utf-8') for p in [pathlib.Path('SKILL.md'),*pathlib.Path('references').glob('*.md')]}
err=[]; E=err.append
HOME={'S':'scenarios.md','N':'norms.md','D':'practice.md','T':'templates.md'}
defs={}
for n,t in f.items():
    for c in re.findall(r'^#+ ([SNDT]-\d+)\.',t,re.M):
        if c in defs: E(f'{c} определена дважды')
        defs[c]=n
        if HOME[c[0]]!=n: E(f'{c} лежит не в своём файле: {n}')
plat=f['platforms.md']; P=set(re.findall(r'^\| (P-[A-Z]+) \|',plat,re.M))
for n,t in f.items():
    for c in set(re.findall(r'(?<![\w/#-])([SNDT]-\d{1,2})(?![\w-])',t)):
        if c not in defs: E(f'{n}: ссылка на несуществующую {c}')
S=dict(re.findall(r'^### (S-\d+)\..*?\n(.*?)(?=^##|\Z)',f['scenarios.md'],re.M|re.S))
V=r'\*\*(МОЖНО|МОЖНО, ЕСЛИ:?|НЕЛЬЗЯ|РАЗВИЛКА|СТОП)\.?\*\*'
for c,t in S.items():
    if not re.search(V,t) and not re.search(r'\*\*Рекомендация — ',t) and 'Вердикт по классу площадки' not in t and 'Вердикт как для' not in t: E(f'{c}: нет вердикта')
    if c not in f['SKILL.md']: E(f'{c}: нет в указателе SKILL.md')
for c in [c for c in defs if c[0]=='T']:
    if c not in f['scenarios.md'] and c not in f['SKILL.md']: E(f'{c}: ни один шаг не ведёт к тексту')
for n in('SKILL.md','scenarios.md','templates.md'):
    if '₽' in f[n]: E(f'{n}: сумма вне norms.md')
if re.search(r'№ ?\d|ст\. \d',f['SKILL.md']): E('SKILL.md: норма вне norms.md')
for w in ('Discord','Twitch','Itch','VK'):
    if re.search(w+r'[^\n|]*(не ограничен|ограничен[аы]?\b)',f['SKILL.md']): E(f'SKILL.md: статус {w} вне platforms.md')
sec={m[0]:m[1] for m in re.findall(r'^## (.+?)\n(.*?)(?=^## |\Z)',plat,re.M|re.S)}
bad=sec['С отсрочкой']+sec['Ограничены']
for w in ('YouTube','Telegram','Instagram','Facebook','Discord','X (Twitter)','WhatsApp'):
    if w not in bad: E(f'T-2 запрещает {w}, а platforms.md нет')
for x in re.findall(r'references/([\w.]+)',f['SKILL.md']):
    if x not in f: E(f'SKILL.md ссылается на отсутствующий {x}')
for n in f:
    if n!='SKILL.md' and n not in f['SKILL.md']: E(f'{n}: SKILL.md не говорит, когда читать')
# Реестр актов: каждый номер «№ …» вне practice.md, кроме номеров дел, есть в реестре, и каждая строка реестра используется.
REQ = re.compile(r'(?<!дело )(?<!дела )№ ?([0-9А-ЯA-Z][^\s,;)]*?)\.?(?=[\s,;):]|$)', re.M)
reg_text = f['norms.md'].split('## Реестр актов', 1)
if len(reg_text) < 2:
    E('norms.md: нет раздела «Реестр актов»')
else:
    registry = set(re.findall(r'^\| ([^|\s]+) \| ', reg_text[1], re.M)) - {'Номер', '---'}
    used = set()
    for n in ('norms.md', 'scenarios.md', 'platforms.md', 'templates.md'):
        body = f[n].split('## Реестр актов', 1)[0]
        for number in REQ.findall(body):
            used.add(number)
            if number not in registry:
                E(f'{n}: реквизит № {number} не в реестре актов')
    for number in registry - used:
        E(f'Реестр актов: № {number} нигде не используется')
meta, records = metadata(src)
for code, count in collections.Counter(re.findall(r'^\| (P-[A-Z]+) \|', plat, re.M)).items():
    if count != 1:
        E(f'{code} определена {count} раз')
for n, body in f.items():
    for code in set(re.findall(r'\bP-[A-Z]+\b', body)) - P:
        E(f'{n}: отсутствует {code}')

# Independent regression expectations for high-impact release decisions.
for row, expected in {
    'Реклама на ограниченной площадке': '100 000–500 000 ₽',
    'Нарушение требований к рекламе по сетям электросвязи': '300 000–1 000 000 ₽',
    'Публичная демонстрация': 'обязательные работы до 100 часов',
}.items():
    if not any(line.startswith('| '+row) and expected in line for line in f['norms.md'].splitlines()):
        E(f'Перепроверить санкцию по тексту КоАП: {row}')
for code, required in {
    'S-01': ['N-09','N-25','N-16','N-22'],
    'S-07': ['N-26'],
    'S-19': ['N-21','промокод','нового распространения'],
    'S-20': ['N-15'],
}.items():
    for term in required:
        if term not in S.get(code, ''):
            E(f'{code}: пропущено {term}')
if 'МОЖНО' in S.get('S-18','') or 'НЕЛЬЗЯ' not in S.get('S-18',''):
    E('S-18: проверить запрет и переходный период')
# S-02: позиция ФАС с рекомендацией перенести, без разрешения (решение владельца 19.12.2026).
if 'МОЖНО' in S.get('S-02','') or 'перенести' not in S.get('S-02',''):
    E('S-02: проверить позицию ФАС и рекомендацию перенести')

cases = sorted((src/'evals').glob('*/case.yaml'))
graders = 0
for case in cases:
    info = yaml.safe_load(case.read_text(encoding='utf-8'))
    if info.get('name') != case.parent.name or not info.get('expected_outcome'):
        E(f'{case}: имя или ожидаемый результат')
    checks = sorted((case.parent/'graders').glob('*.md'))
    if not checks:
        E(f'{case}: нет критериев')
    graders += len(checks)
    for path in [case.parent/'prompt.md', *checks]:
        _, header, body = path.read_text(encoding='utf-8').split('---', 2)
        cfg = yaml.safe_load(header)
        required = 'allowed_tools' if path.name == 'prompt.md' else 'type'
        if not body.strip() or required not in cfg:
            E(f'{path}: пустой текст или нет {required}')
if len(cases) < 70:
    E('Ожидается не менее 70 кейсов')

if site:
    with tempfile.TemporaryDirectory() as work:
        result = subprocess.run([sys.executable, HERE/'build_site.py', src, work],
                                capture_output=True, text=True)
        if result.returncode:
            E(result.stderr)
        for expected in pathlib.Path(work).iterdir():
            actual = site/expected.name
            if not actual.is_file():
                E(f'Нет {actual.name}')
            elif actual.suffix not in PACKAGES and actual.read_bytes() != expected.read_bytes():
                E(f'{actual.name}: отличается от чистой сборки')
    for suffix in PACKAGES:
        package = site/(NAME+suffix)
        if not package.is_file():
            continue
        try:
            with zipfile.ZipFile(package) as archive:
                files = [p.as_posix() for p in package_files()]
                if sorted(archive.namelist()) != sorted(NAME+'/'+n for n in files):
                    E(f'Неверный состав архива {suffix}')
                else:
                    for n in files:
                        if archive.read(NAME+'/'+n) != (src/n).read_bytes():
                            E(f'{n}: устарел в архиве {suffix}')
        except zipfile.BadZipFile:
            E(f'Повреждён архив {suffix}')
    pages = {p.name:p.read_text(encoding='utf-8') for p in site.glob('*.html')}
    anchors = []
    for filename, html in pages.items():
        anchors.extend(filename+'#'+i for i in re.findall(r' id="([^"]+)"',html))
    if len(anchors) != len(set(anchors)):
        E('Повторяющийся HTML id')
    for code in set(defs) | P:
        page = 'platforms' if code in P else HOME[code[0]][:-3]
        if f'{page}.html#{code.lower()}' not in anchors:
            E(f'Нет HTML-якоря {code}')
    for html in pages.values():
        for href in re.findall(r'href="([^"]+)"',html):
            if href.startswith(('http:', 'https:')) or href in anchors:
                continue
            if not (site/('index.html' if href == './' else href)).is_file():
                E(f'Неработающая ссылка {href}')
print('\n'.join(err) or 'расхождений нет')
print(f'Записей {len(defs)+len(P)}, кейсов {len(cases)}, критериев {graders}')
sys.exit(bool(err))
