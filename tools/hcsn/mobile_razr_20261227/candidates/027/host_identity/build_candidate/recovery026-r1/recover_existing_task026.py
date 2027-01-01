#!/usr/bin/env python3
"""A new ordinary UI lease for recovery of one already-started 026 task.

No command in this entry can start a task, configure a model, send business
input, modify App private history, or renew the original task/helper lease.
Only the original reviewed cleanup button is admitted. The old controller is
loaded from its exact source bytes; its on-disk source and STATE are unchanged.
"""
import argparse
import ast
import copy
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import sys
import textwrap
import types

DRIVER = (423090, "c5ba1d95e8e2de71bff64bc80fd4b76b879af3a718f726602e86ce942ee79a6f")
ORIGIN_STATE = (26032, "697cbca6aa03a8d9d3d19a1dd11fe7492a588ab3f46879c3fed66200ec9b3918")
TASK = "31c01d48894d40ecaa5347777c9e3dbc"
DOMAIN = "hepta.ordinary-existing-task-recovery-ui026.v1"
BUTTON = "清理上一次通用任务"
GENERAL_MARKER = "files/general-app.active.v1.json"
SHARED_GUARD = (29368, "fba419256355db3b1d76796ae233bf35f7c4a871f945e247f5df1a73bd6ec502")
IMMUTABLE_BUSINESS = ("general_task_id", "general_pre_start_task_ids", "start_settings",
                      "start_refusal_expectation", "start_attempted_at_host_monotonic", "pre_start_task_id")
PRODUCT = ("apk_sha256", "version_code", "version_name", "instruction", "instruction_sha256",
           "target_package", "target_user", "selection_mode", "expected_profile", "expected_compute")


