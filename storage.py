# storage.py — чтение и запись JSON-файлов приложения с проверкой повреждённых данных.
import json
import math
import os

from units import CATEGORIES, DEFAULT_UNITS, unit_names, MAX_VALUE_LEN

SETTINGS_FILE = 'settings.json'
HISTORY_FILE = 'history.json'
HISTORY_LIMIT = 5      # дополнительное условие варианта: пять последних пересчётов
MAX_PRECISION = 6

# Каталог данных по умолчанию — каталог проекта (для запуска на ПК).
_data_dir = os.path.dirname(os.path.abspath(__file__))


def set_data_dir(directory):
    """Каталог данных: на Android — приватный каталог приложения (user_data_dir)."""
    global _data_dir
    try:
        os.makedirs(directory, exist_ok=True)
        _data_dir = directory
    except OSError:
        pass  # остаёмся в каталоге проекта


def _path(filename):
    """Полный путь к файлу данных в выбранном каталоге."""
    return os.path.join(_data_dir, filename)


def default_settings():
    """Настройки первого запуска."""
    return {
        'category': 'length',
        'units': {cat: list(pair) for cat, pair in DEFAULT_UNITS.items()},
        'precision': 2,
        'value': '1',
    }


def _read_json(path, fallback):
    """Чтение JSON; при отсутствии или повреждении файла — запасное значение."""
    if not os.path.exists(path):
        return fallback
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return fallback


def load_settings():
    """Загрузка настроек с проверкой типа и значения каждого поля."""
    data = _read_json(_path(SETTINGS_FILE), None)
    settings = default_settings()
    if not isinstance(data, dict):
        return settings
    category = data.get('category')
    # isinstance обязателен: нестроковое значение (список/словарь) из повреждённого
    # файла нехешируемо и вызвало бы TypeError при проверке вхождения в словарь.
    if isinstance(category, str) and category in CATEGORIES:
        settings['category'] = category
    precision = data.get('precision')
    if (isinstance(precision, int) and not isinstance(precision, bool)
            and 0 <= precision <= MAX_PRECISION):
        settings['precision'] = precision
    value = data.get('value')
    if (isinstance(value, str) and len(value) <= MAX_VALUE_LEN
            and all(ch in '0123456789.,-' for ch in value)):
        settings['value'] = value
    saved_units = data.get('units')
    if isinstance(saved_units, dict):
        for cat in CATEGORIES:
            pair = saved_units.get(cat)
            names = unit_names(cat)
            if (isinstance(pair, list) and len(pair) == 2
                    and pair[0] in names and pair[1] in names):
                settings['units'][cat] = pair
    return settings


def save_settings(settings):
    """Немедленная запись настроек; False — отказ записи (сообщает интерфейс)."""
    try:
        with open(_path(SETTINGS_FILE), 'w', encoding='utf-8') as f:
            json.dump(settings, f, ensure_ascii=False, indent=2)
        return True
    except OSError:
        return False


def entry_key(category, src, dst, value):
    """Ключ пересчёта: не зависит от точности форматирования строки."""
    return (category, src, dst, float(value))


def is_repeat(history, key):
    """True, если последняя запись истории описывает тот же пересчёт."""
    if not history:
        return False
    prev = history[0]
    return entry_key(prev['category'], prev['src'], prev['dst'],
                     prev['value']) == key


def load_history():
    """Загрузка истории: проверяем каждую запись, отбираем не более пяти валидных."""
    data = _read_json(_path(HISTORY_FILE), [])
    if not isinstance(data, list):
        return []
    result = []
    for item in data:
        if not isinstance(item, dict):
            continue
        needed = ('category', 'src', 'dst', 'value', 'line', 'time')
        if not all(key in item for key in needed):
            continue
        category = item['category']
        # Защита от TypeError: нехешируемая категория из повреждённого файла.
        if not isinstance(category, str) or category not in CATEGORIES:
            continue
        names = unit_names(category)
        if item['src'] not in names or item['dst'] not in names:
            continue
        value = item['value']
        if (isinstance(value, bool) or not isinstance(value, (int, float))
                or not math.isfinite(value)):
            continue
        if not isinstance(item['line'], str) or not isinstance(item['time'], str):
            continue
        # Защита разметки Kivy: квадратные скобки запрещены в обоих текстовых полях.
        if any(ch in item['line'] + item['time'] for ch in '[]'):
            continue
        # Точность необязательна (записи прежних версий), но если есть — проверяем.
        precision = item.get('precision')
        if precision is not None and (isinstance(precision, bool)
                or not isinstance(precision, int)
                or not 0 <= precision <= MAX_PRECISION):
            continue
        result.append(item)
        if len(result) == HISTORY_LIMIT:
            break
    return result


def save_history(history):
    """Запись истории (не более пяти записей); False — отказ записи."""
    try:
        with open(_path(HISTORY_FILE), 'w', encoding='utf-8') as f:
            json.dump(history[:HISTORY_LIMIT], f, ensure_ascii=False, indent=2)
        return True
    except OSError:
        return False