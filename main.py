# main.py — интерфейс приложения Kivy: экран конвертера, история, модальные окна.
import datetime

from kivy.app import App
from kivy.core.window import Window
from kivy.graphics import Color, RoundedRectangle
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.uix.scrollview import ScrollView
from kivy.uix.popup import Popup
from kivy.uix.widget import Widget
from kivy.utils import get_color_from_hex, platform

from units import CATEGORIES, unit_names, unit_title, RATES_DATE, MAX_VALUE_LEN
from converter import (allow_number_chars, parse_value, convert,
                       format_number, format_result, to_input_text)
from storage import (set_data_dir, load_settings, save_settings, load_history,
                     save_history, entry_key, is_repeat,
                     HISTORY_LIMIT, MAX_PRECISION)

# Палитра приложения: тёмный фон, акцент зависит от выбранной категории.
BG = get_color_from_hex('#0D1120')       # фон
SURFACE = get_color_from_hex('#161D33')  # карточки
CONTROL = get_color_from_hex('#212B4A')  # кнопки и поле ввода
TEXT = get_color_from_hex('#F2F4FF')     # основной текст
MUTED = get_color_from_hex('#8E99BC')    # второстепенный текст
DANGER = get_color_from_hex('#FF6B6B')   # ошибки
DARK = get_color_from_hex('#0D1120')     # текст на ярких кнопках
BAR = get_color_from_hex('#3A4670')      # полоса прокрутки
BAR_IDLE = get_color_from_hex('#232C49')
# Подсветка поля ввода при ошибке: цвет ошибки, приглушённый цветом элементов.
ERROR_BG = [DANGER[i] * 0.22 + CONTROL[i] * 0.78 for i in range(3)] + [1.0]


def paint(widget, color, radius=14):
    """Скруглённый фон виджета; возвращает инструкцию Color для смены цвета."""
    with widget.canvas.before:
        color_instruction = Color(*color)
        rect = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[radius])
    widget.bind(pos=lambda w, value: setattr(rect, 'pos', value),
                size=lambda w, value: setattr(rect, 'size', value))
    return color_instruction


def flat_button(text, base_color, text_color=TEXT, font_size=16, height=48,
                on_release=None, bold=False, width=None, stretch=False):
    """Плоская кнопка со скруглением и подсветкой при нажатии (высота >= 48 px)."""
    btn = Button(text=text, font_size=font_size, color=text_color, bold=bold,
                 background_normal='', background_down='',
                 background_color=(0, 0, 0, 0), border=(0, 0, 0, 0),
                 size_hint_y=None, height=height)
    if width is not None:
        btn.size_hint_x = None
        btn.width = width
    if stretch:
        btn.size_hint_y = 1
    btn.base_color = list(base_color)          # текущий «обычный» цвет кнопки
    btn.paint_color = paint(btn, base_color)

    def on_state(instance, state):
        if state == 'down':  # нажатие — заметно осветляем фон
            instance.paint_color.rgba = (
                [min(c * 1.3 + 0.06, 1.0) for c in instance.base_color[:3]] + [1.0])
        else:
            instance.paint_color.rgba = instance.base_color

    btn.bind(state=on_state)
    if on_release is not None:
        btn.bind(on_release=on_release)
    return btn


def text_label(text, color=TEXT, font_size=15, height=22, bold=False, halign='left'):
    """Подпись с переносом по ширине виджета."""
    lbl = Label(text=text, color=color, font_size=font_size, bold=bold,
                size_hint_y=None, height=height, halign=halign, valign='middle',
                markup=True)
    lbl.bind(size=lambda w, s: setattr(w, 'text_size', s))
    return lbl


