#!/usr/bin/env python3
import base64, io, json, os, secrets, threading, time, urllib.error, urllib.request, zipfile
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
import gh_api, theme_bundle

PORT = int(os.environ.get("PORT", 5000))
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")

SESSIONS = {}
SESS_LOCK = threading.Lock()
REQ_TIMES = []

def check_limit():
    now = time.time()
    REQ_TIMES[:] = [t for t in REQ_TIMES if now - t < 3600]
    if len(REQ_TIMES) >= 60:
        raise RuntimeError("Stundenlimit (60 Anfragen) erreicht.")
    REQ_TIMES.append(now)

def get_api_key():
    k = os.environ.get("GEMINI_API_KEY", "").strip()
    if k: return k
    kf = os.path.expanduser("~/.mustafa_gemini_key")
    if os.path.exists(kf):
        with open(kf, "r", encoding="utf-8") as f: return f.read().strip()
    return ""

def list_flash_models(api_key):
    preferred = ["gemini-3.5-flash-lite", "gemini-2.5-flash-lite", "gemini-3.1-flash-lite", "gemini-2.5-flash", "gemini-3.5-flash", "gemini-flash-latest"]
    try:
        req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models", headers={"x-goog-api-key": api_key})
        with urllib.request.urlopen(req, timeout=10) as resp: data = json.loads(resp.read().decode("utf-8"))
        avail = [m.get("name", "").replace("models/", "") for m in data.get("models", []) if "generateContent" in m.get("supportedGenerationMethods", []) and "flash" in m.get("name", "").lower()]
        ordered = [m for m in preferred if m in avail] + [m for m in avail if m not in preferred and all(x not in m for x in ("tts", "image", "live", "thinking", "exp"))]
        if ordered: return ordered
    except Exception: pass
    return preferred

def call_gemini(payload_data):
    check_limit()
    api_key = get_api_key()
    if not api_key: raise RuntimeError("Kein Gemini API-Key gefunden!")
    prompt = f"""Du bist das KI-Gehirn von 'Mustafa Factory'.
Entwirf aus den Vorgaben ein echtes Linux-System-Rezept (Basis Debian {payload_data.get('distro', 'trixie')}, Desktop {payload_data.get('desktop', 'XFCE')}, inklusive Waydroid + Google Play über Wayland).

Nutzer-Eingaben:
- Systemname: {payload_data.get('name', 'MustafaOS')}
- Wunsch: {payload_data.get('prompt', '')}
- Desktop: {payload_data.get('desktop', 'XFCE')}
- Gewählte Module: {', '.join(payload_data.get('features', []))}

Antworte ausschließlich als gültiges JSON mit GENAU diesen Schlüsseln:
{{
  "system_name": "Name des Systems",
  "tagline": "Kurzer cooler Slogan auf Deutsch",
  "summary": "2-3 Sätze Erklärung auf Deutsch",
  "est_ram_idle": "z.B. 360 MB",
  "est_iso_size": "z.B. 1.7 GB",
  "packages": ["echtes-debian-paket-1", "echtes-debian-paket-2"],
  "optimizations": ["Optimierung 1", "Optimierung 2", "Optimierung 3"],
  "build_sh": "Kurzes kommentiertes Bash-Skript",
  "dockerfile": "Kurzes Dockerfile",
  "readme": "Kurzanleitung auf Deutsch"
}}"""
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.4, "responseMimeType": "application/json"}}).encode("utf-8")
    last_err = None
    for model in list_flash_models(api_key)[:6]:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json", "x-goog-api-key": api_key}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=50) as resp: raw = json.loads(resp.read().decode("utf-8"))
            text = raw["candidates"][0]["content"]["parts"][0]["text"].strip()
            if text.startswith("```"): text = text.split("\n", 1)[1].rsplit("```", 1)[0].strip()
            result = json.loads(text); result["model_used"] = model; return result
        except urllib.error.HTTPError as e:
            last_err = f"{model} HTTP {e.code}"
            if e.code == 401: break
            time.sleep(0.5)
        except Exception as e: last_err = f"{model}: {e}"
    raise RuntimeError(last_err or "Gemini Fehler")

def decode_b64_image(data_url):
    if not data_url or "," not in data_url: return None
    return base64.b64decode(data_url.split(",", 1)[1])

