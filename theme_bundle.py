# -*- coding: utf-8 -*-

WAYDROID_PY = r'''#!/usr/bin/env python3
import os, shutil, sqlite3, subprocess, webbrowser
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gtk

HAS_IMG = os.path.exists("/var/lib/waydroid/images/system.img")

def launch_waydroid_now():
    subprocess.run(["sudo", "-n", "systemctl", "start", "waydroid-container"], capture_output=True)
    if os.environ.get("WAYLAND_DISPLAY"):
        subprocess.Popen(["waydroid", "show-full-ui"])
    elif shutil.which("cage"):
        subprocess.Popen(["cage", "--", "waydroid", "show-full-ui"])
    elif shutil.which("weston"):
        subprocess.Popen(["weston", "--", "waydroid", "show-full-ui"])
    else:
        subprocess.Popen(["waydroid", "show-full-ui"])

CSS = b"""
window { background-color: #07112b; color: #f8fafc; }
.card { background-color: rgba(14, 30, 72, 0.92); border: 1.5px solid rgba(56, 189, 248, 0.65); border-radius: 16px; padding: 18px; }
.btn { background-color: #16a34a; color: #ffffff; font-weight: bold; border-radius: 10px; padding: 10px 14px; }
.btn-blue { background-color: #0284c7; color: #ffffff; font-weight: bold; border-radius: 10px; padding: 10px 14px; }
"""

def find_android_id():
    for root, _dirs, files in os.walk("/var/lib/waydroid/data"):
        if "gservices.db" in files:
            try:
                con = sqlite3.connect(os.path.join(root, "gservices.db"))
                cur = con.execute("SELECT value FROM main WHERE name='android_id' LIMIT 1")
                row = cur.fetchone()
                con.close()
                if row:
                    return str(row[0])
            except Exception:
                pass
    try:
        out = subprocess.check_output(
            ["sudo", "-n", "waydroid", "shell", "--", "sh", "-c",
             "sqlite3 /data/data/com.google.android.gsf/databases/gservices.db \"select value from main where name='android_id';\""],
            text=True, timeout=5
        ).strip()
        if out.isdigit():
            return out
    except Exception:
        pass
    return ""

class MustafaWaydroid(Gtk.Window):
    def __init__(self):
        super().__init__(title="Android & Google Play (Waydroid auf Wayland)")
        self.set_default_size(500, 310)
        prov = Gtk.CssProvider()
        prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.get_style_context().add_class("card")
        for m in ("top", "bottom", "start", "end"):
            getattr(box, f"set_margin_{m}")(14)
        self.add(box)

        t = Gtk.Label()
        t.set_markup("<b>📱  Android &amp; Google Play (Waydroid über Wayland)</b>")
        msg = (
            "Android mit Google Play (GAPPS) ist eingerichtet!\nStarte Android über Wayland oder hole dir deine Google-Play-Zertifizierungs-ID:"
            if HAS_IMG else
            "Waydroid ist bereit! Beim ersten Start lädt es einmalig Android INKLUSIVE Google Play Store (GAPPS, ca. 900 MB über WLAN) herunter."
        )
        info = Gtk.Label(label=msg, xalign=0)
        info.set_line_wrap(True)
        box.pack_start(t, False, False, 0)
        box.pack_start(info, True, True, 0)

        self.id_entry = Gtk.Entry()
        self.id_entry.set_placeholder_text("Hier erscheint deine Android-ID für Google Play...")
        box.pack_start(self.id_entry, False, False, 0)

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        b_start = Gtk.Button(label="▶ Android + Play Store starten" if HAS_IMG else "⬇ Android + Google Play einrichten")
        b_start.get_style_context().add_class("btn")
        b_start.connect("clicked", self.on_start)
        row.pack_start(b_start, True, True, 0)

        b_cert = Gtk.Button(label="🔑 Google Play ID &amp; Registrieren")
        b_cert.get_style_context().add_class("btn-blue")
        b_cert.connect("clicked", self.on_cert)
        row.pack_start(b_cert, True, True, 0)
        box.pack_start(row, False, False, 0)

        self.connect("destroy", Gtk.main_quit)
        self.show_all()

    def on_start(self, _btn):
        if HAS_IMG and shutil.which("waydroid"):
            launch_waydroid_now()
            Gtk.main_quit()
            return
        cmd = (
            "sudo modprobe binder_linux devices=binder,hwbinder,vndbinder 2>/dev/null || true; "
            "if ! command -v waydroid >/dev/null; then "
            "echo 'deb http://deb.debian.org/debian trixie-backports main contrib non-free-firmware' | sudo tee /etc/apt/sources.list.d/backports.list; "
            "sudo apt update && sudo apt install -y -t trixie-backports waydroid; fi; "
            "sudo waydroid init -s GAPPS -f && sudo systemctl enable --now waydroid-container; "
            "echo 'Fertig! Starte Android mit Google Play...'; "
            "cage -- waydroid show-full-ui"
        )
        subprocess.Popen(["xfce4-terminal", "--title", "Waydroid + Google Play Setup", "-e", f"bash -c \"{cmd}; read\""])

    def on_cert(self, _btn):
        aid = find_android_id()
        if aid:
            self.id_entry.set_text(aid)
        else:
            self.id_entry.set_text("Bitte erst einmal Android starten & kurz warten, dann nochmal klicken!")
        webbrowser.open("https://www.google.com/android/uncertified/")

if __name__ == "__main__":
    MustafaWaydroid()
    Gtk.main()
'''

