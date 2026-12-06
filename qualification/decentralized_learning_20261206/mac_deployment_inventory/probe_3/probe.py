import datetime, json, os, pathlib, plistlib, subprocess
home = pathlib.Path.home()
result = {"scope": "read-only executable/profile availability; no credential contents", "observed_utc": datetime.datetime.now(datetime.timezone.utc).isoformat()}
binary = pathlib.Path("/opt/homebrew/lib/node_modules/@openai/codex/node_modules/@openai/codex-darwin-arm64/vendor/aarch64-apple-darwin/bin/codex")
result["native_binary"] = {"path": str(binary), "exists": binary.is_file()}
if binary.is_file():
    proc = subprocess.run([str(binary), "--version"], capture_output=True, text=True, timeout=10)
    result["native_binary"].update({"exit_code": proc.returncode, "stdout": proc.stdout[:256], "stderr_present": bool(proc.stderr)})
    proc = subprocess.run([str(binary), "login", "status"], capture_output=True, text=True, timeout=10)
    message = proc.stdout + proc.stderr
    result["login_status"] = {"exit_code": proc.returncode, "logged_in_marker": "Logged in" in message, "not_logged_in_marker": "Not logged in" in message, "raw_output_retained": False}
auth = home / ".codex/auth.json"
result["auth_file"] = {"exists": auth.is_file(), "contents_read": False}
if auth.is_file():
    result["auth_file"].update({"mode": oct(auth.stat().st_mode & 0o777), "uid": auth.stat().st_uid})
for label in ["org.trillionnium.hepta.daily-provider", "org.trillionnium.hepta.daily-bridge"]:
    path = home / "Library/LaunchAgents" / (label + ".plist")
    if not path.is_file():
        continue
    doc = plistlib.loads(path.read_bytes())
    args = doc.get("ProgramArguments", [])
    item = {"label": label, "script": next((s for s in args[1:] if isinstance(s, str) and s.endswith(".py") and s.startswith("/")), None)}
    for flag in ["--model", "--codex", "--state", "--provider-state", "--provider-source"]:
        if flag in args and args.index(flag) + 1 < len(args):
            value = args[args.index(flag) + 1]
            item[flag[2:]] = value
            if value.startswith("/"):
                item[flag[2:] + "_exists"] = pathlib.Path(value).exists()
    result.setdefault("provider_launchers", []).append(item)
for base in [home / "hepta-research", home / "hepta-work", home / "Library/Application Support/HEPTA/provider/v149-r1", home / "ndu-research-633c/repo"]:
    item = {"path": str(base), "exists": base.is_dir()}
    if base.is_dir():
        item["relevant_entry_names"] = sorted(p.name for p in base.iterdir() if not p.name.startswith(".") and any(x in p.name.lower() for x in ["agent", "config", "owner", "observer", "ledger", "witness", "trust", "provider", "bin", "codex", "hepta", "state", "authority"]))[:64]
        if (base / ".git").exists():
            proc = subprocess.run(["/usr/bin/git", "-C", str(base), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=5)
            item["head"] = proc.stdout.strip() if proc.returncode == 0 else None
    result.setdefault("relevant_directories", []).append(item)
print(json.dumps(result, indent=2))
