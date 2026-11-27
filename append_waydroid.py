with open("theme_bundle.py", "r", encoding="utf-8") as f:
    s = f.read()

waydroid_block = r'''
WAYDROID_PY = r"""#!/usr/bin/env python3
import os, shutil, subprocess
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

if HAS_IMG and shutil.which("waydroid"):
    launch_waydroid_now()
    raise SystemExit(0)

CSS = b"""
window { background-color: #07112b; color: #f8fafc; }
.card { background-color: rgba(14, 30, 72, 0.92); border: 1.5px solid rgba(56, 189, 248, 0.65); border-radius: 16px; padding: 18px; }
.btn { background-color: #16a34a; color: #ffffff; font-weight: bold; border-radius: 10px; padding: 10px 16px; }
"""

class MustafaWaydroid(Gtk.Window):
    def __init__(self):
        super().__init__(title="Android (Waydroid auf Wayland)")
        self.set_default_size(460, 260)
        prov = Gtk.CssProvider()
        prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.get_style_context().add_class("card")
        for m in ("top", "bottom", "start", "end"):
            getattr(box, f"set_margin_{m}")(14)
        self.add(box)

        t = Gtk.Label()
        t.set_markup("<b>📱  Android-Apps (Waydroid über Wayland)</b>")
        info = Gtk.Label(
            label="Waydroid ist vorinstalliert! Beim allerersten Start lädt es einmalig das Android-System (ca. 800 MB über WLAN) herunter.\nDanach starten Android-Apps direkt im Wayland-Fenster!",
            xalign=0
        )
        info.set_line_wrap(True)
        box.pack_start(t, False, False, 0)
        box.pack_start(info, True, True, 0)

        btn = Gtk.Button(label="⬇ Android (Waydroid) jetzt einrichten &amp; starten")
        btn.get_style_context().add_class("btn")
        btn.connect("clicked", self.setup_and_run)
        box.pack_start(btn, False, False, 0)
        self.connect("destroy", Gtk.main_quit)
        self.show_all()

    def setup_and_run(self, _btn):
        cmd = (
            "sudo modprobe binder_linux devices=binder,hwbinder,vndbinder 2>/dev/null || true; "
            "if ! command -v waydroid >/dev/null; then "
            "echo 'deb http://deb.debian.org/debian trixie-backports main contrib non-free-firmware' | sudo tee /etc/apt/sources.list.d/backports.list; "
            "sudo apt update && sudo apt install -y -t trixie-backports waydroid; fi; "
            "sudo waydroid init -f && sudo systemctl enable --now waydroid-container; "
            "echo 'Fertig! Starte Android...'; "
            "cage -- waydroid show-full-ui"
        )
        subprocess.Popen(["xfce4-terminal", "--title", "Waydroid Setup", "-e", f"bash -c \"{cmd}; read\""])
        Gtk.main_quit()

if __name__ == "__main__":
    MustafaWaydroid()
    Gtk.main()
"""
'''

if "WAYDROID_PY" not in s:
    s = waydroid_block + "\n" + s
    s = s.replace(
        '("Kamera", "camera-photo", lambda: "python3 /usr/local/bin/mustafa-kamera.py"),',
        '("Kamera", "camera-photo", lambda: "python3 /usr/local/bin/mustafa-kamera.py"),\n    ("Android (Waydroid)", "phone", lambda: "python3 /usr/local/bin/mustafa-waydroid.py"),'
    )
    s = s.replace(
        '["mustafa-widgets.py", "mustafa-menu.py", "mustafa-store.py", "mustafa-kamera.py", "mustafa-bluetooth.py", "mustafa-turbo"]',
        '["mustafa-widgets.py", "mustafa-menu.py", "mustafa-store.py", "mustafa-kamera.py", "mustafa-bluetooth.py", "mustafa-waydroid.py", "mustafa-turbo"]'
    )
    s = s.replace(
        '"mustafa-kamera.desktop": ("Kamera", "camera-photo", "python3 /usr/local/bin/mustafa-kamera.py", False),',
        '"mustafa-kamera.desktop": ("Kamera", "camera-photo", "python3 /usr/local/bin/mustafa-kamera.py", False),\n    "mustafa-waydroid.desktop": ("Android (Waydroid)", "phone", "python3 /usr/local/bin/mustafa-waydroid.py", False),'
    )
    s = s.replace(
        '    <property name="plugin-9" type="string" value="launcher"><property name="items" type="array"><value type="string" value="mustafa-store.desktop"/></property></property>',
        '    <property name="plugin-9" type="string" value="launcher"><property name="items" type="array"><value type="string" value="mustafa-store.desktop"/></property></property>\n    <property name="plugin-22" type="string" value="launcher"><property name="items" type="array"><value type="string" value="mustafa-waydroid.desktop"/></property></property>'
    )
    s = s.replace(
        '<value type="int" value="9"/>',
        '<value type="int" value="9"/><value type="int" value="22"/>'
    )
    s = s.replace(
        'chmod +x /usr/local/bin/mustafa-*',
        'if [ -f /etc/apt/sources.list.d/debian.sources ] || [ -d /etc/apt/sources.list.d ]; then\n'
        '  echo "deb http://deb.debian.org/debian trixie-backports main contrib non-free-firmware" > /etc/apt/sources.list.d/trixie-backports.list\n'
        '  apt-get update && apt-get install -y -t trixie-backports waydroid || true\n'
        'fi\n'
        'mkdir -p /etc/modules-load.d\n'
        'echo "binder_linux" > /etc/modules-load.d/waydroid.conf || true\n'
        'chmod +x /usr/local/bin/mustafa-*'
    )
    s = s.replace(
        'python3-gi-cairo python3-cairo gir1.2-gtk-3.0 gir1.2-gdkpixbuf-2.0',
        'python3-gi-cairo python3-cairo gir1.2-gtk-3.0 gir1.2-gdkpixbuf-2.0 cage weston'
    )
    s = s.replace(
        'lb config --distribution trixie',
        'lb config --distribution trixie --backports true'
    )
    with open("theme_bundle.py", "w", encoding="utf-8") as f:
        f.write(s)
    print("✅ Waydroid + Wayland (Cage) eingebaut!")