WIDGETS_PY = r'''#!/usr/bin/env python3
import datetime, glob, json, os, subprocess, threading, urllib.request
import cairo, gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk

WOCHENTAGE = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
MONATE = ["", "Januar", "Februar", "März", "April", "Mai", "Juni",
          "Juli", "August", "September", "Oktober", "November", "Dezember"]

CSS = b"""
window { background-color: transparent; }
.card {
    background-color: rgba(11, 24, 58, 0.86);
    border: 1.5px solid rgba(56, 189, 248, 0.65);
    border-radius: 16px;
    padding: 12px 14px;
    color: #f1f5f9;
}
.clock-time { font-size: 30px; font-weight: bold; color: #ffffff; }
.clock-date { font-size: 11px; color: #cbd5e1; }
.weather-temp { font-size: 20px; font-weight: bold; color: #fde047; }
.weather-desc { font-size: 11px; color: #bae6fd; }
.card-title { font-size: 13px; font-weight: bold; color: #f8fafc; }
.sub-text { font-size: 11px; color: #93c5fd; }
.stat-label { font-size: 11px; color: #e2e8f0; }
.pill-eco { background-color: rgba(22, 163, 74, 0.25); border: 1px solid rgba(74, 222, 128, 0.6); border-radius: 10px; padding: 4px 10px; color: #86efac; font-size: 11px; font-weight: bold; }
.pill-turbo { background-color: rgba(234, 179, 8, 0.22); border: 1px solid rgba(250, 204, 21, 0.75); border-radius: 10px; padding: 4px 10px; color: #fde047; font-size: 11px; font-weight: bold; }
.check-line { font-size: 11px; color: #cbd5e1; }
progressbar trough { min-height: 7px; border-radius: 5px; background-color: rgba(15, 23, 42, 0.85); }
progressbar progress { min-height: 7px; border-radius: 5px; background-image: linear-gradient(to right, #22c55e, #38bdf8); }
"""

def read_mem():
    info = {}
    with open("/proc/meminfo", "r") as f:
        for line in f:
            k, v = line.split(":", 1)
            info[k] = int(v.strip().split()[0])
    total_mb = info.get("MemTotal", 1) // 1024
    avail_mb = info.get("MemAvailable", info.get("MemFree", 0)) // 1024
    used_mb = max(0, total_mb - avail_mb)
    pct = int(round((used_mb / max(1, total_mb)) * 100))
    return used_mb, total_mb, pct

def read_cpu_raw():
    with open("/proc/stat", "r") as f:
        parts = [int(x) for x in f.readline().split()[1:8]]
    return parts[3] + parts[4], sum(parts)

def read_battery():
    for bat in sorted(glob.glob("/sys/class/power_supply/BAT*")):
        try:
            cap = int(open(os.path.join(bat, "capacity")).read().strip())
            st = open(os.path.join(bat, "status")).read().strip()
            return cap, st
        except Exception:
            pass
    return None, "Netzbetrieb"

class MustafaWidgets(Gtk.Window):
    def __init__(self):
        super().__init__(title="System Widgets")
        self.prev_idle, self.prev_total = read_cpu_raw()
        provider = Gtk.CssProvider()
        provider.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.set_default_size(310, -1)
        self.set_resizable(False)
        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual and screen.is_composited():
            self.set_visual(visual)
            self.set_app_paintable(True)
            self.connect("draw", self.on_draw)
        self.set_decorated(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_type_hint(Gdk.WindowTypeHint.DESKTOP)
        self.stick()

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        for m in ("top", "bottom", "start", "end"):
            getattr(outer, f"set_margin_{m}")(10)
        self.add(outer)

        card1 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        card1.get_style_context().add_class("card")
        outer.add(card1)
        c1_left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.lbl_time = Gtk.Label(xalign=0); self.lbl_time.get_style_context().add_class("clock-time")
        self.lbl_date = Gtk.Label(xalign=0); self.lbl_date.get_style_context().add_class("clock-date")
        c1_left.pack_start(self.lbl_time, False, False, 0); c1_left.pack_start(self.lbl_date, False, False, 0)
        card1.pack_start(c1_left, True, True, 0)
        c1_right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.lbl_temp = Gtk.Label(label="☀ --°C", xalign=1); self.lbl_temp.get_style_context().add_class("weather-temp")
        self.lbl_city = Gtk.Label(label="Lädt Wetter...", xalign=1); self.lbl_city.get_style_context().add_class("weather-desc")
        c1_right.pack_start(self.lbl_temp, False, False, 0); c1_right.pack_start(self.lbl_city, False, False, 0)
        card1.pack_start(c1_right, False, False, 0)

        card2 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        card2.get_style_context().add_class("card")
        outer.add(card2)
        t2 = Gtk.Label(label="⚙  System Status", xalign=0); t2.get_style_context().add_class("card-title")
        card2.pack_start(t2, False, False, 0)
        self.lbl_ram, self.bar_ram = self.make_stat_row(card2, "RAM")
        self.lbl_cpu, self.bar_cpu = self.make_stat_row(card2, "CPU")
        self.lbl_bat, self.bar_bat = self.make_stat_row(card2, "Akku")
        self.lbl_mode = Gtk.Label(label="🌿 Sehr sparsam"); self.lbl_mode.get_style_context().add_class("pill-eco")
        card2.pack_start(self.lbl_mode, False, False, 2)

        card3 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        card3.get_style_context().add_class("card")
        outer.add(card3)
        top3 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        top3_lbls = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        t3 = Gtk.Label(label="👑  Smart Turbo", xalign=0); t3.get_style_context().add_class("card-title")
        s3 = Gtk.Label(label="Automatisch. Intelligent. Stark.", xalign=0); s3.get_style_context().add_class("sub-text")
        top3_lbls.pack_start(t3, False, False, 0); top3_lbls.pack_start(s3, False, False, 0)
        top3.pack_start(top3_lbls, True, True, 0)
        self.turbo_switch = Gtk.Switch(); self.turbo_switch.set_valign(Gtk.Align.CENTER)
        self.turbo_switch.connect("notify::active", self.on_turbo_toggle)
        top3.pack_start(self.turbo_switch, False, False, 0)
        card3.pack_start(top3, False, False, 0)
        for txt in ["✓  Erkennt, was du machst", "✓  Spart Akku beim Surfen", "✓  Volle Leistung bei Spielen", "✓  Räumt RAM automatisch auf"]:
            l = Gtk.Label(label=txt, xalign=0); l.get_style_context().add_class("check-line"); card3.pack_start(l, False, False, 0)
        self.lbl_turbo_info = Gtk.Label(label="", xalign=0); self.lbl_turbo_info.get_style_context().add_class("sub-text")
        card3.pack_start(self.lbl_turbo_info, False, False, 0)

        self.connect("destroy", Gtk.main_quit)
        self.update_stats()
        GLib.timeout_add_seconds(2, self.update_stats)
        threading.Thread(target=self.fetch_weather, daemon=True).start()
        GLib.timeout_add_seconds(1800, self.trigger_weather)
        self.show_all()
        self.position_top_right()

    def make_stat_row(self, parent, name):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        n_lbl = Gtk.Label(label=name, xalign=0); n_lbl.get_style_context().add_class("stat-label")
        val_lbl = Gtk.Label(label="--", xalign=1); val_lbl.get_style_context().add_class("stat-label")
        row.pack_start(n_lbl, True, True, 0); row.pack_start(val_lbl, False, False, 0)
        bar = Gtk.ProgressBar(); bar.set_hexpand(True)
        box.pack_start(row, False, False, 0); box.pack_start(bar, False, False, 0)
        parent.pack_start(box, False, False, 0)
        return val_lbl, bar

    def on_draw(self, widget, cr):
        cr.set_source_rgba(0, 0, 0, 0); cr.set_operator(cairo.OPERATOR_SOURCE); cr.paint(); return False

    def position_top_right(self):
        disp = Gdk.Display.get_default()
        mon = disp.get_primary_monitor() or disp.get_monitor(0)
        if mon:
            geo = mon.get_geometry(); w, _ = self.get_size()
            self.move(geo.x + geo.width - w - 22, geo.y + 40)

    def update_stats(self):
        now = datetime.datetime.now()
        self.lbl_time.set_text(now.strftime("%H:%M"))
        self.lbl_date.set_text(f"{WOCHENTAGE[now.weekday()]}, {now.day}. {MONATE[now.month]} {now.year}")
        used_mb, total_mb, ram_pct = read_mem()
        self.lbl_ram.set_text(f"{used_mb} MB ({ram_pct}%)"); self.bar_ram.set_fraction(min(1.0, ram_pct / 100.0))
        idle, total = read_cpu_raw()
        di, dt = idle - self.prev_idle, max(1, total - self.prev_total)
        cpu_pct = max(0, min(100, int(round(100.0 * (dt - di) / dt))))
        self.prev_idle, self.prev_total = idle, total
        self.lbl_cpu.set_text(f"{cpu_pct}%"); self.bar_cpu.set_fraction(cpu_pct / 100.0)
        cap, status = read_battery()
        if cap is None:
            self.lbl_bat.set_text("Netzbetrieb"); self.bar_bat.set_fraction(1.0)
        else:
            self.lbl_bat.set_text(("⚡" if status == "Charging" else "") + f"{cap}%"); self.bar_bat.set_fraction(min(1.0, cap / 100.0))
        return True

    def trigger_weather(self):
        threading.Thread(target=self.fetch_weather, daemon=True).start(); return True

    def fetch_weather(self):
        try:
            req = urllib.request.Request("https://wttr.in/?format=j1&lang=de", headers={"User-Agent": "curl/8.0"})
            with urllib.request.urlopen(req, timeout=5) as resp: data = json.loads(resp.read().decode("utf-8"))
            cur = data["current_condition"][0]
            temp = cur.get("temp_C", "--")
            area = data.get("nearest_area", [{}])[0].get("areaName", [{}])[0].get("value", "Lokal")
            desc = cur["lang_de"][0].get("value", "") if cur.get("lang_de") else ""
            GLib.idle_add(self.set_weather_ui, f"☀ {temp}°C", f"{desc} • {area}" if desc else area)
        except Exception:
            GLib.idle_add(self.set_weather_ui, "☀ --°C", "Offline (kein WLAN)")

    def set_weather_ui(self, t, d):
        self.lbl_temp.set_text(t); self.lbl_city.set_text(d)

    def on_turbo_toggle(self, switch, _pspec):
        active = switch.get_active()
        ctx = self.lbl_mode.get_style_context()
        if active:
            ctx.remove_class("pill-eco"); ctx.add_class("pill-turbo")
            self.lbl_mode.set_text("⚡ Smart Turbo aktiv"); msg = "Leistung hoch & RAM aufgeräumt"
        else:
            ctx.remove_class("pill-turbo"); ctx.add_class("pill-eco")
            self.lbl_mode.set_text("🌿 Sehr sparsam"); msg = "Energiesparmodus aktiv"
        if os.path.exists("/usr/local/bin/mustafa-turbo"):
            subprocess.Popen(["sudo", "-n", "/usr/local/bin/mustafa-turbo", "on" if active else "off"])
        self.lbl_turbo_info.set_text(msg)

if __name__ == "__main__":
    MustafaWidgets(); Gtk.main()
'''

