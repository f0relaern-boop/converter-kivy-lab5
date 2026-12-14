# test_app.py — автоматизированные тесты конвертера величин и валют (вариант 5).
# Проверяет модель данных, пересчёт, валидацию, форматирование и хранилище.
# Kivy не требуется: тестируются модули units, converter, storage без интерфейса.
# Реальные данные приложения не затрагиваются: хранилище переключается во временный каталог.
# Запуск:  python test_app.py   (из папки проекта, с выбранным интерпретатором .venv)
# Результат: таблица в консоли + файл test_report.md для пояснительной записки.
import datetime
import json
import math
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import units
import converter
import storage

RESULTS = []          # строки таблицы тестирования
_counter = 0


def record(scenario, inputs, expected, actual, ok):
    """Добавить строку в таблицу тестирования (нумерация автоматическая)."""
    global _counter
    _counter += 1
    RESULTS.append({'num': _counter, 'scenario': scenario, 'inputs': inputs,
                    'expected': expected, 'actual': actual,
                    'ok': bool(ok)})


def close(a, b):
    """Сравнение чисел с допуском на погрешность float."""
    return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)


def error_of(func, *args):
    """Вернуть текст ValueError либо None, если ошибки не было."""
    try:
        func(*args)
        return None
    except ValueError as error:
        return str(error)


def show(value):
    """Число в виде, как его показывает приложение (6 знаков)."""
    return converter.format_number(value, 6)


# ---------------------------------------------------------------- Р1: модель данных
def test_model():
    cats = list(units.CATEGORIES)
    ok = cats == ['length', 'mass', 'temperature', 'currency']
    titles = ', '.join(units.CATEGORIES[c]['title'] for c in cats)
    record('Категории величин и валют', 'CATEGORIES',
           'Длина, Масса, Температура, Валюта', titles, ok)

    counts = {c: len(units.unit_names(c)) for c in cats}
    ok = (counts['length'] >= 5 and counts['mass'] >= 5
          and counts['temperature'] == 3 and counts['currency'] >= 5)
    record('Число единиц в категориях', 'unit_names()',
           'длина/масса/валюта ≥ 5, температура = 3', str(counts), ok)

    ok = all(u in units.unit_names(c) for c, pair in units.DEFAULT_UNITS.items() for u in pair)
    record('Пары единиц по умолчанию', 'DEFAULT_UNITS',
           'каждая пара существует в своей категории', 'все пары валидны' if ok else 'ошибка', ok)

    ok = (units.LINEAR_UNITS['length']['м'][1] == 1.0
          and units.LINEAR_UNITS['mass']['кг'][1] == 1.0
          and units.CURRENCY_RATES['RUB'][1] == 1.0)
    record('Базовые единицы', 'м, кг, RUB', 'коэффициент = 1', 'все = 1' if ok else 'ошибка', ok)

    ok = (units.unit_title('length', 'фут') == 'фут'
          and units.unit_title('temperature', 'K') == 'Кельвин'
          and units.unit_title('currency', 'USD') == 'Доллар США')
    record('Полные названия единиц', 'unit_title()',
           'фут / Кельвин / Доллар США', 'совпадает' if ok else 'ошибка', ok)


