#!/usr/bin/env python3
"""Bounded installed CLI and account-alias observation. No provider import or execution."""
import ast
import hashlib
import json
import os
import pathlib
import pwd
import re
import stat
import sys
import time

START = time.monotonic()
CAP = {"seconds": 45, "opens": 1536, "reads": 512,
       "requested_bytes": 12 * 1024 * 1024, "source_files": 20,
       "path_depth": 24, "report_bytes": 65536, "metadata_calls": 512, "readlinks": 48}
WORK = {"opens": 0, "reads": 0, "requested_bytes": 0,
        "returned_bytes": 0, "closes": 0, "close_attempts": 0, "source_files": 0,
        "metadata_calls": 0, "readlinks": 0}
RESULT = {"schema": "hepta-cloud-installation-alias-observation-v1",
          "complete": False, "target": "current-user fixed cloud installation paths",
          "network_calls": 0, "subprocesses": 0, "provider_imports": 0,
          "credential_files_read": 0, "writes": 0, "accounts": {},
          "entries": {}, "sources": [], "routing": None,
          "availability": {"colab": None, "kaggle": None},
          "first_error": None, "close_errors": [], "work": WORK}
CLOUD_DISCOVERY_HOME = pathlib.Path(pwd.getpwuid(os.geteuid()).pw_dir)
if not CLOUD_DISCOVERY_HOME.is_absolute() or str(CLOUD_DISCOVERY_HOME) != os.path.normpath(str(CLOUD_DISCOVERY_HOME)):
    raise SystemExit("HOME_CONTRACT")
ROOTS = [CLOUD_DISCOVERY_HOME / ".local/bin", CLOUD_DISCOVERY_HOME / ".local/share/hepta-colab",
         CLOUD_DISCOVERY_HOME / ".hepta-colab-releases", CLOUD_DISCOVERY_HOME / ".local/share/hepta-kaggle",
         CLOUD_DISCOVERY_HOME / ".hepta-kaggle-releases", CLOUD_DISCOVERY_HOME / ".local/share/hepta-compute",
         CLOUD_DISCOVERY_HOME / ".hepta-compute"]
NAMES = {"hepta-colab-account", "hepta-kaggle-account", "hepta-compute",
         "account_launcher.py", "release_dispatcher.py", "hepta_compute.py",
         "hepta_kaggle.py", "tool_contract.py", "hepta_colab.py",
         "manage_colab.py", "authorize_colab.py"}
ALIAS = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")
PUBLIC = {}
CONFIGS = []
ENTRY_CHAINS = {}

def fail(code):
    raise RuntimeError(code)

def tick():
    if time.monotonic() - START > CAP["seconds"]:
        fail("WORK_DEADLINE")

def bump(key, value=1):
    tick()
    if WORK[key] + value > CAP[key]:
        fail("BUDGET_" + key.upper())
    WORK[key] += value

def stamp(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_uid,
            s.st_size, s.st_mtime_ns, s.st_ctime_ns)

def close(fd):
    WORK["close_attempts"] += 1
    try:
        os.close(fd)
        WORK["closes"] += 1
        return True
    except BaseException as exc:
        RESULT["close_errors"].append(type(exc).__name__)
        return False

def open_ro(path, flags):
    bump("opens")
    return os.open(path, flags)

def read_fixed(path, cap, private=False):
    tick()
    path = pathlib.Path(path)
    if not path.is_absolute() or str(path) != os.path.normpath(str(path)):
        fail("PATH_CONTRACT")
    parts = path.parts[1:]
    if not parts or len(parts) > CAP["path_depth"]:
        fail("PATH_DEPTH")
    parents = []
    leaf = None
    try:
        parents.append(open_ro("/", os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC))
        for component in parts[:-1]:
            bump("opens")
            fd = os.open(component, os.O_RDONLY | os.O_DIRECTORY |
                         os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=parents[-1])
            parents.append(fd)
        bump("opens")
        leaf = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW |
                       os.O_CLOEXEC, dir_fd=parents[-1])
        bump("metadata_calls")
        before = os.fstat(leaf)
        if not stat.S_ISREG(before.st_mode) or before.st_uid not in (0, os.geteuid()):
            fail("REGULAR_OWNER")
        if before.st_size > cap or before.st_mode & 0o022:
            fail("SIZE_OR_WRITABLE")
        if private and (before.st_uid != os.geteuid() or before.st_mode & 0o077
                        or before.st_nlink != 1):
            fail("PRIVATE_CONFIG_METADATA")
        chunks = []
        size = 0
        while True:
            requested = min(32768, cap + 1 - size)
            if requested <= 0:
                fail("FILE_TOO_LARGE")
            bump("reads")
            bump("requested_bytes", requested)
            chunk = os.read(leaf, requested)
            WORK["returned_bytes"] += len(chunk)
            if not chunk:
                break
            chunks.append(chunk)
            size += len(chunk)
            if size > cap:
                fail("FILE_TOO_LARGE")
        bump("metadata_calls", 2)
        after = os.fstat(leaf)
        named = os.stat(parts[-1], dir_fd=parents[-1], follow_symlinks=False)
        if stamp(before) != stamp(after) or stamp(after) != stamp(named) or size != after.st_size:
            fail("FILE_CHANGED")
        return b"".join(chunks), stamp(after)
    finally:
        earlier_error = sys.exc_info()[0] is not None
        closed = True
        if leaf is not None:
            closed = close(leaf) and closed
        for fd in reversed(parents):
            closed = close(fd) and closed
        if not closed and not earlier_error:
            fail("CLOSE_FAILED")