def build_project_files(data):
    sys_name = data.get("system_name", "MustafaOS")
    sys_slug = "".join(c if c.isalnum() or c in "-_" else "-" for c in sys_name.lower()).strip("-") or "mustafa-os"
    distro = data.get("distro", "trixie")
    if distro not in ("trixie", "forky"): distro = "trixie"
    desktop = data.get("desktop", "XFCE")

    pkgs = list(data.get("packages", []))
    for must_pkg in ("firmware-linux", "firmware-misc-nonfree", "firmware-iwlwifi", "firmware-realtek", "firmware-atheros", "firmware-brcm80211", "firmware-mediatek", "firmware-sof-signed", "wpasupplicant", "rfkill", "network-manager-gnome", "blueman", "pipewire-audio", "gvfs-backends", "thunar-volman", "eject", "arc-theme", "papirus-icon-theme", "zram-tools"):
        if must_pkg not in pkgs: pkgs.append(must_pkg)

    wf = theme_bundle.WORKFLOW_1TO1.replace("__SYS_NAME__", sys_name).replace("__SYS_SLUG__", sys_slug).replace("__DISTRO__", distro)
    files = {
        "build.sh": (data.get("build_sh", "#!/bin/bash\n").encode("utf-8"), "100755"),
        "Dockerfile": (data.get("dockerfile", "").encode("utf-8"), "100644"),
        ".github/workflows/build-iso.yml": (wf.encode("utf-8"), "100644"),
        "README.txt": (data.get("readme", "").encode("utf-8"), "100644"),
        "packages.txt": (("\n".join(pkgs) + "\n").encode("utf-8"), "100644"),
        "theme/mustafa-widgets.py": (theme_bundle.WIDGETS_PY.encode("utf-8"), "100755"),
        "theme/mustafa-menu.py": (theme_bundle.MENU_PY.encode("utf-8"), "100755"),
        "theme/mustafa-store.py": (theme_bundle.STORE_PY.encode("utf-8"), "100755"),
        "theme/mustafa-kamera.py": (theme_bundle.KAMERA_PY.encode("utf-8"), "100755"),
        "theme/mustafa-bluetooth.py": (theme_bundle.BT_PY.encode("utf-8"), "100755"),
        "theme/mustafa-waydroid.py": (theme_bundle.WAYDROID_PY.encode("utf-8"), "100755"),
        "theme/mustafa-turbo": (theme_bundle.TURBO_SH.encode("utf-8"), "100755"),
        "theme/prepare_theme.py": (theme_bundle.PREPARE_PY.encode("utf-8"), "100755"),
        "theme/config.json": (json.dumps({
            "sys_name": sys_name, "sys_slug": sys_slug, "desktop": desktop, "distro": distro,
            "taskbar_style": data.get("taskbar_style", "blue_glass"),
            "taskbar_pos": data.get("taskbar_pos", "bottom_float"),
            "veil_mockup": bool(data.get("veil_mockup", True))
        }, ensure_ascii=False).encode("utf-8"), "100644"),
    }
    logo_bytes = decode_b64_image(data.get("logo_b64", ""))
    if logo_bytes: files["assets/logo_upload.png"] = (logo_bytes, "100644")
    elif os.path.exists(os.path.join(STATIC_DIR, "logo.png")):
        with open(os.path.join(STATIC_DIR, "logo.png"), "rb") as lf: files["assets/logo_upload.png"] = (lf.read(), "100644")
    wp_bytes = decode_b64_image(data.get("wallpaper_b64", ""))
    if wp_bytes: files["assets/wallpaper_upload.png"] = (wp_bytes, "100644")
    tb_bytes = decode_b64_image(data.get("taskbar_b64", ""))
    if tb_bytes: files["assets/taskbar_upload.png"] = (tb_bytes, "100644")
    sm_bytes = decode_b64_image(data.get("startmenu_b64", ""))
    if sm_bytes: files["assets/startmenu_upload.png"] = (sm_bytes, "100644")
    return sys_slug, files

