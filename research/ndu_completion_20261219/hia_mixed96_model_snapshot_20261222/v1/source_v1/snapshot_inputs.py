"""Fixed bytes and a fresh copy of the already completed local HIA store."""
from hashlib import sha256
from pathlib import Path
import json
import os
import stat
import sys
import time

ROOT = Path("/home/qian-qi/.cache/ndu-hia-mixed96-model-snapshot-source-282018167c22-v1")
R3 = Path("/home/qian-qi/.cache/ndu-hia-real-model-snapshot-source-282018167c22-v1/revision_03")
OUTPUT = ROOT / "run_v1"
OLD = Path("/home/qian-qi/.cache/ndu-hia-repaired-word-isolated-workflow-282018167c22-v1")
REPAIR = Path("/home/qian-qi/.cache/ndu-hia-evaluate-abi-output-repair-282018167c22-v3")
TREE = REPAIR / "isolated_checkout_v1"
OWNER = Path("/home/qian-qi/.cache/ndu-hia-f64-continuation-owner-282018167c22-v1")
OLD_BINDING = "13e735c811fc548e766881aef3d73993c3f2fb470e49fe0900d2eadbe1666d37"


def need(ok, rule):
    if not ok:
        raise RuntimeError(rule)


def clock(deadline):
    need(time.monotonic() < deadline, "model_copy_absolute_deadline")


def read_pin(path, pin, deadline):
    clock(deadline)
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path, "model_copy_canonical_input")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and before.st_size == pin["bytes"] <= 32 * 1024 ** 2, "model_copy_input_extent")
    with path.open("rb") as stream:
        opened = os.fstat(stream.fileno())
        raw = stream.read(pin["bytes"] + 1)
        after = os.fstat(stream.fileno())
    named = path.lstat()
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    need(all(getattr(before, k) == getattr(opened, k) == getattr(after, k) == getattr(named, k)
             for k in fields) and len(raw) == pin["bytes"]
         and sha256(raw).hexdigest() == pin["sha256"], "model_copy_input_identity:" + str(path))
    clock(deadline)
    return raw


def binding(expected, deadline):
    path = ROOT / "SOURCE_BINDINGS.json"
    raw = path.read_bytes()
    need(len(raw) <= 65536 and sha256(raw).hexdigest() == expected, "model_copy_source_binding")
    value = json.loads(raw)
    need(value["root"] == str(ROOT) and value["schema"] == "ndu.hia.mixed96-model-copy-sources.v1",
         "model_copy_source_schema")
    observed = {str(p) for p in (ROOT / "source_v1").iterdir()}
    expected_set = {p for p in value["files"] if p.startswith(str(ROOT / "source_v1") + "/")}
    need(observed == expected_set, "model_copy_complete_local_sources")
    for p, pin in value["files"].items():
        read_pin(p, pin, deadline)
    return value


