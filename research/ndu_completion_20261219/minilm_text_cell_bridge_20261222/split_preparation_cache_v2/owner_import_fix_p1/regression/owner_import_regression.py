"""One isolated P1 module-definition regression; no Owner.run or child process."""
import ast
from hashlib import sha256
import json
import os
import sys
import time
from types import ModuleType

START = time.monotonic()
INPUT_PIN = {"bytes":61554,"sha256":"75b8232b36c6f123933e139367b0f99eefd0fa9d79fa80a1d8b003e3f91d39fa"}
CAP = 128 << 10
NAMES = ("byte_inputs", "split_original_Owner")
REPORT = {"schema": "hepta.minilm.owner-import-regression-result.v1",
          "complete": False, "first_error": None, "cleanup_errors": [],
          "input_pin": None, "files": {}, "ast_parses": 0,
          "loader_definition_compiles": 0, "loader_definition_execs": 0,
          "owner_import": {}, "import_bindings": {},
          "Owner_run_attempts": 0, "original_helper_call_attempts": 0,
          "unexpected_Owner_function_calls": 0, "forbidden_effects": [],
          "original_13_executed": False, "Git_calls": 0,
          "preparation_files_written": 0, "model_calls": 0,
          "physical_import_IO_measured": False}


def need(ok, rule):
    if not ok:
        raise RuntimeError(rule)


def unique(pairs):
    value = {}
    for key, item in pairs:
        need(key not in value, "duplicate_JSON_key")
        value[key] = item
    return value


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def check_work():
    need(time.monotonic() - START < 45, "definition_regression_work_deadline")


def error(exc, cleanup=False):
    row = {"type": type(exc).__name__, "message": str(exc)[:2000]}
    if not cleanup and REPORT["first_error"] is None:
        REPORT["first_error"] = row
    else:
        REPORT["cleanup_errors"].append(row)


def one_function(tree, name):
    matches = [node for node in tree.body
               if isinstance(node, ast.FunctionDef) and node.name == name]
    need(len(matches) == 1 and not matches[0].decorator_list,
         "one_plain_original_function:" + name)
    node = matches[0]
    need(not node.args.defaults and not any(node.args.kw_defaults)
         and node.returns is None and all(arg.annotation is None
             for arg in node.args.posonlyargs + node.args.args + node.args.kwonlyargs),
         "function_definition_has_no_executable_defaults_or_annotations:" + name)
    return node


def literal(tree, name):
    matches = [node for node in tree.body if isinstance(node, ast.Assign)
               and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
               and node.targets[0].id == name]
    need(len(matches) == 1, "one_literal_assignment:" + name)
    return ast.literal_eval(matches[0].value)


def audit(event, args):
    process = event in {"subprocess.Popen", "os.system", "os.fork",
                        "os.forkpty", "os.exec", "os.posix_spawn"}
    network = event in {"socket.connect", "socket.bind", "socket.getaddrinfo",
                        "socket.sendto", "socket.sendmsg", "urllib.Request"}
    mutation = event in {"os.chdir", "os.chmod", "os.chown", "os.link", "os.symlink",
                         "os.mkdir", "os.rename", "os.remove", "os.rmdir",
                         "os.truncate", "os.utime", "os.putenv", "os.unsetenv",
                         "shutil.copyfile"}
    writing = False
    if event == "open":
        _, mode, flags = args
        writing = ((type(mode) is str and any(c in mode for c in "wax+"))
                   or (type(flags) is int and bool(flags &
                       (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))))
    if process or network or mutation or writing:
        REPORT["forbidden_effects"].append(event)
        raise RuntimeError("forbidden_definition_effect:" + event)


