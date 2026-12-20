"""Примерный расчёт штрафа по таблице «Суммы по статусу» из references/norms.md.

Читается только локальная таблица. Не применяйте расчёт к другой ревизии. Запуск из папки скилла:

    python3 scripts/estimate_fine.py --status ooo --violation platform --violation erid
    python3 scripts/estimate_fine.py --status fiz --violation erid --episodes 3

Статусы: fiz (физлицо, самозанятый без ИП), ip (ИП, должностное лицо),
ooo (ООО), msp (ООО из реестра малых и микропредприятий).
"""
import argparse
import pathlib
import re
import sys

NORMS = pathlib.Path(__file__).resolve().parent.parent / 'references' / 'norms.md'
STATUSES = {'fiz': 1, 'ip': 2, 'ooo': 3, 'msp': 4}
STATUS_NAMES = {'fiz': 'физлицо', 'ip': 'ИП или должностное лицо', 'ooo': 'ООО',
                'msp': 'ООО из реестра малых и микропредприятий'}
# Нарушение → признак строки таблицы (код записи N или начало названия).
VIOLATIONS = {
    'platform': 'N-04',
    'erid': 'Нет erid',
    'data': 'Не переданы данные',
    'vpn': 'N-12',
    'symbol': 'ч. 1 ст. 20.3',
    'email': 'N-24',
    'order': 'N-07',
}
# Отдельная санкция для иностранцев за те же действия: печатается вместе с symbol.
FOREIGN_SYMBOL = 'ч. 3 ст. 20.3'
AD_LAW = {'platform', 'erid', 'data', 'vpn', 'email'}
DISCLAIMER = 'Примерно. Это не юридическая консультация, будьте разумны.'
RANGE = re.compile(r'(\d[\d\s\u00a0\u202f]*)–(\d[\d\s\u00a0\u202f]*)\s*₽')


def load_table(path=NORMS):
    text = path.read_text(encoding="utf-8")
    checked = re.search(r'^Проверено: (\S+)$', text, re.M)
    section = re.search(r'^## Суммы по статусу\n(.*?)(?=^## )', text, re.M | re.S)
    if not section:
        raise SystemExit('В norms.md нет раздела «Суммы по статусу»: считай по базе вручную.')
    rows = []
    for line in section[1].splitlines():
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if len(cells) >= 6 and not set(cells[0]) <= set('-') and cells[0] != 'Нарушение':
            rows.append(cells)
    return (checked[1] if checked else 'дата не указана'), rows


def find_row(rows, key):
    marker = VIOLATIONS[key]
    found = [r for r in rows if marker in r[0]]
    if len(found) != 1:
        raise SystemExit(f'Строка «{marker}» в таблице не найдена однозначно: считай по norms.md вручную.')
    return found[0]


def revision(path=NORMS):
    header = path.parent.parent / 'SKILL.md'
    if header.is_file():
        match = re.search(r'^  revision: "([^"]+)"$', header.read_text(encoding="utf-8"), re.M)
        if match:
            return match[1]
    return 'не указана'


def estimate(status, violations, episodes=1, path=NORMS, expected_revision=None):
    if not violations or len(violations) != len(set(violations)):
        raise SystemExit('Укажите каждый состав один раз. Эпизоды оценивайте отдельно.')
    if episodes < 1:
        raise SystemExit('Число эпизодов должно быть положительным.')
    local = revision(path)
    if expected_revision and expected_revision != local:
        raise SystemExit('Другая ревизия. Сверьте таблицу и первичный источник вручную.')
    checked, rows = load_table(path)
    lines = [f'Локальная таблица от {checked}, ревизия {local}. Статус: {STATUS_NAMES[status]}.',
             'Примерно за один состав для одного ответственного лица. Роль сначала проверьте по норме.']
    for key in violations:
        row = find_row(rows, key)
        cell = row[STATUSES[status]]
        if not RANGE.search(cell):
            if cell != 'Не предусмотрен':
                raise SystemExit('Неизвестный формат санкции. Проверьте таблицу вручную.')
            lines.append(f'- {row[0]}: {cell}. В расчёт не входит.')
            continue
        lines.append(f'- {row[0]}: {cell}. Предупреждение за первый раз: {row[5]}.')
    if len(violations) > 1 or episodes > 1:
        lines.append(f'Эпизодов: {episodes}. Не складывайте суммы автоматически. Проверьте действия, '
                     'подведомственность и число контрольных мероприятий (N-05).')
    if set(violations) & AD_LAW:
        lines.append('ФАС может также предписать удалить рекламу (N-07).')
    if 'symbol' in violations:
        foreign = [r for r in rows if FOREIGN_SYMBOL in r[0]]
        if len(foreign) == 1 and foreign[0][STATUSES[status]] != '—':
            sanction = foreign[0][1]
            lines.append(f'Для иностранца или лица без гражданства по {FOREIGN_SYMBOL}: '
                         f'{sanction[0].lower()}{sanction[1:]} (N-15).')
    lines.extend(['Уголовные риски таблица не считает.', DISCLAIMER])
    return '\n'.join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description='Примерный расчёт штрафа по базе gamedev-ads.')
    parser.add_argument('--status', required=True, choices=STATUSES)
    parser.add_argument('--violation', required=True, action='append', choices=VIOLATIONS)
    parser.add_argument('--episodes', type=int, default=1)
    parser.add_argument('--revision', help='Ожидаемая ревизия используемой базы')
    args = parser.parse_args(argv)
    print(estimate(args.status, args.violation, args.episodes, expected_revision=args.revision))


if __name__ == '__main__':
    sys.exit(main())
