"""Verify the selected Linux bwrap and actual isolated loopback setup."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

from linux_runtime_apparmor import verify_ubuntu26_apparmor_conffile


NAMESPACES = ("user", "mnt", "pid", "net")
LOOPBACK_PROBE = """
import json, os, socket
from pathlib import Path
namespaces = {name: os.readlink('/proc/self/ns/' + name) for name in ('user', 'mnt', 'pid', 'net')}
interfaces = sorted(name for _, name in socket.if_nameindex())
assert interfaces == ['lo'], interfaces
with socket.socket() as listener:
    listener.settimeout(2)
    listener.bind(('127.0.0.1', 0))
    listener.listen(1)
    with socket.socket() as client:
        client.settimeout(2)
        client.connect(listener.getsockname())
        connection, _ = listener.accept()
        with connection:
            connection.settimeout(2)
            client.sendall(b'probe')
            assert connection.recv(5) == b'probe'
            connection.sendall(b'ready')
            assert client.recv(5) == b'ready'
status = dict(line.split(':', 1) for line in Path('/proc/self/status').read_text().splitlines())
print(json.dumps({'namespaces': namespaces, 'interfaces': interfaces, 'loopback_roundtrip': True,
                  'no_new_privileges': int(status['NoNewPrivs'].strip())}))
"""


def observe(path):
    try:
        return {"path": str(path), "value": path.read_text().strip()}
    except OSError as error:
        return {"path": str(path), "error": str(error)}


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("receipt", type=Path)
parser.add_argument("--require-apparmor-profile", action="store_true")
options = parser.parse_args()
receipt_path = options.receipt
cwd = Path.cwd().resolve()
receipt = {"schema": "codex.hia.linux-runtime-prerequisites.v2", "cwd": str(cwd),
           "path": os.environ.get("PATH"), "candidates": [], "namespace_probes": []}
try:
    if receipt["path"] is None:
        raise RuntimeError("PATH is unset")
    selected = None
    for directory in receipt["path"].split(os.pathsep):
        candidate = Path(directory) / "bwrap"
        if not candidate.is_file() or not os.access(candidate, os.X_OK):
            continue
        try:
            resolved = candidate.resolve(strict=True)
        except OSError:
            continue
        excluded = cwd.parent != cwd and resolved.is_relative_to(cwd)
        receipt["candidates"].append({"path": str(candidate), "resolved": str(resolved),
                                      "excluded_under_cwd": excluded})
        if not excluded:
            selected = resolved
            break
    if selected is None:
        raise RuntimeError("no eligible system bwrap on PATH")
    metadata = selected.stat()
    receipt["selected"] = str(selected)
    receipt["sha256"] = hashlib.sha256(selected.read_bytes()).hexdigest()
    receipt["stat"] = {"bytes": metadata.st_size, "mode": oct(stat.S_IMODE(metadata.st_mode)),
                       "uid": metadata.st_uid, "gid": metadata.st_gid,
                       "mtime_ns": metadata.st_mtime_ns}
    receipt["kernel"] = list(os.uname())
    receipt["apparmor"] = [observe(Path(path)) for path in (
        "/sys/module/apparmor/parameters/enabled", "/proc/self/attr/current",
        "/proc/sys/kernel/apparmor_restrict_unprivileged_userns")]
    probes = [
        ("package", ["dpkg-query", "-W", "-f=${Package}\t${Version}\t${Status}\n", "bubblewrap"]),
        ("package_owner", ["dpkg-query", "-S", str(selected)]),
        ("version", [str(selected), "--version"]),
        ("help", [str(selected), "--help"]),
    ]
    for label, argv in probes:
        result = subprocess.run(argv, capture_output=True, text=True, timeout=10, check=False)
        receipt[label] = {"argv": argv, "returncode": result.returncode,
                          "stdout": result.stdout, "stderr": result.stderr}
        if result.returncode:
            raise RuntimeError(f"{label} probe failed: {result.returncode}")
    help_text = receipt["help"]["stdout"] + receipt["help"]["stderr"]
    receipt["capabilities"] = {
        option: option in help_text
        for option in ("--as-pid-1", "--perms", "--argv0", "--ro-bind-fd")
    }
    if not all(receipt["capabilities"][option] for option in ("--as-pid-1", "--perms")):
        raise RuntimeError("selected bwrap lacks mandatory launcher capabilities")
    packaged = Path("/usr/share/apparmor/extra-profiles/bwrap-userns-restrict")
    installed = Path("/etc/apparmor.d/bwrap-userns-restrict")
    receipt["apparmor_profile"] = {
        str(path): {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                    "bytes": path.stat().st_size}
        for path in (packaged, installed) if path.is_file()
    }
    if options.require_apparmor_profile:
        if not installed.is_file():
            raise RuntimeError("Ubuntu 24.04 requires its packaged bwrap AppArmor profile")
        if not packaged.is_file():
            verify_ubuntu26_apparmor_conffile(installed, receipt)
        else:
            if packaged.read_bytes() != installed.read_bytes():
                raise RuntimeError("installed bwrap AppArmor profile differs from the package")
            for label, argv in (
                ("apparmor_package", ["dpkg-query", "-W", "-f=${Package}\t${Version}\t${Status}\n", "apparmor-profiles"]),
                ("apparmor_profile_owner", ["dpkg-query", "-S", str(packaged)]),
            ):
                result = subprocess.run(argv, capture_output=True, text=True, timeout=10, check=False)
                receipt[label] = {"argv": argv, "returncode": result.returncode,
                                  "stdout": result.stdout, "stderr": result.stderr}
                if result.returncode:
                    raise RuntimeError(f"{label} probe failed: {result.returncode}")
    parent_namespaces = {name: os.readlink("/proc/self/ns/" + name) for name in NAMESPACES}
    receipt["parent_namespaces"] = parent_namespaces
    command = [str(selected), "--die-with-parent", "--new-session", "--unshare-user",
               "--unshare-pid", "--unshare-net", "--ro-bind", "/", "/", "--proc", "/proc",
               "--dev", "/dev", "--", sys.executable, "-c", LOOPBACK_PROBE]
    for label, prefix, no_new_privileges in (
        ("isolated_loopback", [], False),
        ("isolated_loopback_no_new_privileges", ["/usr/bin/setpriv", "--no-new-privs"], True),
    ):
        argv = prefix + command
        result = subprocess.run(argv, capture_output=True, text=True, timeout=15, check=False)
        row = {"name": label, "argv": argv, "returncode": result.returncode,
               "stdout": result.stdout, "stderr": result.stderr, "passed": False}
        receipt["namespace_probes"].append(row)
        if result.returncode:
            raise RuntimeError(f"{label} probe failed: {result.returncode}")
        observed = json.loads(result.stdout)
        if (observed.get("loopback_roundtrip") is not True or observed.get("interfaces") != ["lo"]
                or set(observed.get("namespaces", {})) != set(NAMESPACES)
                or any(observed["namespaces"][name] == parent_namespaces[name] for name in NAMESPACES)
                or (no_new_privileges and observed.get("no_new_privileges") != 1)):
            raise RuntimeError(f"{label} did not establish the expected isolated namespaces")
        row.update(passed=True, observed=observed)
    receipt["state"] = "qualified_system_dependency"
except Exception as error:
    receipt["state"] = "failed"
    receipt["error"] = f"{type(error).__name__}: {error}"
finally:
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))
sys.exit(0 if receipt["state"] == "qualified_system_dependency" else 1)