def profile(frame, event, arg):
    if event != "call":
        return
    module = frame.f_globals.get("__name__")
    name = frame.f_code.co_name
    if module == "byte_inputs" and name != "<module>":
        REPORT["original_helper_call_attempts"] += 1
        raise RuntimeError("helper_definitions_only")
    if module == "split_original_Owner" and name not in ("<module>", "_LinuxSubreaper"):
        if name == "run":
            REPORT["Owner_run_attempts"] += 1
        else:
            REPORT["unexpected_Owner_function_calls"] += 1
        raise RuntimeError("Owner_definitions_only:" + name)


def main():
    prior = {name: sys.modules.get(name) for name in NAMES}
    present = {name: name in sys.modules for name in NAMES}
    prior_profile = sys.getprofile()
    origins = {}
    try:
        need(__debug__ and sys.platform == "linux" and sys.byteorder == "little"
             and sys.version_info[:2] == (3, 12) and sys.executable == "/usr/bin/python3.12"
             and sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1,
             "desktop_isolated_Python312")
        need(not any(present.values()) and prior_profile is None,
             "initial_module_names_and_profile_absent")
        raw = sys.stdin.buffer.read(CAP + 1)
        need(len(raw) <= CAP and pin(raw) == INPUT_PIN, "complete_regression_input")
        REPORT["input_pin"] = pin(raw)
        data = json.loads(raw, object_pairs_hook=unique,
                          parse_constant=lambda _: (_ for _ in ()).throw(ValueError("constant")))
        need(data["schema"] == "hepta.minilm.owner-import-regression-input.v1"
             and data["original_Owner_blob"] == "f63107c6786ada223029e7ea0a572b5ed796f783",
             "frozen_original_Owner_input")
        expected = ("check_time", "require", "write_json", "write_new")
        need(tuple(data["expected_imports"]) == expected
             and set(data["files"]) == {"split_git_export.py", "split_prepare_io.py",
                                        "byte_inputs.py", "owned_command.py"}, "four_frozen_sources")
        files, trees = {}, {}
        for name, value in data["files"].items():
            check_work()
            need(value["encoding"] == "utf-8" and type(value["content"]) is str,
                 "source_encoding")
            files[name] = value["content"].encode("utf-8", "strict")
            need(pin(files[name]) == value["pin"], "complete_source_pin:" + name)
            REPORT["files"][name] = value["pin"]
            trees[name] = ast.parse(files[name], filename=value["origin"], mode="exec")
            REPORT["ast_parses"] += 1
        core, support, original = (trees["split_git_export.py"],
                                   trees["split_prepare_io.py"], trees["owned_command.py"])
        imports = [node for node in original.body if isinstance(node, ast.ImportFrom)
                   and node.module == "byte_inputs" and node.level == 0]
        need(len(imports) == 1 and tuple(x.name for x in imports[0].names) == expected
             and all(x.asname is None for x in imports[0].names), "actual_four_Owner_imports")
        loader = one_function(core, "_owner_from_verified_bytes")
        exporter = one_function(core, "export")
        calls = [node for node in ast.walk(exporter) if isinstance(node, ast.Call)
                 and isinstance(node.func, ast.Name)
                 and node.func.id == "_owner_from_verified_bytes"]
        need(len(calls) == 1, "production_export_calls_this_exact_loader_once")
        owner_pin = literal(support, "OWNER_PIN")
        helper_pin = literal(core, "OWNER_HELPER_PIN")
        need(owner_pin == pin(files["owned_command.py"])
             and helper_pin == pin(files["byte_inputs.py"])
             and tuple(literal(core, "OWNER_HELPERS")) == expected
             and literal(core, "COMMON_FIXED_BUNDLE_PIN") == data["helper_container"],
             "actual_production_loader_constants")
        nodes = [one_function(support, "need"), one_function(support, "pin"), loader]
        namespace = {"__name__": "_split_owner_import_regression_loader",
                     "sha256": sha256, "sys": sys, "ModuleType": ModuleType,
                     "OWNER_PIN": owner_pin, "OWNER_HELPER_PIN": helper_pin,
                     "OWNER_HELPERS": expected}
        REPORT["loader_definition_compiles"] += 1
        definitions = compile(ast.Module(body=nodes, type_ignores=[]),
                              "<pinned-original-loader-definitions>", "exec",
                              dont_inherit=True, optimize=0)
        exec(definitions, namespace)
        REPORT["loader_definition_execs"] += 1
        origins = {"byte_inputs": data["files"]["byte_inputs.py"]["origin"],
                   "split_original_Owner": data["files"]["owned_command.py"]["origin"]}
        need(origins["byte_inputs"].endswith("/COMMON_FIXED_BUNDLE.json!byte_inputs.py"),
             "bundle_member_compile_origin")
        sys.addaudithook(audit)
        sys.setprofile(profile)
        check_work()
        owner = namespace["_owner_from_verified_bytes"](
            files["byte_inputs.py"], files["owned_command.py"],
            origins["byte_inputs"], origins["split_original_Owner"], REPORT["owner_import"])
        helper = sys.modules["byte_inputs"]
        need(sys.modules["split_original_Owner"] is owner
             and helper.__file__ == origins["byte_inputs"]
             and owner.__file__ == origins["split_original_Owner"], "registered_module_origins")
        for name in expected:
            REPORT["import_bindings"][name] = (getattr(owner, name) is getattr(helper, name)
                                               and callable(getattr(helper, name))
                                               and getattr(helper, name).__module__ == "byte_inputs")
        need(all(REPORT["import_bindings"].values())
             and REPORT["owner_import"]["imports"] == dict.fromkeys(expected, True),
             "four_actual_import_objects_bound")
        need(REPORT["owner_import"]["compile_attempts"] == 2
             and REPORT["owner_import"]["compile_returns"] == 2
             and REPORT["owner_import"]["exec_attempts"] == 2
             and REPORT["owner_import"]["exec_returns"] == 2, "two_definition_compiles_and_execs")
        need(helper.IO == {"read_bytes": 0, "read_calls": 0, "write_bytes": 0, "write_calls": 0}
             and helper.CLEANUP == [] and not owner._SUBREAPER_LOCK.locked(),
             "definitions_do_not_call_original_IO_or_enter_subreaper")
        need(REPORT["Owner_run_attempts"] == REPORT["original_helper_call_attempts"]
             == REPORT["unexpected_Owner_function_calls"] == 0
             and not REPORT["forbidden_effects"], "no_execution_beyond_module_definitions")
        check_work()
    except BaseException as exc:
        error(exc)
    finally:
        try:
            sys.setprofile(prior_profile)
        except BaseException as exc:
            error(exc, True)
        for name in reversed(NAMES):
            try:
                if not present[name] and name in sys.modules:
                    need(getattr(sys.modules[name], "__file__", None) == origins.get(name),
                         "only_owned_module_cleanup")
                    del sys.modules[name]
                need((name in sys.modules) == present[name]
                     and (not present[name] or sys.modules[name] is prior[name]),
                     "module_registry_restored")
            except BaseException as exc:
                error(exc, True)
        REPORT["elapsed_seconds"] = time.monotonic() - START
        REPORT["complete"] = (REPORT["first_error"] is None
                              and not REPORT["cleanup_errors"]
                              and REPORT["elapsed_seconds"] < 55)
        if REPORT["elapsed_seconds"] >= 55:
            error(RuntimeError("definition_regression_final_deadline"))
        REPORT["control_python"] = {"executable": sys.executable, "version": sys.version}
        output = (json.dumps(REPORT, sort_keys=True, separators=(",", ":"),
                             allow_nan=False) + "\n").encode("utf-8")
        if len(output) > 16384:
            return 2
        if sys.stdout.buffer.write(output) != len(output):
            return 2
        sys.stdout.buffer.flush()
        if time.monotonic() - START >= 55:
            return 2
        return 0 if REPORT["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
