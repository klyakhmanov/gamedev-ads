"""Optional smoke test. Install Playwright and Chromium, then run python3 smoke_browser.py."""
import shutil
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright


def exercise(page, html, width):
    errors, requests = [], []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('request', lambda request: requests.append(request.url))
    page.clock.set_fixed_time('2026-12-17T10:00:00Z')
    page.set_content(html)

    def pick(key, value):
        page.select_option('#'+key, value)

    def result():
        return page.inner_text('#status')

    assert page.locator('#service option').count() == 23
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    pick('service', 'P-TELEGRAM')
    assert 'до конца 2026' in result()
    page.fill('#day', '2027-01-01')
    assert 'закончился' in result()
    pick('geo', 'foreign')
    pick('pay', 'meta')
    meta_out = result()
    assert meta_out.startswith('СТОП.') and 'адвокату' in meta_out
    assert 'сохран' not in meta_out.lower() and 'удал' not in meta_out.lower(), meta_out
    assert 'Повторите проверку' not in meta_out, meta_out
    pick('pay', 'none')
    pick('geo', 'ru')
    pick('service', 'P-STEAM')
    for day, expected in [('2027-01-15', 'отчётность'), ('2027-01-16', 'более 30'),
                          ('2027-03-16', 'более 30'), ('2027-03-17', '90 дней')]:
        page.fill('#day', day)
        assert expected in result(), (day, result())
    page.fill('#day', '2026-12-17')
    pick('service', 'P-ITCH')
    assert 'отложите' in result()
    pick('service', 'P-DISCORD')
    assert 'нельзя' in result()
    page.fill('#game', '<img src=x onerror=alert()>')
    assert '<img' in page.input_value('#draft') and page.locator('img').count() == 0
    for lang in ('ru', 'en'):
        pick('language', lang)
        for channel in ('email', 'curator'):
            pick('channel', channel)
            text = page.input_value('#draft')
            assert ('Curator Connect' in text) == (channel == 'curator')
            assert (('[key]' if lang == 'en' else '[ключ]') in text) == (channel == 'email')
    fines_count = page.evaluate('data.fines.length')
    assert fines_count == 8
    for i in range(fines_count):
        pick('offence', str(i))
        for j in range(1, 5):
            pick('person', str(j))
            cell = page.evaluate(f'data.fines[{i}][{j}]')
            out = page.inner_text('#amount').lower()
            if cell in ('Не предусмотрен', '—'):
                assert 'не предусмотрена' in out and 'примерно' not in out, (i, j, out)
            else:
                assert cell.lower() in out, (i, j, out)
                assert ('примерно' in out) == ('₽' in cell), (i, j, out)
    assert not requests and not errors, (requests, errors)
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    print('OK', width, '23 platform rows, date/geo/payment gates, 4 drafts, 32 cells, 0 requests')


if __name__ == '__main__':
    site = Path(sys.argv[1])
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for width in [375, 1280]:
            page = browser.new_page(viewport={'width': width, 'height': 920})
            exercise(page, (site/'tools.html').read_text(encoding='utf-8'), width)
            page.close()
        browser.close()
