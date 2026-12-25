"""Inspect existing session/keyring metadata; never read or unlock a secret."""
import contextlib
import hashlib
import importlib.metadata
import json
import logging
import os
from pathlib import Path
import pwd
import signal
import stat
import subprocess
import sys
import time


def command(argv):
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=4, check=False)
        return {"exit_code": p.returncode, "stdout": p.stdout[:8192],
                "stderr_bytes": len(p.stderr.encode()), "truncated": len(p.stdout) > 8192}
    except Exception as error:
        return {"exception_type": type(error).__name__}


def metadata(path):
    try:
        s = path.lstat()
        return {"exists": True, "uid": s.st_uid, "gid": s.st_gid,
                "mode": oct(stat.S_IMODE(s.st_mode)), "directory": stat.S_ISDIR(s.st_mode),
                "socket": stat.S_ISSOCK(s.st_mode), "symlink": stat.S_ISLNK(s.st_mode)}
    except OSError as error:
        return {"exists": False, "exception_type": type(error).__name__}


def run():
    uid = os.getuid()
    directory = Path("/run/user") / str(uid)
    bus_address = "unix:path=" + str(directory / "bus")
    result = {"schema": "hepta.ndu.keyring-metadata-health.v1", "unix_time": time.time(),
              "uid": uid, "euid": os.geteuid(), "gid": os.getgid(), "egid": os.getegid(),
              "user_name": pwd.getpwuid(uid).pw_name, "interpreter": sys.executable,
              "inherited_environment": {
                  "xdg_runtime_present": "XDG_RUNTIME_DIR" in os.environ,
                  "xdg_runtime_matches_launcher": os.environ.get("XDG_RUNTIME_DIR") == str(directory),
                  "dbus_address_present": "DBUS_SESSION_BUS_ADDRESS" in os.environ,
                  "dbus_address_matches_launcher": os.environ.get("DBUS_SESSION_BUS_ADDRESS") == bus_address,
                  "display_present": bool(os.environ.get("DISPLAY")),
                  "wayland_display_present": bool(os.environ.get("WAYLAND_DISPLAY")),
                  "ssh_connection_present": bool(os.environ.get("SSH_CONNECTION"))},
              "runtime_directory": metadata(directory), "session_bus_socket": metadata(directory / "bus"),
              "credential_reads": 0, "unlock_calls": 0, "provider_requests": 0,
              "configuration_changes": 0}
    # Exact process-local defaults set by the installed account launcher.
    os.environ["XDG_RUNTIME_DIR"] = str(directory)
    os.environ["DBUS_SESSION_BUS_ADDRESS"] = bus_address
    result["login_user"] = command(["loginctl", "show-user", str(uid),
                                    "-p", "State", "-p", "Linger", "-p", "Sessions", "-p", "Display"])
    result["user_services"] = command(["systemctl", "--user", "show", "dbus.service",
        "gnome-keyring-daemon.service", "gnome-keyring-daemon.socket", "-p", "Id",
        "-p", "LoadState", "-p", "ActiveState", "-p", "SubState", "-p", "Result", "-p", "MainPID"])
    base = ["busctl", "--address=" + bus_address, "call", "org.freedesktop.DBus",
            "/org/freedesktop/DBus", "org.freedesktop.DBus"]
    owner = command(base + ["NameHasOwner", "s", "org.freedesktop.secrets"])
    result["secret_service_has_owner"] = owner
    if owner.get("exit_code") != 0 or owner.get("stdout", "").strip() != "b true":
        result["collection_probe"] = {"skipped": "No confirmed existing service; do not activate one"}
        return result
    service_pid = command(base + ["GetConnectionUnixProcessID", "s", "org.freedesktop.secrets"])
    result["secret_service_pid"] = service_pid
    fields = service_pid.get("stdout", "").split()
    if service_pid.get("exit_code") == 0 and len(fields) == 2 and fields[0] == "u" and fields[1].isdigit():
        process = Path("/proc") / fields[1]
        result["secret_service_process"] = {"uid": process.stat().st_uid,
                                             "comm": (process / "comm").read_text().strip()}
    import keyring
    from keyring.backends import SecretService, chainer
    import secretstorage
    backend = keyring.get_keyring()
    result["selected_backend"] = type(backend).__module__ + "." + type(backend).__name__
    if isinstance(backend, chainer.ChainerBackend):
        backend = backend.backends[0] if backend.backends else None
    result["primary_backend"] = type(backend).__module__ + "." + type(backend).__name__
    result["package_versions"] = {name: importlib.metadata.version(name) for name in ("keyring", "SecretStorage")}
    result["inspected_code_sha256"] = {
        "SecretService.py": hashlib.sha256(Path(SecretService.__file__).read_bytes()).hexdigest(),
        "secretstorage_collection.py": hashlib.sha256(Path(secretstorage.collection.__file__).read_bytes()).hexdigest(),
        "secretstorage_init.py": hashlib.sha256(Path(secretstorage.__file__).read_bytes()).hexdigest()}
    if isinstance(backend, SecretService.Keyring):
        preferred = getattr(backend, "preferred_collection", None)
        with contextlib.closing(secretstorage.dbus_init()) as bus:
            # Collection reads Label and Locked properties. Do not call
            # get_default_collection/get_preferred_collection: those can create/unlock.
            collection = secretstorage.Collection(bus, preferred) if preferred else secretstorage.Collection(bus)
            result["collection_probe"] = {"preferred_collection_configured": bool(preferred),
                                           "locked": bool(collection.is_locked()),
                                           "metadata_read_succeeded": True}
    else:
        result["collection_probe"] = {"skipped": "Selected primary backend is not SecretService"}
    return result


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    signal.signal(signal.SIGALRM, lambda *args: (_ for _ in ()).throw(TimeoutError()))
    signal.alarm(30)
    try:
        report = run()
        report["completed"] = True
    except Exception as error:
        report = {"completed": False, "exception_type": type(error).__name__}
    finally:
        signal.alarm(0)
    print(json.dumps(report, sort_keys=True), flush=True)
    raise SystemExit(0 if report["completed"] else 1)
