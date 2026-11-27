# -*- coding: utf-8 -*-
import base64, json, os, time, urllib.error, urllib.parse, urllib.request

DEFAULT_CLIENT_ID = "178c6fc778ccc68e1d6a"

def get_client_id():
    cid = os.environ.get("GITHUB_CLIENT_ID", "").strip()
    if cid:
        return cid
    cf = os.path.expanduser("~/.mustafa_github_client_id")
    if os.path.exists(cf):
        with open(cf, "r", encoding="utf-8") as f:
            v = f.read().strip()
            if v:
                return v
    return DEFAULT_CLIENT_ID

def start_device_flow():
    body = urllib.parse.urlencode({
        "client_id": get_client_id(),
        "scope": "repo workflow"
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://github.com/login/device/code",
        data=body,
        headers={
            "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "MustafaFactory",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))

def poll_device_flow(device_code):
    body = urllib.parse.urlencode({
        "client_id": get_client_id(),
        "device_code": device_code,
        "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://github.com/login/oauth/access_token",
        data=body,
        headers={
            "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "MustafaFactory",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        res = json.loads(resp.read().decode("utf-8"))

    if "access_token" in res:
        tok = res["access_token"]
        u = gh_req("GET", "/user", tok)
        return {
            "status": "ok",
            "token": tok,
            "user": u.get("login", "GitHub-Nutzer"),
            "avatar": u.get("avatar_url", "")
        }
    err = res.get("error", "authorization_pending")
    if err in ("authorization_pending", "slow_down"):
        return {"status": err}
    return {"status": "error", "error": res.get("error_description", err)}

def gh_req(method, path, token, data=None):
    url = path if path.startswith("http") else f"https://api.github.com{path}"
    body = json.dumps(data).encode("utf-8") if data is not None else None
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "MustafaFactory",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if body is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as e:
        txt = e.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"GitHub HTTP {e.code}: {txt[:240]}")

def push_and_build(token, repo_name, files_dict):
    user = gh_req("GET", "/user", token)["login"]
    try:
        repo_info = gh_req("POST", "/user/repos", token, {
            "name": repo_name,
            "private": False,
            "auto_init": True,
            "description": "Erstellt mit Mustafa Factory"
        })
    except RuntimeError as e:
        if "422" in str(e):
            repo_info = gh_req("GET", f"/repos/{user}/{repo_name}", token)
        else:
            raise

    branch = repo_info.get("default_branch") or "main"
    head_sha = None
    for _ in range(10):
        try:
            ref = gh_req("GET", f"/repos/{user}/{repo_name}/git/ref/heads/{branch}", token)
            head_sha = ref["object"]["sha"]
            break
        except Exception:
            time.sleep(1.0)
    if not head_sha:
        raise RuntimeError("GitHub Repo braucht noch einen Moment – bitte nochmal klicken!")

    commit_info = gh_req("GET", f"/repos/{user}/{repo_name}/git/commits/{head_sha}", token)
    base_tree = commit_info["tree"]["sha"]

    tree_entries = []
    for rel_path, (content_bytes, mode) in files_dict.items():
        b64 = base64.b64encode(content_bytes).decode("ascii")
        blob = gh_req("POST", f"/repos/{user}/{repo_name}/git/blobs", token, {
            "content": b64,
            "encoding": "base64"
        })
        tree_entries.append({
            "path": rel_path, "mode": mode, "type": "blob", "sha": blob["sha"]
        })

    new_tree = gh_req("POST", f"/repos/{user}/{repo_name}/git/trees", token, {
        "base_tree": base_tree, "tree": tree_entries
    })
    new_commit = gh_req("POST", f"/repos/{user}/{repo_name}/git/commits", token, {
        "message": "Build via Mustafa Factory Website",
        "tree": new_tree["sha"], "parents": [head_sha]
    })
    gh_req("PATCH", f"/repos/{user}/{repo_name}/git/refs/heads/{branch}", token, {
        "sha": new_commit["sha"], "force": True
    })

    return {
        "full_name": f"{user}/{repo_name}",
        "actions_url": f"https://github.com/{user}/{repo_name}/actions",
        "releases_url": f"https://github.com/{user}/{repo_name}/releases"
    }

def get_build_status(token, full_name):
    runs = gh_req("GET", f"/repos/{full_name}/actions/runs?per_page=1", token).get("workflow_runs", [])
    if not runs:
        return {"status": "waiting", "step": "Warte auf GitHub-Server...", "assets": []}
    r = runs[0]
    status = r.get("status", "queued")
    conclusion = r.get("conclusion")
    step_txt = "In Warteschlange..."
    try:
        jobs = gh_req("GET", f"/repos/{full_name}/actions/runs/{r['id']}/jobs", token).get("jobs", [])
        if jobs:
            for st in jobs[0].get("steps", []):
                if st.get("status") == "in_progress":
                    step_txt = st.get("name", "Läuft...")
                    break
            if status == "completed":
                step_txt = "Fertig! ✅" if conclusion == "success" else f"Fehlgeschlagen ({conclusion}) ❌"
    except Exception:
        pass

    assets = []
    if status == "completed" and conclusion == "success":
        try:
            rel = gh_req("GET", f"/repos/{full_name}/releases/latest", token)
            for a in rel.get("assets", []):
                assets.append({
                    "name": a["name"],
                    "size_mb": round(a["size"] / (1024 * 1024), 1),
                    "url": a["browser_download_url"]
                })
        except Exception:
            pass

    return {
        "status": status, "conclusion": conclusion, "step": step_txt,
        "run_url": r.get("html_url", ""), "assets": assets
    }
