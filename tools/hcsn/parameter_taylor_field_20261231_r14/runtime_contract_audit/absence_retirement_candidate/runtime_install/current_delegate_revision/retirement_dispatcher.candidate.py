"""One exact R14 maintenance scope and fail-closed legacy-identity quarantine.

Other requests delegate unchanged. The fixed original key/job/request cannot
enter legacy lifecycle code after this scoped entry is activated. This is an
entry restriction, not evidence of cloud absence or of historical science.
"""
from __future__ import annotations
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import pwd
import stat
import sys

OLD_OUTER = ".hepta-colab-releases/scoped-cpu600-strict-dispatch-v3/science_dispatcher.py"
OLD_OUTER_SHA = "44265d1b1e9b71fde299a8da6a5f89fcf0c3b6241b7ae7c6568354f7d74bce04"
OLD_ROUTER = ".hepta-colab-releases/current-contract-control-stage-cpu600-9356-v1/release_dispatcher.py"
OLD_ROUTER_SHA = "17b14ce00e6ce19f11580467662c0ab884849273377e3c9ed84a94cd8e66b264"
POLICY = ".config/hepta-colab/scoped-r14-resource-absence-v1.json"
POLICY_SHA = "84102c33129dd533efcf9201bd37b74ae7fbadc50bc53a31e4f167e7570ea03d"
COMMANDS = ("stage-plan-absent-history-retire", "stage-absent-history-retire",
            "stage-inspect-absent-history-retire")
SCOPE = {"account":"sunfo","request_id":"hcsn-r14-parameter-field-20261231-v1","provision_key":"hc-06bf090da676bcccc8609d960b8ccb52eb4706c0","job_id":"60f30406-ec4f-4070-8691-46d137aa3cba","intent_sha256":"fd2357e12d0251556060bd3f551e3b49f206ab27af576a272955652ce9bc8c68","source_sha256":"6e0c3548322c146809b4decd906b84a20e9e322a4c9f61c2213cf8ce0ff379c5","runner_sha256":"2943b41378097ca035410fd9d60b1f8e9b565ab390236b19e0af86ce4fa766b3"}
QUARANTINE = {
    "account": SCOPE["account"],
    "exact_values": [SCOPE["provision_key"], SCOPE["job_id"], SCOPE["request_id"]],
    "legacy_actions": ["manage", "run"],
    "effect": "reject_before_legacy_dispatch",
    "active_from": "scoped_entry_activation",
    "current_resource_absence_asserted": False,
}


def protected_reference(argv):
    """Recognize exact identity values, including --option=value forms.

    This deliberately does not parse a mutable phase and then delegate: the
    scope is quarantined throughout activation, planning, custody and retirement.
    The retained parser determines the account/action for referenced argv.
    """
    values = QUARANTINE["exact_values"]
    return any(type(token) is str and (token in values or
        (token.startswith("--") and "=" in token and token.split("=", 1)[1] in values))
        for token in argv)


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


def need(value, code):
    if not value:
        raise ValueError(code)