def unique(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            fail("DUPLICATE_JSON_KEY")
        out[key] = value
    return out

def config(path):
    raw, identity = read_fixed(path, 65536, True)
    value = json.loads(raw, object_pairs_hook=unique)
    if not isinstance(value, dict):
        fail("CONFIG_OBJECT")
    CONFIGS.append((path, raw, identity))
    return value

def source_path(path):
    path = pathlib.Path(path)
    if (not path.is_absolute() or str(path) != os.path.normpath(str(path))
            or path.name not in NAMES
            or not any(path == root or root in path.parents for root in ROOTS)):
        fail("PUBLIC_SOURCE_SCOPE")
    return path

def entry_target(path):
    path = source_path(path)
    chain = []
    for _ in range(8):
        tick()
        bump("metadata_calls")
        s = os.lstat(path)
        if not stat.S_ISLNK(s.st_mode):
            chain.append((str(path), stamp(s), None))
            return path, chain
        if s.st_uid not in (0, os.geteuid()) or s.st_nlink != 1:
            fail("ENTRY_LINK_OWNER")
        bump("readlinks")
        target = os.readlink(path)
        chain.append((str(path), stamp(s), target))
        path = source_path(pathlib.Path(os.path.normpath(os.path.join(path.parent, target))))
    fail("ENTRY_LINK_LIMIT")

def source(path):
    path = source_path(path)
    key = str(path)
    if key in PUBLIC:
        return PUBLIC[key][0]
    bump("source_files")
    raw, identity = read_fixed(path, 262144)
    text = raw.decode("utf-8")
    version = None
    parser_tokens = []
    try:
        tree = ast.parse(text)
    except SyntaxError:
        tree = None
    if tree is not None:
        for node in ast.walk(tree):
            if (isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant)
                    and isinstance(node.value.value, str)):
                if any(isinstance(t, ast.Name) and t.id == "VERSION" for t in node.targets):
                    value = node.value.value
                    if re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,3}[A-Za-z0-9_.+-]{0,32}", value):
                        version = value
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr in ("add_argument", "add_parser")):
                for arg in node.args:
                    if (isinstance(arg, ast.Constant) and isinstance(arg.value, str)
                            and re.fullmatch(r"[A-Za-z0-9_-]{1,80}", arg.value)):
                        parser_tokens.append(arg.value)
    parser_tokens = sorted(set(parser_tokens))
    if len(parser_tokens) > 128:
        fail("PARSER_TOKEN_CAP")
    row = {"path": key, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
           "metadata": list(identity), "literal_VERSION": version,
           "static_parser_tokens": parser_tokens, "executed": False}
    RESULT["sources"].append(row)
    PUBLIC[key] = (text, raw, identity)
    return text

def optional_source(path):
    try:
        return source(path)
    except FileNotFoundError:
        return None

