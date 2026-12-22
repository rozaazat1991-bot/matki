import os
import sqlite3
import shutil
from datetime import datetime, timedelta
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.spinner import Spinner
from kivy.uix.popup import Popup
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.graphics import Color, Rectangle
from kivy.utils import platform

Window.clearcolor = (0.92, 0.94, 0.96, 1)

C_BG = (0.92, 0.94, 0.96, 1)
C_HEADER = (0.45, 0.25, 0.12, 1)
C_TAB_ACTIVE = (0.82, 0.52, 0.12, 1)
C_TAB_INACTIVE = (0.34, 0.42, 0.48, 1)
C_CARD_OK = (0.85, 0.93, 0.86, 1)
C_CARD_WARN = (0.99, 0.91, 0.72, 1)
C_CARD_ALARM = (0.98, 0.76, 0.76, 1)
C_BTN_PRIMARY = (0.18, 0.50, 0.72, 1)
C_BTN_SUCCESS = (0.20, 0.56, 0.34, 1)
C_BTN_DANGER = (0.76, 0.24, 0.24, 1)
C_TEXT_DARK = (0.10, 0.12, 0.15, 1)
C_TEXT_LIGHT = (1, 1, 1, 1)

class StyledBox(BoxLayout):
    def __init__(self, bg_color=C_BG, **kwargs):
        super().__init__(**kwargs)
        with self.canvas.before:
            self._color = Color(*bg_color)
            self._rect = Rectangle(size=self.size, pos=self.pos)
        self.bind(size=self._update_rect, pos=self._update_rect)

    def _update_rect(self, instance, value):
        self._rect.pos = instance.pos
        self._rect.size = instance.size