def dispatch_plan(argv):
    argv = tuple(argv)
    home = Path(pwd.getpwuid(os.geteuid()).pw_dir)
    original = load(home / OLD_OUTER, "_retirement_retained_outer", OLD_OUTER_SHA)
    maintenance = len(argv) >= 3 and argv[1] == "manage" and argv[2] in COMMANDS
    if not maintenance and not protected_reference(argv):
        return original.dispatch_plan(argv)
    router = load(home / OLD_ROUTER, "_retirement_retained_router", OLD_ROUTER_SHA)
    if not maintenance:
        # Use the unchanged parser so account options before the account/action
        # and --key=value spellings cannot bypass the fixed identity scope.
        parsed, _, _ = router._parse(argv)
        if (parsed.account != QUARANTINE["account"]
                or parsed.action not in QUARANTINE["legacy_actions"]):
            return original.dispatch_plan(argv)
    else:
        command = argv[2]
        expected = (SCOPE["account"], "manage", command, "--key", SCOPE["provision_key"],
                    "--job-id", SCOPE["job_id"], "--request-id", SCOPE["request_id"])
        if command == COMMANDS[0]:
            need(argv == expected, "RETIREMENT_EXACT_ARGUMENTS")
        else:
            need(len(argv) == 11 and argv[:9] == expected and argv[9] == "--plan-sha256"
                 and len(argv[10]) == 64 and all(ch in "0123456789abcdef" for ch in argv[10]),
                 "RETIREMENT_EXACT_ARGUMENTS")
    raw_policy = router._read_file(home / POLICY, private=True, limit=65536)
    need(hashlib.sha256(raw_policy).hexdigest() == POLICY_SHA, "RETIREMENT_POLICY_CHANGED")
    policy = json.loads(raw_policy, object_pairs_hook=router._unique_object)
    need(set(policy) == {"schema", "scope", "retained_release_map_sha256",
         "retained_outer_source_sha256", "retained_router_source_sha256",
         "control_release", "commands", "legacy_identity_quarantine", "provider_mutation_allowed",
         "historical_scientific_result", "sha256"}, "RETIREMENT_POLICY_FIELDS")
    need(policy["schema"] == "hepta.colab.scoped-current-absence-retirement.v1"
         and policy["scope"] == SCOPE and policy["commands"] == list(COMMANDS)
         and policy["legacy_identity_quarantine"] == QUARANTINE
         and policy["provider_mutation_allowed"] is False
         and policy["historical_scientific_result"] == "unknown"
         and policy["retained_outer_source_sha256"] == OLD_OUTER_SHA
         and policy["retained_router_source_sha256"] == OLD_ROUTER_SHA,
         "RETIREMENT_POLICY_SCOPE")
    unsigned = {k:v for k,v in policy.items() if k != "sha256"}
    need(policy["sha256"] == router._identity_digest(policy["schema"], unsigned),
         "RETIREMENT_POLICY_IDENTITY")
    config_path = home / ".config/hepta-colab/release-map.json"
    retained_raw = router._read_file(config_path, private=True, limit=262144)
    need(hashlib.sha256(retained_raw).hexdigest() == policy["retained_release_map_sha256"],
         "RETIREMENT_RETAINED_MAP_CHANGED")
    retained = json.loads(retained_raw, object_pairs_hook=router._unique_object)
    releases, current, runners, old_control, observation = router._routing_envelope(retained)
    proposed_routing = dict(retained["original_routing"])
    proposed_routing["control"] = policy["control_release"]
    checked = router._routing_map(proposed_routing)
    control = checked[3]
    need(control["label"] == "current-r14-absence-retirement-v1"
         and control["directory"] == str(home / ".hepta-colab-releases/current-r14-absence-retirement-v1")
         and control["base_job_release"] == current
         and control["runner_sha256"] == SCOPE["runner_sha256"],
         "RETIREMENT_COMPLETE_CONTROL_IDENTITY")
    # In-memory validation only: never replace the global routing envelope.
    need(checked[0] == releases and checked[1] == current and checked[2] == runners,
         "RETIREMENT_ORIGINAL_REGISTRY_PRESERVED")
    accounts_path = home / ".config/hepta-colab/accounts.json"
    accounts_raw = router._read_file(accounts_path, private=True, limit=262144)
    accounts = json.loads(accounts_raw, object_pairs_hook=router._unique_object)
    state = router._account(accounts, SCOPE["account"])
    need(router._ledger_runner(state, "job_id", SCOPE["job_id"]) == SCOPE["runner_sha256"]
         and router._ledger_runner(state, "idempotency_key", SCOPE["provision_key"]) ==
             SCOPE["runner_sha256"], "RETIREMENT_ORIGINAL_RUNNER_JOIN")
    router._verify_release(control)
    command_argv = (control["python"], "-I", "-B", "-X", "pycache_prefix=/dev/null",
                    str(Path(control["directory"]) / "account_launcher.py"), *argv)
    need(router._read_file(config_path, private=True, limit=262144) == retained_raw
         and router._read_file(accounts_path, private=True, limit=262144) == accounts_raw
         and router._read_file(home / POLICY, private=True, limit=65536) == raw_policy,
         "RETIREMENT_CONFIG_CHANGED")
    need(router._ledger_runner(state, "job_id", SCOPE["job_id"]) == SCOPE["runner_sha256"],
         "RETIREMENT_LEDGER_ROUTE_CHANGED")
    # Even PLANNED/PENDING custody must never enter a legacy manager which does
    # not understand the new phase. No read-check-delegate race is introduced.
    need(maintenance, "RETIREMENT_ORIGINAL_SCOPE_QUARANTINED")
    return router.DispatchPlan(control["label"], "exact_scoped_current_absence_retirement",
                               command_argv, str(home))


def main(argv=None):
    os.umask(0o077)
    try:
        plan = dispatch_plan(sys.argv[1:] if argv is None else argv)
        os.execve(plan.command[0], plan.command, plan.environment())
    except Exception as exc:
        code = str(exc) if type(exc) is ValueError else None
        print(json.dumps({"status": "blocked", "error_class": type(exc).__name__,
                          "error_code": code if isinstance(code, str) and
                          code.startswith("RETIREMENT_") else "RETIREMENT_ROUTE_UNAVAILABLE"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
