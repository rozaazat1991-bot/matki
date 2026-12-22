import os, sqlite3, shutil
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
C_HDR = (0.45, 0.25, 0.12, 1)
C_TAB_A = (0.82, 0.52, 0.12, 1)
C_TAB_I = (0.34, 0.42, 0.48, 1)
C_OK = (0.85, 0.93, 0.86, 1)
C_WARN = (0.99, 0.91, 0.72, 1)
C_ALRM = (0.98, 0.76, 0.76, 1)
C_PRI = (0.18, 0.50, 0.72, 1)
C_SUC = (0.20, 0.56, 0.34, 1)
C_DNG = (0.76, 0.24, 0.24, 1)
C_DARK = (0.10, 0.12, 0.15, 1)
C_WHT = (1, 1, 1, 1)

def send_top_notification(notif_id, title, text):
    if platform != "android":
        return False
    try:
        from jnius import autoclass
        Context = autoclass("android.content.Context")
        NotificationManager = autoclass("android.app.NotificationManager")
        NotificationChannel = autoclass("android.app.NotificationChannel")
        NotificationBuilder = autoclass("android.app.Notification$Builder")
        PendingIntent = autoclass("android.app.PendingIntent")
        Intent = autoclass("android.content.Intent")
        String = autoclass("java.lang.String")
        PythonActivity = autoclass("org.kivy.android.PythonActivity")

        activity = PythonActivity.mActivity
        nm = activity.getSystemService(Context.NOTIFICATION_SERVICE)
        ch_id = String("matki_urgent")
        channel = NotificationChannel(ch_id, String("Вывод маток"), NotificationManager.IMPORTANCE_HIGH)
        channel.enableVibration(True)
        nm.createNotificationChannel(channel)

        intent = Intent(activity, PythonActivity)
        intent.setFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP)
        flags = PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT
        pi = PendingIntent.getActivity(activity, int(notif_id), intent, flags)

        icon_id = activity.getApplicationInfo().icon
        builder = NotificationBuilder(activity, ch_id)
        builder.setContentTitle(String(title))
        builder.setContentText(String(text))
        builder.setSmallIcon(icon_id)
        builder.setAutoCancel(True)
        builder.setContentIntent(pi)
        nm.notify(int(notif_id), builder.build())
        return True
    except Exception:
        return False

class StyledBox(BoxLayout):
    def __init__(self, bg_color=C_BG, **kwargs):
        super().__init__(**kwargs)
        with self.canvas.before:
            Color(*bg_color)
            self._rect = Rectangle(size=self.size, pos=self.pos)
        self.bind(size=self._upd, pos=self._upd)
    def _upd(self, *a):
        self._rect.pos = self.pos
        self._rect.size = self.size

