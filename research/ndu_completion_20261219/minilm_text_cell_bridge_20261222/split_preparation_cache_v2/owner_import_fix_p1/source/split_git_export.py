"""One optional local Git object extraction using the unchanged original process Owner."""
from pathlib import Path
from types import ModuleType
import os
import stat
import sys
from split_prepare_io import ROOT, SOURCE, OWNER_PIN, need, pin, stamp, complete_H
from split_materials import MATERIAL_PIN


COMMON_FIXED_BUNDLE_PIN = {"bytes": 2288240, "sha256":
    "7c37e3eb11ada95e56aa3f0a298cb15dff747549bafc8ddc61e229d2696b52fd"}
OWNER_HELPER_PIN = {"bytes": 9429, "sha256":
    "872986ecef8101845f2f89c5addfe64ad6cba5e8be9e1b4974a20c6b96b471f6"}
OWNER_HELPERS = ("check_time", "require", "write_json", "write_new")


def _owner_from_verified_bytes(helper_raw, owner_raw, helper_origin, owner_origin, record):
    need("byte_inputs" not in sys.modules and "split_original_Owner" not in sys.modules,
         "fresh_original_Owner_module_names")
    need(type(helper_raw) is bytes and pin(helper_raw) == OWNER_HELPER_PIN
         and type(owner_raw) is bytes and pin(owner_raw) == OWNER_PIN,
         "exact_original_Owner_and_helper_bytes")
    record.update(helper_origin=helper_origin, owner_origin=owner_origin,
                  helper_pin=pin(helper_raw), owner_pin=pin(owner_raw),
                  compile_attempts=0, compile_returns=0, exec_attempts=0, exec_returns=0,
                  helper_registered=False, owner_registered=False, imports={})
    record["compile_attempts"] += 1
    helper_code = compile(helper_raw, helper_origin, "exec", dont_inherit=True, optimize=0)
    record["compile_returns"] += 1
    record["compile_attempts"] += 1
    owner_code = compile(owner_raw, owner_origin, "exec", dont_inherit=True, optimize=0)
    record["compile_returns"] += 1
    helper = ModuleType("byte_inputs")
    helper.__file__, helper.__package__ = helper_origin, ""
    sys.modules["byte_inputs"] = helper
    record["helper_registered"] = True
    record["exec_attempts"] += 1
    exec(helper_code, helper.__dict__)
    record["exec_returns"] += 1
    owner = ModuleType("split_original_Owner")
    owner.__file__, owner.__package__ = owner_origin, ""
    sys.modules["split_original_Owner"] = owner
    record["owner_registered"] = True
    record["exec_attempts"] += 1
    exec(owner_code, owner.__dict__)
    record["exec_returns"] += 1
    need(sys.modules["byte_inputs"] is helper and sys.modules["split_original_Owner"] is owner,
         "original_Owner_module_identity_retained")
    for name in OWNER_HELPERS:
        record["imports"][name] = (getattr(owner, name, None) is getattr(helper, name, None)
                                   and callable(getattr(helper, name, None)))
    need(all(record["imports"].values()), "four_original_Owner_import_bindings")
    return owner


class Disk:
    def __init__(self, io):
        self.io, self.samples = io, []
        self.last_completed_ns = None
        self.last_completed_source = None
        self.free_attempted = 0

    def check_free(self, deadline=None, reason=None, force=False):
        self.free_attempted += 1
        return self.io.free()

    def sample(self, root, deadline=None, strict=False):
        need(Path(root) == ROOT, "fixed_preparation_disk_root")
        import time
        todo, entries, total = [ROOT], 0, 0
        while todo:
            self.io.check()
            directory = todo.pop()
            with os.scandir(directory) as scan:
                for item in scan:
                    entries += 1
                    need(entries <= 25000, "bounded_preparation_root_inventory")
                    s = self.io.meta(item.path)
                    if stat.S_ISDIR(s.st_mode):
                        todo.append(Path(item.path))
                    elif stat.S_ISREG(s.st_mode) or stat.S_ISLNK(s.st_mode):
                        total += s.st_size
                    else:
                        raise RuntimeError("no_special_preparation_member")
        need(total <= 12 << 30, "original_owned_root_12GiB")
        self.samples.append({"bytes": total, "entries": entries})
        need(len(self.samples) <= 128, "preparation_disk_scan_cap")
        self.last_completed_ns = time.monotonic_ns()
        self.last_completed_source = "split_git_export_original_Owner"
        return total

    def report(self):
        return {"samples": [dict(x) for x in self.samples],
                "fixed_root": str(ROOT), "physical_IO_measured": False}