class ConverterApp(App):
    """Экран конвертера величин и валют."""

    def build(self):
        self.title = 'Конвертер величин и валют'
        Window.clearcolor = BG
        if platform in ('win', 'linux', 'macosx'):
            Window.size = (430, 820)  # окно «под телефон» при запуске на ПК

        # Единое место хранения данных на ПК и Android — до чтения файлов.
        set_data_dir(self.user_data_dir)
        self.prefs = load_settings()
        self.history = load_history()
        self.category = self.prefs['category']
        self.precision = self.prefs['precision']
        self.last_result = None  # (исходное число, результат) последнего корректного пересчёта
        self.unit_buttons = {}
        self.save_failed = False   # отказ записи на диск — сообщаем в футере

        root = BoxLayout(orientation='vertical', padding=14, spacing=10)

        # --- Заголовок и цветная полоса-акцент категории ---
        root.add_widget(text_label('Конвертер величин и валют', TEXT, 21, 30, bold=True))
        root.add_widget(text_label('Офлайн · настройки и история сохраняются на устройстве',
                                   MUTED, 13, 20))
        self.accent_bar = Widget(size_hint_y=None, height=3)
        self.bar_paint = paint(self.accent_bar, self.accent(), radius=2)
        root.add_widget(self.accent_bar)

        # --- Кнопки категорий ---
        chips = GridLayout(cols=4, spacing=8, size_hint_y=None, height=48)
        self.chip_buttons = {}
        for key in CATEGORIES:
            btn = flat_button(CATEGORIES[key]['title'], CONTROL, MUTED, font_size=13,
                              on_release=lambda inst, cat=key: self.set_category(cat))
            self.chip_buttons[key] = btn
            chips.add_widget(btn)
        root.add_widget(chips)

        # --- Карточка конвертера ---
        card = BoxLayout(orientation='vertical', padding=14, spacing=10,
                         size_hint_y=None, height=424)
        paint(card, SURFACE, radius=18)

        card.add_widget(text_label('Перевести из', MUTED, 13, 18))
        card.add_widget(self.make_unit_row('src'))

        self.value_input = TextInput(
            text=self.prefs['value'], multiline=False, font_size=26,
            size_hint_y=None, height=56, input_filter=allow_number_chars,
            hint_text='Введите число', background_normal='', background_active='',
            background_color=CONTROL, foreground_color=TEXT, hint_text_color=MUTED,
            cursor_color=self.accent(), padding=[14, 12, 14, 12], write_tab=False)
        self.value_input.bind(text=self.on_value_text,
                              on_text_validate=self.add_history)  # Enter — в историю
        card.add_widget(self.value_input)

        # Ряд: обмен единиц + точность округления
        controls = BoxLayout(size_hint_y=None, height=48, spacing=8)
        controls.add_widget(flat_button('Обмен единиц', CONTROL, TEXT, font_size=14,
                                        on_release=self.swap_units))
        controls.add_widget(Label(text='Точность:', color=MUTED, font_size=13,
                                  size_hint=(None, None), size=(72, 48)))
        controls.add_widget(flat_button('-', CONTROL, TEXT, font_size=20, width=48,
                                        on_release=lambda inst: self.step_precision(-1)))
        self.precision_label = Label(text=str(self.precision), color=TEXT, font_size=16,
                                     bold=True, size_hint=(None, None), size=(30, 48))
        controls.add_widget(self.precision_label)
        controls.add_widget(flat_button('+', CONTROL, TEXT, font_size=20, width=48,
                                        on_release=lambda inst: self.step_precision(1)))
        card.add_widget(controls)

        card.add_widget(text_label('В единицу', MUTED, 13, 18))
        card.add_widget(self.make_unit_row('dst'))

        # --- Карточка результата ---
        result_box = BoxLayout(size_hint_y=None, height=84, padding=12, spacing=10)
        self.result_paint = paint(result_box, self.tinted_accent(), radius=14)
        result_texts = BoxLayout(orientation='vertical')
        self.result_label = Label(text='—', font_size=27, bold=True, color=self.accent(),
                                  halign='left', valign='middle', size_hint_y=0.62)
        self.result_label.bind(size=lambda w, s: setattr(w, 'text_size', s))
        self.result_caption = Label(text='', font_size=12, color=MUTED,
                                    halign='left', valign='middle', size_hint_y=0.38)
        self.result_caption.bind(size=lambda w, s: setattr(w, 'text_size', s))
        result_texts.add_widget(self.result_label)
        result_texts.add_widget(self.result_caption)
        result_box.add_widget(result_texts)
        self.history_button = flat_button('В историю', self.accent(), DARK, font_size=14,
                                          width=112, stretch=True, bold=True,
                                          on_release=self.add_history)
        result_box.add_widget(self.history_button)
        card.add_widget(result_box)
        root.add_widget(card)

        # --- История: заголовок, счётчик, очистка ---
        hist_header = BoxLayout(size_hint_y=None, height=48)
        self.history_title = text_label('История', TEXT, 16, 48, bold=True)
        hist_header.add_widget(self.history_title)
        self.clear_button = flat_button('Очистить', CONTROL, MUTED, font_size=13, width=110,
                                        on_release=self.ask_clear_history)
        hist_header.add_widget(self.clear_button)
        root.add_widget(hist_header)

        scroll = ScrollView(bar_width=4, bar_color=BAR, bar_inactive_color=BAR_IDLE,
                            scroll_type=['bars', 'content'])
        self.history_box = GridLayout(cols=1, spacing=8, size_hint_y=None, padding=[0, 2])
        self.history_box.bind(minimum_height=self.history_box.setter('height'))
        scroll.add_widget(self.history_box)
        root.add_widget(scroll)

        self.footer = text_label('', MUTED, 12, 18, halign='center')
        root.add_widget(self.footer)

        # Первичная отрисовка состояния
        self.refresh_chips()
        self.refresh_units()
        self.update_footer()
        self.recalc()
        self.refresh_history()
        return root

    # ---------- Жизненный цикл ----------

    def on_pause(self):
        """Уход в фон: контрольная запись данных (пишем и после каждого изменения)."""
        self.persist_settings()
        self.persist_history()
        return True

    def on_resume(self):
        """Возврат из фона: состояние уже восстановлено из файлов."""
        return True

    def on_stop(self):
        """Закрытие приложения: контрольная запись данных."""
        self.persist_settings()
        self.persist_history()

    # ---------- Цвета ----------

    def accent(self):
        """Акцентный цвет текущей категории."""
        return get_color_from_hex(CATEGORIES[self.category]['hex'])

    def tinted_accent(self):
        """Фон карточки результата: акцент, приглушённый поверхностью."""
        a = self.accent()
        return [a[i] * 0.18 + SURFACE[i] * 0.82 for i in range(3)] + [1.0]

    # ---------- Ряд выбора единицы ----------

    def make_unit_row(self, which):
        """Ряд: стрелка влево, кнопка единицы (открывает список), стрелка вправо."""
        row = BoxLayout(size_hint_y=None, height=56, spacing=8)
        row.add_widget(flat_button('<', CONTROL, TEXT, font_size=20, width=48, stretch=True,
                                   on_release=lambda inst: self.step_unit(which, -1)))
        unit_btn = flat_button('', CONTROL, TEXT, font_size=15, stretch=True,
                               on_release=lambda inst: self.open_unit_picker(which))
        unit_btn.markup = True
        self.unit_buttons[which] = unit_btn
        row.add_widget(unit_btn)
        row.add_widget(flat_button('>', CONTROL, TEXT, font_size=20, width=48, stretch=True,
                                   on_release=lambda inst: self.step_unit(which, 1)))
        return row

    # ---------- Обработчики ----------

    def set_category(self, cat):
        """Смена категории: сохранить, перекрасить интерфейс, пересчитать."""
        self.category = cat
        self.prefs['category'] = cat
        self.persist_settings()
        self.refresh_chips()
        self.refresh_units()
        self.value_input.cursor_color = self.accent()
        self.bar_paint.rgba = self.accent()
        self.result_paint.rgba = self.tinted_accent()
        self.history_button.base_color = self.accent()
        self.history_button.paint_color.rgba = self.accent()
        self.update_footer()
        self.recalc()

    def refresh_chips(self):
        """Подсветка активной категории."""
        for key, btn in self.chip_buttons.items():
            if key == self.category:
                btn.base_color = get_color_from_hex(CATEGORIES[key]['hex'])
                btn.color = DARK
                btn.bold = True
            else:
                btn.base_color = list(CONTROL)
                btn.color = MUTED
                btn.bold = False
            btn.paint_color.rgba = btn.base_color

    def refresh_units(self):
        """Подписи кнопок единиц: короткое имя и полное название."""
        src, dst = self.prefs['units'][self.category]
        for which, unit in (('src', src), ('dst', dst)):
            self.unit_buttons[which].text = (
                f'[b]{unit}[/b]\n[size=12]{unit_title(self.category, unit)}[/size]')

    def step_unit(self, which, delta):
        """Стрелки < >: следующая/предыдущая единица по кругу."""
        names = unit_names(self.category)
        pair = self.prefs['units'][self.category]
        index = 0 if which == 'src' else 1
        pair[index] = names[(names.index(pair[index]) + delta) % len(names)]
        self.persist_settings()
        self.refresh_units()
        self.recalc()

    def open_unit_picker(self, which):
        """Модальное окно со списком всех единиц категории."""
        names = unit_names(self.category)
        current = self.prefs['units'][self.category][0 if which == 'src' else 1]
        content = BoxLayout(orientation='vertical', padding=10, spacing=8)
        scroll = ScrollView(bar_width=4, bar_color=BAR, bar_inactive_color=BAR_IDLE)
        grid = GridLayout(cols=1, spacing=6, size_hint_y=None)
        grid.bind(minimum_height=grid.setter('height'))
        popup = Popup(title='Выберите единицу', content=content, size_hint=(0.86, 0.62),
                      title_color=TEXT, title_size=16, separator_color=self.accent(),
                      background_color=SURFACE)
        for name in names:
            active = name == current
            btn = flat_button(f'{name} — {unit_title(self.category, name)}',
                              self.accent() if active else CONTROL,
                              DARK if active else TEXT, font_size=15, height=52,
                              on_release=lambda inst, unit=name:
                              self.pick_unit(which, unit, popup))
            grid.add_widget(btn)
        scroll.add_widget(grid)
        content.add_widget(scroll)
        popup.open()

    def pick_unit(self, which, unit, popup):
        """Выбор единицы из списка."""
        self.prefs['units'][self.category][0 if which == 'src' else 1] = unit
        self.persist_settings()
        self.refresh_units()
        self.recalc()
        popup.dismiss()

    def swap_units(self, *args):
        """Обмен единиц: результат становится исходным значением."""
        pair = self.prefs['units'][self.category]
        pair[0], pair[1] = pair[1], pair[0]
        skipped = False
        if self.last_result is not None:
            text = to_input_text(self.last_result[1])
            if text is None:
                skipped = True  # подстановка исказила бы число — пропускаем её
            else:
                self.value_input.text = text
        self.persist_settings()
        self.refresh_units()
        self.recalc()
        if skipped:
            self.result_caption.text = 'Подстановка пропущена: число слишком велико или мало'
            self.result_caption.color = DANGER

    def step_precision(self, delta):
        """Точность округления: 0–6 знаков."""
        self.precision = max(0, min(MAX_PRECISION, self.precision + delta))
        self.prefs['precision'] = self.precision
        self.precision_label.text = str(self.precision)
        self.persist_settings()
        self.recalc()

    def on_value_text(self, instance, text):
        """Ввод значения: ограничение длины, немедленное сохранение, пересчёт."""
        if len(text) > MAX_VALUE_LEN:
            instance.text = text[:MAX_VALUE_LEN]
            return
        self.prefs['value'] = instance.text
        self.persist_settings()
        self.recalc()

    def recalc(self, *args):
        """Мгновенный пересчёт и вывод результата либо сообщения об ошибке."""
        src, dst = self.prefs['units'][self.category]
        text = self.value_input.text
        if not text.strip():
            self.last_result = None
            self.value_input.background_color = CONTROL
            self.result_label.text = '—'
            self.result_label.font_size = 27
            self.result_label.color = MUTED
            self.result_caption.text = 'Введите число для пересчёта'
            self.result_caption.color = MUTED
            return
        try:
            value = parse_value(text, self.category)
            result = convert(self.category, value, src, dst)
        except ValueError as error:
            self.last_result = None
            self.value_input.background_color = ERROR_BG  # подсветка поля до исправления
            self.result_label.text = str(error)
            self.result_label.font_size = 15
            self.result_label.color = DANGER
            self.result_caption.text = 'Исправьте значение и попробуйте снова'
            self.result_caption.color = DANGER
            return
        self.last_result = (value, result)
        self.value_input.background_color = CONTROL
        shown, shortened = format_result(result, self.precision)
        self.result_label.text = shown
        # длинные числа уменьшаем, чтобы результат не выходил за карточку
        self.result_label.font_size = 27 if len(shown) <= 12 else (20 if len(shown) <= 18 else 15)
        self.result_label.color = self.accent()
        caption = f'{unit_title(self.category, dst)} ({dst})'
        if shortened:
            caption += ' · сокращено, полная запись в истории'
        self.result_caption.text = caption
        self.result_caption.color = MUTED

    # ---------- История ----------

    def add_history(self, *args):
        """Подтверждённый пересчёт — в начало истории, не более пяти записей."""
        if self.last_result is None:
            self.result_caption.text = 'Сначала введите корректное число'
            self.result_caption.color = DANGER
            return
        value, result = self.last_result
        src, dst = self.prefs['units'][self.category]
        key = entry_key(self.category, src, dst, value)
        if is_repeat(self.history, key):
            return  # подряд одинаковый пересчёт не дублируем (точность не влияет)
        line = (f'{format_number(value, self.precision)} {src} → '
                f'{format_number(result, self.precision)} {dst}')
        entry = {'category': self.category, 'src': src, 'dst': dst, 'value': value,
                 'precision': self.precision, 'line': line,
                 'time': datetime.datetime.now().strftime('%d.%m.%Y %H:%M')}
        self.history.insert(0, entry)
        del self.history[HISTORY_LIMIT:]
        self.persist_history()
        self.refresh_history()

    def refresh_history(self):
        """Перерисовка списка истории и счётчика."""
        self.history_box.clear_widgets()
        self.history_title.text = f'История · {len(self.history)}/{HISTORY_LIMIT}'
        active = bool(self.history)
        self.clear_button.disabled = not active
        self.clear_button.base_color = list(CONTROL if active else SURFACE)
        self.clear_button.paint_color.rgba = self.clear_button.base_color
        self.clear_button.color = MUTED if active else BAR_IDLE
        if not self.history:
            self.history_box.add_widget(text_label(
                'История пуста. Выполните пересчёт и нажмите «В историю».',
                MUTED, 13, 56, halign='center'))
            return
        for entry in self.history:
            row = BoxLayout(size_hint_y=None, height=64, spacing=10, padding=[12, 8])
            paint(row, SURFACE, radius=12)
            cat = entry['category']
            info = Label(
                markup=True, halign='left', valign='middle', color=TEXT, font_size=13,
                text=(f'[b]{entry["line"]}[/b]\n[size=11]'
                      f'[color={CATEGORIES[cat]["hex"]}]{CATEGORIES[cat]["title"]}[/color]'
                      f' · {entry["time"]}[/size]'))
            info.bind(size=lambda w, s: setattr(w, 'text_size', s))
            row.add_widget(info)
            row.add_widget(flat_button('Повторить', CONTROL, TEXT, font_size=13,
                                       width=104, stretch=True,
                                       on_release=lambda inst, item=entry:
                                       self.restore_entry(item)))
            self.history_box.add_widget(row)

    def restore_entry(self, entry):
        """«Повторить»: восстановить категорию, единицы, точность и значение."""
        category = entry['category']
        self.prefs['units'][category] = [entry['src'], entry['dst']]
        precision = entry.get('precision')
        if (isinstance(precision, int) and not isinstance(precision, bool)
                and 0 <= precision <= MAX_PRECISION):
            self.precision = precision
            self.prefs['precision'] = precision
            self.precision_label.text = str(precision)
        self.set_category(category)
        text = to_input_text(entry['value'])
        if text is None:
            self.result_caption.text = 'Подстановка пропущена: число слишком велико или мало'
            self.result_caption.color = DANGER
            return
        self.value_input.text = text
        self.recalc()

    def ask_clear_history(self, *args):
        """Подтверждение очистки истории (destructive-действие)."""
        content = BoxLayout(orientation='vertical', padding=12, spacing=10)
        content.add_widget(Label(text='Удалить все записи истории?',
                                 color=TEXT, font_size=15))
        buttons = BoxLayout(size_hint_y=None, height=48, spacing=8)
        popup = Popup(title='Очистка истории', content=content, size_hint=(0.8, 0.34),
                      title_color=TEXT, title_size=16, separator_color=DANGER,
                      background_color=SURFACE)
        buttons.add_widget(flat_button('Очистить', DANGER, DARK, font_size=14, stretch=True,
                                       on_release=lambda inst: self.clear_history(popup)))
        buttons.add_widget(flat_button('Отмена', CONTROL, TEXT, font_size=14, stretch=True,
                                       on_release=lambda inst: popup.dismiss()))
        content.add_widget(buttons)
        popup.open()

    def clear_history(self, popup):
        """Очистка истории после подтверждения."""
        self.history = []
        self.persist_history()
        self.refresh_history()
        popup.dismiss()

    # ---------- Запись данных ----------

    def persist_settings(self):
        """Запись настроек; успех снимает предупреждение, отказ — ставит."""
        if save_settings(self.prefs):
            self.clear_save_failure()
        else:
            self.note_save_failure()

    def persist_history(self):
        """Запись истории; успех снимает предупреждение, отказ — ставит."""
        if save_history(self.history):
            self.clear_save_failure()
        else:
            self.note_save_failure()

    def clear_save_failure(self):
        """Успешная запись снимает предупреждение об отказе."""
        if self.save_failed:
            self.save_failed = False
            self.update_footer()

    def note_save_failure(self):
        """Отказ записи: данные только в памяти сеанса."""
        self.save_failed = True
        self.update_footer()

    def update_footer(self):
        """Нижняя подсказка: отказ записи, дата курсов либо штатный текст."""
        if self.save_failed:
            self.footer.text = 'Внимание: данные не записаны на диск (нет прав записи)'
            self.footer.color = DANGER
            return
        self.footer.color = MUTED
        if self.category == 'currency':
            self.footer.text = f'Курсы зафиксированы {RATES_DATE} · пересчёт выполняется офлайн'
        else:
            self.footer.text = 'Настройки и история сохраняются на устройстве'


if __name__ == '__main__':
    ConverterApp().run()