def need(ok, message):
    if not ok:
        raise ValueError("RECOVERY026_" + message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def read(path, expected=None, maximum=4 * 1024 * 1024):
    path = Path(path)
    need(path.is_absolute() and path.is_file() and not path.is_symlink()
         and path.resolve(strict=True) == path, "ORDINARY_CANONICAL_SOURCE")
    before = path.stat()
    raw = path.read_bytes()
    after = path.stat()
    fields = lambda st: (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
    need(fields(before) == fields(after) and len(raw) == before.st_size and len(raw) <= maximum,
         "STABLE_BOUNDED_SOURCE")
    if expected is not None:
        need((len(raw), sha(raw)) == expected, "EXACT_SOURCE_PIN")
    return raw


def reference(path, raw):
    return {"path": str(path), **pin(raw)}


def function(source, name):
    lines = source.splitlines(True)
    found = [node for node in ast.parse(source).body if isinstance(node, ast.FunctionDef) and node.name == name]
    need(len(found) == 1, "ONE_ORIGINAL_FUNCTION_" + name)
    node = found[0]
    return "".join(lines[node.lineno - 1:node.end_lineno]) + "\n"


def replace_once(text, before, after):
    need(text.count(before) == 1, "EXACT_REPLACEMENT_PRECONDITION")
    return text.replace(before, after)


def method(source, class_name, name):
    lines = source.splitlines(True)
    classes = [node for node in ast.parse(source).body if isinstance(node, ast.ClassDef) and node.name == class_name]
    need(len(classes) == 1, "ONE_ORIGINAL_CLASS_" + class_name)
    found = [node for node in classes[0].body if isinstance(node, ast.FunctionDef) and node.name == name]
    need(len(found) == 1, "ONE_ORIGINAL_METHOD_" + name)
    node = found[0]
    return textwrap.dedent("".join(lines[node.lineno - 1:node.end_lineno])) + "\n"


class Context:
    def __init__(self, driver_path, origin_path, journal_path, journal_sha256):
        need(sys.flags.optimize == 0, "ORIGINAL_ASSERT_GUARDS_REQUIRED")
        self.driver_path = Path(driver_path).resolve(strict=True)
        self.driver_raw = read(self.driver_path, DRIVER)
        self.driver = types.ModuleType("hepta_recovery026_exact_original_driver")
        self.driver.__file__ = str(self.driver_path)
        exec(compile(self.driver_raw, str(self.driver_path), "exec"), self.driver.__dict__)
        self.origin_path = Path(origin_path).resolve(strict=True)
        self.origin_raw = read(self.origin_path, ORIGIN_STATE)
        self.origin = self.driver.general_json(self.origin_raw)
        old = self.origin
        need(old.get("schema") == self.driver.SCHEMA and old.get("general_task_id") == TASK
             and old.get("start_attempted") is True and old.get("general_start_observed") is True
             and old.get("selection_mode") == "general" and old.get("target_user") == 10
             and old.get("target_package") == "com.philkes.notallyx"
             and old.get("expected_profile") == "hepta-leased-stem-gles31-f64-state316-notally"
             and old.get("expected_compute") == "gpu"
             and old.get("general_start_host_quiet", {}).get("completed") is True
             and old.get("physical_change_latched") is False, "REAL_ORIGINAL_START_SCOPE")
        self.driver.activation_api().require_product(old)
        self.journal_path = Path(journal_path).resolve(strict=True)
        self.journal_raw = read(self.journal_path, maximum=196608)
        need(re.fullmatch("[0-9a-f]{64}", journal_sha256) and sha(self.journal_raw) == journal_sha256,
             "EXPECTED_CURRENT_JOURNAL_BYTES")
        self.journal = self.driver.general_json(self.journal_raw)
        self.subject = self.journal_identity(self.journal)
        need(self.journal["state"] in ("CLOSING", "CLEANUP_UNKNOWN", "RELEASED"),
             "ORIGINAL_RECOVERY_STATE_REQUIRED")
        self.sources = {"driver": reference(self.driver_path, self.driver_raw),
                        "original_start_state": reference(self.origin_path, self.origin_raw),
                        "expected_current_journal": reference(self.journal_path, self.journal_raw),
                        "recovery_entry": reference(Path(__file__).resolve(strict=True), Path(__file__).read_bytes())}
        self.binding = {"schema": DOMAIN + ".expected-subject", "sources": self.sources,
                        "phone_boot": old["phone_boot"], "task_id": TASK,
                        "original_start_host_boot": old["host_boot"],
                        "business_generation": self.subject["generation"], "scope_sha256": self.subject["scope_sha256"],
                        "created_elapsed_ms": self.journal["created_elapsed_ms"],
                        "expires_elapsed_ms": self.journal["expires_elapsed_ms"],
                        "new_business_start_allowed": False, "old_cleanup_claimed_known": False}
        self.binding_sha = sha(encoded(self.binding))
        self.transforms = []

    def journal_identity(self, journal):
        identity = self.driver.general_journal_identity(journal, self.origin)
        old = self.origin["general_last_observation"]
        need(identity["task_id"] == TASK and old.get("start_observed") is True
             and old.get("cleanup_known") is False
             and all(identity[key] == old[key] for key in
                     ("task_id", "generation", "owner_sha256", "scope_sha256", "target_wire")),
             "SAME_ALREADY_STARTED_TASK_AND_ORIGINAL_DEADLINE_SCOPE")
        return identity

    def recheck_sources(self):
        for row in self.sources.values():
            read(Path(row["path"]), (row["bytes"], row["sha256"]))

    def seed_or_require_state(self, state, creating):
        if creating and state.get("recovery_protocol") is None:
            need(state.get("status") == "CREATING_FRESH_ORDINARY_UI"
                 and not any(state.get(key) for key in ("start_attempted", "pid", "generation", "display_id",
                     "helper_launch_attempted", "ui_launch_attempted", "released")), "ONLY_A_NEW_UI_LEASE")
            for key in PRODUCT:
                need(state.get(key) == self.origin[key], "ORIGINAL_PRODUCT_AND_TASK_CONFIGURATION")
            for key in IMMUTABLE_BUSINESS:
                if key in self.origin:
                    state[key] = copy.deepcopy(self.origin[key])
            state.update(recovery_protocol=DOMAIN, recovery_binding=copy.deepcopy(self.binding),
                         recovery_binding_sha256=self.binding_sha, recovery_ui_start_attempted=False,
                         recovery_cleanup_input_attempted=False, recovery_origin_cleanup_known=False,
                         start_attempted=True, general_start_observed=True,
                         general_start_dispatch_attempted=False,
                         business_start_observed=self.origin["business_start_observed"],
                         business_task_id=self.origin["business_task_id"],
                         status="CREATING_RECOVERY_ONLY_UI")
            # The legacy boolean describes the proven original Start. It is not
            # a Start by this new UI and never authorizes another input.
            state["inherited_start_fact"] = {"source": self.sources["original_start_state"],
                "original_session_id": self.origin["session_id"], "original_task_id": TASK,
                "original_host_boot": self.origin["host_boot"],
                "original_start_attempted": True, "new_ui_start_attempted": False}
        self.require_state(state)

    def require_state(self, state):
        need(state.get("recovery_protocol") == DOMAIN and state.get("recovery_binding") == self.binding
             and state.get("recovery_binding_sha256") == self.binding_sha
             and sha(encoded(state.get("recovery_binding"))) == self.binding_sha
             and sha(encoded(self.binding)) == self.binding_sha
             and state.get("recovery_ui_start_attempted") is False
             and state.get("recovery_origin_cleanup_known") is False
             and state.get("start_attempted") is True and state.get("general_start_observed") is True
             and state.get("general_start_dispatch_attempted") is False
             and state.get("session_id") != self.origin["session_id"]
             and state.get("remote") != self.origin["remote"], "RECOVERY_ONLY_NEW_UI_DOMAIN")
        need(all(state.get(key) == self.origin[key] for key in PRODUCT), "IMMUTABLE_ORIGINAL_TASK_SELECTION")
        need(all(state.get(key) == self.origin.get(key) for key in IMMUTABLE_BUSINESS),
             "IMMUTABLE_ORIGINAL_START_RECORDS")
        inherited = state.get("inherited_start_fact")
        need(type(inherited) is dict and inherited == {
            "source": self.sources["original_start_state"], "original_session_id": self.origin["session_id"],
            "original_host_boot": self.origin["host_boot"],
            "original_task_id": TASK, "original_start_attempted": True, "new_ui_start_attempted": False},
             "ORIGINAL_START_PROVENANCE_REQUIRED")
        if state.get("phone_boot") is not None:
            need(state["phone_boot"] == self.origin["phone_boot"], "SAME_PHONE_BOOT")
        if state.get("generation") is not None:
            need(state["generation"] != self.origin["generation"], "FRESH_OUTER_GENERATION")
        need(state.get("controller_entry_mode") == self.driver.MAIN_VD_MODE, "ONLY_ORDINARY_MAIN_VIRTUAL_DISPLAY")

    def require_observation(self, observation, state):
        self.require_state(state)
        # All legacy/other-domain idle checks remain exact. The one explicitly
        # named GeneralApp journal is handled as a recovery subject, not absence.
        self.driver.require_idle({"control": observation.get("control"), "markers": {}})
        need(set(observation.get("markers", {})) == {"general-app.active.v1.json"},
             "NO_OTHER_BUSY_DOMAIN_MARKERS")
        record = observation.get("general", {}).get("files", {}).get(GENERAL_MARKER)
        need(type(record) is dict and record.get("value") == self.journal
             and record.get("bytes") == len(self.journal_raw) and record.get("sha256") == sha(self.journal_raw),
             "EXACT_EXPECTED_JOURNAL_AT_NEW_UI_ADMISSION")
        self.journal_identity(record["value"])
        status = self.driver.general_recovery_subject(observation, state)
        need(status.get("generation") == self.subject["generation"]
             and status.get("scope_sha256") == self.subject["scope_sha256"], "ORIGINAL_RECOVERY_SUBJECT")
        return status

    def require_expired(self, phone, state):
        self.require_state(state)
        _, raw = phone.command(["cat", "/proc/uptime"], "recovery-original-deadline-clock")
        need(type(raw) is bytes and len(raw) <= 128
             and re.fullmatch(rb"[0-9]+\.[0-9]+ [0-9]+\.[0-9]+\n?", raw), "COMPLETE_PHONE_UPTIME")
        elapsed_ms = int(Decimal(raw.decode().split()[0]) * 1000)
        need(elapsed_ms >= self.journal["expires_elapsed_ms"], "ORIGINAL_TASK_NOT_YET_EXPIRED")
        state["recovery_original_expiry_observation"] = {
            "phone_boot": state["phone_boot"], "uptime_bytes": pin(raw), "observed_elapsed_ms": elapsed_ms,
            "original_expires_elapsed_ms": self.journal["expires_elapsed_ms"],
            "original_task_deadline_extended": False, "cleanup_proof": False}

    def allowed_marker(self, user, relative, raw):
        need(type(user) is int and user == 0 and relative == GENERAL_MARKER and raw == self.journal_raw,
             "ONLY_EXACT_ORIGINAL_USER0_RECOVERY_MARKER")
        self.journal_identity(self.driver.general_json(raw))

    def marker_summary(self, user, markers):
        need(type(user) is int and user in (0, 10), "EXACT_ORIGINAL_USER_SET")
        wanted = {GENERAL_MARKER: sha(self.journal_raw)} if user == 0 else {}
        need(markers == wanted, "EXACT_RECOVERY_MARKER_SET_AND_OTHER_USER_ABSENCE")
        return {"markers_absent": not bool(markers), "java_model_slot_observed": False,
                "recovery_subject": self.binding_sha if user == 0 else None,
                "new_start_authority": False, "original_cleanup_known": False}

    def helper_creation_allowed(self, state):
        self.require_state(state)
        return (state.get("status") == "CREATING_RECOVERY_ONLY_UI"
                and state.get("recovery_ui_start_attempted") is False
                and state.get("general_start_dispatch_attempted") is False)


def install_marker_guard(context, namespace, raw, state):
    context.require_state(state)
    need((len(raw), sha(raw)) == SHARED_GUARD, "EXACT_ORIGINAL_SHARED_BUSY_GUARD")
    source = raw.decode("utf-8")
    active = function(source, "active_absent")
    updated = replace_once(active,
        "   if raw is not None:markers[rel]=hashlib.sha256(raw).hexdigest()",
        "   if raw is not None:\n"
        "    _recovery_allowed_marker(user,rel,raw)\n"
        "    markers[rel]=hashlib.sha256(raw).hexdigest()")
    updated = replace_once(updated,
        "  assert not markers,'active/interruption/qualification marker: '+repr((user,markers))\n"
        "  item={'markers_absent':True,'java_model_slot_observed':False}",
        "  item=_recovery_marker_summary(user,markers)")
    census = function(source, "readonly_census")
    next_census = replace_once(census, "'hepta.package-upgrade.readonly-census.v1'",
                              "'hepta.recovery-only.readonly-census.v1'")
    next_census = replace_once(next_census,
        " path=out/(label+'.json');path.write_text(json.dumps(data,ensure_ascii=False,indent=2))",
        " data.update(recovery_binding_sha256=_recovery_binding_sha,permits_new_start=False,"
        "original_cleanup_claimed_known=False,historical_release_rewritten=False)\n"
        " path=out/(label+'.json');path.write_text(json.dumps(data,ensure_ascii=False,indent=2))")
    namespace.update(_recovery_allowed_marker=context.allowed_marker,
                     _recovery_marker_summary=context.marker_summary,
                     _recovery_binding_sha=context.binding_sha)
    exec(compile(updated + "\n" + next_census, "<explicit-recovery-only-busy-domain>", "exec"), namespace)
    context.transforms.extend([
        {"name": "shared_guard.active_absent", "original": pin(active.encode()), "recovery": pin(updated.encode()),
         "change": "Only fixed user0 old-task journal admitted as present; all other markers and control checks retained"},
        {"name": "shared_guard.readonly_census", "original": pin(census.encode()), "recovery": pin(next_census.encode()),
         "change": "Report domain and explicit no-Start/no-historical-cleanup fields only"}])


def install_route(context, command):
    driver = context.driver
    source = context.driver_raw.decode("utf-8")
    original_phone, original_tap = driver.Phone, driver.tap
    driver.recovery_require_observation = context.require_observation
    driver.recovery_require_expired = context.require_expired
    driver.recovery_helper_creation_allowed = context.helper_creation_allowed
    driver.recovery_install_marker_guard = lambda namespace, raw, state: install_marker_guard(context, namespace, raw, state)
    old_create = function(source, "create")
    new_create = replace_once(old_create, "    before_app = app_observation(phone, out, 'before-create')",
        "    recovery_require_expired(phone, state)\n"
        "    before_app = app_observation(phone, out, 'before-create')")
    new_create = replace_once(new_create, "    require_idle(before_app)",
                              "    recovery_require_observation(before_app, state)")
    new_create = replace_once(new_create, "    require_idle(app)", "    recovery_require_observation(app, state)")
    new_create = replace_once(new_create, "    state['status'] = 'AWAITING_ORDINARY_UI_CONFIG_OR_START'",
                              "    state['status'] = 'AWAITING_RECOVERY_ONLY_INPUT'")
    old_census = function(source, "precreate_busy_domain_census")
    new_census = replace_once(old_census, "state.get('status') == 'CREATING_FRESH_ORDINARY_UI'",
                             "state.get('status') == 'CREATING_RECOVERY_ONLY_UI'")
    new_census = replace_once(new_census, "'helper_create_receipt_budget', 'ui_launch_attempted', 'start_attempted'",
                             "'helper_create_receipt_budget', 'ui_launch_attempted', 'recovery_ui_start_attempted'")
    new_census = replace_once(new_census,
        "    exec(compile(guard_raw, _PRECREATE_BUSY_GUARD['path'], 'exec'), namespace)",
        "    exec(compile(guard_raw, _PRECREATE_BUSY_GUARD['path'], 'exec'), namespace)\n"
        "    recovery_install_marker_guard(namespace, guard_raw, state)")
    new_census = replace_once(new_census,
        "    proof = namespace[census_name]('precreate-domain')",
        "    need(census_name == 'readonly_census', 'recovery creates only a new ordinary Main virtual display')\n"
        "    proof = {'first': namespace[census_name]('precreate-domain-first'),\n"
        "             'second': namespace[census_name]('precreate-domain-second')}")
    new_census = replace_once(new_census, "{'schema': SCHEMA + '.precreate-busy-domain.v1',",
                             "{'schema': 'hepta.ordinary-existing-task-recovery-ui026.v1.precreate-census',")
    old_main = function(source, "main")
    new_main = replace_once(old_main,
        "            result['business'] = reconcile_business(app, state)\n            if args.idle_proof:",
        "            result['business'] = reconcile_business(app, state, validate_runtime=False)\n            if args.idle_proof:")
    for name, before, after in (("create", old_create, new_create),
                               ("precreate_busy_domain_census", old_census, new_census),
                               ("main", old_main, new_main)):
        exec(compile(after, "<recovery-only-" + name + ">", "exec"), driver.__dict__)
        context.transforms.append({"name": name, "original": pin(before.encode()), "recovery": pin(after.encode())})

    old_command = method(source, "Phone", "command")
    new_command = replace_once(old_command, "and not self.state.get('start_attempted')",
                                "and recovery_helper_creation_allowed(self.state)")
    method_namespace = dict(driver.__dict__)
    exec(compile(new_command, "<recovery-only-helper-create-budget>", "exec"), method_namespace)
    # The original class remains untouched. Only this isolated derived parent's
    # helper-budget predicate recognizes the explicit inherited-Start domain.
    creation_phone = type("RecoveryCreationPhone", (original_phone,), {"command": method_namespace["command"]})
    context.transforms.append({"name": "Phone.command", "original": pin(old_command.encode()),
        "recovery": pin(new_command.encode()),
        "change": "Only new-UI-no-Start predicate; all original 25-second and exact helper command gates preserved"})

    class RecoveryPhone(creation_phone):
        def __init__(self, out, fd, state):
            context.seed_or_require_state(state, command == "create")
            super().__init__(out, fd, state)

        def installed(self):
            result = super().installed()
            context.require_state(self.state)
            need(self.state["phone_boot"] == context.origin["phone_boot"], "ACTUAL_PHONE_BOOT_MUST_MATCH_ORIGIN")
            return result

        def private(self, relative, *args, **kwargs):
            raw = super().private(relative, *args, **kwargs)
            if relative == GENERAL_MARKER and raw is not None:
                journal = driver.general_json(raw)
                context.journal_identity(journal)
                need(journal["state"] in ("CLOSING", "CLEANUP_UNKNOWN", "RELEASED"),
                     "ORIGINAL_TASK_MUST_REMAIN_IN_RECOVERY_STATE")
            return raw

        def command(self, cmd, label, *args, **kwargs):
            context.require_state(self.state)
            if cmd and cmd[0] == "input":
                need(command == "tap" and label == "ordinary-owner-ui"
                     and getattr(self, "general_recovery_original_dispatch", False) is True
                     and getattr(self, "general_start_original_dispatch", False) is False
                     and self.state.get("last_input", {}).get("target", {}).get("text") == BUTTON
                     and self.state.get("recovery_cleanup_input_attempted") is False
                     and type(self.state.get("general_recovery_dispatch")) is dict
                     and len(cmd) == 6 and cmd[:4] == ["input", "-d", str(self.state["display_id"]), "tap"],
                     "ONE_REVIEWED_ORDINARY_RECOVERY_BUTTON_ONLY")
                self.state["recovery_cleanup_input_attempted"] = True
                driver.persist(self.out.parent, self.state)
            return super().command(cmd, label, *args, **kwargs)

    def recovery_tap(phone, state, out, session, args):
        context.require_state(state)
        need(state.get("status") == "AWAITING_RECOVERY_ONLY_INPUT" and args.text == BUTTON
             and not args.start_task and not args.stop_task and not args.owner_task_ui
             and state.get("recovery_cleanup_input_attempted") is False,
             "RECOVERY_ONLY_INPUT_SCOPE")
        return original_tap(phone, state, out, session, args)

    driver.Phone = RecoveryPhone
    driver.tap = recovery_tap
    return driver


def build_argv(args, context):
    """Closed front-end argument mapping; none of the original Start flags pass."""
    need(args.command in ("create", "capture", "tap", "release"), "NO_OTHER_OPERATION")
    need(args.session is not None, "NEW_RECOVERY_SESSION_PATH_REQUIRED")
    argv = [str(context.driver_path), args.command, "--session", str(args.session)]
    if args.command == "create":
        need(args.dex is not None and args.inspection is None and args.frame_sha256 is None
             and args.x is None and args.y is None, "CREATE_HAS_NO_INPUT_RECEIPT")
        old = context.origin
        argv += ["--dex", str(args.dex), "--instruction", old["instruction"],
                 "--target-package", old["target_package"], "--target-user", str(old["target_user"]),
                 "--selection-mode", "general", "--ordinary-main-vd",
                 "--expected-profile", old["expected_profile"], "--expected-compute", old["expected_compute"],
                 "--apk-sha256", old["apk_sha256"], "--version-code", str(old["version_code"]),
                 "--version-name", old["version_name"]]
    elif args.command == "tap":
        need(args.dex is None and args.inspection is not None and args.frame_sha256 is not None
             and re.fullmatch("[0-9a-f]{64}", args.frame_sha256)
             and type(args.x) is int and type(args.y) is int, "REVIEWED_RECOVERY_BUTTON_INSPECTION_REQUIRED")
        argv += ["--inspection", str(args.inspection), "--frame-sha256", args.frame_sha256,
                 "--text", BUTTON, "--x", str(args.x), "--y", str(args.y)]
    else:
        need(args.dex is None and args.inspection is None and args.frame_sha256 is None
             and args.x is None and args.y is None, "READ_OR_RELEASE_HAS_NO_INPUT_ARGUMENTS")
    need(not any(flag in argv for flag in ("--start-task", "--stop-task", "--owner-task-ui", "--business-seconds")),
         "NO_NEW_TASK_OR_BUSINESS_INPUT_CAPABILITY")
    return argv


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "create", "capture", "tap", "release"))
    parser.add_argument("--source-driver", type=Path, required=True)
    parser.add_argument("--origin-state", type=Path, required=True)
    parser.add_argument("--journal", type=Path, required=True)
    parser.add_argument("--journal-sha256", required=True)
    parser.add_argument("--guard-source", type=Path)
    parser.add_argument("--session", type=Path)
    parser.add_argument("--dex", type=Path)
    parser.add_argument("--inspection", type=Path)
    parser.add_argument("--frame-sha256")
    parser.add_argument("--x", type=int)
    parser.add_argument("--y", type=int)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    context = Context(args.source_driver, args.origin_state, args.journal, args.journal_sha256)
    driver = install_route(context, args.command)
    if args.guard_source is not None:
        guard_path = args.guard_source.resolve(strict=True)
        guard_raw = read(guard_path, SHARED_GUARD)
        driver._PRECREATE_BUSY_GUARD = reference(guard_path, guard_raw)
    else:
        guard_path = Path(driver._PRECREATE_BUSY_GUARD["path"])
        guard_raw = read(guard_path, SHARED_GUARD)
    context.sources["original_shared_busy_guard"] = reference(guard_path, guard_raw)
    # The selected guard path is bound together with its fixed bytes for every
    # invocation, so a later command cannot silently switch guard inputs.
    context.binding["sources"] = context.sources
    context.binding_sha = sha(encoded(context.binding))
    if args.command == "prepare":
        need(args.out is not None and args.session is None and args.dex is None
             and args.inspection is None and args.frame_sha256 is None and args.x is None and args.y is None,
             "PREPARE_IS_LOCAL_ONLY")
        args.out.mkdir(parents=True, exist_ok=False)
        (args.out / "EXPECTED-RECOVERY-SUBJECT.private.json").write_bytes(encoded(context.binding))
        (args.out / "SOURCE-TRANSFORMS.json").write_bytes(encoded(context.transforms))
        result = {"schema": DOMAIN + ".source-preparation", "source_inputs_verified": True,
                  "new_ui_created": False, "phone_checks_run": False, "old_helper_absence_verified": False,
                  "old_task_cleanup_known": False, "phone_inputs": 0,
                  "expected_binding_sha256": context.binding_sha,
                  "required_live_checks": ["same installed product and phone boot", "original expiry via phone uptime",
                      "exact old journal and original recovery-state predicate", "two complete busy-domain censuses",
                      "both physical screens unchanged", "new helper receipt and ordinary UI task binding",
                      "original inspected-button, final AX and 30-second recovery quiet gates"]}
        (args.out / "RESULT.json").write_bytes(encoded(result))
        print(json.dumps(result, ensure_ascii=False))
        context.recheck_sources()
        return 0
    need(args.out is None, "PHONE_OPERATIONS_USE_ORIGINAL_SESSION_OUTPUTS")
    argv = build_argv(args, context)
    previous = sys.argv
    try:
        sys.argv = argv
        return driver.main()
    finally:
        sys.argv = previous
        context.recheck_sources()


if __name__ == "__main__":
    raise SystemExit(main())
