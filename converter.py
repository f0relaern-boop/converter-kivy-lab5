# converter.py — бизнес-логика: фильтр ввода, валидация, пересчёт и форматирование.
import math

from units import LINEAR_UNITS, CURRENCY_RATES, MAX_VALUE_LEN

# Максимум знаков после запятой при возврате числа в поле ввода.
INPUT_PRECISION = 6


def allow_number_chars(text, from_undo):
    """Фильтр TextInput: пропускаем только цифры, точку, запятую и минус."""
    return ''.join(ch for ch in text if ch in '0123456789.,-')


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
        return from_celsius(celsius, dst)
    # Длина, масса и валюта пересчитываются через базовую единицу.
    table = CURRENCY_RATES if category == 'currency' else LINEAR_UNITS[category]
    return value * table[src][1] / table[dst][1]


def format_number(value, precision):
    """Формат результата: тысячи — пробелом, дробная часть — запятой."""
    if round(value, precision) == 0:
        value = 0.0  # убираем «минус ноль» при округлении (например, -0,5 при точности 0)
    return f'{value:,.{precision}f}'.replace(',', ' ').replace('.', ',')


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