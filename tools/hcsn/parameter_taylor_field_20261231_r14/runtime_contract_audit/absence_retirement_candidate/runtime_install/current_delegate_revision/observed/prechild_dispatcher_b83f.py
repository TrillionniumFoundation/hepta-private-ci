"""A single owned metadata resource-control route; all science uses retained routes."""
from __future__ import annotations
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import pwd
import stat
import sys

OLD = ".hepta-colab-releases/scoped-cpu600-wire-dispatch-v2/science_dispatcher.py"
OLD_SHA256 = "5f70b04f3a5f496878cff28299e7c777e5c10323fad2341075526ebfc3f648fe"


def source(path, expected):
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    fd = os.open("/", flags)
    try:
        for part in path.parts[1:-1]:
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
            info = os.fstat(fd)
            if info.st_uid not in (0, os.geteuid()) or info.st_mode & 0o022:
                raise ValueError("SOURCE_PARENT_UNSAFE")
        item = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd)
        try:
            before = os.fstat(item)
            if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                    or before.st_uid not in (0, os.geteuid()) or before.st_mode & 0o022
                    or not 1 <= before.st_size <= 65536):
                raise ValueError("SOURCE_FILE_UNSAFE")
            raw = b""
            while len(raw) <= 65536:
                chunk = os.read(item, min(65536, 65537 - len(raw)))
                if not chunk:
                    break
                raw += chunk
            identity = lambda value: (value.st_dev, value.st_ino, value.st_size,
                                      value.st_mtime_ns, value.st_ctime_ns)
            if (identity(before) != identity(os.fstat(item))
                    or identity(before) != identity(os.stat(
                        path.name, dir_fd=fd, follow_symlinks=False))
                    or hashlib.sha256(raw).hexdigest() != expected):
                raise ValueError("SOURCE_CHANGED")
            return raw
        finally:
            os.close(item)
    finally:
        os.close(fd)


def load(path, name, expected):
    raw = source(path, expected)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


REQUEST_ID = "pft-colab-runtime-metadata-v1-debb7f791085-20261231"
KEY = "hc-3e667ee199b367f41e74d38134b4adb0e0a5ba6b"
JOB = "d45084f1-276b-4ac4-ac5b-232f6f1b7775"
COMMANDS = ("prechild-plan", "prechild-close", "prechild-inspect")
LABEL = "cpu600-metadata-prechild-a5fbb143-v1"
POLICY_NAME = "scoped-metadata-prechild-a5fbb143-v1.json"
SCHEMA = "hepta.colab.owned-metadata-prechild-control.v1"
EXTRA = {
    "manage_colab.py": "30aef16b9bf0b6b435083eb546639d9897278a6fc16b6e3430151230b90b0d35",
    "prechild_rejection_contract_v1.py": "80df5e46173f15d273f2def1076c39354b8866e01164af168988ba5360b1b9b1",
    "prechild_rejection_io_v1.py": "a5fbb143e179f5548e8a928fa3321efbdce89d46685aa11d738709a654f75c31",
    "prechild_rejection_backend_v1.py": "dad96314553244b7bc6737584882a00eddeefb45f4376344913968612fb7c939",
    "prechild_rejection_control_v1.py": "6f23b89736505bc165bf124e818496b90e2a74255246504905553edfa7b2cadc"}


def need(value, code):
    if not value:
        raise ValueError(code)


def arguments(argv):
    # A closed, canonical CLI language. No alternate account, path or resource flags.
    need(type(argv) in (list, tuple) and all(type(x) is str for x in argv),
         "PRECHILD_ARGV_TYPE")
    need(len(argv) in (9, 11) and tuple(argv[:2]) == ("qiqian", "manage")
         and argv[2] in COMMANDS, "PRECHILD_COMMAND_SCOPE")
    need(tuple(argv[3:9]) == ("--key", KEY, "--job-id", JOB, "--request-id", REQUEST_ID),
         "PRECHILD_EXACT_OWNER_SCOPE")
    if argv[2] == COMMANDS[0]:
        need(len(argv) == 9, "PRECHILD_PLAN_FLAGS")
    else:
        need(len(argv) == 11 and argv[9] == "--plan-sha256"
             and len(argv[10]) == 64
             and all(x in "0123456789abcdef" for x in argv[10]), "PRECHILD_FROZEN_PLAN")
    return tuple(argv)