class FlatButton(Button):
    def __init__(self, bg_color=C_PRI, text_color=C_WHT, **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ""
        self.background_down = ""
        self.background_color = bg_color
        self.color = text_color
        self.bold = True

class MatkiApp(App):
    def build(self):
        self.title = "Вывод маток"
        os.makedirs(self.user_data_dir, exist_ok=True)
        self.db_path = os.path.join(self.user_data_dir, "matki.db")
        self.conn = sqlite3.connect(self.db_path)
        c = self.conn.cursor()
        c.execute("CREATE TABLE IF NOT EXISTS batches (id INTEGER PRIMARY KEY AUTOINCREMENT, nurse_hive TEXT, mother_hive TEXT, start_date TEXT, material_type TEXT, brood_interval INTEGER DEFAULT 7, last_brood_date TEXT, cells_left INTEGER DEFAULT 0, active INTEGER DEFAULT 1, notes TEXT DEFAULT '')")
        c.execute("CREATE TABLE IF NOT EXISTS sent_notifs (tag TEXT PRIMARY KEY)")
        self.conn.commit()

        if platform == "android":
            try:
                from android.permissions import request_permissions, Permission
                request_permissions([Permission.POST_NOTIFICATIONS])
            except Exception:
                pass
            try:
                from jnius import autoclass
                activity = autoclass("org.kivy.android.PythonActivity").mActivity
                service = autoclass("org.test.matki.ServiceMonitor")
                service.start(activity, "")
            except Exception:
                pass

        root = StyledBox(orientation="vertical", padding=dp(8), spacing=dp(6))
        hdr = StyledBox(bg_color=C_HDR, size_hint_y=None, height=dp(48))
        hdr.add_widget(Label(text="ВЫВОД МАТОК — ОПОВЕЩЕНИЯ", bold=True, font_size="17sp", color=C_WHT))
        root.add_widget(hdr)

        tabs = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(6))
        self.b_act = FlatButton(text="В работе", bg_color=C_TAB_A)
        self.b_new = FlatButton(text="+ Закладка", bg_color=C_TAB_I)
        self.b_arc = FlatButton(text="Архив", bg_color=C_TAB_I)
        self.b_act.bind(on_release=lambda x: self.go("act"))
        self.b_new.bind(on_release=lambda x: self.go("new"))
        self.b_arc.bind(on_release=lambda x: self.go("arc"))
        tabs.add_widget(self.b_act); tabs.add_widget(self.b_new); tabs.add_widget(self.b_arc)
        root.add_widget(tabs)

        self.box = BoxLayout(orientation="vertical")
        root.add_widget(self.box)

        ftr = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
        b_test = FlatButton(text="Тест шторки", bg_color=C_PRI, size_hint_x=0.45, font_size="13sp")
        b_bk = FlatButton(text="Копия базы", bg_color=C_TAB_I, size_hint_x=0.55, font_size="13sp")
        b_test.bind(on_release=self.test_notif)
        b_bk.bind(on_release=self.backup)
        ftr.add_widget(b_test); ftr.add_widget(b_bk)
        root.add_widget(ftr)

        self.check_and_notify()
        self.go("act")
        return root

    def test_notif(self, x):
        ok = send_top_notification(999, "Вывод маток: Проверка", "Так будет приходить оповещение сверху экрана!")
        if not ok:
            self.msg("Проверка оповещения", "На телефоне всплывёт верхняя шторка со звуком и вибрацией!")

    def check_and_notify(self):
        rows = self.conn.cursor().execute("SELECT id, nurse_hive, start_date, material_type, brood_interval, last_brood_date FROM batches WHERE active=1").fetchall()
        today = datetime.now().date()
        t_str = today.strftime("%Y-%m-%d")
        c = self.conn.cursor()
        for bid, nurse, s_str, m_type, b_int, lb_str in rows:
            dt_s = datetime.strptime(s_str, "%d.%m.%Y").date()
            dt_lb = datetime.strptime(lb_str, "%d.%m.%Y").date()
            sh = 1 if "личинка" in m_type else 0
            d_cut = (dt_s + timedelta(days=7 - sh) - today).days
            d_iso = (dt_s + timedelta(days=11 - sh) - today).days
            d_brd = (dt_lb + timedelta(days=b_int) - today).days

            alerts = []
            if d_iso in (0, 1):
                alerts.append((f"iso_{bid}_{t_str}", bid * 10 + 1, f"Улей №{nurse}: СРОЧНО изоляция маточников!", "Изолируйте маточники в клеточки, чтобы не разгрызли и не ушли роем!"))
            if d_cut in (0, 1):
                alerts.append((f"cut_{bid}_{t_str}", bid * 10 + 2, f"Улей №{nurse}: Срезка лишних маточников (7 дн.)", "Срежьте лишние маточники на др. рамках и подставьте свежий расплод."))
            if d_brd in (0, 1):
                alerts.append((f"brd_{bid}_{t_str}", bid * 10 + 3, f"Улей №{nurse}: Подставить расплод ({b_int} дн.)", "Пора поставить контрольную рамку открытого расплода от трутовок."))

            for tag, nid, title, body in alerts:
                exists = c.execute("SELECT 1 FROM sent_notifs WHERE tag=?", (tag,)).fetchone()
                if not exists:
                    if send_top_notification(nid, title, body):
                        c.execute("INSERT INTO sent_notifs (tag) VALUES (?)", (tag,))
                        self.conn.commit()

    def go(self, t):
        self.b_act.background_color = C_TAB_A if t == "act" else C_TAB_I
        self.b_new.background_color = C_TAB_A if t == "new" else C_TAB_I
        self.b_arc.background_color = C_TAB_A if t == "arc" else C_TAB_I
        self.box.clear_widgets()
        if t == "act": self.view_act()
        elif t == "new": self.view_new()
        else: self.view_arc()

    def view_act(self):
        rows = self.conn.cursor().execute("SELECT id, nurse_hive, mother_hive, start_date, material_type, brood_interval, last_brood_date, notes FROM batches WHERE active=1 ORDER BY id DESC").fetchall()
        if not rows:
            self.box.add_widget(Label(text="Активных закладок нет.\nНажмите «+ Закладка».", color=C_DARK, font_size="16sp", halign="center"))
            return
        sc = ScrollView()
        lst = BoxLayout(orientation="vertical", spacing=dp(10), padding=[0, dp(6)], size_hint_y=None)
        lst.bind(minimum_height=lst.setter("height"))
        today = datetime.now().date()

        for bid, nurse, mother, s_str, m_type, b_int, lb_str, notes in rows:
            dt_s = datetime.strptime(s_str, "%d.%m.%Y").date()
            dt_lb = datetime.strptime(lb_str, "%d.%m.%Y").date()
            sh = 1 if "личинка" in m_type else 0
            day_cut = dt_s + timedelta(days=7 - sh)
            day_iso = dt_s + timedelta(days=11 - sh)
            day_hat = dt_s + timedelta(days=13 - sh)
            day_mat = dt_s + timedelta(days=25 - sh)
            day_brd = dt_lb + timedelta(days=b_int)

            dc, di, db = (day_cut - today).days, (day_iso - today).days, (day_brd - today).days
            bg, al = C_OK, "Оповещения включены — всё по графику"
            if di <= 1:
                bg, al = C_ALRM, "СРОЧНО! ИЗОЛЯЦИЯ МАТОЧНИКОВ!"
            elif dc <= 1:
                bg, al = C_WARN, "ВНИМАНИЕ! Пора срезать лишние маточники!"
            elif db <= 1:
                bg, al = C_WARN, f"ВНИМАНИЕ! Пора дать расплод ({b_int} дн.)!"

            card = StyledBox(bg_color=bg, orientation="vertical", padding=dp(10), spacing=dp(5), size_hint_y=None)
            card.bind(minimum_height=card.setter("height"))
            card.add_widget(Label(text=f"Воспитательница: №{nurse} | Материнская: №{mother or '—'}", color=C_DARK, bold=True, font_size="15sp", size_hint_y=None, height=dp(26)))
            sl = Label(text=al, color=(0.75, 0.1, 0.1, 1) if bg == C_ALRM else C_DARK, bold=True, font_size="14sp", size_hint_y=None, height=dp(30))
            sl.bind(size=lambda i, v: setattr(i, "text_size", (v[0], None)))
            card.add_widget(sl)

            txt = (
                f"Закладка: {s_str} ({m_type})\n"
                f"1. Срезка лишних (7 дн): {day_cut.strftime('%d.%m.%Y')} (ост: {dc} дн.)\n"
                f"2. Изоляция в клеточки: {day_iso.strftime('%d.%m.%Y')} (ост: {di} дн.)\n"
                f"3. Выход: ~{day_hat.strftime('%d.%m.%Y')} | Облёт: ~{day_mat.strftime('%d.%m.%Y')}\n"
                f"4. Подстановка расплода ({b_int} дн): {day_brd.strftime('%d.%m.%Y')} (ост: {db} дн.)"
            )
            if notes: txt += f"\nЗаметка: {notes}"
            bl = Label(text=txt, color=C_DARK, font_size="13sp", size_hint_y=None, height=dp(112))
            bl.bind(size=lambda i, v: setattr(i, "text_size", (v[0], None)))
            card.add_widget(bl)

            rw = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(6))
            bb = FlatButton(text=f"Расплод дал (+{b_int} дн)", bg_color=C_PRI, font_size="13sp")
            bd = FlatButton(text="Зачервила (В архив)", bg_color=C_SUC, font_size="13sp")
            bb.bind(on_release=lambda x, i=bid: (self.conn.cursor().execute("UPDATE batches SET last_brood_date=? WHERE id=?", (datetime.now().strftime("%d.%m.%Y"), i)), self.conn.commit(), self.go("act")))
            bd.bind(on_release=lambda x, i=bid: (self.conn.cursor().execute("UPDATE batches SET active=0 WHERE id=?", (i,)), self.conn.commit(), self.go("act")))
            rw.add_widget(bb); rw.add_widget(bd); card.add_widget(rw)
            lst.add_widget(card)
        sc.add_widget(lst); self.box.add_widget(sc)

    def view_new(self):
        sc = ScrollView()
        fm = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(4), size_hint_y=None)
        fm.bind(minimum_height=fm.setter("height"))
        fm.add_widget(Label(text="Улей-воспитательница:", color=C_DARK, bold=True, size_hint_y=None, height=dp(24)))
        in_n = TextInput(hint_text="Например: 41", multiline=False, font_size="16sp", size_hint_y=None, height=dp(42))
        fm.add_widget(in_n)
        fm.add_widget(Label(text="Материнская семья:", color=C_DARK, bold=True, size_hint_y=None, height=dp(24)))
        in_m = TextInput(hint_text="Например: 1", multiline=False, font_size="16sp", size_hint_y=None, height=dp(42))
        fm.add_widget(in_m)
        fm.add_widget(Label(text="Дата постановки (ДД.ММ.ГГГГ):", color=C_DARK, bold=True, size_hint_y=None, height=dp(24)))
        in_d = TextInput(text=datetime.now().strftime("%d.%m.%Y"), multiline=False, font_size="16sp", size_hint_y=None, height=dp(42))
        fm.add_widget(in_d)
        fm.add_widget(Label(text="Материал:", color=C_DARK, bold=True, size_hint_y=None, height=dp(24)))
        sp_m = Spinner(text="Свежее яйцо / суточный расплод", values=["Свежее яйцо / суточный расплод", "Однодневная личинка (-1 день)"], size_hint_y=None, height=dp(44), background_normal="", background_color=C_TAB_I, color=C_WHT)
        fm.add_widget(sp_m)
        fm.add_widget(Label(text="Цикл расплода от трутовок:", color=C_DARK, bold=True, size_hint_y=None, height=dp(24)))
        sp_i = Spinner(text="7 дней", values=["7 дней", "8 дней"], size_hint_y=None, height=dp(44), background_normal="", background_color=C_TAB_I, color=C_WHT)
        fm.add_widget(sp_i)
        fm.add_widget(Label(text="Заметки:", color=C_DARK, bold=True, size_hint_y=None, height=dp(24)))
        in_nt = TextInput(multiline=False, font_size="15sp", size_hint_y=None, height=dp(42))
        fm.add_widget(in_nt)

        bs = FlatButton(text="Запустить контроль", bg_color=C_SUC, font_size="16sp", size_hint_y=None, height=dp(48))
        def create(x):
            if not in_n.text.strip(): return self.msg("Ошибка", "Укажите номер улья.")
            try: datetime.strptime(in_d.text.strip(), "%d.%m.%Y")
            except ValueError: return self.msg("Ошибка", "Формат даты: ДД.ММ.ГГГГ")
            iv = 8 if "8" in sp_i.text else 7
            self.conn.cursor().execute("INSERT INTO batches (nurse_hive, mother_hive, start_date, material_type, brood_interval, last_brood_date, active, notes) VALUES (?, ?, ?, ?, ?, ?, 1, ?)", (in_n.text.strip(), in_m.text.strip(), in_d.text.strip(), sp_m.text, iv, in_d.text.strip(), in_nt.text.strip()))
            self.conn.commit(); self.check_and_notify(); self.go("act")
        bs.bind(on_release=create); fm.add_widget(bs); sc.add_widget(fm); self.box.add_widget(sc)

    def view_arc(self):
        rows = self.conn.cursor().execute("SELECT id, nurse_hive, mother_hive, start_date FROM batches WHERE active=0 ORDER BY id DESC").fetchall()
        if not rows:
            self.box.add_widget(Label(text="Архив пуст.", color=C_DARK))
            return
        sc = ScrollView()
        lst = BoxLayout(orientation="vertical", spacing=dp(8), padding=[0, dp(6)], size_hint_y=None)
        lst.bind(minimum_height=lst.setter("height"))
        for bid, nurse, mother, s_str in rows:
            card = StyledBox(bg_color=(0.84, 0.87, 0.90, 1), padding=dp(8), size_hint_y=None, height=dp(52))
            card.add_widget(Label(text=f"Улей №{nurse} (от №{mother or '—'}) | {s_str}", color=C_DARK, font_size="14sp"))
            bd = FlatButton(text="Удалить", bg_color=C_DNG, size_hint_x=0.28, font_size="13sp")
            bd.bind(on_release=lambda x, i=bid: (self.conn.cursor().execute("DELETE FROM batches WHERE id=?", (i,)), self.conn.commit(), self.go("arc")))
            card.add_widget(bd); lst.add_widget(card)
        sc.add_widget(lst); self.box.add_widget(sc)

    def backup(self, x):
        p = os.path.join(self.user_data_dir, f"matki_bk_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db")
        shutil.copy2(self.db_path, p)
        self.msg("Копия создана", p)

    def msg(self, t, txt):
        bx = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(8))
        l = Label(text=txt, color=C_WHT, font_size="14sp")
        l.bind(size=lambda i, v: setattr(i, "text_size", (v[0] - dp(10), None)))
        b = FlatButton(text="OK", bg_color=C_PRI, size_hint_y=None, height=dp(40))
        bx.add_widget(l); bx.add_widget(b)
        pp = Popup(title=t, content=bx, size_hint=(0.85, 0.42))
        b.bind(on_release=pp.dismiss); pp.open()

if __name__ == "__main__":
    MatkiApp().run()
    