# ---------------------------------------------------------------- Р2: пересчёт
def test_convert():
    cases = [
        ('Длина: метры в футы', 'length', 1, 'м', 'фут', 1 / 0.3048),
        ('Длина: мили в километры', 'length', 1, 'миля', 'км', 1.609344),
        ('Длина: сантиметры в дюймы', 'length', 2.54, 'см', 'дюйм', 1.0),
        ('Масса: килограммы в фунты', 'mass', 1, 'кг', 'фунт', 1 / 0.45359237),
        ('Масса: тонны в килограммы', 'mass', 1, 'т', 'кг', 1000.0),
        ('Масса: граммы в килограммы', 'mass', 1000, 'г', 'кг', 1.0),
    ]
    for name, cat, value, src, dst, expected in cases:
        result = converter.convert(cat, value, src, dst)
        record(name, f'{value} {src} → {dst}', show(expected), show(result), close(result, expected))

    temp_cases = [
        ('Температура: кипение воды', 100, '°C', '°F', 212.0),
        ('Температура: точка совпадения шкал', -40, '°C', '°F', -40.0),
        ('Температура: Цельсий в Кельвин', 0, '°C', 'K', 273.15),
        ('Температура: замерзание воды', 32, '°F', '°C', 0.0),
        ('Температура: Кельвин в Цельсий', 300, 'K', '°C', 26.85),
    ]
    for name, value, src, dst, expected in temp_cases:
        result = converter.convert('temperature', value, src, dst)
        record(name, f'{value} {src} → {dst}', show(expected), show(result), close(result, expected))

    cur_cases = [
        ('Валюта: доллары в рубли', 1, 'USD', 'RUB', 91.50),
        ('Валюта: рубли в доллары', 91.50, 'RUB', 'USD', 1.0),
        ('Валюта: кросс-курс USD → EUR', 1, 'USD', 'EUR', 91.50 / 99.20),
        ('Валюта: иены в рубли', 100, 'JPY', 'RUB', 61.0),
    ]
    for name, value, src, dst, expected in cur_cases:
        result = converter.convert('currency', value, src, dst)
        record(name, f'{value} {src} → {dst}', show(expected), show(result), close(result, expected))

    ok = all(close(converter.convert(c, 7.5, u, u), 7.5)
             for c, u in [('length', 'м'), ('mass', 'кг'), ('temperature', '°C'), ('currency', 'USD')])
    record('Пересчёт единицы в саму себя', '7,5 X → X (4 категории)', '7,5', 'совпадает' if ok else 'ошибка', ok)

    ok = all(close(converter.convert(c, 0, s, d), 0)
             for c, s, d in [('length', 'м', 'фут'), ('mass', 'кг', 'фунт'),
                             ('currency', 'USD', 'RUB')])
    record('Граница: ноль', '0 (длина, масса, валюта)', '0', 'совпадает' if ok else 'ошибка', ok)

    result = converter.convert('temperature', -273.15, '°C', 'K')
    record('Граница: абсолютный ноль допустим', '-273,15 °C → K', '0', show(result), close(result, 0))

    msg1 = error_of(converter.convert, 'temperature', -274, '°C', 'K')
    msg2 = error_of(converter.convert, 'temperature', -500, 'K', '°C')
    msg3 = error_of(converter.convert, 'temperature', -460, '°F', '°C')
    ok = all(m == 'Ниже абсолютного нуля' for m in (msg1, msg2, msg3))
    record('Ниже абсолютного нуля', '-274 °C; -500 K; -460 °F',
           '«Ниже абсолютного нуля» (3 случая)', 'совпадает' if ok else str((msg1, msg2, msg3)), ok)

    result = converter.convert('mass', 1e24, 'т', 'мг')
    record('Граница: очень большое число', '10^24 т → мг', '10^33 (без переполнения)',
           f'{result:.3e}', close(result, 1e33))


