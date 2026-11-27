with open("theme_bundle.py", "r", encoding="utf-8") as f:
    s = f.read()

# 1. Alle Hardware-Treiber (WLAN, Bluetooth, Video, Ton, USB, SD, CD)
old_pkgs = 'network-manager network-manager-gnome firmware-linux firmware-iwlwifi bluez bluez-firmware blueman pulseaudio pulseaudio-module-bluetooth udisks2 gvfs exfatprogs ntfs-3g xorg xfce4-terminal xfce4-screenshooter thunar mousepad firefox-esr arc-theme papirus-icon-theme zram-tools'
new_pkgs = 'network-manager network-manager-gnome wpasupplicant wireless-tools iw rfkill firmware-linux firmware-linux-free firmware-linux-nonfree firmware-misc-nonfree firmware-iwlwifi firmware-realtek firmware-atheros firmware-brcm80211 firmware-mediatek firmware-libertas firmware-amd-graphics firmware-sof-signed bluez bluez-firmware blueman pulseaudio pulseaudio-module-bluetooth pavucontrol alsa-utils udisks2 gvfs gvfs-backends gvfs-fuse thunar-volman eject dosfstools exfatprogs ntfs-3g xorg xserver-xorg-video-all libgl1-mesa-dri mesa-utils va-driver-all vlc xfce4-terminal xfce4-screenshooter thunar mousepad firefox-esr arc-theme papirus-icon-theme zram-tools'
assert old_pkgs in s, "pkgs line not found"
s = s.replace(old_pkgs, new_pkgs)

# 2. Startmenü: eigenes Hintergrundbild + kein sofortiges Zuklappen
s = s.replace('import glob, os, shutil, subprocess', 'import glob, os, shutil, subprocess, time', 1)
s = s.replace('super().__init__(title="System Menü")', 'super().__init__(title="System Menü")\n        self.opened_at = time.monotonic()')
s = s.replace('self.connect("focus-out-event", lambda *_: Gtk.main_quit())', 'self.connect("focus-out-event", lambda _w, _e: Gtk.main_quit() if time.monotonic() - self.opened_at > 0.7 else None)')
s = s.replace(
    'provider = Gtk.CssProvider(); provider.load_from_data(CSS)',
    'extra_css = b\'\\n.menu-frame { background-image: url("/usr/share/mustafa/startmenu-bg.png"); background-size: cover; }\\n\' if os.path.exists("/usr/share/mustafa/startmenu-bg.png") else b""\n        provider = Gtk.CssProvider(); provider.load_from_data(CSS + extra_css)',
    1
)