MENU_PY = r'''#!/usr/bin/env python3
import glob, os, shutil, subprocess, time
import cairo, gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, Gtk

CSS = b"""
window { background-color: transparent; }
.menu-frame { background-color: rgba(10, 22, 54, 0.94); border: 1.5px solid rgba(56, 189, 248, 0.75); border-radius: 18px; padding: 14px; color: #f8fafc; }
.search-entry { background-color: rgba(15, 34, 80, 0.9); border: 1px solid rgba(96, 165, 250, 0.6); border-radius: 12px; padding: 8px 12px; color: #ffffff; font-size: 13px; }
.side-btn { background: transparent; border: none; border-radius: 10px; padding: 6px 10px; color: #cbd5e1; font-size: 12px; }
.side-btn:hover { background-color: rgba(56, 189, 248, 0.18); color: #ffffff; }
.side-btn-active { background-color: rgba(56, 189, 248, 0.28); border: 1px solid rgba(56, 189, 248, 0.6); color: #ffffff; font-weight: bold; }
.section-title { font-size: 13px; font-weight: bold; color: #fde047; margin-bottom: 4px; }
.app-tile { background-color: rgba(20, 42, 92, 0.75); border: 1px solid rgba(96, 165, 250, 0.35); border-radius: 14px; padding: 7px 6px; color: #f1f5f9; font-size: 11px; }
.app-tile:hover { background-color: rgba(56, 189, 248, 0.28); border-color: rgba(125, 211, 252, 0.9); }
.quote-txt { font-size: 10px; font-style: italic; color: #93c5fd; }
.power-btn { background-color: rgba(239, 68, 68, 0.22); border: 1px solid rgba(248, 113, 113, 0.55); border-radius: 10px; padding: 8px 12px; color: #fecaca; font-weight: bold; }
"""

def open_cmd(cmd):
    subprocess.Popen(cmd, shell=True, start_new_session=True)

def pick_browser_url(url):
    for b in ("firefox-esr", "firefox", "chromium", "xdg-open"):
        if shutil.which(b): return f"{b} '{url}'"
    return f"xdg-open '{url}'"

FAVORITEN = [
    ("Browser", "firefox-esr", lambda: pick_browser_url("https://www.google.de")),
    ("Google Play / Android", "phone", lambda: "python3 /usr/local/bin/mustafa-waydroid.py"),
    ("KI Assistent", "applications-science", lambda: pick_browser_url("https://gemini.google.com")),
    ("Kamera", "camera-photo", lambda: "python3 /usr/local/bin/mustafa-kamera.py"),
    ("Explorer", "system-file-manager", lambda: "thunar || dolphin || nautilus || pcmanfm"),
    ("Terminal", "utilities-terminal", lambda: "xfce4-terminal || konsole || gnome-terminal"),
    ("Einstellungen", "preferences-system", lambda: "xfce4-settings-manager || systemsettings || gnome-control-center"),
    ("App Store", "system-software-install", lambda: "python3 /usr/local/bin/mustafa-store.py"),
    ("Spotify", "multimedia-audio-player", lambda: pick_browser_url("https://open.spotify.com")),
    ("Discord", "internet-chat", lambda: pick_browser_url("https://discord.com/app")),
    ("Instagram", "emblem-photos", lambda: pick_browser_url("https://www.instagram.com")),
    ("Bluetooth", "bluetooth", lambda: "python3 /usr/local/bin/mustafa-bluetooth.py"),
]

WEBAPPS = [
    ("Gemini AI", "applications-science", lambda: pick_browser_url("https://gemini.google.com")),
    ("Spotify", "multimedia-audio-player", lambda: pick_browser_url("https://open.spotify.com")),
    ("Discord", "internet-chat", lambda: pick_browser_url("https://discord.com/app")),
    ("Instagram", "emblem-photos", lambda: pick_browser_url("https://www.instagram.com")),
    ("YouTube", "multimedia-video-player", lambda: pick_browser_url("https://www.youtube.com")),
    ("Suche", "web-browser", lambda: pick_browser_url("https://www.google.de")),
]

KI_APPS = [
    ("Gemini AI", "applications-science", lambda: pick_browser_url("https://gemini.google.com")),
    ("ChatGPT", "applications-internet", lambda: pick_browser_url("https://chatgpt.com")),
    ("Wikipedia", "accessories-dictionary", lambda: pick_browser_url("https://de.wikipedia.org")),
]

EINSTELLUNGEN = [
    ("Alle Einstellungen", "preferences-system", lambda: "xfce4-settings-manager"),
    ("WLAN verwalten", "network-wireless", lambda: "nm-connection-editor"),
    ("Bluetooth Manager", "bluetooth", lambda: "python3 /usr/local/bin/mustafa-bluetooth.py"),
    ("Android / Google Play", "phone", lambda: "python3 /usr/local/bin/mustafa-waydroid.py"),
    ("Bildschirm", "preferences-desktop-display", lambda: "xfce4-display-settings"),
    ("Energieverwaltung", "battery", lambda: "xfce4-power-manager-settings"),
]

DATEIEN = [
    ("Persönlicher Ordner", "user-home", lambda: "thunar ~"),
    ("Dieser PC", "computer", lambda: "thunar computer:///"),
    ("Papierkorb", "user-trash", lambda: "thunar trash:///"),
    ("CD / SD-Karten", "drive-optical", lambda: "thunar"),
]

SICHERHEIT = [
    ("Passwort ändern", "dialog-password", lambda: "xfce4-terminal -e 'passwd'"),
    ("App Store (Updates)", "system-software-update", lambda: "python3 /usr/local/bin/mustafa-store.py"),
]

PFLEGE = [
    ("RAM aufräumen", "edit-clear", lambda: "sudo -n /usr/local/bin/mustafa-turbo on"),
    ("Task-Manager", "utilities-system-monitor", lambda: "xfce4-taskmanager"),
    ("Widgets neu starten", "view-refresh", lambda: "pkill -f mustafa-widgets.py; python3 /usr/local/bin/mustafa-widgets.py"),
    ("Bildschirmfoto", "applets-screenshooter", lambda: "xfce4-screenshooter"),
    ("App Store", "system-software-install", lambda: "python3 /usr/local/bin/mustafa-store.py"),
]

def load_system_apps():
    apps, seen = [], set()
    for d in ("/usr/share/applications", os.path.expanduser("~/.local/share/applications")):
        if not os.path.isdir(d): continue
        for p in sorted(glob.glob(os.path.join(d, "*.desktop"))):
            name, icon, exec_cmd, nodisp = "", "application-x-executable", "", False
            try:
                with open(p, encoding="utf-8", errors="ignore") as f:
                    in_entry = False
                    for line in f:
                        line = line.strip()
                        if line == "[Desktop Entry]": in_entry = True; continue
                        if line.startswith("[") and line != "[Desktop Entry]": in_entry = False
                        if not in_entry or "=" not in line: continue
                        k, v = line.split("=", 1)
                        if k == "Name" and not name: name = v
                        elif k == "Name[de]": name = v
                        elif k == "Icon": icon = v
                        elif k == "Exec": exec_cmd = v.split("%")[0].strip()
                        elif k == "NoDisplay" and v.lower() == "true": nodisp = True
                if name and exec_cmd and not nodisp and name not in seen:
                    seen.add(name); apps.append((name, icon, lambda c=exec_cmd: c))
            except Exception: pass
    return apps

class MustafaMenu(Gtk.Window):
    def __init__(self):
        super().__init__(title="System Menü")
        self.opened_at = time.monotonic()
        self.all_apps = load_system_apps()
        self.current_cat = "favoriten"
        extra_css = b'\n.menu-frame { background-image: url("/usr/share/mustafa/startmenu-bg.png"); background-size: cover; }\n' if os.path.exists("/usr/share/mustafa/startmenu-bg.png") else b""
        provider = Gtk.CssProvider(); provider.load_from_data(CSS + extra_css)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.set_default_size(690, 520); self.set_resizable(False)
        screen = self.get_screen(); visual = screen.get_rgba_visual()
        if visual and screen.is_composited():
            self.set_visual(visual); self.set_app_paintable(True); self.connect("draw", self.on_draw)
        self.set_decorated(False); self.set_skip_taskbar_hint(True)
        self.connect("focus-out-event", lambda _w, _e: Gtk.main_quit() if time.monotonic() - self.opened_at > 0.7 else None)
        self.connect("key-press-event", lambda _w, e: Gtk.main_quit() if e.keyval == Gdk.KEY_Escape else None)
        self.connect("destroy", Gtk.main_quit)

        frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10); frame.get_style_context().add_class("menu-frame")
        for m in ("top", "bottom", "start", "end"): getattr(frame, f"set_margin_{m}")(6)
        self.add(frame)

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        if os.path.exists("/usr/share/mustafa/logo-round-64.png"):
            pb = GdkPixbuf.Pixbuf.new_from_file_at_size("/usr/share/mustafa/logo-round-64.png", 36, 36)
            top.pack_start(Gtk.Image.new_from_pixbuf(pb), False, False, 0)
        self.search = Gtk.Entry(); self.search.set_placeholder_text("🔍  Apps, Dateien, Einstellungen suchen...")
        self.search.get_style_context().add_class("search-entry"); self.search.connect("changed", lambda *_: self.refresh_grid())
        top.pack_start(self.search, True, True, 0); frame.pack_start(top, False, False, 0)

        body = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12); frame.pack_start(body, True, True, 0)
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3); left.set_size_request(180, -1); body.pack_start(left, False, False, 0)

        self.cat_btns = {}
        for key, label in [
            ("favoriten", "⭐  Favoriten"), ("apps", "⊞  Apps"), ("webapps", "🌐  Web-Apps"),
            ("einstellungen", "⚙  Einstellungen"), ("dateien", "📁  Dateien"), ("ki", "🧠  KI & Assistent"),
            ("sicherheit", "🛡  Sicherheit"), ("pflege", "✨  Systempflege"), ("energie", "🌿  Energie"),
        ]:
            b = Gtk.Button(label=label)
            if b.get_child(): b.get_child().set_xalign(0.0)
            b.get_style_context().add_class("side-btn"); b.connect("clicked", self.on_cat, key)
            left.pack_start(b, False, False, 0); self.cat_btns[key] = b

        spacer = Gtk.Box(); spacer.set_vexpand(True); left.pack_start(spacer, True, True, 0)
        quote = Gtk.Label(label="„Ein besseres Morgen\nbeginnt mit einem\nstarken System.“\n♡ Mustafa", xalign=0)
        quote.get_style_context().add_class("quote-txt"); left.pack_start(quote, False, False, 4)

        right_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); body.pack_start(right_box, True, True, 0)
        self.cat_title = Gtk.Label(label="👑  Apps", xalign=0); self.cat_title.get_style_context().add_class("section-title")
        right_box.pack_start(self.cat_title, False, False, 0)
        scroll = Gtk.ScrolledWindow(); scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        right_box.pack_start(scroll, True, True, 0)
        self.flow = Gtk.FlowBox(); self.flow.set_valign(Gtk.Align.START)
        self.flow.set_max_children_per_line(3); self.flow.set_min_children_per_line(3)
        self.flow.set_column_spacing(8); self.flow.set_row_spacing(8); self.flow.set_selection_mode(Gtk.SelectionMode.NONE)
        scroll.add(self.flow)

        self.select_cat("favoriten"); self.show_all()
        disp = Gdk.Display.get_default(); mon = disp.get_primary_monitor() or disp.get_monitor(0)
        if mon:
            geo = mon.get_geometry(); _, h = self.get_size()
            self.move(geo.x + 18, geo.y + geo.height - h - 66)
        self.search.grab_focus()

    def on_draw(self, w, cr):
        cr.set_source_rgba(0, 0, 0, 0); cr.set_operator(cairo.OPERATOR_SOURCE); cr.paint(); return False

    def on_cat(self, _b, key):
        self.search.set_text(""); self.select_cat(key)

    def select_cat(self, key):
        self.current_cat = key
        for k, b in self.cat_btns.items():
            b.get_style_context().add_class("side-btn-active") if k == key else b.get_style_context().remove_class("side-btn-active")
        self.refresh_grid()

    def refresh_grid(self):
        for child in self.flow.get_children(): self.flow.remove(child)
        q = self.search.get_text().strip().lower()
        if q:
            self.cat_title.set_text(f"🔍  Suche: {q}")
            items = [x for x in (FAVORITEN + WEBAPPS + KI_APPS + self.all_apps) if q in x[0].lower()]
            seen, unique = set(), []
            for it in items:
                if it[0] not in seen: seen.add(it[0]); unique.append(it)
            items = unique[:24]
        elif self.current_cat == "energie":
            self.cat_title.set_text("🌿  Energie & Sitzung")
            for label, cmd in [
                ("⏻  Herunterfahren", "systemctl poweroff || xfce4-session-logout --halt"),
                ("↻  Neu starten", "systemctl reboot || xfce4-session-logout --reboot"),
                ("🔒  Abmelden", "xfce4-session-logout --logout"),
                ("🌙  Energiesparen", "systemctl suspend"),
                ("⚡  Turbo EIN", "sudo -n /usr/local/bin/mustafa-turbo on"),
                ("🌿  Sparmodus", "sudo -n /usr/local/bin/mustafa-turbo off"),
            ]:
                b = Gtk.Button(label=label); b.get_style_context().add_class("power-btn"); b.set_size_request(140, 56)
                b.connect("clicked", lambda _w, c=cmd: (open_cmd(c), Gtk.main_quit()))
                self.flow.add(b)
            self.flow.show_all(); return
        else:
            mapping = {
                "favoriten": ("👑  Favoriten & Android", FAVORITEN), "apps": ("⊞  Alle installierten Apps", self.all_apps),
                "webapps": ("🌐  Web-Apps", WEBAPPS), "einstellungen": ("⚙  Einstellungen", EINSTELLUNGEN),
                "dateien": ("📁  Dateien & Laufwerke", DATEIEN), "ki": ("🧠  KI & Assistent", KI_APPS),
                "sicherheit": ("🛡  Sicherheit", SICHERHEIT), "pflege": ("✨  Systempflege", PFLEGE),
            }
            title, items = mapping.get(self.current_cat, ("Apps", FAVORITEN))
            self.cat_title.set_text(title)
        for name, icon_name, cmd_fn in items:
            btn = Gtk.Button(); btn.get_style_context().add_class("app-tile"); btn.set_size_request(138, 82)
            vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5); vb.set_halign(Gtk.Align.CENTER); vb.set_valign(Gtk.Align.CENTER)
            img = Gtk.Image.new_from_icon_name(icon_name, Gtk.IconSize.DIALOG); img.set_pixel_size(32)
            lbl = Gtk.Label(label=name); lbl.set_max_width_chars(16); lbl.set_ellipsize(3)
            vb.pack_start(img, False, False, 0); vb.pack_start(lbl, False, False, 0); btn.add(vb)
            btn.connect("clicked", lambda _w, fn=cmd_fn: (open_cmd(fn()), Gtk.main_quit()))
            self.flow.add(btn)
        self.flow.show_all()

if __name__ == "__main__":
    MustafaMenu(); Gtk.main()
'''