def runtime(io, expected, record):
    need(expected["schema"] == "hepta.minilm.desktop-owner7-runtime.v1"
         and type(expected["files"]) is dict and len(expected["files"]) == 15,
         "actual_fifteen_Owner_objects")
    for path, wanted in expected["files"].items():
        need(type(path) is str and path.startswith("/") and ".." not in Path(path).parts,
             "absolute_observed_runtime_object")
        row, _ = io.read(path, 32 << 20)
        need(row["pin"] == wanted, "actual_current_Owner_runtime_pin")
        record[path] = row


def compiler(io, expected, plan, record):
    need(expected["schema"] == "ndu.owner.compiler-profile.v1"
         and len(expected["rows"]) == 97 and len(expected["objects"]) <= 97
         and expected["snapshot_executes_compiler"] is False, "complete_current_compiler_profile")
    need(set(expected["rows"]) == set(plan["files"]) and len(plan["manifests"]) == 5
         and len(plan["fixed"]) == 7, "actual_original_97_5_7_profile")
    for item in plan["manifests"] + plan["fixed"]:
        row, _ = io.read(item["path"], 512 << 20)
        need(row["pin"] == item["pin"], "actual_fixed_tool_or_manifest_pin")
        record["fixed"][item["path"]] = row
    for path, wanted in expected["objects"].items():
        row, _ = io.read(path, 1 << 30, allow_multiple_links=True)
        need(row == wanted, "fresh_observed_compiler_object")
        record["objects"][path] = row
    for path, wanted in expected["rows"].items():
        p = Path(path)
        observed = {"resolved": str(p.resolve(strict=True)),
                    "link_target": os.readlink(p) if p.is_symlink() else None,
                    "metadata": stamp(io.meta(p))}
        need(observed == wanted and observed["resolved"] in expected["objects"],
             "fresh_observed_compiler_alias")
        record["rows"][path] = observed
    need(sum(x["pin"]["bytes"] for x in record["objects"].values()) == expected["bytes"],
         "same_compiler_profile_total")