# ---------------------------------------------------------------- Р4: валидация
def test_validation():
    ok = (converter.parse_value('12.5', 'length') == 12.5
          and converter.parse_value('12,5', 'length') == 12.5
          and converter.parse_value(' 7 ', 'mass') == 7.0)
    record('Ввод числа: точка, запятая, пробелы', "'12.5'; '12,5'; ' 7 '",
           '12.5; 12.5; 7', 'совпадает' if ok else 'ошибка', ok)

    msgs = [error_of(converter.parse_value, t, 'length') for t in ('', '-', '.', '-.', '   ')]
    ok = all(m == 'Введите число' for m in msgs)
    record('Пустой и неполный ввод', "''; '-'; '.'; '-.'; '   '",
           '«Введите число» (5 случаев)', 'совпадает' if ok else str(msgs), ok)

    msgs = [error_of(converter.parse_value, t, 'length') for t in ('1.2.3', '--5', '1,2,3')]
    ok = all(m == 'Некорректное число' for m in msgs)
    record('Некорректное число', "'1.2.3'; '--5'; '1,2,3'",
           '«Некорректное число» (3 случая)', 'совпадает' if ok else str(msgs), ok)

    msgs = [error_of(converter.parse_value, '-5', c) for c in ('length', 'mass', 'currency')]
    temp_ok = converter.parse_value('-5', 'temperature') == -5.0
    ok = all(m == 'Допустимы только значения ≥ 0' for m in msgs) and temp_ok
    record('Отрицательные значения', "'-5' во всех категориях",
           'запрет кроме температуры; -5 °C допустимо', 'совпадает' if ok else str(msgs), ok)

    msg = error_of(converter.parse_value, '1' + '0' * 400, 'length')
    record('Переполнение числа', '1 и 400 нулей', '«Слишком большое число»', str(msg),
           msg == 'Слишком большое число')

    filtered = converter.allow_number_chars('12aбв!e+ ', False)
    kept = converter.allow_number_chars('1,5-.', False)
    ok = filtered == '12' and kept == '1,5-.'
    record('Фильтр символов ввода', "'12aбв!e+ '; '1,5-.'", "'12'; '1,5-.'",
           f"'{filtered}'; '{kept}'", ok)


# ---------------------------------------------------------------- Р8: форматирование
def test_format():
    cases = [
        (1234.5678, 2, '1 234,57'),
        (1234567.891, 3, '1 234 567,891'),
        (0.0, 2, '0,00'),
    ]
    for value, precision, expected in cases:
        actual = converter.format_number(value, precision)
        record('Формат результата', f'{value}; точность {precision}', expected, actual, actual == expected)

    cases = [(-0.5, 0, '0'), (-0.001, 2, '0,00'), (0.5, 0, '0'), (1.5, 0, '2')]
    ok = all(converter.format_number(v, p) == e for v, p, e in cases)
    record('Округление и «минус ноль»', '-0,5 (т.0); -0,001 (т.2); 0,5 (т.0); 1,5 (т.0)',
           "'0'; '0,00'; '0'; '2'", 'совпадает' if ok else 'ошибка', ok)

    cases = [
        (3.280839895013123, '3.28084'),
        (2.0, '2'),
        (0.0, '0'),
        (-0.0, '0'),
    ]
    for value, expected in cases:
        actual = converter.to_input_text(value)
        record('Число в строку для поля ввода', str(value), expected, str(actual), actual == expected)

    ok = (converter.to_input_text(1e-9) is None
          and converter.to_input_text(1e-7) is None)
    record('Подстановка слишком малого числа', '10^-9; 10^-7',
           'None (подстановка пропускается)', 'None; None' if ok else 'ошибка', ok)

    ok = (converter.to_input_text(1e23) is not None
          and converter.to_input_text(1e25) is None
          and converter.to_input_text(1e33) is None)
    record('Граница длины поля (24 символа)', '10^23; 10^25; 10^33',
           '10^23 помещается; 10^25 и 10^33 → None', 'совпадает' if ok else 'ошибка', ok)


# ---------------------------------------------------------------- Р5, Р6: хранилище
def make_entry(i, category='length', src='м', dst='фут'):
    """Валидная запись истории для тестов."""
    return {'category': category, 'src': src, 'dst': dst, 'value': float(i),
            'line': f'{i} {src} → {i} {dst}', 'time': '11.12.2026 12:00'}