STORE_PY = r'''#!/usr/bin/env python3
import shutil, subprocess
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gtk

CSS = b"""
window { background-color: #07112b; color: #f8fafc; }
.header-lbl { font-size: 20px; font-weight: bold; color: #ffffff; }
.sub-lbl { font-size: 12px; color: #93c5fd; }
.store-card { background-color: rgba(14, 30, 72, 0.92); border: 1.5px solid rgba(56, 189, 248, 0.55); border-radius: 14px; padding: 12px; }
.install-btn { background-color: #0284c7; color: #ffffff; font-weight: bold; border-radius: 10px; padding: 6px 14px; }
"""

APPS = [
    ("Kamera (Cheese)", "Webcam-App für Fotos und Videos", "cheese", "cheese", "camera-photo"),
    ("VLC Media Player", "Spielt alle Videos, Musik und DVDs/CDs ab", "vlc", "vlc", "multimedia-video-player"),
    ("LibreOffice Suite", "Textverarbeitung, Tabellen und Präsentationen", "libreoffice", "libreoffice", "libreoffice-startcenter"),
    ("GIMP Bildbearbeitung", "Bilder malen, schneiden und bearbeiten", "gimp", "gimp", "applications-graphics"),
    ("Luanti (Minecraft-Klon)", "Leichtes 3D-Klötzchen-Spiel", "minetest", "minetest", "applications-games"),
    ("System-Updates installieren", "Aktualisiert alle Pakete über WLAN", "__UPDATE__", "__NONE__", "system-software-update"),
]

class MustafaStore(Gtk.Window):
    def __init__(self):
        super().__init__(title="App Store")
        self.set_default_size(560, 480)
        prov = Gtk.CssProvider(); prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        for m in ("top", "bottom", "start", "end"): getattr(outer, f"set_margin_{m}")(16)
        self.add(outer)
        hdr = Gtk.Label(label="🛍  App Store", xalign=0); hdr.get_style_context().add_class("header-lbl")
        sub = Gtk.Label(label="Klicke auf Installieren (WLAN erforderlich).", xalign=0); sub.get_style_context().add_class("sub-lbl")
        outer.pack_start(hdr, False, False, 0); outer.pack_start(sub, False, False, 0)
        scroll = Gtk.ScrolledWindow(); scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC); outer.pack_start(scroll, True, True, 0)
        lst = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10); scroll.add(lst)
        for title, desc, pkg, cmd_check, icon in APPS:
            card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12); card.get_style_context().add_class("store-card")
            img = Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.DIALOG); img.set_pixel_size(36); card.pack_start(img, False, False, 0)
            txt = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            t = Gtk.Label(xalign=0); t.set_markup(f"<b>{title}</b>")
            d = Gtk.Label(label=desc, xalign=0); d.get_style_context().add_class("sub-lbl")
            txt.pack_start(t, False, False, 0); txt.pack_start(d, False, False, 0); card.pack_start(txt, True, True, 0)
            installed = (cmd_check != "__NONE__" and shutil.which(cmd_check) is not None)
            btn = Gtk.Button(label="✔ Installiert" if installed else ("▶ Starten" if pkg == "__UPDATE__" else "⬇ Installieren"))
            btn.get_style_context().add_class("install-btn")
            if installed: btn.set_sensitive(False)
            btn.connect("clicked", lambda _b, p=pkg, tt=title: subprocess.Popen(["xfce4-terminal", "--title", tt, "-e", f"bash -c \"{'sudo apt update && sudo apt upgrade -y' if p == '__UPDATE__' else 'sudo apt update && sudo apt install -y ' + p}; echo 'Fertig! Enter...'; read\""]))
            card.pack_start(btn, False, False, 0); lst.pack_start(card, False, False, 0)
        self.connect("destroy", Gtk.main_quit); self.show_all()

if __name__ == "__main__":
    MustafaStore(); Gtk.main()
'''