def export(io, materials, cfg, record):
    need(cfg["host"] == "desktop" and sys.executable == "/usr/bin/python3.12",
         "desktop_local_object_stage")
    selected = cfg["git"]
    need(type(selected) is dict and set(selected) == {
        "directory", "observation_H", "compiler_profile_pin", "owner_runtime_pin", "tool_plan_pin"},
        "one_explicit_existing_Git_and_profiles")
    complete_H(selected["observation_H"])
    gitdir = Path(selected["directory"])
    need(gitdir.is_absolute() and gitdir.resolve(strict=True) == gitdir
         and gitdir.is_dir() and ".." not in gitdir.parts
         and not gitdir.is_relative_to(ROOT), "Root_selected_existing_local_git_directory")
    prof_path = ROOT / "prepare_inputs_v1/COMPILER_PROFILE.desktop.actual.json"
    rt_path = ROOT / "prepare_inputs_v1/OWNER_RUNTIME.desktop.json"
    plan_path = ROOT / "prepare_inputs_v1/TOOL_PLAN.desktop.json"
    prof, prof_row, _ = io.json(prof_path, selected["compiler_profile_pin"], 1 << 20)
    rt, rt_row, _ = io.json(rt_path, selected["owner_runtime_pin"], 65536)
    plan, plan_row, _ = io.json(plan_path, selected["tool_plan_pin"], 65536)
    for label, path, row in (("Git_compiler_profile", prof_path, prof_row),
                             ("Git_owner_runtime", rt_path, rt_row),
                             ("Git_tool_plan", plan_path, plan_row)):
        materials.inputs[label] = {"path": str(path), **row}
    record["runtime_before"], record["runtime_after"] = {}, {}
    record["compiler_before"] = {"rows": {}, "objects": {}, "fixed": {}}
    record["compiler_after"] = {"rows": {}, "objects": {}, "fixed": {}}
    runtime(io, rt, record["runtime_before"])
    compiler(io, prof, plan, record["compiler_before"])
    need("/usr/bin/git" in record["compiler_before"]["fixed"],
         "actual_fixed_git_binary")
    bundle_path = SOURCE / "COMMON_FIXED_BUNDLE.json"
    bundle, bundle_row, _ = io.json(bundle_path, COMMON_FIXED_BUNDLE_PIN, 4 << 20)
    materials.inputs["Git_owner_helper_bundle"] = {"path": str(bundle_path), **bundle_row}
    need(bundle["schema"] == "hepta.minilm.split-common-fixed-bundle.v1"
         and bundle["count"] == 21 and bundle["bytes"] == 2129306,
         "fixed_original_Owner_helper_container")
    member = bundle["files"]["byte_inputs.py"]
    need(member["encoding"] == "utf-8" and type(member["content"]) is str
         and member["pin"] == OWNER_HELPER_PIN, "exact_original_Owner_helper_member")
    helper_raw = member["content"].encode("utf-8", "strict")
    need(pin(helper_raw) == OWNER_HELPER_PIN, "whole_original_Owner_helper_content")
    owner_row, owner_raw = io.read(SOURCE / "owned_command.py", OWNER_PIN["bytes"], keep=True)
    need(owner_row["pin"] == OWNER_PIN, "unchanged_original_Owner7")
    record["owner_import"] = {"helper_container": {"path": str(bundle_path), **bundle_row}}
    owner = _owner_from_verified_bytes(
        helper_raw, owner_raw, str(bundle_path) + "!byte_inputs.py",
        str(SOURCE / "owned_command.py"), record["owner_import"])
    output = ROOT / "git_export_v1"
    io.new_dir(output)
    io.new_dir(output / "commands")
    original = [s for s in materials.files if s["path"].startswith("checkout_v1/")]
    need(len(original) == 10505, "all_fixed_source_blob_requests")
    data = "".join(s["git_blob"] + "\n" for s in original).encode("ascii")
    need(len(data) == 430705, "fixed_cat_file_stdin_bytes")
    command = ["/usr/bin/git", "--no-pager", "--no-replace-objects", "--no-lazy-fetch",
               "--git-dir=" + str(gitdir),
               "-c", "credential.helper=", "-c", "core.fsmonitor=false",
               "cat-file", "--batch"]
    env = {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C",
           "GIT_NO_LAZY_FETCH": "1", "GIT_OPTIONAL_LOCKS": "0",
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_SYSTEM": "/dev/null",
           "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_TERMINAL_PROMPT": "0",
           "GIT_NO_REPLACE_OBJECTS": "1", "GIT_ATTR_NOSYSTEM": "1",
           "GIT_TRACE": "0", "GIT_TRACE_PACKET": "0", "GIT_CURL_VERBOSE": "0"}
    disk = Disk(io)
    disk.check_free(force=True)
    io.external_write_upper = (128 << 20) + (8 << 20) + len(data) + (2 << 20)
    need(io.write_bytes + io.external_write_upper <= io.write_cap, "one_Owner_total_write_reservation")
    record["Owner_calls"] = 1
    answer = owner.run(command, str(ROOT), env, output / "commands", "cat_file", io.work,
                       128 << 20, stdin=data, disk_root=ROOT, disk_limit=12 << 30,
                       stderr_limit=8 << 20, disk_measure=disk)
    receipt, row, raw = io.json(output / "commands/cat_file.receipt.json", cap=1 << 20)
    need(receipt == answer["receipt"] and receipt["passed"] is True
         and receipt["first_error"] is None and receipt["cleanup_error"] is None
         and receipt["wait_returned"] and receipt["waitpid_ECHILD"]
         and receipt["process_group_absent"] and all(receipt["eof"].values()),
         "original_Git_Owner_complete")
    stdout, _ = io.read(output / "commands/cat_file.stdout.bin", 128 << 20)
    need(stdout["pin"] == {"bytes": receipt["observed_bytes"]["stdout"],
                          "sha256": receipt["observed_sha256"]["stdout"]},
         "whole_original_Git_stdout")
    record.update(schema="hepta.minilm.split-git-export.v1", stdout=stdout,
                  Owner_complete=True, git_blob_requests=10505, material_pin=MATERIAL_PIN,
                  original_receipt=row, no_network=True, no_checkout_mutation=True)
    runtime(io, rt, record["runtime_after"])
    compiler(io, prof, plan, record["compiler_after"])
    need(record["runtime_before"] == record["runtime_after"]
         and record["compiler_before"] == record["compiler_after"], "actual_Git_inputs_unchanged")
    need(io.read(SOURCE / "owned_command.py", OWNER_PIN["bytes"])[0] == owner_row,
         "same_original_Owner_source_after")
    # Owner writes are separately budgeted at their retained caps; they are not IO.put calls.
    record["Owner_write_upper_bytes"] = (128 << 20) + (8 << 20) + len(data) + (2 << 20)
    record["Owner_observed_retained_bytes"] = sum(receipt["retained_log_bytes"].values()) + len(data)