def validate_policy(policy, verified, base):
    router = verified.router
    need(type(policy) is dict and set(policy) == {
        "schema", "account", "request_id", "key", "job_id", "commands", "label",
        "retained_dispatcher_sha256", "base_release_sha256", "release", "sha256"},
        "PRECHILD_POLICY_FIELDS")
    need(policy["schema"] == SCHEMA and policy["account"] == "qiqian"
         and policy["request_id"] == REQUEST_ID and policy["key"] == KEY
         and policy["job_id"] == JOB and policy["commands"] == list(COMMANDS)
         and policy["label"] == LABEL
         and policy["retained_dispatcher_sha256"] == OLD_SHA256,
         "PRECHILD_POLICY_SCOPE")
    need(policy["base_release_sha256"] == router._identity_digest(
        "hepta.colab.job-release.v1", base), "PRECHILD_RETAINED_BASE")
    release = policy["release"]
    need(type(release) is dict and set(release) == set(base)
         and release["directory"] == str(verified.home / ".hepta-colab-releases" / LABEL)
         and release["python"] == base["python"]
         and release["python_sha256"] == base["python_sha256"]
         and release["runner_sha256"] == base["runner_sha256"],
         "PRECHILD_CONTROL_RELEASE_IDENTITY")
    expected = dict(base["files"], **EXTRA)
    need(len(base["files"]) == 34 and len(expected) == 38
         and release["files"] == expected, "PRECHILD_EXACT_38_SOURCE_CLOSURE")
    unsigned = {k:v for k,v in policy.items() if k != "sha256"}
    need(policy["sha256"] == router._identity_digest(SCHEMA, unsigned),
         "PRECHILD_POLICY_DIGEST")
    router._release_map({"schema":1,"current":LABEL,"releases":{LABEL:release}})
    return release


def checked_policy(original, verified, base):
    router = verified.router
    path = verified.home / ".config/hepta-colab" / POLICY_NAME
    raw = router._read_file(path, private=True, limit=65536)
    policy = json.loads(raw, object_pairs_hook=router._unique_object)
    release = validate_policy(policy, verified, base)
    router._verify_release(release)
    need(router._read_file(path, private=True, limit=65536) == raw,
         "PRECHILD_POLICY_CHANGED")
    return release


def dispatch_plan(argv):
    home = Path(pwd.getpwuid(os.geteuid()).pw_dir)
    original = load(home / OLD, "_hepta_prechild_retained_dispatcher", OLD_SHA256)
    if len(argv) < 3 or argv[1] != "manage" or argv[2] not in COMMANDS:
        return original.dispatch_plan(argv)
    argv = arguments(argv)
    # This validates all retained 21 closures, then the existing five-key 34-source
    # release. The new control is one additional closure, never a new science route.
    verified = original.retained_sources()
    _, base = original.checked_policy(verified)
    retained = original.dispatch_plan((
        "qiqian", "--provision-key", KEY, "run", "status", "--job-id", JOB, "--local"))
    need(retained.release == "cpu600-wire-session-db53e9d6-v2"
         and retained.reason == "original_wire_science_runner"
         and Path(retained.command[5]).parent == Path(base["directory"]),
         "PRECHILD_ORIGINAL_JOB_ROUTE")
    release = checked_policy(original, verified, base)
    # Repeat the complete original source/route check after the candidate admission.
    latest = original.dispatch_plan((
        "qiqian", "--provision-key", KEY, "run", "status", "--job-id", JOB, "--local"))
    need((latest.release, latest.reason, tuple(latest.command), latest.home)
         == (retained.release, retained.reason, tuple(retained.command), retained.home),
         "PRECHILD_ORIGINAL_ROUTE_CHANGED")
    command = (release["python"], "-I", "-B", "-X", "pycache_prefix=/dev/null",
               str(Path(release["directory"]) / "account_launcher.py"), *argv)
    return verified.router.DispatchPlan(LABEL, "fixed_owned_metadata_prechild_control",
                                       tuple(command), str(home))


def main(argv=None):
    os.umask(0o077)
    try:
        plan = dispatch_plan(sys.argv[1:] if argv is None else argv)
        os.execve(plan.command[0], plan.command, plan.environment())
    except Exception as exc:
        print(json.dumps({"status":"blocked", "error_class":type(exc).__name__,
                          "error_code":"PRECHILD_ROUTE_UNAVAILABLE"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
