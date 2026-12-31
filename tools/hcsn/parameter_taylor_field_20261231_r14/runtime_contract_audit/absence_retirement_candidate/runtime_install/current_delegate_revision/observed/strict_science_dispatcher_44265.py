"""Route one strict-binding CPU600 science closure for five explicit fresh keys."""
from __future__ import annotations
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import pwd
import stat
import sys

OLD = ".hepta-colab-releases/scoped-metadata-prechild-a5fbb143-v1/prechild_dispatcher.py"
OLD_SHA256 = "b83f593f534dec2873871cdc57b60e344c1536bc8ab004eef46d2b83029c379d"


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


REQUEST_IDS = (
    "pft-colab-runtime-metadata-v2-debb7f791085-20261231",
    "pft-real-prior-configured_parent-rows0-512-20261231-v1",
    "pft-real-prior-configured_parent-rows512-768-20261231-v1",
    "pft-real-prior-latest_retained-rows0-512-20261231-v1",
    "pft-real-prior-latest_retained-rows512-768-20261231-v1")
PROVISION_KEYS = tuple(sorted("hc-" + hashlib.sha256(x.encode()).hexdigest()[:40] for x in REQUEST_IDS))
LABEL = "cpu600-strict-binding-f38eea1e-v3"
POLICY_NAME = "scoped-cpu600-strict-binding-v3.json"
POLICY_SCHEMA = "hepta.colab.scoped-cpu600-strict-binding.v1"
RETAINED_POLICY_SHA = "1d861d4af34c520aa76f75f307399ed68c703b48db5341a76540c61015ba676b"
RUNNER_SHA = "f38eea1e7075e398a02ddbe0356fdda646e36cb19f4958e0519513f931c38782"
ADAPTER_SHA = "db53e9d69813e9b0601e4a8bcab11450a3f35c3622e363f9bfb284472fae44ad"
HELPER_SHA = "9b666e503c76bc5a003680f116013f77093a82aee5b43c3073ac2b69e5bb8bf7"
RETAINED_OBSERVATION_ARGV = (
    "qiqian", "manage", "connection-observe", "--key",
    "hc-18f94c616964f33e3c18105b058744b6f029be57", "--job-id",
    "eca7a059-2b2d-4f60-892b-28cb8bcb6243", "--observation-id",
    "connection-only-r2")


def need(value, code):
    if not value:
        raise ValueError(code)


def retained_sources():
    home = Path(pwd.getpwuid(os.geteuid()).pw_dir)
    current = load(home / OLD, "_hepta_strict_retained_control", OLD_SHA256)
    science = current.load(home / current.OLD, "_hepta_strict_retained_science",
                           current.OLD_SHA256)
    # Verify all 21 older closures, the retained 34-source science release,
    # and the separately retained 38-source owned resource control (23 total).
    verified = science.retained_sources()
    _, base = science.checked_policy(verified)
    current.checked_policy(science, verified, base)
    raw = verified.router._read_file(
        home / ".config/hepta-colab" / current.POLICY_NAME, private=True, limit=65536)
    need(hashlib.sha256(raw).hexdigest() == RETAINED_POLICY_SHA,
         "SCIENCE_RETAINED_POLICY_CHANGED")
    return verified, base