class Handler(BaseHTTPRequestHandler):
    def get_session(self):
        c = SimpleCookie(self.headers.get("Cookie", ""))
        sid = c["mustafa_sid"].value if "mustafa_sid" in c else ""
        is_new = False
        with SESS_LOCK:
            if not sid or sid not in SESSIONS:
                sid = secrets.token_urlsafe(24)
                SESSIONS[sid] = {}
                is_new = True
            return sid, SESSIONS[sid], is_new

    def send_json(self, code, obj, set_sid=None):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        if set_sid:
            self.send_header("Set-Cookie", f"mustafa_sid={set_sid}; Path=/; HttpOnly; SameSite=Lax")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        parsed = urlparse(self.path); path = parsed.path
        sid, sess, is_new = self.get_session()
        cookie_sid = sid if is_new else None

        if path == "/api/status":
            self.send_json(200, {
                "key_configured": bool(get_api_key()),
                "github_user": sess.get("gh_user", ""),
                "github_avatar": sess.get("gh_avatar", ""),
            }, set_sid=cookie_sid)
            return

        if path == "/api/github-status":
            token = sess.get("gh_token", "")
            repo = parse_qs(parsed.query).get("repo", [""])[0]
            if not token: self.send_json(401, {"error": "Bitte zuerst mit GitHub anmelden!"}, set_sid=cookie_sid); return
            if not repo: self.send_json(400, {"error": "Repo fehlt"}, set_sid=cookie_sid); return
            try: self.send_json(200, gh_api.get_build_status(token, repo), set_sid=cookie_sid)
            except Exception as e: self.send_json(500, {"error": str(e)}, set_sid=cookie_sid)
            return

        if path in ("/", ""): path = "/index.html"
        full_path = os.path.join(STATIC_DIR, os.path.normpath(path.lstrip("/")))
        if not full_path.startswith(STATIC_DIR) or not os.path.isfile(full_path): self.send_error(404, "Not found"); return
        ctype = "image/png" if full_path.endswith(".png") else "text/html; charset=utf-8"
        with open(full_path, "rb") as f: data = f.read()
        self.send_response(200); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(data)))
        if cookie_sid: self.send_header("Set-Cookie", f"mustafa_sid={cookie_sid}; Path=/; HttpOnly; SameSite=Lax")
        self.end_headers(); self.wfile.write(data)

    def do_POST(self):
        parsed = urlparse(self.path); path = parsed.path
        sid, sess, is_new = self.get_session()
        cookie_sid = sid if is_new else None
        length = int(self.headers.get("Content-Length", "0"))
        if length > 30 * 1024 * 1024: self.send_json(413, {"error": "Dateien zu groß (max 30 MB)"}, set_sid=cookie_sid); return
        data = json.loads((self.rfile.read(length) if length > 0 else b"{}").decode("utf-8"))

        if path == "/api/auth/github/start":
            try:
                res = gh_api.start_device_flow()
                with SESS_LOCK:
                    SESSIONS[sid]["pending_device_code"] = res.get("device_code", "")
                self.send_json(200, {
                    "user_code": res.get("user_code", ""),
                    "verification_uri": res.get("verification_uri", "https://github.com/login/device"),
                    "interval": res.get("interval", 5)
                }, set_sid=sid)
            except Exception as e:
                self.send_json(500, {"error": str(e)}, set_sid=cookie_sid)
            return

        if path == "/api/auth/github/poll":
            dc = sess.get("pending_device_code", "")
            if not dc: self.send_json(400, {"status": "error", "error": "Kein aktiver Login-Code"}, set_sid=cookie_sid); return
            try:
                res = gh_api.poll_device_flow(dc)
                if res.get("status") == "ok":
                    with SESS_LOCK:
                        SESSIONS[sid]["gh_token"] = res["token"]
                        SESSIONS[sid]["gh_user"] = res["user"]
                        SESSIONS[sid]["gh_avatar"] = res["avatar"]
                        SESSIONS[sid].pop("pending_device_code", None)
                    self.send_json(200, {"status": "ok", "user": res["user"], "avatar": res["avatar"]}, set_sid=cookie_sid)
                else:
                    self.send_json(200, res, set_sid=cookie_sid)
            except Exception as e:
                self.send_json(500, {"status": "error", "error": str(e)}, set_sid=cookie_sid)
            return

        if path == "/api/auth/github/logout":
            with SESS_LOCK:
                SESSIONS[sid].pop("gh_token", None)
                SESSIONS[sid].pop("gh_user", None)
                SESSIONS[sid].pop("gh_avatar", None)
                SESSIONS[sid].pop("pending_device_code", None)
            self.send_json(200, {"ok": True}, set_sid=cookie_sid)
            return

        if path == "/api/generate":
            try: self.send_json(200, call_gemini(data), set_sid=cookie_sid)
            except Exception as e: self.send_json(500, {"error": str(e)}, set_sid=cookie_sid)
            return

        if path == "/api/github-build":
            token = sess.get("gh_token", "")
            if not token: self.send_json(401, {"error": "Bitte zuerst oben mit deinem eigenen GitHub-Konto anmelden!"}, set_sid=cookie_sid); return
            try:
                sys_slug, files = build_project_files(data)
                self.send_json(200, gh_api.push_and_build(token, f"{sys_slug}-factory", files), set_sid=cookie_sid)
            except Exception as e: self.send_json(500, {"error": str(e)}, set_sid=cookie_sid)
            return

        if path == "/api/download-zip":
            sys_slug, files = build_project_files(data); buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
                for rp, (cb, _m) in files.items(): zf.writestr(f"{sys_slug}/{rp}", cb)
            zb = buf.getvalue()
            self.send_response(200); self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Disposition", f'attachment; filename="{sys_slug}-factory.zip"')
            self.send_header("Content-Length", str(len(zb)))
            if cookie_sid: self.send_header("Set-Cookie", f"mustafa_sid={cookie_sid}; Path=/; HttpOnly; SameSite=Lax")
            self.end_headers(); self.wfile.write(zb); return

        self.send_error(404, "Unknown endpoint")

class FactoryServer(ThreadingHTTPServer):
    allow_reuse_address = True

if __name__ == "__main__":
    print(f"Mustafa Factory Multi-User läuft auf Port {PORT}")
    FactoryServer(("0.0.0.0", PORT), Handler).serve_forever()