KAMERA_PY = r'''#!/usr/bin/env python3
import shutil, subprocess
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gtk

for app in ("cheese", "guvcview"):
    if shutil.which(app):
        subprocess.Popen([app]); raise SystemExit(0)

CSS = b"window { background-color: #07112b; color: #f8fafc; } .card { background-color: rgba(14, 30, 72, 0.92); border: 1.5px solid rgba(56, 189, 248, 0.6); border-radius: 16px; padding: 18px; } .btn { background-color: #0284c7; color: #ffffff; font-weight: bold; border-radius: 10px; padding: 8px 16px; }"

class MustafaKamera(Gtk.Window):
    def __init__(self):
        super().__init__(title="Kamera"); self.set_default_size(420, 230)
        prov = Gtk.CssProvider(); prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12); box.get_style_context().add_class("card")
        for m in ("top", "bottom", "start", "end"): getattr(box, f"set_margin_{m}")(14)
        self.add(box)
        t = Gtk.Label(); t.set_markup("<b>📷  Kamera</b>")
        info = Gtk.Label(label="Installiere Cheese mit 1 Klick über WLAN oder nimm ein Bildschirmfoto auf:", xalign=0); info.set_line_wrap(True)
        box.pack_start(t, False, False, 0); box.pack_start(info, True, True, 0)
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        b1 = Gtk.Button(label="⬇ Cheese laden"); b1.get_style_context().add_class("btn")
        b1.connect("clicked", lambda *_: subprocess.Popen(["xfce4-terminal", "-e", "bash -c 'sudo apt update && sudo apt install -y cheese && cheese'"]))
        b2 = Gtk.Button(label="🖼 Bildschirmfoto"); b2.get_style_context().add_class("btn")
        b2.connect("clicked", lambda *_: subprocess.Popen(["xfce4-screenshooter"]))
        row.pack_start(b1, True, True, 0); row.pack_start(b2, True, True, 0); box.pack_start(row, False, False, 0)
        self.connect("destroy", Gtk.main_quit); self.show_all()

if __name__ == "__main__":
    MustafaKamera(); Gtk.main()
'''

BT_PY = r'''#!/usr/bin/env python3
import subprocess, threading
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

class MustafaBluetooth(Gtk.Window):
    def __init__(self):
        super().__init__(title="Bluetooth Manager"); self.set_default_size(420, 360)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        for m in ("top", "bottom", "start", "end"): getattr(box, f"set_margin_{m}")(12)
        self.add(box)
        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.lbl_status = Gtk.Label(label="Bluetooth wird geprüft...", xalign=0); top.pack_start(self.lbl_status, True, True, 0)
        for txt, fn in [("Ein", lambda *_: self.run_bt(["power", "on"])), ("Aus", lambda *_: self.run_bt(["power", "off"])), ("Suchen (5s)", lambda *_: self.scan_devices())]:
            b = Gtk.Button(label=txt); b.connect("clicked", fn); top.pack_start(b, False, False, 0)
        box.pack_start(top, False, False, 0)
        scroll = Gtk.ScrolledWindow(); self.listbox = Gtk.ListBox(); scroll.add(self.listbox); box.pack_start(scroll, True, True, 0)
        btns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        for txt, act in [("Koppeln", "pair"), ("Verbinden", "connect"), ("Trennen", "disconnect")]:
            b = Gtk.Button(label=txt); b.connect("clicked", lambda *_, a=act: self.action(a)); btns.pack_start(b, True, True, 0)
        box.pack_start(btns, False, False, 0)
        self.connect("destroy", Gtk.main_quit); self.show_all(); self.refresh_list()

    def run_bt(self, args):
        threading.Thread(target=lambda: (subprocess.run(["bluetoothctl"] + args, capture_output=True), GLib.idle_add(self.refresh_list)), daemon=True).start()

    def scan_devices(self):
        self.lbl_status.set_text("Suche nach Geräten...")
        threading.Thread(target=lambda: (subprocess.run(["bluetoothctl", "--timeout", "5", "scan", "on"], capture_output=True), GLib.idle_add(self.refresh_list)), daemon=True).start()

    def refresh_list(self):
        for c in self.listbox.get_children(): self.listbox.remove(c)
        try:
            st = subprocess.run(["bluetoothctl", "show"], capture_output=True, text=True, timeout=3)
            self.lbl_status.set_text("Bluetooth: EIN" if "Powered: yes" in st.stdout else "Bluetooth: AUS")
            res = subprocess.run(["bluetoothctl", "devices"], capture_output=True, text=True, timeout=3)
            for line in res.stdout.splitlines():
                parts = line.split(" ", 2)
                if len(parts) >= 3 and parts[0] == "Device":
                    row = Gtk.ListBoxRow(); row.mac = parts[1]; row.add(Gtk.Label(label=f"{parts[2]} ({parts[1]})", xalign=0)); self.listbox.add(row)
        except Exception as e:
            self.lbl_status.set_text(f"Hinweis: {e}")
        self.listbox.show_all()

    def action(self, cmd):
        row = self.listbox.get_selected_row()
        if not row: return
        def worker():
            if cmd == "pair": subprocess.run(["bluetoothctl", "trust", row.mac], capture_output=True)
            subprocess.run(["bluetoothctl", cmd, row.mac], capture_output=True); GLib.idle_add(self.refresh_list)
        threading.Thread(target=worker, daemon=True).start()

if __name__ == "__main__":
    MustafaBluetooth(); Gtk.main()
'''

TURBO_SH = r'''#!/bin/bash
MODE="$1"
for cpu in /sys/devices/system/cpu/cpu*/cpufreq; do
  [ -d "$cpu" ] || continue
  AVAIL=$(cat "$cpu/scaling_available_governors" 2>/dev/null)
  if [ "$MODE" = "on" ]; then
    echo "$AVAIL" | grep -qw performance && echo performance > "$cpu/scaling_governor"
  else
    if echo "$AVAIL" | grep -qw schedutil; then echo schedutil > "$cpu/scaling_governor"
    elif echo "$AVAIL" | grep -qw powersave; then echo powersave > "$cpu/scaling_governor"
    fi
  fi
done
if [ "$MODE" = "on" ]; then sync; echo 1 > /proc/sys/vm/drop_caches 2>/dev/null || true; fi
'''

