"""Read only: verify installed control and reveal the actual SDK source without importing Client."""
import ast
import hashlib
import importlib.machinery
import json
import os
import resource
import stat
import sys
import time

SDK = "/home/qian-qi/.hepta-colab-releases/sdk-20261107-d2d977949417/venv/bin/python"
SDK_SHA = "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"
MAP = "/home/qian-qi/.config/hepta-colab/release-map.json"
MAP_SHA = "a827b61cfd05f32e22048748db6ff47412a7376f530cea4e096fd0d8f43e90fd"
MANAGER_SHA = "1d7154e7efc6c751945e911ec458d2b972b4291be9280e489b278fe9696a3ae1"
DISPATCH_SHA = "17b14ce00e6ce19f11580467662c0ab884849273377e3c9ed84a94cd8e66b264"
UPSTREAM_CLIENT_SHA = "7081d2c9decbc9a4cafb4ab89202c7e7a644f72bd74a7e846bffce5344839a06"
START = time.monotonic()
BLOCKED = []
READS = []

def need(value, code):
    if not value:
        raise RuntimeError(code)

def audit(event, args):
    denied = event.startswith("socket.") or event in {
        "subprocess.Popen", "os.system", "os.exec", "os.posix_spawn",
        "os.fork", "os.forkpty", "os.remove", "os.rename", "os.rmdir",
        "os.mkdir", "os.link", "os.symlink", "os.truncate", "os.chmod",
        "os.chown", "os.utime"}
    if event == "open":
        mode = args[1] if len(args) > 1 else None
        flags = args[2] if len(args) > 2 else 0
        denied = denied or (isinstance(mode, str) and any(x in mode for x in "wax+"))
        denied = denied or (isinstance(flags, int) and bool(flags & (
            os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)))
    if denied:
        if len(BLOCKED) < 32:
            BLOCKED.append(event)
        raise RuntimeError("READ_ONLY_EVENT_DENIED")

sys.addaudithook(audit)
resource.setrlimit(resource.RLIMIT_CPU, (12, 13))
resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

def check():
    need(time.monotonic() - START < 35, "READ_ONLY_WALL_LIMIT")

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}

def signature(st):
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)

def whole(path, cap, expected=None):
    check()
    need(type(path) is str and os.path.isabs(path), "ABSOLUTE_SOURCE_REQUIRED")
    resolved = os.path.realpath(path)
    fd = os.open(resolved, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and 0 < before.st_size <= cap, "SOURCE_FILE_SHAPE")
        chunks = []
        total = 0
        while True:
            block = os.read(fd, min(65536, cap + 1 - total))
            if not block:
                break
            chunks.append(block)
            total += len(block)
            need(total <= cap, "SOURCE_READ_CAP")
            check()
        after = os.fstat(fd)
        current = os.stat(resolved, follow_symlinks=False)
        need(signature(before) == signature(after) == signature(current)
             and total == before.st_size, "SOURCE_CHANGED_DURING_READ")
    finally:
        os.close(fd)
    raw = b"".join(chunks)
    identity = pin(raw)
    need(expected is None or identity["sha256"] == expected, "SOURCE_EXPECTED_SHA_MISMATCH")
    READS.append({"path": path, "resolved": resolved, **identity})
    return raw, identity

def main():
    need(os.path.abspath(sys.executable) == SDK, "PINNED_SDK_INTERPRETER_REQUIRED")
    _, python_pin = whole(SDK, 16 << 20, SDK_SHA)
    raw_map, map_pin = whole(MAP, 65536, MAP_SHA)
    mapping = json.loads(raw_map)
    need(mapping["schema"] == 3, "EXACT_NORMAL_ROUTE_SCHEMA")
    control = mapping["original_routing"]["control"]
    need(control["label"] == "private-owned-encoder-control-v1"
         and control["python"] == SDK and control["python_sha256"] == SDK_SHA,
         "EXACT_CONTROL_AND_SDK_BINDING")
    manager_path = control["directory"] + "/manage_colab.py"
    dispatcher_path = control["directory"] + "/release_dispatcher.py"
    need(control["files"]["manage_colab.py"] == MANAGER_SHA
         and control["files"]["release_dispatcher.py"] == DISPATCH_SHA,
         "EXACT_CONTROL_SOURCE_DECLARATIONS")
    manager_raw, manager_pin = whole(manager_path, 131072, MANAGER_SHA)
    _, dispatcher_pin = whole(dispatcher_path, 65536, DISPATCH_SHA)
    # PathFinder only resolves source locations. It neither imports colab_cli nor constructs Client.
    package = importlib.machinery.PathFinder.find_spec("colab_cli", sys.path)
    need(package is not None and package.submodule_search_locations is not None,
         "COLAB_CLI_SOURCE_PACKAGE_NOT_FOUND")
    client = importlib.machinery.PathFinder.find_spec(
        "colab_cli.client", list(package.submodule_search_locations))
    need(client is not None and type(client.origin) is str and client.origin.endswith("/colab_cli/client.py")
         and isinstance(client.loader, importlib.machinery.SourceFileLoader),
         "COLAB_CLI_CLIENT_REGULAR_SOURCE_REQUIRED")
    raw_client, client_pin = whole(client.origin, 262144)
    client_text = raw_client.decode("utf-8", "strict")
    tree = ast.parse(client_text, filename=client.origin)
    classes = {}
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            classes[node.name] = {"line": node.lineno, "methods": [
                {"name": f.name, "line": f.lineno, "end_line": f.end_lineno}
                for f in node.body if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))]}
    need({"Client", "Assignment", "GetAssignmentResponse", "PostAssignmentResponse"} <= set(classes),
         "INSTALLED_SDK_API_SHAPE_CHANGED")
    whole(MAP, 65536, map_pin["sha256"])
    whole(manager_path, 131072, manager_pin["sha256"])
    whole(dispatcher_path, 65536, dispatcher_pin["sha256"])
    whole(SDK, 16 << 20, python_pin["sha256"])
    whole(client.origin, 262144, client_pin["sha256"])
    need(not BLOCKED, "READ_ONLY_EXTERNAL_EVENT_ATTEMPTED")
    check()
    return {"schema": "hepta-owned-sdk-readonly-observation-v1",
            "status": "SOURCE_OBSERVATION_COMPLETE", "success": True,
            "provider_api_called": False, "client_constructed_or_imported": False,
            "observer_requested_authorization_or_credentials": False, "observer_filesystem_writes": 0,
            "readonly_audit_blocked_events": BLOCKED, "python": python_pin,
            "route": map_pin, "manager": manager_pin, "dispatcher": dispatcher_pin,
            "client": {"path": client.origin, **client_pin, "source_utf8": client_text,
                       "api_classes": {k: classes[k] for k in
                          ("Client", "Assignment", "GetAssignmentResponse", "PostAssignmentResponse")},
                       "equals_pinned_upstream_candidate": client_pin["sha256"] == UPSTREAM_CLIENT_SHA},
            "whole_reads": READS,
            "wall_seconds": time.monotonic() - START,
            "not_a_runtime_allocation_or_ownership_proof": True}

try:
    result = main()
except Exception as exc:
    result = {"schema": "hepta-owned-sdk-readonly-observation-v1",
              "status": "SOURCE_OBSERVATION_FAILED", "success": False,
              "error_type": type(exc).__name__, "error_code": str(exc)[:160],
              "readonly_audit_blocked_events": BLOCKED, "whole_reads": READS}
print(json.dumps(result, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False))
sys.exit(0 if result["success"] else 2)