class FlatButton(Button):
    def __init__(self, bg_color=C_BTN_PRIMARY, text_color=C_TEXT_LIGHT, **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ""
        self.background_down = ""
        self.background_color = bg_color
        self.color = text_color
        self.bold = True

class MatkiDB:
    def __init__(self, db_path):
        self.db_path = db_path
        self.conn = sqlite3.connect(self.db_path)
        self.create_tables()

    def create_tables(self):
        cur = self.conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS batches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nurse_hive TEXT,
                mother_hive TEXT,
                start_date TEXT,
                material_type TEXT,
                brood_interval INTEGER DEFAULT 7,
                last_brood_date TEXT,
                cells_left INTEGER DEFAULT 0,
                active INTEGER DEFAULT 1,
                notes TEXT DEFAULT ''
            )
        """)
        self.conn.commit()

    def add_batch(self, nurse_hive, mother_hive, start_date, material_type, brood_interval, notes):
        cur = self.conn.cursor()
        cur.execute("""
            INSERT INTO batches (nurse_hive, mother_hive, start_date, material_type, brood_interval, last_brood_date, active, notes)
            VALUES (?, ?, ?, ?, ?, ?, 1, ?)
        """, (nurse_hive.strip(), mother_hive.strip(), start_date, material_type, int(brood_interval), start_date, notes.strip()))
        self.conn.commit()

    def get_batches(self, active=1):
        cur = self.conn.cursor()
        cur.execute("""
            SELECT id, nurse_hive, mother_hive, start_date, material_type, brood_interval, last_brood_date, cells_left, notes
            FROM batches WHERE active=? ORDER BY id DESC
        """, (active,))
        return cur.fetchall()

    def reset_brood_timer(self, batch_id, new_date_str):
        cur = self.conn.cursor()
        cur.execute("UPDATE batches SET last_brood_date=? WHERE id=?", (new_date_str, batch_id))
        self.conn.commit()

    def finish_batch(self, batch_id):
        cur = self.conn.cursor()
        cur.execute("UPDATE batches SET active=0 WHERE id=?", (batch_id,))
        self.conn.commit()

    def delete_batch(self, batch_id):
        cur = self.conn.cursor()
        cur.execute("DELETE FROM batches WHERE id=?", (batch_id,))
        self.conn.commit()

class MatkiApp(App):
    def build(self):
        self.title = "Вывод маток"
        data_dir = self.user_data_dir
        os.makedirs(data_dir, exist_ok=True)
        self.db_path = os.path.join(data_dir, "matki.db")
        self.db = MatkiDB(self.db_path)

        root = StyledBox(bg_color=C_BG, orientation="vertical", padding=dp(8), spacing=dp(6))

        header = StyledBox(bg_color=C_HEADER, size_hint_y=None, height=dp(48), padding=[dp(10), 0])
        header.add_widget(Label(
            text="ВЫВОД МАТОК — КОНТРОЛЬ",
            bold=True,
            font_size="18sp",
            color=C_TEXT_LIGHT
        ))
        root.add_widget(header)

        tabs = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(6))
        self.btn_tab_active = FlatButton(text="В работе", bg_color=C_TAB_ACTIVE, font_size="15sp")
        self.btn_tab_new = FlatButton(text="+ Закладка", bg_color=C_TAB_INACTIVE, font_size="15sp")
        self.btn_tab_arch = FlatButton(text="Архив", bg_color=C_TAB_INACTIVE, font_size="15sp")

        self.btn_tab_active.bind(on_release=lambda x: self.switch_tab("active"))
        self.btn_tab_new.bind(on_release=lambda x: self.switch_tab("new"))
        self.btn_tab_arch.bind(on_release=lambda x: self.switch_tab("arch"))

        tabs.add_widget(self.btn_tab_active)
        tabs.add_widget(self.btn_tab_new)
        tabs.add_widget(self.btn_tab_arch)
        root.add_widget(tabs)

        self.content = BoxLayout(orientation="vertical")
        root.add_widget(self.content)

        footer = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
        btn_backup = FlatButton(text="Копия базы (для переноса)", bg_color=C_TAB_INACTIVE, font_size="14sp")
        btn_backup.bind(on_release=self.make_backup)
        footer.add_widget(btn_backup)
        root.add_widget(footer)

        self.switch_tab("active")
        return root

    def switch_tab(self, tab_name):
        self.btn_tab_active.background_color = C_TAB_ACTIVE if tab_name == "active" else C_TAB_INACTIVE
        self.btn_tab_new.background_color = C_TAB_ACTIVE if tab_name == "new" else C_TAB_INACTIVE
        self.btn_tab_arch.background_color = C_TAB_ACTIVE if tab_name == "arch" else C_TAB_INACTIVE

        self.content.clear_widgets()
        if tab_name == "active":
            self.build_active_view()
        elif tab_name == "new":
            self.build_new_view()
        elif tab_name == "arch":
            self.build_arch_view()

    def schedule_calendar_event(self, target_date, hour, minute, title, description):
        if platform == "android":
            try:
                from jnius import autoclass
                Intent = autoclass("android.content.Intent")
                String = autoclass("java.lang.String")
                PythonActivity = autoclass("org.kivy.android.PythonActivity")

                dt_start = datetime(target_date.year, target_date.month, target_date.day, hour, minute)
                dt_end = dt_start + timedelta(hours=1)
                start_ms = int(dt_start.timestamp() * 1000)
                end_ms = int(dt_end.timestamp() * 1000)

                intent = Intent(Intent.ACTION_EDIT)
                intent.setType(String("vnd.android.cursor.item/event"))
                intent.putExtra(String("title"), String(title))
                intent.putExtra(String("description"), String(description))
                intent.putExtra(String("beginTime"), start_ms)
                intent.putExtra(String("endTime"), end_ms)
                intent.putExtra(String("hasAlarm"), 1)
                PythonActivity.mActivity.startActivity(intent)
                return
            except Exception:
                pass
        self.show_msg(
            "Напоминание",
            f"Дата: {target_date.strftime('%d.%m.%Y')} в {hour:02d}:{minute:02d}\n{title}"
        )

    def build_active_view(self):
        batches = self.db.get_batches(active=1)
        if not batches:
            self.content.add_widget(Label(
                text="Активных закладок нет.\nНажмите «+ Закладка», чтобы начать отсчёт.",
                color=C_TEXT_DARK,
                font_size="16sp",
                halign="center"
            ))
            return

        scroll = ScrollView()
        lst = BoxLayout(orientation="vertical", spacing=dp(10), padding=[0, dp(6), 0, dp(6)], size_hint_y=None)
        lst.bind(minimum_height=lst.setter("height"))

        today = datetime.now().date()

        for b_id, nurse, mother, start_str, mat_type, b_int, last_b_str, _, notes in batches:
            dt_start = datetime.strptime(start_str, "%d.%m.%Y").date()
            dt_last_b = datetime.strptime(last_b_str, "%d.%m.%Y").date()

            shift = 1 if "личинка" in mat_type else 0
            day_cut = dt_start + timedelta(days=7 - shift)
            day_iso = dt_start + timedelta(days=11 - shift)
            day_hatch = dt_start + timedelta(days=13 - shift)
            day_mating = dt_start + timedelta(days=25 - shift)
            day_next_brood = dt_last_b + timedelta(days=b_int)

            d_to_cut = (day_cut - today).days
            d_to_iso = (day_iso - today).days
            d_to_brood = (day_next_brood - today).days

            card_bg = C_CARD_OK
            alert_txt = "Всё по графику"
            if d_to_iso <= 1:
                card_bg = C_CARD_ALARM
                alert_txt = "СРОЧНО! ИЗОЛЯЦИЯ МАТОЧНИКОВ (чтобы не погрызли и не ушли роем)!"
            elif d_to_cut <= 1:
                card_bg = C_CARD_WARN
                alert_txt = "ВНИМАНИЕ! Пора срезать лишние маточники на др. рамках!"
            elif d_to_brood <= 1:
                card_bg = C_CARD_WARN
                alert_txt = f"ВНИМАНИЕ! Пора подставить свежий расплод (цикл {b_int} дн.)!"

            card = StyledBox(bg_color=card_bg, orientation="vertical", padding=dp(10), spacing=dp(5), size_hint_y=None)
            card.bind(minimum_height=card.setter("height"))

            title_lbl = Label(
                text=f"Воспитательница: Улей №{nurse}  |  Материнская: №{mother or '—'}",
                color=C_TEXT_DARK, bold=True, font_size="15sp", size_hint_y=None, height=dp(26)
            )
            card.add_widget(title_lbl)

            status_lbl = Label(
                text=alert_txt,
                color=(0.75, 0.1, 0.1, 1) if card_bg == C_CARD_ALARM else C_TEXT_DARK,
                bold=True, font_size="14sp", size_hint_y=None, height=dp(38)
            )
            status_lbl.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))
            card.add_widget(status_lbl)

            info_lines = (
                f"Закладка: {start_str} ({mat_type})\n"
                f"1. Срезка лишних (7 дн): {day_cut.strftime('%d.%m.%Y')} (ост: {d_to_cut} дн.)\n"
                f"2. Изоляция в клеточки: {day_iso.strftime('%d.%m.%Y')} (ост: {d_to_iso} дн.)\n"
                f"3. Выход маток: ~{day_hatch.strftime('%d.%m.%Y')} | Облёт: ~{day_mating.strftime('%d.%m.%Y')}\n"
                f"4. След. подстановка расплода ({b_int} дн): {day_next_brood.strftime('%d.%m.%Y')} (ост: {d_to_brood} дн.)"
            )
            if notes:
                info_lines += f"\nЗаметка: {notes}"

            body_lbl = Label(text=info_lines, color=C_TEXT_DARK, font_size="13sp", size_hint_y=None, height=dp(115))
            body_lbl.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))
            card.add_widget(body_lbl)

            row1 = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
            btn_alarm_cut = FlatButton(text="Сигнал: Срезка (7д)", bg_color=C_TAB_INACTIVE, font_size="13sp")
            btn_alarm_iso = FlatButton(text="Сигнал: Изоляция (11д)", bg_color=C_BTN_DANGER, font_size="13sp")
            btn_alarm_cut.bind(on_release=lambda x, n=nurse, d=day_cut: self.schedule_calendar_event(
                d, 8, 0,
                f"Пасека Улей №{n}: Срезка лишних маточников + расплод",
                "Срезать лишние свищевые маточники на других рамках и подставить свежий расплод от трутовок."
            ))
            btn_alarm_iso.bind(on_release=lambda x, n=nurse, d=day_iso: self.schedule_calendar_event(
                d, 8, 0,
                f"Пасека Улей №{n}: СРОЧНО изоляция маточников!",
                "Изолировать маточники в клеточки Титова или раздать по отводкам, чтобы не разгрызли и не ушли роем!"
            ))
            row1.add_widget(btn_alarm_cut)
            row1.add_widget(btn_alarm_iso)
            card.add_widget(row1)

            row2 = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
            btn_brood = FlatButton(text=f"Расплод дал (+{b_int} дн)", bg_color=C_BTN_PRIMARY, font_size="13sp")
            btn_done = FlatButton(text="Зачервила (В архив)", bg_color=C_BTN_SUCCESS, font_size="13sp")

            def do_brood(inst, bid=b_id):
                self.db.reset_brood_timer(bid, datetime.now().strftime("%d.%m.%Y"))
                self.switch_tab("active")

            def do_done(inst, bid=b_id):
                self.db.finish_batch(bid)
                self.switch_tab("active")

            btn_brood.bind(on_release=do_brood)
            btn_done.bind(on_release=do_done)
            row2.add_widget(btn_brood)
            row2.add_widget(btn_done)
            card.add_widget(row2)

            lst.add_widget(card)

        scroll.add_widget(lst)
        self.content.add_widget(scroll)

    def build_new_view(self):
        scroll = ScrollView()
        form = BoxLayout(orientation="vertical", spacing=dp(8), padding=[dp(4), dp(6)], size_hint_y=None)
        form.bind(minimum_height=form.setter("height"))

        form.add_widget(Label(text="Улей-воспитательница (куда поставили рамку):", color=C_TEXT_DARK, bold=True, size_hint_y=None, height=dp(24)))
        inp_nurse = TextInput(hint_text="Например: 19", multiline=False, font_size="16sp", size_hint_y=None, height=dp(42))
        form.add_widget(inp_nurse)

        form.add_widget(Label(text="Материнская семья (откуда взяли расплод):", color=C_TEXT_DARK, bold=True, size_hint_y=None, height=dp(24)))
        inp_mother = TextInput(hint_text="Например: 1 (эталонная)", multiline=False, font_size="16sp", size_hint_y=None, height=dp(42))
        form.add_widget(inp_mother)

        form.add_widget(Label(text="Дата постановки рамки (ДД.ММ.ГГГГ):", color=C_TEXT_DARK, bold=True, size_hint_y=None, height=dp(24)))
        inp_date = TextInput(text=datetime.now().strftime("%d.%m.%Y"), multiline=False, font_size="16sp", size_hint_y=None, height=dp(42))
        form.add_widget(inp_date)

        form.add_widget(Label(text="Материал на рамке:", color=C_TEXT_DARK, bold=True, size_hint_y=None, height=dp(24)))
        sp_mat = Spinner(
            text="Свежее яйцо / суточный расплод",
            values=["Свежее яйцо / суточный расплод", "Однодневная личинка (сдвиг -1 день)"],
            size_hint_y=None, height=dp(44),
            background_normal="", background_color=C_TAB_INACTIVE, color=C_TEXT_LIGHT, font_size="14sp"
        )
        form.add_widget(sp_mat)

        form.add_widget(Label(text="Цикл подстановки расплода от трутовок:", color=C_TEXT_DARK, bold=True, size_hint_y=None, height=dp(24)))
        sp_int = Spinner(
            text="7 дней",
            values=["7 дней", "8 дней"],
            size_hint_y=None, height=dp(44),
            background_normal="", background_color=C_TAB_INACTIVE, color=C_TEXT_LIGHT, font_size="15sp"
        )
        form.add_widget(sp_int)

        form.add_widget(Label(text="Заметки (необязательно):", color=C_TEXT_DARK, bold=True, size_hint_y=None, height=dp(24)))
        inp_notes = TextInput(hint_text="Деление на пол-лёта / осиротение...", multiline=False, font_size="15sp", size_hint_y=None, height=dp(42))
        form.add_widget(inp_notes)

        btn_save = FlatButton(text="Запустить контроль вывода", bg_color=C_BTN_SUCCESS, font_size="16sp", size_hint_y=None, height=dp(48))

        def do_create(inst):
            if not inp_nurse.text.strip():
                self.show_msg("Ошибка", "Укажите номер улья-воспитательницы.")
                return
            try:
                datetime.strptime(inp_date.text.strip(), "%d.%m.%Y")
            except ValueError:
                self.show_msg("Ошибка", "Введите дату в формате ДД.ММ.ГГГГ (например, 15.05.2026).")
                return
            interval_num = 8 if "8" in sp_int.text else 7
            self.db.add_batch(inp_nurse.text, inp_mother.text, inp_date.text.strip(), sp_mat.text, interval_num, inp_notes.text)
            self.switch_tab("active")

        btn_save.bind(on_release=do_create)
        form.add_widget(btn_save)

        scroll.add_widget(form)
        self.content.add_widget(scroll)

    def build_arch_view(self):
        batches = self.db.get_batches(active=0)
        if not batches:
            self.content.add_widget(Label(text="Архив завершённых выводов пуст.", color=C_TEXT_DARK, font_size="15sp"))
            return

        scroll = ScrollView()
        lst = BoxLayout(orientation="vertical", spacing=dp(8), padding=[0, dp(6)], size_hint_y=None)
        lst.bind(minimum_height=lst.setter("height"))

        for b_id, nurse, mother, start_str, mat_type, _, _, _, notes in batches:
            card = StyledBox(bg_color=(0.84, 0.87, 0.90, 1), padding=dp(8), spacing=dp(6), size_hint_y=None, height=dp(56))
            lbl = Label(
                text=f"Улей №{nurse} (от №{mother or '—'}) | Закладка: {start_str}",
                color=C_TEXT_DARK, font_size="14sp"
            )
            btn_del = FlatButton(text="Удалить", bg_color=C_BTN_DANGER, size_hint_x=0.28, font_size="13sp")
            btn_del.bind(on_release=lambda x, bid=b_id: (self.db.delete_batch(bid), self.switch_tab("arch")))
            card.add_widget(lbl)
            card.add_widget(btn_del)
            lst.add_widget(card)

        scroll.add_widget(lst)
        self.content.add_widget(scroll)

    def make_backup(self, instance):
        try:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            b_path = os.path.join(self.user_data_dir, f"matki_backup_{ts}.db")
            shutil.copy2(self.db_path, b_path)
            self.show_msg("Резервная копия", f"Файл базы сохранён:\n{b_path}")
        except Exception as e:
            self.show_msg("Ошибка", str(e))

    def show_msg(self, title, text):
        box = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(10))
        lbl = Label(text=text, color=C_TEXT_LIGHT, font_size="15sp")
        lbl.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0] - dp(10), None)))
        btn = FlatButton(text="OK", bg_color=C_BTN_PRIMARY, size_hint_y=None, height=dp(42))
        box.add_widget(lbl)
        box.add_widget(btn)
        popup = Popup(title=title, content=box, size_hint=(0.86, 0.42))
        btn.bind(on_release=popup.dismiss)
        popup.open()

if __name__ == "__main__":
    MatkiApp().run()
    