def test_storage(tmp):
    storage.set_data_dir(tmp)

    settings = storage.load_settings()
    history = storage.load_history()
    ok = (settings == storage.default_settings() and history == [])
    record('Первый запуск (файлов нет)', 'пустой каталог данных',
           'настройки по умолчанию, история пуста', 'совпадает' if ok else 'ошибка', ok)

    prefs = storage.default_settings()
    prefs.update({'category': 'currency', 'precision': 4, 'value': '100'})
    prefs['units']['currency'] = ['USD', 'EUR']
    storage.save_settings(prefs)
    history = [make_entry(i) for i in (1, 2, 3)]
    storage.save_history(history)
    loaded_prefs = storage.load_settings()
    loaded_history = storage.load_history()
    ok = loaded_prefs == prefs and loaded_history == history
    record('Перезапуск: настройки и история', 'валюта USD→EUR, точность 4, значение 100; 3 записи',
           'полное совпадение после повторной загрузки', 'совпадает' if ok else 'ошибка', ok)

    ok = (storage.HISTORY_LIMIT == 5 and storage.MAX_PRECISION == 6)
    record('Константы варианта', 'HISTORY_LIMIT; MAX_PRECISION', '5; 6',
           f'{storage.HISTORY_LIMIT}; {storage.MAX_PRECISION}', ok)

    seven = [make_entry(i) for i in range(1, 8)]
    storage.save_history(seven)
    with open(os.path.join(tmp, storage.HISTORY_FILE), encoding='utf-8') as f:
        on_disk = json.load(f)
    loaded = storage.load_history()
    ok = (len(on_disk) == 5 and len(loaded) == 5
          and [e['value'] for e in loaded] == [1.0, 2.0, 3.0, 4.0, 5.0])
    record('Лимит истории — пять записей', 'сохранение 7 записей',
           'в файле и при загрузке ровно 5 (первые пять)', f'файл: {len(on_disk)}, загрузка: {len(loaded)}', ok)

    with open(os.path.join(tmp, storage.SETTINGS_FILE), 'w', encoding='utf-8') as f:
        f.write('{битый json')
    ok = storage.load_settings() == storage.default_settings()
    record('Повреждённый settings.json', 'некорректный JSON',
           'настройки по умолчанию, без падения', 'совпадает' if ok else 'ошибка', ok)

    bad_categories = [{'category': []}, {'category': {}}, {'category': 42}, {'category': 'volume'}]
    ok = True
    for data in bad_categories:
        with open(os.path.join(tmp, storage.SETTINGS_FILE), 'w', encoding='utf-8') as f:
            json.dump(data, f)
        try:
            ok = ok and storage.load_settings()['category'] == 'length'
        except Exception:
            ok = False
    record('Невалидная категория в файле', '[]; {}; 42; "volume"',
           'категория по умолчанию, без TypeError', 'совпадает' if ok else 'ошибка', ok)

    with open(os.path.join(tmp, storage.SETTINGS_FILE), 'w', encoding='utf-8') as f:
        json.dump({'precision': 99, 'value': 'abc', 'units': {'length': ['м', 'литр']}}, f)
    s = storage.load_settings()
    ok = s['precision'] == 2 and s['value'] == '1' and s['units']['length'] == ['м', 'фут']
    record('Невалидные поля настроек', 'точность 99; значение "abc"; единица "литр"',
           'каждое поле заменено значением по умолчанию', 'совпадает' if ok else 'ошибка', ok)

    with open(os.path.join(tmp, storage.SETTINGS_FILE), 'w', encoding='utf-8') as f:
        json.dump({'precision': True}, f)
    ok = storage.load_settings()['precision'] == 2
    record('Логическое значение вместо точности', 'precision = true', 'точность по умолчанию (2)',
           'совпадает' if ok else 'ошибка', ok)

    with open(os.path.join(tmp, storage.HISTORY_FILE), 'w', encoding='utf-8') as f:
        f.write('[не json')
    ok = storage.load_history() == []
    record('Повреждённый history.json', 'некорректный JSON', 'пустая история, без падения',
           'совпадает' if ok else 'ошибка', ok)

    good = make_entry(1)
    bad_items = [
        'строка вместо записи',
        {'category': [], 'src': 'м', 'dst': 'фут', 'value': 1, 'line': 'x', 'time': 't'},
        {'category': 'length', 'src': 'м', 'dst': 'литр', 'value': 1, 'line': 'x', 'time': 't'},
        {'category': 'length', 'src': 'м', 'dst': 'фут', 'value': True, 'line': 'x', 'time': 't'},
        {'category': 'length', 'src': 'м', 'dst': 'фут', 'value': '1', 'line': 'x', 'time': 't'},
        {'category': 'length', 'src': 'м', 'dst': 'фут', 'value': 1, 'line': '[b]инъекция[/b]', 'time': 't'},
        {'category': 'length', 'src': 'м', 'dst': 'фут', 'value': 1, 'line': 'x', 'time': '[color=ff0000]t[/color]'},
        {'category': 'length', 'src': 'м', 'value': 1, 'line': 'x', 'time': 't'},
    ]
    with open(os.path.join(tmp, storage.HISTORY_FILE), 'w', encoding='utf-8') as f:
        json.dump([good] + bad_items, f, ensure_ascii=False)
    try:
        loaded = storage.load_history()
        ok = loaded == [good]
        actual = f'загружено {len(loaded)} (только валидная)'
    except Exception as error:
        ok, actual = False, f'падение: {error}'
    record('Фильтрация повреждённых записей истории', '1 валидная + 8 повреждённых',
           'остаётся 1 валидная, без падения', actual, ok)

    with open(os.path.join(tmp, storage.HISTORY_FILE), 'w', encoding='utf-8') as f:
        json.dump({'not': 'a list'}, f)
    ok = storage.load_history() == []
    record('История: не список в файле', 'словарь вместо списка', 'пустая история',
           'совпадает' if ok else 'ошибка', ok)

    prefs = storage.default_settings()
    prefs['value'] = '42'
    storage.save_settings(prefs)
    with open(os.path.join(tmp, storage.SETTINGS_FILE), encoding='utf-8') as f:
        ok = json.load(f)['value'] == '42'
    record('Немедленная запись на диск', 'изменение значения → save_settings',
           'файл обновлён сразу (уход в фон не теряет данные)', 'совпадает' if ok else 'ошибка', ok)


