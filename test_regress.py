# test_regress.py — регрессионные тесты на исправления Д1–Д5.
# Запуск: python test_regress.py
# Ожидание: 11 из 11 пройдено (unittest считает тестовые методы).

import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import converter
import storage


class TestD3UnicodeMinus(unittest.TestCase):
    """Д3: типографский минус и полноширинные цифры не теряют знак."""

    def test_typographic_minus_keeps_sign(self):
        for ch in ('\u2212', '\u2013', '\u2014'):
            filtered = converter.allow_number_chars(ch + '5', False)
            self.assertEqual(filtered, '-5', f'Символ {ch!r} должен стать "-"')
            value = converter.parse_value(filtered, 'temperature')
            self.assertEqual(value, -5.0)

    def test_fullwidth_digits(self):
        filtered = converter.allow_number_chars('\uff11\uff12\uff0c\uff15', False)
        self.assertEqual(filtered, '12,5')


class TestD5LongResult(unittest.TestCase):
    """Д5: слишком длинный результат сокращается."""

    def test_short_result_unchanged(self):
        text, shortened = converter.format_result(3.28084, 5)
        self.assertEqual(text, '3,28084')
        self.assertFalse(shortened)

    def test_long_result_shortened(self):
        value = converter.convert('mass', 10 ** 24, 'т', 'мг')
        text, shortened = converter.format_result(value, 6)
        self.assertTrue(shortened)
        self.assertLessEqual(len(text), 24, 'Результат должен помещаться в карточку')


class TestD4SaveStatus(unittest.TestCase):
    """Д4: функции записи возвращают статус."""

    def test_save_settings_returns_true(self):
        with tempfile.TemporaryDirectory() as d:
            storage.set_data_dir(d)
            self.assertTrue(storage.save_settings(storage.default_settings()))

    def test_save_history_returns_true(self):
        with tempfile.TemporaryDirectory() as d:
            storage.set_data_dir(d)
            self.assertTrue(storage.save_history([]))

    def test_save_returns_false_on_error(self):
        with tempfile.TemporaryDirectory() as d:
            storage.set_data_dir(d)
            with mock.patch('builtins.open', side_effect=OSError('нет доступа')):
                self.assertFalse(storage.save_settings(storage.default_settings()))
                self.assertFalse(storage.save_history([]))


class TestD2DedupByKey(unittest.TestCase):
    """Д2: дубликат определяется по ключу (категория, единицы, значение)."""

    def _entry(self, precision, line):
        return {
            'category': 'length', 'src': 'м', 'dst': 'фут', 'value': 1.0,
            'precision': precision, 'line': line, 'time': '01.01.2026 12:00'
        }

    def test_same_conversion_different_precision_is_repeat(self):
        hist = [self._entry(2, '1,00 м → 3,28 фут')]
        key = storage.entry_key('length', 'м', 'фут', 1.0)
        self.assertTrue(storage.is_repeat(hist, key),
                        'Тот же пересчёт при другой точности — дубликат')

    def test_different_value_is_not_repeat(self):
        hist = [self._entry(2, '1,00 м → 3,28 фут')]
        key = storage.entry_key('length', 'м', 'фут', 2.0)
        self.assertFalse(storage.is_repeat(hist, key))


class TestD1PrecisionInHistory(unittest.TestCase):
    """Д1: точность сохраняется в истории и восстанавливается."""

    def _entry(self, precision):
        return {
            'category': 'length', 'src': 'м', 'dst': 'фут', 'value': 1.0,
            'precision': precision, 'line': 'x', 'time': '01.01.2026 12:00'
        }

    def test_precision_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            storage.set_data_dir(d)
            storage.save_history([self._entry(6)])
            loaded = storage.load_history()
            self.assertEqual(len(loaded), 1)
            self.assertEqual(loaded[0]['precision'], 6)

    def test_invalid_precision_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            storage.set_data_dir(d)
            storage.save_history([self._entry(99)])
            loaded = storage.load_history()
            self.assertEqual(len(loaded), 0, 'Запись с недопустимой точностью отбрасывается')


if __name__ == '__main__':
    unittest.main(verbosity=2)