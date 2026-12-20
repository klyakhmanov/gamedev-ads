"""Тесты скриптов скилла. Запуск из этой папки: python3 -m unittest -v test_scripts"""
import importlib.util
import random
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from release import NAME, SCRIPTS

SKILL = Path(__file__).resolve().parents[1] / 'skills' / NAME


def load(name):
    spec = importlib.util.spec_from_file_location(name, SKILL / 'scripts' / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fine = load('estimate_fine')
runes = load('runes')


class EstimateTests(unittest.TestCase):
    def test_every_violation_has_one_row(self):
        _, rows = fine.load_table()
        for key in fine.VIOLATIONS:
            with self.subTest(key=key):
                self.assertEqual(len(fine.find_row(rows, key)), 6)

    def test_separate_risks(self):
        _, rows = fine.load_table()
        for status, column in fine.STATUSES.items():
            text = fine.estimate(status, list(fine.VIOLATIONS))
            for key in fine.VIOLATIONS:
                self.assertIn(fine.find_row(rows, key)[column], text)
            self.assertNotIn('Итого', text)
            self.assertTrue(text.endswith(fine.DISCLAIMER))

    def test_episodes_do_not_multiply(self):
        one = fine.estimate('ooo', ['platform'])
        three = fine.estimate('ooo', ['platform'], episodes=3)
        self.assertIn('N-05', three)
        self.assertNotIn('N-05', one)
        self.assertEqual(fine.RANGE.findall(one), fine.RANGE.findall(three))

    def test_revision_and_inputs(self):
        fine.estimate('ooo', ['platform'], expected_revision=fine.revision())
        for keys, n, rev in [(['data','data'], 1, None), (['data'], 0, None),
                             (['platform'], 1, '2000-01-01.1')]:
            with self.assertRaises(SystemExit):
                fine.estimate('ooo', keys, n, expected_revision=rev)

    def test_symbol_mentions_foreigner_sanction(self):
        for status in ('fiz', 'ip'):
            self.assertIn('ч. 3 ст. 20.3', fine.estimate(status, ['symbol']))
        for status in ('ooo', 'msp'):
            self.assertNotIn('ч. 3 ст. 20.3', fine.estimate(status, ['symbol']))
        self.assertNotIn('ч. 3 ст. 20.3', fine.estimate('fiz', ['erid']))

    def test_no_fine_cell_is_skipped(self):
        text = fine.estimate('fiz', ['order'])
        self.assertIn('В расчёт не входит', text)
        self.assertNotIn('Итого', text)

    def test_changed_table_is_read_not_cached(self):
        with tempfile.TemporaryDirectory() as temp:
            norms = Path(temp) / 'norms.md'
            shutil.copy(SKILL / 'references' / 'norms.md', norms)
            text = norms.read_text(encoding='utf-8')
            row = next(l for l in text.splitlines() if 'Нет erid' in l)
            cells = row.split('|')
            cells[2] = ' 1–2 ₽ '  # [0] пусто до первой черты, [1] название
            norms.write_text(text.replace(row, '|'.join(cells)), encoding='utf-8')
            self.assertIn('1–2 ₽', fine.estimate('fiz', ['erid'], path=norms))

    def test_missing_table_fails_loudly(self):
        with tempfile.TemporaryDirectory() as temp:
            norms = Path(temp) / 'norms.md'
            norms.write_text('# Нормы\n', encoding='utf-8')
            with self.assertRaises(SystemExit):
                fine.estimate('fiz', ['erid'], path=norms)


class RuneTests(unittest.TestCase):
    def test_every_reading_has_notice(self):
        for seed in range(50):
            for criminal, notice in [(True, runes.CRIMINAL_NOTICE), (False, runes.NOTICE)]:
                text = runes.render(runes.draw(random.Random(seed)), criminal=criminal)
                self.assertEqual(text.splitlines()[0], notice)
                self.assertEqual(text.count('получайте гадание'), 1)
                self.assertIn('к адвокату' if criminal else 'к юристу', notice)

    def test_spread_shape(self):
        for seed in range(200):
            spread = runes.draw(random.Random(seed))
            names = [s[2][1] for s in spread]
            self.assertIn(len(spread), (3, 4, 5))
            self.assertEqual(len(set(names)), len(names))
            self.assertEqual([s[:2] for s in spread], runes.POSITIONS[len(spread)])
            self.assertFalse(any(flipped and rune[4] is None for _, _, rune, flipped in spread))

    def test_all_sizes_and_flips_happen(self):
        spreads = [runes.draw(random.Random(seed)) for seed in range(300)]
        self.assertEqual({len(s) for s in spreads}, {3, 4, 5})
        self.assertTrue(any(r[3] for s in spreads for r in s))

    def test_elder_futhark(self):
        self.assertEqual(len(runes.FUTHARK), 24)
        self.assertEqual(len({r[0] for r in runes.FUTHARK}), 24)
        counts = {aett: sum(r[2] == aett for r in runes.FUTHARK) for aett in runes.AETTIR}
        self.assertEqual(counts, {aett: 8 for aett in runes.AETTIR})
        self.assertTrue(all(r[3] and r[5] for r in runes.FUTHARK))

    def test_render_gives_material_for_reading(self):
        for seed in range(50):
            spread = runes.draw(random.Random(seed))
            text = runes.render(spread)
            for position, role, rune, flipped in spread:
                self.assertIn(f'{position} ({role})', text)
                self.assertIn(rune[4] if flipped else rune[3], text)
                self.assertIn(rune[5], text)
            self.assertIn('Перевёрнутых рун', text)
            self.assertEqual(sum(k in text for k in ('Преобладает', 'Поровну', 'разных аттов')), 1)
            self.assertTrue(text.endswith('Руны не меняют вердикт, условия и суммы.'))

    def test_real_randomness_by_default(self):
        source = (SKILL / 'scripts' / 'runes.py').read_text(encoding='utf-8')
        self.assertIn('secrets.SystemRandom()', source)
        self.assertIn('Это шутка', runes.render(runes.draw()))


class SkillTextTests(unittest.TestCase):
    def test_skill_explains_every_script(self):
        text = (SKILL / 'SKILL.md').read_text(encoding='utf-8')
        for script in SCRIPTS:
            self.assertIn(f'scripts/{script}', text)
        self.assertIn('Это не юридическая консультация, будьте разумны.', text)
        self.assertIsNone(re.search(r'\bClaude\b', text))


if __name__ == '__main__':
    unittest.main()