PREPARE_PY = r'''#!/usr/bin/env python3
import json, os, shutil
from PIL import Image, ImageDraw, ImageFilter, ImageOps

cfg = json.load(open("theme/config.json", encoding="utf-8"))
SYS_NAME = cfg.get("sys_name", "MustafaOS").replace("'", "").replace('"', '')
SYS_SLUG = cfg.get("sys_slug", "mustafaos")
DESKTOP = cfg.get("desktop", "XFCE")
TB_STYLE = cfg.get("taskbar_style", "blue_glass")
TB_POS = cfg.get("taskbar_pos", "bottom_float")
VEIL_MOCKUP = cfg.get("veil_mockup", True)
DISTRO = cfg.get("distro", "trixie")

CHROOT = "config/includes.chroot"
for d in [
    f"{CHROOT}/usr/share/mustafa", f"{CHROOT}/usr/local/bin", f"{CHROOT}/usr/share/applications",
    f"{CHROOT}/etc/lightdm", f"{CHROOT}/etc/default", f"{CHROOT}/etc/sysctl.d", f"{CHROOT}/etc/sudoers.d",
    f"{CHROOT}/etc/xdg/xfce4/panel", f"{CHROOT}/etc/skel/.config/gtk-3.0",
    f"{CHROOT}/etc/skel/.config/autostart", f"{CHROOT}/etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml",
    "config/hooks/live", "config/package-lists"
]:
    os.makedirs(d, exist_ok=True)

DESKTOP_MAP = {
    "XFCE": ["lightdm", "lightdm-gtk-greeter", "xfce4", "xfce4-goodies"],
    "KDE": ["sddm", "kde-plasma-desktop", "plasma-workspace", "kwin-wayland", "konsole", "dolphin"],
    "GNOME": ["gdm3", "gnome-core", "gnome-terminal", "nautilus"],
    "Cinnamon": ["lightdm", "lightdm-gtk-greeter", "cinnamon-core"],
    "MATE": ["lightdm", "lightdm-gtk-greeter", "mate-desktop-environment-core"],
    "LXQt": ["lightdm", "lightdm-gtk-greeter", "lxqt-core", "qterminal"],
    "LXDE": ["lightdm", "lightdm-gtk-greeter", "lxde-core", "lxterminal"],
}
with open("theme/desktop_packages.txt", "w") as f:
    for p in DESKTOP_MAP.get(DESKTOP, DESKTOP_MAP["XFCE"]):
        f.write(p + "\n")

def make_round_logo(src, out_path, size):
    im = Image.open(src).convert("RGBA")
    w, h = im.size; px = im.load(); xs, ys = [], []
    step = max(1, min(w, h) // 100)
    for y in range(0, h, step):
        for x in range(0, w, step):
            r, g, b, a = px[x, y]
            if a > 20 and max(r, g, b) > 70: xs.append(x); ys.append(y)
    if xs and ys:
        x0, x1 = max(0, min(xs) - step), min(w, max(xs) + step)
        y0, y1 = max(0, min(ys) - step), min(h, max(ys) + step)
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        half = max(x1 - x0, y1 - y0) / 2.0
        if min(w, h) * 0.25 < half < min(w, h) * 0.49:
            im = im.crop((int(cx - half), int(cy - half), int(cx + half), int(cy + half)))
    im = ImageOps.fit(im, (size, size), method=Image.Resampling.LANCZOS)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse((1, 1, size - 2, size - 2), fill=255)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(im, (0, 0), mask)
    out.save(out_path, "PNG")

def make_default_logo(out_path, size):
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((2, 2, size - 3, size - 3), fill=(12, 26, 62, 255), outline=(56, 189, 248, 255), width=max(2, size // 24))
    d.ellipse((size // 6, size // 6, size - size // 6, size - size // 6), outline=(250, 204, 21, 255), width=max(2, size // 32))
    im.save(out_path, "PNG")

logo_src = "assets/logo_upload.png" if os.path.exists("assets/logo_upload.png") else None
for sz in (64, 256):
    out_p = f"{CHROOT}/usr/share/mustafa/logo-round-{sz}.png"
    make_round_logo(logo_src, out_p, sz) if logo_src else make_default_logo(out_p, sz)

logo_256 = Image.open(f"{CHROOT}/usr/share/mustafa/logo-round-256.png").convert("RGBA")

def make_wallpaper(out_path):
    W, H = 1920, 1080
    wp_src = "assets/wallpaper_upload.png" if os.path.exists("assets/wallpaper_upload.png") else None
    if wp_src:
        im = Image.open(wp_src).convert("RGBA")
        w, h = im.size
        if w / float(h) >= 1.5:
            canvas = ImageOps.fit(im, (W, H), method=Image.Resampling.LANCZOS)
        else:
            bg = ImageOps.fit(im, (W, H), method=Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(28))
            canvas = Image.alpha_composite(bg, Image.new("RGBA", (W, H), (8, 15, 38, 130)))
            new_w = int(w * (H / float(h)))
            center = im.resize((new_w, H), Image.Resampling.LANCZOS)
            cx = (W - new_w) // 2
            canvas.paste(center, (cx, 0), center)
            if VEIL_MOCKUP:
                ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                od = ImageDraw.Draw(ov)
                od.rectangle((0, H - 84, W, H), fill=(8, 16, 42, 225))
                sr = new_w / 1080.0
                od.rounded_rectangle((cx + int(12 * sr), 314, cx + int(468 * sr), 928), radius=26, fill=(18, 28, 68, 232))
                od.rounded_rectangle((cx + int(734 * sr), 14, cx + int(1070 * sr), 532), radius=22, fill=(14, 24, 58, 225))
                canvas = Image.alpha_composite(canvas, ov)
    else:
        canvas = Image.new("RGBA", (W, H), (8, 18, 48, 255))
        d = ImageDraw.Draw(canvas)
        for y in range(H):
            t = y / float(H)
            d.line([(0, y), (W, y)], fill=(int(10 + 25 * t), int(18 + 20 * (1 - t)), int(52 + 45 * t), 255))
        lg = logo_256.resize((260, 260), Image.Resampling.LANCZOS)
        canvas.paste(lg, (W // 2 - 130, 140), lg)
    canvas.convert("RGB").save(out_path, "PNG")

make_wallpaper(f"{CHROOT}/usr/share/mustafa/wallpaper-1920x1080.png")

if os.path.exists("assets/taskbar_upload.png"):
    tb_im = Image.open("assets/taskbar_upload.png").convert("RGBA")
    ImageOps.fit(tb_im, (1800, 64), method=Image.Resampling.LANCZOS).save(f"{CHROOT}/usr/share/mustafa/taskbar-bg.png", "PNG")
if os.path.exists("assets/startmenu_upload.png"):
    sm_im = Image.open("assets/startmenu_upload.png").convert("RGBA")
    ImageOps.fit(sm_im, (700, 520), method=Image.Resampling.LANCZOS).save(f"{CHROOT}/usr/share/mustafa/startmenu-bg.png", "PNG")

def make_boot_splash(w, h, out_path):
    im = Image.new("RGBA", (w, h), (10, 18, 46, 255))
    d = ImageDraw.Draw(im)
    for y in range(h):
        t = y / float(h)
        d.line([(0, y), (w, y)], fill=(int(10 + 24 * t), int(16 + 14 * t), int(48 + 44 * (1 - t)), 255))
    sz = int(h * 0.36)
    lg = logo_256.resize((sz, sz), Image.Resampling.LANCZOS)
    im.paste(lg, (w // 2 - sz // 2, int(h * 0.14)), lg)
    im.convert("RGB").save(out_path, "PNG")

os.makedirs("config/includes.binary/isolinux", exist_ok=True)
os.makedirs("config/includes.binary/boot/grub", exist_ok=True)
make_boot_splash(640, 480, "config/includes.binary/isolinux/splash.png")
make_boot_splash(800, 600, "config/includes.binary/boot/grub/splash.png")

if os.path.isdir("/usr/share/live/build/bootloaders"):
    if os.path.exists("config/bootloaders"): shutil.rmtree("config/bootloaders")
    shutil.copytree("/usr/share/live/build/bootloaders", "config/bootloaders", symlinks=True, ignore_dangling_symlinks=True)
    for sub, sz in [("isolinux", (640, 480)), ("syslinux_common", (640, 480)), ("grub-pc", (800, 600)), ("grub-efi", (800, 600))]:
        p = f"config/bootloaders/{sub}"
        if os.path.isdir(p):
            svg = os.path.join(p, "splash.svg")
            if os.path.exists(svg): os.remove(svg)
            sp = os.path.join(p, "splash.png")
            if os.path.islink(sp): os.unlink(sp)
            make_boot_splash(sz[0], sz[1], sp)

for fn in ["mustafa-widgets.py", "mustafa-menu.py", "mustafa-store.py", "mustafa-kamera.py", "mustafa-bluetooth.py", "mustafa-waydroid.py", "mustafa-turbo"]:
    shutil.copy(f"theme/{fn}", f"{CHROOT}/usr/local/bin/{fn}")
    os.chmod(f"{CHROOT}/usr/local/bin/{fn}", 0o755)

with open(f"{CHROOT}/usr/local/bin/mustafa-menu-toggle", "w") as f:
    f.write("#!/bin/bash\nif pgrep -f /usr/local/bin/mustafa-menu.py >/dev/null; then pkill -f /usr/local/bin/mustafa-menu.py; else python3 /usr/local/bin/mustafa-menu.py & fi\n")
os.chmod(f"{CHROOT}/usr/local/bin/mustafa-menu-toggle", 0o755)

with open(f"{CHROOT}/usr/local/bin/mustafa-wallpaper-init", "w") as f:
    f.write("#!/bin/bash\nM=\"$HOME/.config/.mustafa-wp-done\"\n[ -f \"$M\" ] && exit 0\nsleep 3\nfor p in $(xfconf-query -c xfce4-desktop -l 2>/dev/null | grep last-image); do\n  xfconf-query -c xfce4-desktop -p \"$p\" -s /usr/share/mustafa/wallpaper-1920x1080.png || true\ndone\nmkdir -p \"$HOME/.config\"\ntouch \"$M\"\n")
os.chmod(f"{CHROOT}/usr/local/bin/mustafa-wallpaper-init", 0o755)

desktop_apps = {
    "mustafa-start.desktop": ("Startmenü", "/usr/share/mustafa/logo-round-64.png", "/usr/local/bin/mustafa-menu-toggle", True),
    "mustafa-search.desktop": ("Suche", "system-search", "python3 /usr/local/bin/mustafa-menu.py", True),
    "mustafa-explorer.desktop": ("Explorer", "system-file-manager", "thunar || dolphin || nautilus", False),
    "mustafa-browser.desktop": ("Browser", "firefox-esr", "firefox-esr %u", False),
    "mustafa-terminal.desktop": ("Terminal", "utilities-terminal", "xfce4-terminal || konsole || gnome-terminal", False),
    "mustafa-kamera.desktop": ("Kamera", "camera-photo", "python3 /usr/local/bin/mustafa-kamera.py", False),
    "mustafa-settings.desktop": ("Einstellungen", "preferences-system", "xfce4-settings-manager || systemsettings", False),
    "mustafa-store.desktop": ("App Store", "system-software-install", "python3 /usr/local/bin/mustafa-store.py", False),
    "mustafa-waydroid.desktop": ("Android & Google Play", "phone", "python3 /usr/local/bin/mustafa-waydroid.py", False),
    "mustafa-bluetooth.desktop": ("Bluetooth", "bluetooth", "python3 /usr/local/bin/mustafa-bluetooth.py", False),
    "mustafa-spotify.desktop": ("Spotify", "multimedia-audio-player", "firefox-esr https://open.spotify.com", False),
    "mustafa-discord.desktop": ("Discord", "internet-chat", "firefox-esr https://discord.com/app", False),
    "mustafa-instagram.desktop": ("Instagram", "emblem-photos", "firefox-esr https://www.instagram.com", False),
}
l_map = {"mustafa-start.desktop":1,"mustafa-search.desktop":2,"mustafa-explorer.desktop":4,"mustafa-browser.desktop":5,"mustafa-terminal.desktop":6,"mustafa-kamera.desktop":7,"mustafa-settings.desktop":8,"mustafa-store.desktop":9,"mustafa-waydroid.desktop":22,"mustafa-bluetooth.desktop":10,"mustafa-spotify.desktop":11,"mustafa-discord.desktop":12,"mustafa-instagram.desktop":13}
for fn, (nm, ic, ex, nod) in desktop_apps.items():
    txt = f"[Desktop Entry]\nVersion=1.0\nType=Application\nName={nm}\nIcon={ic}\nExec={ex}\nTerminal=false\n"
    with open(f"{CHROOT}/usr/share/applications/{fn}", "w") as f: f.write(txt)
    pid = l_map.get(fn)
    if pid:
        ld = f"{CHROOT}/etc/skel/.config/xfce4/panel/launcher-{pid}"; os.makedirs(ld, exist_ok=True)
        with open(f"{ld}/{fn}", "w") as f: f.write(txt)

STYLES = {
    "blue_glass": ("rgba(10, 22, 54, 0.88)", "rgba(56, 189, 248, 0.72)", "#f8fafc"),
    "black_gold": ("rgba(8, 8, 14, 0.90)", "rgba(250, 204, 21, 0.80)", "#fef08a"),
    "cyber_purple": ("rgba(28, 10, 56, 0.88)", "rgba(232, 121, 249, 0.80)", "#f5d0fe"),
    "light_glass": ("rgba(241, 245, 249, 0.85)", "rgba(56, 189, 248, 0.65)", "#0f172a"),
    "emerald": ("rgba(6, 36, 26, 0.88)", "rgba(52, 211, 153, 0.78)", "#ecfdf5"),
}
bg_col, bd_col, fg_col = STYLES.get(TB_STYLE, STYLES["blue_glass"])
radius = "0px" if TB_POS == "bottom_full" else "16px"
tb_img_css = 'background-image: url("/usr/share/mustafa/taskbar-bg.png"); background-size: cover;' if os.path.exists(f"{CHROOT}/usr/share/mustafa/taskbar-bg.png") else ""

with open(f"{CHROOT}/etc/skel/.config/gtk-3.0/gtk.css", "w") as f:
    f.write(f"""
.xfce4-panel, .xfce4-panel .background, .xfce4-panel.background {{
    background-color: {bg_col};
    {tb_img_css}
    border: 1.5px solid {bd_col};
    border-radius: {radius};
    color: {fg_col};
}}
.xfce4-panel.background button, .xfce4-panel.background button.flat {{ background-color: transparent; background-image: none; border-color: transparent; box-shadow: none; border-radius: 12px; color: {fg_col}; padding: 3px; }}
.xfce4-panel.background button:hover {{ background-color: rgba(56, 189, 248, 0.28); }}
""")

pos_str = "p=6;x=0;y=0" if TB_POS == "top_float" else "p=10;x=0;y=0"
len_str = "100" if TB_POS == "bottom_full" else "94"

with open(f"{CHROOT}/etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-desktop.xml", "w") as f:
    f.write("""<?xml version="1.0" encoding="UTF-8"?>
<channel name="xfce4-desktop" version="1.0">
  <property name="desktop-icons" type="empty">
    <property name="style" type="int" value="2"/><property name="icon-size" type="uint" value="48"/>
    <property name="file-icons" type="empty">
      <property name="show-home" type="bool" value="true"/><property name="show-filesystem" type="bool" value="true"/>
      <property name="show-trash" type="bool" value="true"/><property name="show-removable" type="bool" value="true"/>
    </property>
  </property>
  <property name="backdrop" type="empty"><property name="single-workspace-mode" type="bool" value="true"/></property>
</channel>
""")

with open(f"{CHROOT}/etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfwm4.xml", "w") as f:
    f.write("""<?xml version="1.0" encoding="UTF-8"?>
<channel name="xfwm4" version="1.0">
  <property name="general" type="empty"><property name="use_compositing" type="bool" value="true"/><property name="frame_opacity" type="int" value="100"/></property>
</channel>
""")

os.makedirs(f"{CHROOT}/etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml", exist_ok=True)
for pxml in (f"{CHROOT}/etc/xdg/xfce4/panel/default.xml", f"{CHROOT}/etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml"):
  with open(pxml, "w") as f:
    f.write(f"""<?xml version="1.0" encoding="UTF-8"?>
<channel name="xfce4-panel" version="1.0">
  <property name="configver" type="int" value="2"/>
  <property name="panels" type="array">
    <value type="int" value="1"/>
    <property name="dark-mode" type="bool" value="true"/>
    <property name="panel-1" type="empty">
      <property name="position" type="string" value="{pos_str}"/>
      <property name="length" type="uint" value="{len_str}"/>
      <property name="length-adjust" type="bool" value="false"/>
      <property name="position-locked" type="bool" value="true"/>
      <property name="icon-size" type="uint" value="26"/>
      <property name="size" type="uint" value="50"/>
      <property name="background-style" type="uint" value="0"/>
      <property name="plugin-ids" type="array">
        <value type="int" value="1"/><value type="int" value="2"/><value type="int" value="3"/>
        <value type="int" value="4"/><value type="int" value="5"/><value type="int" value="6"/>
        <value type="int" value="7"/><value type="int" value="8"/><value type="int" value="9"/>
        <value type="int" value="22"/><value type="int" value="10"/><value type="int" value="11"/>
        <value type="int" value="12"/><value type="int" value="13"/><value type="int" value="14"/>
        <value type="int" value="15"/><value type="int" value="16"/><value type="int" value="17"/>
        <value type="int" value="18"/><value type="int" value="19"/><value type="int" value="20"/><value type="int" value="21"/>
      </property>
    </property>
  </property>
  <property name="plugins" type="empty">
    <property name="plugin-1" type="string" value="launcher"><property name="items" type="array"><value type="string" value="mustafa-start.desktop"/></property></property>
    <property name="plugin-2" type="string" value="launcher"><property name="items" type="array"><value type="string" value="mustafa-search.desktop"/></property></property>
    <property name="plugin-3" type="string" value="separator"><property name="style" type="uint" value="1"/></property>
    <property name="plugin-4" type="string" value="launcher"><property name="items" type="array"><value type="string" value="mustafa-explorer.desktop"/></property></property>
    <property name="plugin-5" type="string" value="launcher"><property name="items" type="array"><value type="string" value="mustafa-browser.desktop"/></property></property>
    <property name="plugin-6" type="string" value="launcher"><property name="items" type="array"><value type="string" value="mustafa-terminal.desktop"/></property></property>
    <property name="plugin-7" type="string" value="launcher"><property name="items" type="array"><value type="string" value="mustafa-kamera.desktop"/></property></property>
    <property name="plugin-8" type="string" value="launcher"><property name="items" type="array"><value type="string" value="mustafa-settings.desktop"/></property></property>
    <property name="plugin-9" type="string" value="launcher"><property name="items" type="array"><value type="string" value="mustafa-store.desktop"/></property></property>
    <property name="plugin-22" type="string" value="launcher"><property name="items" type="array"><value type="string" value="mustafa-waydroid.desktop"/></property></property>
    <property name="plugin-10" type="string" value="launcher"><property name="items" type="array"><value type="string" value="mustafa-bluetooth.desktop"/></property></property>
    <property name="plugin-11" type="string" value="launcher"><property name="items" type="array"><value type="string" value="mustafa-spotify.desktop"/></property></property>
    <property name="plugin-12" type="string" value="launcher"><property name="items" type="array"><value type="string" value="mustafa-discord.desktop"/></property></property>
    <property name="plugin-13" type="string" value="launcher"><property name="items" type="array"><value type="string" value="mustafa-instagram.desktop"/></property></property>
    <property name="plugin-14" type="string" value="separator"><property name="style" type="uint" value="1"/></property>
    <property name="plugin-15" type="string" value="tasklist"><property name="grouping" type="uint" value="1"/><property name="show-labels" type="bool" value="false"/><property name="flat-buttons" type="bool" value="true"/></property>
    <property name="plugin-16" type="string" value="separator"><property name="expand" type="bool" value="true"/><property name="style" type="uint" value="0"/></property>
    <property name="plugin-17" type="string" value="systray"><property name="square-icons" type="bool" value="true"/><property name="icon-size" type="int" value="20"/></property>
    <property name="plugin-18" type="string" value="pipewire-audio"><property name="enable-keyboard-shortcuts" type="bool" value="true"/></property>
    <property name="plugin-19" type="string" value="power-manager-plugin"/>
    <property name="plugin-20" type="string" value="clock"><property name="mode" type="uint" value="2"/><property name="digital-layout" type="uint" value="1"/><property name="digital-time-format" type="string" value="%H:%M"/><property name="digital-date-format" type="string" value="%d.%m.%Y"/><property name="show-frame" type="bool" value="false"/></property>
    <property name="plugin-21" type="string" value="showdesktop"/>
  </property>
</channel>
""")

with open(f"{CHROOT}/etc/skel/.config/autostart/mustafa-widgets.desktop", "w") as f:
    f.write("[Desktop Entry]\nType=Application\nName=System Widgets\nExec=bash -c 'sleep 2 && python3 /usr/local/bin/mustafa-widgets.py'\nX-GNOME-Autostart-enabled=true\n")
with open(f"{CHROOT}/etc/skel/.config/autostart/mustafa-wallpaper-init.desktop", "w") as f:
    f.write("[Desktop Entry]\nType=Application\nName=Wallpaper Setup\nExec=/usr/local/bin/mustafa-wallpaper-init\nX-GNOME-Autostart-enabled=true\n")
with open(f"{CHROOT}/etc/lightdm/lightdm-gtk-greeter.conf", "w") as f:
    f.write("[greeter]\nbackground=/usr/share/mustafa/wallpaper-1920x1080.png\ndefault-user-image=/usr/share/mustafa/logo-round-256.png\ntheme-name=Arc-Dark\nicon-theme-name=Papirus-Dark\nposition=50%,center 50%,center\n")
with open(f"{CHROOT}/etc/default/zramswap", "w") as f:
    f.write("ALGO=lz4\nPERCENT=50\nPRIORITY=100\n")
with open(f"{CHROOT}/etc/sysctl.d/99-mustafa-speed.conf", "w") as f:
    f.write("vm.swappiness=100\nvm.vfs_cache_pressure=50\nvm.page-cluster=0\n")
with open(f"{CHROOT}/etc/sudoers.d/mustafa-turbo", "w") as f:
    f.write("%sudo ALL=(ALL) NOPASSWD: /usr/local/bin/mustafa-turbo, /usr/bin/systemctl, /usr/bin/waydroid\nuser ALL=(ALL) NOPASSWD: /usr/local/bin/mustafa-turbo, /usr/bin/systemctl, /usr/bin/waydroid\n")
os.chmod(f"{CHROOT}/etc/sudoers.d/mustafa-turbo", 0o440)

wd_install = (
    'echo "deb http://deb.debian.org/debian trixie-backports main contrib non-free-firmware" > /etc/apt/sources.list.d/backports.list && apt-get update && apt-get install -y -t trixie-backports waydroid || true'
    if DISTRO == "trixie" else
    'apt-get update && apt-get install -y waydroid || true'
)

hook_path = "config/hooks/live/010-mustafa.hook.chroot"
with open(hook_path, "w") as f:
    f.write(f"""#!/bin/bash
set -e
mkdir -p /etc/alternatives /usr/share/images/desktop-base /etc/modules-load.d
ln -sf /usr/share/mustafa/wallpaper-1920x1080.png /etc/alternatives/desktop-background
ln -sf /usr/share/mustafa/wallpaper-1920x1080.png /usr/share/images/desktop-base/desktop-background
cp /usr/share/mustafa/logo-round-256.png /etc/skel/.face
echo "{SYS_SLUG}" > /etc/hostname
echo "Willkommen bei {SYS_NAME} (\\l)" > /etc/issue
sed -i 's/^PRETTY_NAME=.*/PRETTY_NAME="{SYS_NAME}"/' /etc/os-release || true
sed -i 's/^NAME=.*/NAME="{SYS_NAME}"/' /etc/os-release || true
if [ -f /etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml ]; then
  sed -i 's/value="Adwaita"/value="Arc-Dark"/g' /etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml || true
  sed -i 's/value="Adwaita-dark"/value="Arc-Dark"/g' /etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml || true
  sed -i 's/value="gnome"/value="Papirus-Dark"/g' /etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml || true
  sed -i 's/value="Tango"/value="Papirus-Dark"/g' /etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml || true
fi
{wd_install}
echo "binder_linux" > /etc/modules-load.d/waydroid.conf || true
rfkill unblock all || true
systemctl enable NetworkManager 2>/dev/null || true
chmod +x /usr/local/bin/mustafa-*
chmod 0440 /etc/sudoers.d/mustafa-turbo
""")
os.chmod(hook_path, 0o755)
print("Theme + Waydroid GAPPS + Taskleiste vorbereitet!")
'''

