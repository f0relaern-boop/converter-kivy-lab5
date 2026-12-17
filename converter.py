# converter.py — бизнес-логика: фильтр ввода, валидация, пересчёт и форматирование.
import math
import unicodedata

from units import LINEAR_UNITS, CURRENCY_RATES, MAX_VALUE_LEN

# Максимум знаков после запятой при возврате числа в поле ввода.
INPUT_PRECISION = 6
ALLOWED_CHARS = '0123456789.,-'      # допустимые символы поля ввода
MINUS_ALIASES = '\u2212\u2013\u2014'  # типографские минусы приводим к ASCII
RESULT_MAX_LEN = 24                  # длиннее — экспоненциальная запись


def allow_number_chars(text, from_undo):
    """Фильтр TextInput: нормализуем Unicode и оставляем цифры, точку, запятую, минус.

    NFKC приводит полноширинные цифры к обычным, типографские минусы
    заменяем на ASCII: иначе вставка «−5» теряла знак и меняла смысл.
    """
    text = unicodedata.normalize('NFKC', text)
    for ch in MINUS_ALIASES:
        text = text.replace(ch, '-')
    return ''.join(ch for ch in text if ch in ALLOWED_CHARS)


def parse_value(text, category):
    """Преобразует строку в число. При ошибке — ValueError с текстом для пользователя."""
    cleaned = text.strip().replace(',', '.')  # допускаем запятую как разделитель
    if cleaned in ('', '-', '.', '-.'):
        raise ValueError('Введите число')
    try:
        value = float(cleaned)
    except ValueError:
        raise ValueError('Некорректное число')
    if not math.isfinite(value):
        raise ValueError('Слишком большое число')
    if category != 'temperature' and value < 0:
        raise ValueError('Допустимы только значения ≥ 0')
    return value


def to_celsius(value, unit):
    """Перевод температуры в градусы Цельсия."""
    if unit == '°C':
        return value
    if unit == '°F':
        return (value - 32.0) * 5.0 / 9.0
    return value - 273.15  # K


def from_celsius(value, unit):
    """Перевод температуры из градусов Цельсия."""
    if unit == '°C':
        return value
    if unit == '°F':
        return value * 9.0 / 5.0 + 32.0
    return value + 273.15  # K


def convert(category, value, src, dst):
    """Пересчёт значения между единицами. Ошибки — ValueError с текстом для пользователя."""
    if category == 'temperature':
        celsius = to_celsius(value, src)
        if celsius < -273.15 - 1e-9:  # допуск на погрешность float
            raise ValueError('Ниже абсолютного нуля')
        result = from_celsius(celsius, dst)
    else:
        # Длина, масса и валюта пересчитываются через базовую единицу.
        table = CURRENCY_RATES if category == 'currency' else LINEAR_UNITS[category]
        result = value * table[src][1] / table[dst][1]
    # Страховка: конечное входное значение на краю диапазона может дать inf
    # (например, 1e308 т → мг). Сообщаем пользователю, а не показываем «inf».
    if not math.isfinite(result):
        raise ValueError('Слишком большое число')
    return result


def format_number(value, precision):
    """Формат результата: тысячи — пробелом, дробная часть — запятой."""
    if round(value, precision) == 0:
        value = 0.0  # убираем «минус ноль» при округлении
    return f'{value:,.{precision}f}'.replace(',', ' ').replace('.', ',')


def format_result(value, precision):
    """Текст для карточки результата и признак сокращения.

    Длиннее RESULT_MAX_LEN символов полная запись не влезает в карточку —
    показываем экспоненциальную форму, полная строка остаётся в истории.
    """
    text = format_number(value, precision)
    if len(text) <= RESULT_MAX_LEN:
        return text, False
    return f'{value:.4e}'.replace('.', ','), True


def to_input_text(value):
    """Число в строку для поля ввода: без экспоненты, без лишних нулей.

    Возвращает None, если число нельзя подставить без искажения:
    целая часть длиннее лимита поля или значение округляется до нуля.
    Обрезать цифры нельзя — изменился бы порядок величины.
    """
    for precision in range(INPUT_PRECISION, -1, -1):
        text = f'{value:.{precision}f}'
        if precision > 0:
            text = text.rstrip('0').rstrip('.')
        if text in ('-0', ''):
            text = '0'
        if text == '0' and value != 0:
            return None  # слишком малое число: подстановка обнулила бы результат
        if len(text) <= MAX_VALUE_LEN:
            return text
    return None  # слишком большое число: целая часть не помещается в поле