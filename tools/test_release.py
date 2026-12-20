"""Regression tests. Run python3 -m unittest -v test_release from this directory."""
from pathlib import Path
import shutil
import subprocess
import sys
import re
import tempfile
import unittest

from release import NAME

ROOT = Path(__file__).resolve().parent


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.src = Path(temp.name) / NAME
        self.out = self.src.parent / 'site'
        shutil.copytree(ROOT.parent / 'skills' / NAME, self.src)
        self.build()

    def build(self):
        subprocess.run([sys.executable, ROOT/'build_site.py', self.src, self.out],
                       check=True, capture_output=True)

    def verify(self, error=''):
        result = subprocess.run([sys.executable, ROOT/'check.py', self.out],
                                cwd=self.src, text=True, capture_output=True)
        self.assertEqual(result.returncode, int(bool(error)), result.stdout+result.stderr)
        self.assertIn(error or 'расхождений нет', result.stdout+result.stderr)

    def replace(self, path, old, new):
        text = path.read_text(encoding='utf-8')
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, 1), encoding='utf-8')

    def bump_revision(self):
        path = self.src/'SKILL.md'
        import yaml
        meta = yaml.safe_load(path.read_text(encoding='utf-8').split('---', 2)[1])['metadata']
        revision = meta['revision']
        day, serial = revision.split('.')
        self.replace(path, revision, f'{day}.{int(serial)+1}')

    def test_platform_only_update(self):
        self.verify()
        before = (self.out/'index.md').read_text(encoding='utf-8')
        self.replace(self.src/'references/platforms.md', '2026-12-16', '2026-12-17')
        with self.assertRaises(subprocess.CalledProcessError) as failure:
            self.build()
        self.assertIn(b'metadata.revision', failure.exception.stderr)
        self.bump_revision()
        self.build()
        after = (self.out/'index.md').read_text(encoding='utf-8')
        self.assertNotEqual(before, after)
        self.assertIn('platforms.md | 2026-12-17', after)
        self.assertIn('Проверено: 2026-12-16', after)
        self.verify()

    def test_source_mutations(self):
        for file, old, new, error in [
            ('platforms','P-MAX','P-VK','P-VK определена'),
            ('norms','100 000–500 000','800 000–950 000','Перепроверить санкцию'),
            ('scenarios','нового распространения','закрепа','S-19: пропущено'),
            ('scenarios','P-REDDIT','P-MISSING','отсутствует P-MISSING'),
            ('scenarios','N-21','N-99','несуществующую N-99'),
        ]:
            with self.subTest(change=new):
                path = self.src/'references'/(file+'.md')
                original = path.read_bytes()
                self.replace(path, old, new)
                self.bump_revision()
                self.build()
                self.verify(error)
                path.write_bytes(original)

    def test_version_rollback(self):
        index = self.out/'index.md'
        current = re.search(r'^Версия: (\S+)$', index.read_text(encoding='utf-8'), re.M)[0]
        major, minor, _ = current.split(': ')[1].split('.')
        self.replace(index, current, f'Версия: {major}.{int(minor)+10}.0')
        with self.assertRaises(subprocess.CalledProcessError) as failure:
            self.build()
        self.assertIn('Откат версии'.encode(), failure.exception.stderr)
        self.replace(index, f'Версия: {major}.{int(minor)+10}.0', 'Версия: 0.0.1')
        self.build()
        self.assertIn(current, index.read_text(encoding='utf-8'))

    def test_invalid_base_date(self):
        self.replace(self.src/'SKILL.md', 'base_checked: "2026-12-16"', 'base_checked: "2040-01-01"')
        self.verify('base_checked')

    def test_distribution_mutations(self):
        self.replace(self.out/'scenarios.html', 'id="s-19"', 'id="wrong"')
        self.verify('Нет HTML-якоря S-19')
        self.replace(self.out/'index.md', '2026-12-16', '2040-01-01')
        self.verify('index.md: отличается')
        (self.out/(NAME+'.skill')).unlink()
        self.verify('Нет '+NAME+'.skill')