def validate_policy(policy, verified, base):
    router = verified.router
    need(type(policy) is dict and set(policy) == {
        "schema", "account", "request_ids", "allowed_provision_keys", "label",
        "base_release_sha256", "retained_policy_sha256", "release", "sha256"},
        "SCIENCE_POLICY_FIELDS")
    need(policy["schema"] == POLICY_SCHEMA and policy["label"] == LABEL,
         "SCIENCE_POLICY_SCHEMA")
    need(policy["account"] == verified.scope["account"] == "qiqian",
         "SCIENCE_ACCOUNT_SCOPE")
    need(policy["request_ids"] == sorted(REQUEST_IDS)
         and policy["allowed_provision_keys"] == list(PROVISION_KEYS),
         "SCIENCE_REQUEST_SCOPE")
    need(policy["retained_policy_sha256"] == RETAINED_POLICY_SHA
         and policy["base_release_sha256"] == router._identity_digest(
             "hepta.colab.job-release.v1", base),
         "SCIENCE_BASE_RELEASE_BINDING")
    release = policy["release"]
    need(type(release) is dict and set(release) == set(base),
         "SCIENCE_RELEASE_FIELDS")
    need(release["directory"] == str(verified.home / ".hepta-colab-releases" / LABEL)
         and release["python"] == base["python"]
         and release["python_sha256"] == base["python_sha256"]
         and release["runner_sha256"] == RUNNER_SHA,
         "SCIENCE_RELEASE_IDENTITY")
    expected = dict(base["files"], **{
        "hepta_colab.py": ADAPTER_SHA, "fixed_kernel_connection.py": HELPER_SHA,
        "remote_runner.py": RUNNER_SHA})
    need(len(expected) == 34 and release["files"] == expected,
         "SCIENCE_EXACT_CPU600_CLOSURE")
    unsigned = {k:v for k,v in policy.items() if k != "sha256"}
    need(policy["sha256"] == router._identity_digest(POLICY_SCHEMA, unsigned),
         "SCIENCE_POLICY_DIGEST")
    router._release_map({"schema":1, "current":LABEL, "releases":{LABEL:release}})
    return release


def checked_policy(verified, base):
    path = verified.home / ".config/hepta-colab" / POLICY_NAME
    raw = verified.router._read_file(path, private=True, limit=65536)
    policy = json.loads(raw, object_pairs_hook=verified.router._unique_object)
    release = validate_policy(policy, verified, base)
    verified.router._verify_release(release)
    need(verified.router._read_file(path, private=True, limit=65536) == raw,
         "SCIENCE_POLICY_CHANGED")
    return policy, release


def dispatch_plan(argv):
    home = Path(pwd.getpwuid(os.geteuid()).pw_dir)
    original = load(home / OLD, "_hepta_science_prior_dispatcher", OLD_SHA256)
    router = load(home / ".hepta-colab-releases/scoped-science-dispatch-daaea271-v1/release_dispatcher.py",
                  "_hepta_science_original_router",
                  "daaea271e589e639b8cd914773429e1733fac7aa3b5d243b93fab7ca21b7606e")
    args, field, identity = router._parse(tuple(argv))
    if field is None:
        return original.dispatch_plan(argv)
    state = router._account(router._json_file(home / ".config/hepta-colab/accounts.json"), args.account)
    runner = router._ledger_runner(state, field, identity)
    new_absent = runner is None and field == "idempotency_key" and identity in PROVISION_KEYS
    if not new_absent and runner != RUNNER_SHA:
        return original.dispatch_plan(argv)
    need(args.account == "qiqian" and args.provision_key in PROVISION_KEYS
         and (not new_absent or args.provision_key == identity),
         "SCIENCE_COMMAND_SCOPE")
    verified, base = retained_sources()
    need(verified.account_root / "jobs" == state, "SCIENCE_ACCOUNT_ROOT_CHANGED")
    policy, release = checked_policy(verified, base)
    need(router._ledger_runner(state, field, identity) == runner,
         "SCIENCE_LEDGER_ROUTE_CHANGED")
    command = (release["python"], "-I", "-B", "-X", "pycache_prefix=/dev/null",
               str(Path(release["directory"]) / "account_launcher.py"), *argv)
    return router.DispatchPlan(LABEL,
        "verified_absent_strict_science_key" if new_absent else "original_strict_science_runner",
        tuple(command), str(home))


def main(argv=None):
    os.umask(0o077)
    try:
        plan = dispatch_plan(sys.argv[1:] if argv is None else argv)
        os.execve(plan.command[0], plan.command, plan.environment())
    except Exception as exc:
        code = getattr(exc, "code", None)
        print(json.dumps({"status": "blocked", "error_class": type(exc).__name__,
                          "error_code": code if isinstance(code, str) and
                          code.startswith("SCIENCE_") else "SCIENCE_ROUTE_UNAVAILABLE"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())


