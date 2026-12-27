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