# ---------------------------------------------------------------- сценарии приложения
def test_scenarios():
    result = converter.convert('length', 1, 'м', 'фут')
    text = converter.to_input_text(result)
    back = converter.convert('length', converter.parse_value(text, 'length'), 'фут', 'м')
    ok = text == '3.28084' and abs(back - 1.0) < 1e-4
    record('«Обмен единиц»: прямой и обратный пересчёт', '1 м → фут → обмен → фут → м',
           '3.28084; обратно ≈ 1 (погрешность < 0,0001)', f'{text}; {show(back)}', ok)

    big = converter.convert('mass', 1e24, 'т', 'мг')
    ok = converter.to_input_text(big) is None
    record('«Обмен единиц»: результат не помещается', '10^24 т → мг (33 знака)',
           'подстановка пропущена (None), число не искажено', 'None' if ok else 'ошибка', ok)

    entry = make_entry(5, 'currency', 'USD', 'RUB')
    text = converter.to_input_text(entry['value'])
    result = converter.convert(entry['category'], converter.parse_value(text, entry['category']),
                               entry['src'], entry['dst'])
    ok = text == '5' and close(result, 457.5)
    record('«Повторить»: восстановление записи', '5 USD → RUB из истории', '457,5', show(result), ok)


# ---------------------------------------------------------------- ручной чек-лист интерфейса
MANUAL_CHECKLIST = [
    'Кнопки категорий переключают экран, акцентный цвет меняется (длина/масса/температура/валюта).',
    'Результат пересчитывается мгновенно при вводе цифр, без кнопки «Рассчитать».',
    'Стрелки < > листают единицы по кругу; нажатие на единицу открывает список всех единиц.',
    '«Обмен единиц» меняет единицы местами и подставляет результат в поле ввода.',
    'Кнопки − и + меняют точность 0–6; результат округляется сразу.',
    'Enter или «В историю» добавляет запись; шестая запись вытесняет самую старую (счётчик n/5).',
    'При пустой истории видно сообщение «История пуста…», кнопка «Очистить» неактивна.',
    '«Очистить» спрашивает подтверждение; «Отмена» ничего не удаляет.',
    '«Повторить» восстанавливает категорию, единицы и значение записи.',
    'Закрыть и снова открыть приложение: категория, единицы, точность, значение и история на месте.',
]