def main():
    for provider in ("colab", "kaggle"):
        path = CLOUD_DISCOVERY_HOME / ".config" / ("hepta-" + provider) / "accounts.json"
        try:
            value = config(path)
        except FileNotFoundError:
            RESULT["accounts"][provider] = {"state": "absent", "aliases": []}
            continue
        accounts = value.get("accounts")
        if not isinstance(accounts, dict) or not 1 <= len(accounts) <= 16:
            fail("ACCOUNT_ALIAS_COUNT")
        if not all(isinstance(k, str) and ALIAS.fullmatch(k) and isinstance(v, dict)
                   for k, v in accounts.items()):
            fail("ACCOUNT_ALIAS_SCHEMA")
        default = value.get("default_account")
        if default is not None and (not isinstance(default, str) or default not in accounts):
            fail("DEFAULT_ALIAS_SCHEMA")
        RESULT["accounts"][provider] = {"state": "observed",
            "aliases": sorted(accounts), "default_alias": default,
            "entry_values_exposed": False, "credentials_checked": False}
    for name in ("hepta-colab-account", "hepta-kaggle-account", "hepta-compute"):
        path = CLOUD_DISCOVERY_HOME / ".local/bin" / name
        try:
            target, chain = entry_target(path)
            ENTRY_CHAINS[str(path)] = (str(target), chain)
            text = source(target)
        except FileNotFoundError:
            RESULT["entries"][name] = {"path": str(path), "state": "absent"}
            continue
        RESULT["entries"][name] = {"path": str(path), "resolved_path": str(target),
                                  "state": "source_observed", "callable_verified": False}
        # Only literal public-code paths with exact known basenames, never config entry paths.
        candidates = re.findall(r"""['"](/[^'"\n]{1,512}/(?:release_dispatcher|account_launcher|hepta_compute|hepta_kaggle)\.py)['"]""", text)
        if len(candidates) > 8:
            fail("WRAPPER_PATH_COUNT")
        for candidate in sorted(set(candidates)):
            optional_source(source_path(candidate))
        if name == "hepta-compute":
            optional_source(target.parent / "hepta_compute.py")
    # Current non-job Colab dispatch uses this exact documented routing schema.
    path = CLOUD_DISCOVERY_HOME / ".config/hepta-colab/release-map.json"
    try:
        route = config(path)
    except FileNotFoundError:
        RESULT["routing"] = {"state": "absent"}
    else:
        releases, current = route.get("releases"), route.get("current")
        if (type(route.get("schema")) is not int or route["schema"] != 1
                or not isinstance(releases, dict) or not 1 <= len(releases) <= 16
                or not isinstance(current, str) or not ALIAS.fullmatch(current)
                or current not in releases or not isinstance(releases[current], dict)):
            fail("RELEASE_MAP_SCHEMA")
        chosen = releases[current]
        directory, python = chosen.get("directory"), chosen.get("python")
        if not isinstance(directory, str) or not isinstance(python, str):
            fail("RELEASE_PATH_SCHEMA")
        root = source_path(pathlib.Path(directory) / "account_launcher.py").parent
        if not pathlib.Path(python).is_absolute() or len(python) > 512:
            fail("RELEASE_PYTHON_PATH")
        RESULT["routing"] = {"state": "current_projection", "current_label": current,
            "source_directory": str(root), "python_path": python,
            "full_release_verified": False, "python_identity_verified": False}
        for name in ("account_launcher.py", "manage_colab.py", "hepta_colab.py", "authorize_colab.py"):
            source(root / name)
    # The Kaggle launcher declares a fixed batch release; read only its public parser/version.
    launcher_texts = [v[0] for p, v in PUBLIC.items()
                      if "hepta-kaggle" in p or p.endswith("/hepta-kaggle-account")]
    batches = sorted(set(re.findall(r"batch-[0-9][A-Za-z0-9_.-]{0,63}",
                                   "\n".join(launcher_texts))))
    if len(batches) > 4:
        fail("BATCH_RELEASE_COUNT")
    for label in batches:
        root = CLOUD_DISCOVERY_HOME / ".local/share/hepta-kaggle/releases" / label
        optional_source(root / "hepta_kaggle.py")
        optional_source(root / "tool_contract.py")
    for path, expected in ENTRY_CHAINS.items():
        target, chain = entry_target(path)
        if (str(target), chain) != expected:
            fail("ENTRY_AFTER_CHANGED")
    # Repeat only actually visited files; no credential or job-ledger traversal.
    for path, (_, raw, identity) in PUBLIC.items():
        again, now = read_fixed(path, 262144)
        if again != raw or now != identity:
            fail("SOURCE_AFTER_CHANGED")
    for path, raw, identity in CONFIGS:
        again, now = read_fixed(path, 65536, True)
        if again != raw or now != identity:
            fail("CONFIG_AFTER_CHANGED")
    RESULT["complete"] = True
    RESULT["visited_sources_unchanged"] = True
    RESULT["visited_configs_unchanged"] = True
    RESULT["installation_or_account_readiness_proven"] = False
    RESULT["observer_python"] = {"executable": sys.executable, "version": sys.version.split()[0],
                                 "binary_sha256_verified": False}

try:
    main()
except BaseException as exc:
    RESULT["first_error"] = {"type": type(exc).__name__,
                            "code": str(exc) if type(exc) is RuntimeError else "OBSERVATION_FAILED"}
if RESULT["close_errors"]:
    RESULT["complete"] = False
RESULT["elapsed_seconds"] = time.monotonic() - START
out = json.dumps(RESULT, sort_keys=True, separators=(",", ":")).encode("utf-8")
if len(out) > CAP["report_bytes"]:
    out = json.dumps({"schema": RESULT["schema"], "complete": False,
                      "first_error": "REPORT_CAP", "work": WORK}).encode("utf-8")
    RESULT["complete"] = False
sys.stdout.buffer.write(out + b"\n")
sys.stdout.buffer.flush()
raise SystemExit(0 if RESULT["complete"] else 1)