def enter(expected, publication_sha, deadline):
    bound = binding(expected, deadline)
    publication_path = ROOT / "PUBLICATION_RECEIPT.json"
    raw = publication_path.read_bytes()
    need(len(raw) <= 65536 and sha256(raw).hexdigest() == publication_sha,
         "actual_model_copy_publication")
    publication = json.loads(raw)
    new = {str(Path(p).relative_to(ROOT)): pin for p, pin in bound["files"].items()
           if ROOT in Path(p).parents}
    need(publication["schema"] == "ndu.hia.mixed96-model-copy-source-publication.v1"
         and publication["source_binding_sha256"] == expected
         and publication["full_content_readback"] is True and publication["files"] == new
         and type(publication["source_commit"]) is str
         and len(publication["source_commit"]) == 40
         and all(c in "0123456789abcdef" for c in publication["source_commit"]),
         "actual_model_copy_source_readback")
    sys.path[:0] = [str(ROOT / "source_v1"), str(R3 / "source_v1"), str(OWNER / "source_v1"),
                   str(OWNER / "references"), str(OLD / "source_v1")]
    from entry_common import start, fixed_json, parent_gate, dependency_files
    old_binding, parent_binding = start(OLD_BINDING, deadline)
    retained = json.loads((ROOT / "RETAINED_CONTEXT.json").read_bytes())
    admission = fixed_json(OLD / "ADMISSION.json", {k: retained["original_admission"][k] for k in ("bytes", "sha256")}, deadline)
    parent = parent_gate(admission, deadline)
    deps = fixed_json(OLD / "dependency_probe_v1/RESULT.json", {k: retained["dependencies"][k] for k in ("bytes", "sha256")}, deadline)
    dependency_files(deps, deadline)
    actual = fixed_json(OLD / "run_v1/RESULT.json", {k: retained["actual_result"][k] for k in ("bytes", "sha256")}, deadline)
    need(actual["passed"] is True and actual["adopted"] is False
         and actual["all_source_and_runtime_pins_unchanged"] is True
         and actual["actual_word_validation"]["word_cases"] == 12
         and actual["actual_word_validation"]["native_measured_calls"] == 24
         and actual["abi_refusals"] == 4, "retained_actual_12_and_4")
    h = retained["actual_control"]
    need(h["exit_code"] == 0 and all(h[k] is True for k in
         ("output_complete", "durable", "terminal_confirmed", "stdout_eof", "stderr_eof")),
         "parent_observed_actual_H")
    manifest = fixed_json(OLD / "run_v1/OUTPUT_MANIFEST.json", {k: retained["output_manifest"][k] for k in ("bytes", "sha256")}, deadline)
    state_pins = {name.removeprefix("state/"): pin for name, pin in manifest["files"].items()
                  if name.startswith("state/")}
    need(len(state_pins) == retained["state_files"] == 104
         and "state.sqlite3" in state_pins, "complete_retained_state_manifest")
    old_state = state_identity(OLD / "run_v1/state", state_pins, deadline)
    return dict(binding=bound, old_binding=old_binding, parent_binding=parent_binding,
                parent=parent, dependencies=deps, retained=retained,
                state_pins=state_pins, old_state=old_state, publication=publication)


def state_identity(root, pins, deadline):
    from byte_inputs import file_identity
    root = Path(root)
    need(root.resolve(strict=True) == root, "canonical_retained_state")
    names = set()
    for directory, dirs, files in os.walk(root, followlinks=False):
        clock(deadline)
        need(not any((Path(directory) / n).is_symlink() for n in dirs), "retained_state_directory_link")
        names.update((Path(directory) / n).relative_to(root).as_posix() for n in files)
    need(names == set(pins), "exact_closed_state_files")
    actual = {name: file_identity(root / name, deadline) for name in sorted(pins)}
    need(actual == pins, "all_closed_state_bytes")
    return actual


def copy_state(context, destination, deadline):
    from byte_inputs import write_new
    destination = Path(destination)
    destination.mkdir(mode=0o700)
    (destination / "artifacts").mkdir(mode=0o700)
    for name, pin in sorted(context["state_pins"].items()):
        need(name == "state.sqlite3" or (name.startswith("artifacts/") and name.count("/") == 1
             and len(name[10:]) == 64 and all(c in "0123456789abcdef" for c in name[10:])),
             "closed_store_relative_name")
        raw = read_pin(OLD / "run_v1/state" / name, pin, deadline)
        write_new(destination / name, raw)
        os.chmod(destination / name, 0o600 if name == "state.sqlite3" else 0o400)
    state_identity(destination, context["state_pins"], deadline)
    need(state_identity(OLD / "run_v1/state", context["state_pins"], deadline)
         == context["old_state"], "original_state_unchanged_after_copy")


def finish_inputs(context, expected, deadline):
    from byte_inputs import tree_identities
    from entry_common import source_after, dependency_files
    binding(expected, deadline)
    source_after(context["old_binding"], context["parent_binding"], deadline)
    dependency_files(context["dependencies"], deadline)
    tree = tree_identities(TREE, context["parent"]["manifest"], deadline)
    need(tree == context["parent"]["before"], "complete_repaired_tree_unchanged")
    need(state_identity(OLD / "run_v1/state", context["state_pins"], deadline)
         == context["old_state"], "original_completed_store_unchanged")
    clock(deadline)
    return {"whole_tree_files": len(tree), "whole_tree_bytes": sum(p["bytes"] for p in tree.values()),
            "whole_tree_identity_sha256": sha256(json.dumps(tree, sort_keys=True,
                separators=(",", ":")).encode()).hexdigest(),
            "source_and_runtime_unchanged": True, "original_state_files_unchanged": 104}