# ---------------------------------------------------------------- вывод таблицы
def print_table():
    widths = (3, 36, 34, 36, 34, 8)
    headers = ('№', 'Сценарий', 'Входные данные', 'Ожидаемый результат', 'Фактический результат', 'Вывод')

    def cut(text, width):
        text = str(text).replace('\n', ' ')
        return text if len(text) <= width else text[:width - 1] + '…'

    def row(cells):
        return ' | '.join(cut(c, w).ljust(w) for c, w in zip(cells, widths))

    print('=' * 140)
    print('ТАБЛИЦА ТЕСТИРОВАНИЯ (автоматические тесты)')
    print('=' * 140)
    print(row(headers))
    print('-' * 140)
    for r in RESULTS:
        print(row((r['num'], r['scenario'], r['inputs'], r['expected'], r['actual'],
                   'пройден' if r['ok'] else 'ПРОВАЛ')))
    print('-' * 140)


def write_report(path):
    lines = ['# Таблица тестирования конвертера величин и валют',
             f'Дата прогона: {datetime.datetime.now().strftime("%d.%m.%Y %H:%M")}',
             f'Python {sys.version.split()[0]}; модули: units, converter, storage (без интерфейса).', '',
             '| № | Сценарий | Входные данные | Ожидаемый результат | Фактический результат | Вывод |',
             '|---|---|---|---|---|---|']
    for r in RESULTS:
        cells = [str(r[k]).replace('|', '\\|').replace('\n', ' ')
                 for k in ('num', 'scenario', 'inputs', 'expected', 'actual')]
        lines.append('| ' + ' | '.join(cells) + (' | пройден |' if r['ok'] else ' | ПРОВАЛ |'))
    passed = sum(r['ok'] for r in RESULTS)
    lines += ['', f'Итого: {len(RESULTS)} тестов, пройдено {passed}, провалено {len(RESULTS) - passed}.',
              '', '## Ручной чек-лист интерфейса (выполняется в запущенном приложении)', '']
    lines += [f'{i}. {item}' for i, item in enumerate(MANUAL_CHECKLIST, 1)]
    with open(path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')


def main():
    print(f'Прогон тестов: {datetime.datetime.now().strftime("%d.%m.%Y %H:%M")}, Python {sys.version.split()[0]}')
    test_model()
    test_convert()
    test_validation()
    test_format()
    with tempfile.TemporaryDirectory(prefix='converter_test_') as tmp:
        test_storage(tmp)
    test_scenarios()
    print_table()

    passed = sum(r['ok'] for r in RESULTS)
    failed = [r['num'] for r in RESULTS if not r['ok']]
    print(f'ИТОГО: {len(RESULTS)} тестов, пройдено {passed}, провалено {len(RESULTS) - passed}.')
    if failed:
        print('ПРОВАЛЕНЫ тесты №:', ', '.join(map(str, failed)))
    else:
        print('ВСЕ ТЕСТЫ ПРОЙДЕНЫ.')

    print('\nРУЧНОЙ ЧЕК-ЛИСТ ИНТЕРФЕЙСА (проверить в запущенном приложении):')
    for i, item in enumerate(MANUAL_CHECKLIST, 1):
        print(f'  {i:2d}. {item}')

    report = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_report.md')
    try:
        write_report(report)
        print(f'\nОтчёт для пояснительной записки сохранён: {report}')
    except OSError:
        pass
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()