WORKFLOW_1TO1 = r'''name: Build __SYS_NAME__ ISO
on:
  workflow_dispatch:
  push:
    branches: [ main, master ]

permissions:
  contents: write

jobs:
  build:
    runs-on: ubuntu-latest
    timeout-minutes: 90
    steps:
      - uses: actions/checkout@v6
      - name: Speicherplatz freigeben
        run: |
          sudo rm -rf /usr/share/dotnet /usr/local/lib/android /opt/ghc /usr/local/.ghcup
          docker image prune -af
      - name: Echte ISO in Debian (__DISTRO__) bauen
        run: |
          docker run --rm --privileged -v "$PWD:/work" -w /work debian:__DISTRO__ bash -e -c '
            export DEBIAN_FRONTEND=noninteractive
            sed -i "s/Components: main/Components: main contrib non-free non-free-firmware/g" /etc/apt/sources.list.d/debian.sources
            apt-get update
            apt-get install -y live-build squashfs-tools xorriso isolinux syslinux-common dosfstools mtools python3-pil

            rm -rf config auto .build binary chroot cache
            BP_FLAG=""
            [ "__DISTRO__" = "trixie" ] && BP_FLAG="--backports true"
            lb config --distribution __DISTRO__ $BP_FLAG --architectures amd64 --linux-flavours amd64 --binary-images iso-hybrid --archive-areas "main contrib non-free non-free-firmware" --bootappend-live "boot=live components locales=de_DE.UTF-8 keyboard-layouts=de quiet splash"

            if [ -f theme/prepare_theme.py ]; then
              python3 theme/prepare_theme.py
            fi

            mkdir -p config/package-lists
            printf "%s\n" live-boot live-config live-config-systemd systemd-sysv sudo locales console-setup keyboard-configuration network-manager network-manager-gnome wpasupplicant wireless-tools iw rfkill firmware-linux firmware-linux-free firmware-linux-nonfree firmware-misc-nonfree firmware-iwlwifi firmware-realtek firmware-atheros firmware-brcm80211 firmware-mediatek firmware-libertas firmware-amd-graphics firmware-sof-signed bluez bluez-firmware blueman pipewire-audio pavucontrol alsa-utils udisks2 gvfs gvfs-backends gvfs-fuse thunar-volman eject dosfstools exfatprogs ntfs-3g xorg xserver-xorg-video-all libgl1-mesa-dri mesa-utils va-driver-all vlc xfce4-terminal xfce4-screenshooter thunar mousepad firefox-esr arc-theme papirus-icon-theme zram-tools python3 python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-3.0 gir1.2-gdkpixbuf-2.0 cage weston > config/package-lists/custom.list.chroot

            for listf in theme/desktop_packages.txt packages.txt; do
              [ -f "$listf" ] || continue
              while IFS= read -r pkg || [ -n "$pkg" ]; do
                pkg=$(echo "$pkg" | tr -d "\r" | xargs)
                [ -z "$pkg" ] && continue
                case "$pkg" in pulseaudio|pulseaudio-module-bluetooth) continue ;; esac
                apt-cache show "$pkg" >/dev/null 2>&1 && echo "$pkg" >> config/package-lists/custom.list.chroot || true
              done < "$listf"
            done

            lb build
          '
      - name: ISO als Release hochladen
        env:
          GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}
        run: |
          ISO_FILE=$(ls -1 live-image-*.iso | head -n1)
          mv "$ISO_FILE" "__SYS_SLUG__.iso"
          TAG="build-${{ github.run_number }}"
          SIZE=$(stat -c%s "__SYS_SLUG__.iso")
          if [ "$SIZE" -gt 2000000000 ]; then
            split -b 1800M -d "__SYS_SLUG__.iso" "__SYS_SLUG__.iso.part-"
            gh release create "$TAG" __SYS_SLUG__.iso.part-* --title "__SYS_NAME__ ($TAG)" --notes "Gebaut mit Mustafa Factory (inkl. Waydroid + Google Play)!"
          else
            gh release create "$TAG" "__SYS_SLUG__.iso" --title "__SYS_NAME__ ($TAG)" --notes "Gebaut mit Mustafa Factory (inkl. Waydroid + Google Play)!"
          fi
'''