# 3. Taskleiste CSS (.xfce4-panel.background), Startmenü-Bild & echte Launcher-Ordner in skel
s = s.replace(
    'if os.path.exists("assets/taskbar_upload.png"):\n    tb_im = Image.open("assets/taskbar_upload.png").convert("RGBA")\n    ImageOps.fit(tb_im, (1800, 64), method=Image.Resampling.LANCZOS).save(f"{CHROOT}/usr/share/mustafa/taskbar-bg.png", "PNG")',
    'if os.path.exists("assets/taskbar_upload.png"):\n    tb_im = Image.open("assets/taskbar_upload.png").convert("RGBA")\n    ImageOps.fit(tb_im, (1800, 64), method=Image.Resampling.LANCZOS).save(f"{CHROOT}/usr/share/mustafa/taskbar-bg.png", "PNG")\nif os.path.exists("assets/startmenu_upload.png"):\n    sm_im = Image.open("assets/startmenu_upload.png").convert("RGBA")\n    ImageOps.fit(sm_im, (700, 520), method=Image.Resampling.LANCZOS).save(f"{CHROOT}/usr/share/mustafa/startmenu-bg.png", "PNG")'
)
s = s.replace(
    '.xfce4-panel {{',
    '.xfce4-panel, .xfce4-panel .background, .xfce4-panel.background {{'
)
s = s.replace(
    '.xfce4-panel button {{ border-radius: 10px; color: {fg_col}; }}',
    '.xfce4-panel.background button, .xfce4-panel.background button.flat {{ background-color: transparent; background-image: none; border-color: transparent; box-shadow: none; border-radius: 12px; color: {fg_col}; padding: 3px; }}'
)
s = s.replace('.xfce4-panel button:hover {{', '.xfce4-panel.background button:hover {{')
s = s.replace(
    'for fn, (nm, ic, ex, nod) in desktop_apps.items():\n    with open(f"{CHROOT}/usr/share/applications/{fn}", "w") as f:\n        f.write(f"[Desktop Entry]\\nType=Application\\nName={nm}\\nIcon={ic}\\nExec={ex}\\n")\n        if nod: f.write("NoDisplay=true\\n")',
    'l_map = {"mustafa-start.desktop":1,"mustafa-search.desktop":2,"mustafa-explorer.desktop":4,"mustafa-browser.desktop":5,"mustafa-terminal.desktop":6,"mustafa-kamera.desktop":7,"mustafa-settings.desktop":8,"mustafa-store.desktop":9,"mustafa-waydroid.desktop":22,"mustafa-bluetooth.desktop":10,"mustafa-spotify.desktop":11,"mustafa-discord.desktop":12,"mustafa-instagram.desktop":13}\nfor fn, (nm, ic, ex, nod) in desktop_apps.items():\n    txt = f"[Desktop Entry]\\nVersion=1.0\\nType=Application\\nName={nm}\\nIcon={ic}\\nExec={ex}\\nTerminal=false\\n"\n    with open(f"{CHROOT}/usr/share/applications/{fn}", "w") as f: f.write(txt)\n    pid = l_map.get(fn)\n    if pid:\n        ld = f"{CHROOT}/etc/skel/.config/xfce4/panel/launcher-{pid}"; os.makedirs(ld, exist_ok=True)\n        with open(f"{ld}/{fn}", "w") as f: f.write(txt)'
)
s = s.replace(
    'with open(f"{CHROOT}/etc/xdg/xfce4/panel/default.xml", "w") as f:',
    'os.makedirs(f"{CHROOT}/etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml", exist_ok=True)\nfor pxml in (f"{CHROOT}/etc/xdg/xfce4/panel/default.xml", f"{CHROOT}/etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml"):\n  with open(pxml, "w") as f:'
)
s = s.replace(
    'chmod +x /usr/local/bin/mustafa-*',
    'rfkill unblock all || true\nsystemctl enable NetworkManager 2>/dev/null || true\nchmod +x /usr/local/bin/mustafa-*'
)

with open("theme_bundle.py", "w", encoding="utf-8") as f:
    f.write(s)

with open("server.py", "r", encoding="utf-8") as f:
    sv = f.read()
sv = sv.replace(
    'for must_pkg in ("firmware-linux", "firmware-iwlwifi", "network-manager-gnome", "blueman", "arc-theme", "papirus-icon-theme", "zram-tools"):',
    'for must_pkg in ("firmware-linux", "firmware-misc-nonfree", "firmware-iwlwifi", "firmware-realtek", "firmware-atheros", "firmware-brcm80211", "firmware-mediatek", "firmware-sof-signed", "wpasupplicant", "rfkill", "network-manager-gnome", "blueman", "pulseaudio-module-bluetooth", "gvfs-backends", "thunar-volman", "eject", "arc-theme", "papirus-icon-theme", "zram-tools"):'
)
sv = sv.replace(
    'tb_bytes = decode_b64_image(data.get("taskbar_b64", ""))\n    if tb_bytes: files["assets/taskbar_upload.png"] = (tb_bytes, "100644")',
    'tb_bytes = decode_b64_image(data.get("taskbar_b64", ""))\n    if tb_bytes: files["assets/taskbar_upload.png"] = (tb_bytes, "100644")\n    sm_bytes = decode_b64_image(data.get("startmenu_b64", ""))\n    if sm_bytes: files["assets/startmenu_upload.png"] = (sm_bytes, "100644")'
)
with open("server.py", "w", encoding="utf-8") as f:
    f.write(sv)
print("✅ Treiber, Startmenü-Bild & Taskleiste gepatcht!")
