import datetime, json, os, pathlib, plistlib, re, subprocess, urllib.parse
import tomllib
home = pathlib.Path.home()
result = {"scope": "read-only deployment metadata, no credentials", "observed_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "launchers": [], "source_candidates": [], "versions": [], "cwd": []}
labels = ["org.trillionnium.hepta.runtime-controller", "org.trillionnium.hepta.daily-provider", "org.trillionnium.hepta.daily-bridge", "org.heptabao.kv2", "org.hepta.research.pft5471"]
for label in labels:
    path = home / "Library/LaunchAgents" / (label + ".plist")
    item = {"path": str(path), "exists": path.exists()}
    if path.is_file():
        try:
            doc = plistlib.loads(path.read_bytes())
            args = doc.get("ProgramArguments", [])
            item.update({"label": doc.get("Label"), "executable": doc.get("Program") or (args[0] if args else None), "working_directory": doc.get("WorkingDirectory"), "argument_count": len(args), "flag_names": [x.split("=", 1)[0] for x in args if isinstance(x, str) and re.fullmatch(r"--[a-zA-Z][a-zA-Z0-9_-]*(?:=.*)?", x)], "environment_values_read": False})
        except Exception as error:
            item["error_type"] = type(error).__name__
    result["launchers"].append(item)
for package in [pathlib.Path("/opt/homebrew/lib/node_modules/@openai/codex/package.json"), home / "pft-boundary-live-6c8f/tooling-v3/node_modules/@openai/codex/package.json"]:
    item = {"package": str(package), "exists": package.exists()}
    if package.is_file():
        try:
            doc = json.loads(package.read_text())
            item.update({"name": doc.get("name"), "version": doc.get("version")})
        except Exception as error:
            item["error_type"] = type(error).__name__
    result["versions"].append(item)
binary = pathlib.Path("/opt/homebrew/bin/codex")
if binary.exists():
    proc = subprocess.run([str(binary), "--version"], capture_output=True, text=True, timeout=10)
    result["codex_version"] = {"exit_code": proc.returncode, "stdout": proc.stdout[:256], "stderr_present": bool(proc.stderr)}
for pid in [1443, 1444, 6523, 13181, 58237, 88282]:
    proc = subprocess.run(["/usr/sbin/lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn"], capture_output=True, text=True, timeout=5)
    result["cwd"].append({"pid": pid, "exit_code": proc.returncode, "directories": [x[1:] for x in proc.stdout.splitlines() if x.startswith("n")]})
config = home / ".codex/config.toml"
result["codex_config"] = {"exists": config.is_file()}
if config.is_file():
    try:
        doc = tomllib.loads(config.read_text())
        info = {k: doc[k] for k in ["model", "model_provider", "model_reasoning_effort", "profile"] if k in doc and isinstance(doc[k], (str, int, bool))}
        info["mcp_servers"] = []
        for name, value in doc.get("mcp_servers", {}).items():
            if isinstance(value, dict):
                endpoint = urllib.parse.urlsplit(str(value.get("url", "")))
                info["mcp_servers"].append({"name": name, "command": value.get("command"), "url_scheme": endpoint.scheme or None, "url_hostname": endpoint.hostname, "enabled": value.get("enabled", True), "env_or_secret_values_read": False})
        info["model_providers"] = []
        for name, value in doc.get("model_providers", {}).items():
            if isinstance(value, dict):
                endpoint = urllib.parse.urlsplit(str(value.get("base_url", "")))
                info["model_providers"].append({"name": name, "wire_api": value.get("wire_api"), "url_scheme": endpoint.scheme or None, "url_hostname": endpoint.hostname, "requires_openai_auth": value.get("requires_openai_auth"), "secret_values_read": False})
        info["owner_related_key_paths"] = []
        def walk(value, prefix):
            if not isinstance(value, dict):
                return
            for key, val in value.items():
                path = prefix + [key]
                if re.search(r"observer|ledger|witness|final.?use|learning.?trust|shared.?terminal", key, re.I):
                    entry = {"key_path": ".".join(path), "type": type(val).__name__}
                    if isinstance(val, str) and val.startswith("/") and not re.search(r"token|secret|password|key", key, re.I):
                        entry.update({"path": val, "exists": pathlib.Path(val).exists()})
                    info["owner_related_key_paths"].append(entry)
                if len(prefix) < 5:
                    walk(val, path)
        walk(doc, [])
        result["codex_config"].update(info)
    except Exception as error:
        result["codex_config"]["error_type"] = type(error).__name__
for base in [home, home / "work", home / "src", home / "workspace", home / "Projects"]:
    if not base.is_dir():
        continue
    names = sorted(p for p in base.iterdir() if p.is_dir() and not p.name.startswith(".") and re.search(r"hepta|trillionnium", p.name, re.I))
    result["source_candidates"].append({"base": str(base), "matching_count": len(names), "paths": [str(p) for p in names[:80]], "limit": 80})
app_root = home / "Library/Application Support/Hepta"
result["hepta_app_support"] = {"exists": app_root.is_dir(), "entry_names": sorted(p.name for p in app_root.iterdir())[:64] if app_root.is_dir() else []}
current = home / ".local/lib/hepta-runtime/current"
result["runtime_current"] = {"path": str(current), "resolved": str(current.resolve()), "is_directory": current.is_dir()}
print(json.dumps(result, ensure_ascii=False, indent=2))
