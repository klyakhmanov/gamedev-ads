import json
from pathlib import Path
import tempfile
import subprocess
import sys
import unittest
from zipfile import ZipFile

from release import DIST, MIRROR, NAME, WEB, metadata, package_files
from support import citations, inputs, register, tools

SRC = Path(__file__).resolve().parents[1]/'skills'/NAME
REF = SRC/'references'


class SupportTests(unittest.TestCase):
    def test_inventory(self):
        uses = citations(REF)
        output = register(REF)
        self.assertIn('Без повторной сверки', output)
        self.assertEqual(set(uses), {s for s in output.splitlines() if s.startswith('http')})
        self.assertTrue(any({'N-13', 'N-14'} <= uses[url] for url in uses))

    def test_form_data(self):
        meta, _ = metadata(SRC)
        data = json.loads(inputs(REF, meta))
        self.assertEqual(len(data['platforms']), 23)
        self.assertEqual(len(data['fines']), 8)
        self.assertEqual(len(data['statuses']), 4)
        self.assertEqual(data['revision'], meta['revision'])
        body = tools(REF, meta)
        self.assertNotIn('__DATA__', body)
        for word in ('innerHTML', 'fetch(', 'localStorage', 'XMLHttpRequest', 'sendBeacon'):
            self.assertNotIn(word, body)
        groups = {p['group'] for p in data['platforms']}
        for expected in ('С отсрочкой', 'Ограничены', 'Ограничение не установлено по сведениям базы'):
            self.assertIn(expected, groups)
            self.assertIn(f"p.group==='{expected}'", body)
        meta_block = body.split("if (pay === 'meta')", 1)[1].split('} else', 1)[0].lower()
        self.assertNotIn('сохран', meta_block)
        self.assertNotIn('удал', meta_block)

    def test_dist_matches_build(self):
        root = SRC.parents[1]
        with tempfile.TemporaryDirectory() as stage:
            subprocess.run([sys.executable, root/'tools'/'build_site.py', SRC, stage],
                           check=True, capture_output=True)
            for name in DIST:
                self.assertEqual((root/'dist'/name).read_bytes(),
                                 (Path(stage)/name).read_bytes(), name)

    def test_mirror_addresses(self):
        text = (SRC/'SKILL.md').read_text(encoding='utf-8')
        index = (SRC.parents[1]/'dist'/'index.md').read_text(encoding='utf-8')
        for name in ('index.md', *WEB):
            self.assertIn(MIRROR + name, text)
        for name in WEB:
            self.assertIn(f'- {MIRROR}{name} |', index)

    def test_dialog_instructions(self):
        text = (SRC/'SKILL.md').read_text(encoding='utf-8')
        for rule in ['уже этот ответ и каждый последующий', 'ничего не говори об удалении',
                     'это решает адвокат', 'Не чаще раза за разговор', '--criminal']:
            self.assertIn(rule, text)
        fresh = text.split('## Свежесть', 1)[1].split('\n## ', 1)[0]
        for rule in ['В сторону осторожности', 'Применяй сразу', 'В сторону смягчения',
                     'больше не пытайся', 'решение строй по встроенному значению',
                     'направление которого неясно', 'без него это изменение отклони']:
            self.assertIn(rule, fresh)
        for rule in ['старшее', 'Старшее число другое', 'один раз за разговор',
                     'Сам ничего не скачивай', 'нет в твоих локальных файлах',
                     'https://github.com/klyakhmanov/gamedev-ads/raw/main/dist/' + NAME + '.zip']:
            self.assertIn(rule, fresh)
        self.assertNotIn('той же версии скилла', fresh)
        warning = text.split('## Первая строка при уголовном риске', 1)[1].split('\n> ', 1)[1].split('\n', 1)[0]
        self.assertNotIn('удал', warning.lower())
