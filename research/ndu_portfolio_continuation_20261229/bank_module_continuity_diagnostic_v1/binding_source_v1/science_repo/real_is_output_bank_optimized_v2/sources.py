"""First/final full reads; a versioned middle two-module observation."""
from pathlib import Path
import sys

from .common import canonical, digest, read_file
from .contract import need
from .source_pins import PINS
from .continuity import regular_version, symbols, loaded_names, assert_continuity, MAX_SYMBOLS

OWN_FILES = (
    "__init__.py", "contract.py", "common.py", "source_pins.py", "sources.py",
    "private_inputs.py", "registry.py", "model_words.py", "evidence.py",
    "owner_query.py", "owner_validate.py", "owner_readback.py", "controller.py",
    "input_profile.py", "continuity.py", "lifecycle_guard.py")
OWN_TOTAL_CAP = 131072
REQUIRED = (
    "durable_state_v1.budget_types", "durable_state_v1.durable_owner",
    "durable_state_v1.shared_budget", "joint_state_v1.joint_owner",
    "joint_real_forward_v1.joint_bridge", "durable_real_forward_v1.durable_bridge",
    "owner_bridge", "state_codec", "real_adapters", "model_store",
    "h36_p256_fixed_family_v1.inherited_work",
    "h36_is_quality_replay_v1.quality_contract")
MODEL_MODULES = ("text_models", "image_models", "speech_models",
                 "natural_text_frozen_hcsn.config", "natural_text_frozen_hcsn.model")
ADDED_PINS = frozenset(MODEL_MODULES[-2:])


def _entries(m, require_models, previous):
    root = Path(__file__).resolve().parent
    required = REQUIRED + (MODEL_MODULES if require_models else ())
    need(all(name in sys.modules for name in required), "BANK_SOURCE_MODULES")
    if previous is not None:
        assert_continuity(previous)
    own, inherited, files, total, seen_symbols = [], [], {}, 0, 0
    for name in OWN_FILES:
        path = str(root/name)
        version = regular_version(path)
        module_name = __package__ if name == "__init__.py" else __package__+"."+name[:-3]
        module = sys.modules.get(module_name)
        need(module is not None and getattr(module, "__file__", None) == path,
             "ALL_NEW_OWN_MODULES_ALREADY_LOADED")
        found = symbols(module)
        seen_symbols += len(found)
        total += version[2]
        need(seen_symbols <= MAX_SYMBOLS and total <= OWN_TOTAL_CAP, "OWN_SOURCE_TOTAL")
        files["own:"+name] = dict(path=path, version=version, module=module, symbols=found)
        own.append((name, path, version[2]))
    for name, (size, sha) in sorted(PINS.items()):
        module = sys.modules.get(name)
        if module is None:
            continue
        path = getattr(module, "__file__", None)
        need(type(path) is str, "LOADED_MODULE_SOURCE_PATH")
        version = regular_version(path)
        need(version[2] == size, "EXACT_INHERITED_SOURCE_LENGTH")
        found = symbols(module)
        seen_symbols += len(found)
        need(seen_symbols <= MAX_SYMBOLS, "COMPLETE_SOURCE_SYMBOL_CAP")
        files[name] = dict(path=path, version=version, module=module, symbols=found)
        inherited.append((name, path, size, sha))
    return own, inherited, dict(files=files, loaded_names=loaded_names())


def sources(expected_generation, m, require_models=False):
    previous = m.trace.get("_source_snapshot")
    own_inputs, inherited_inputs, snapshot = m.step("source_manifest", 65536,
        lambda: _entries(m, require_models, previous))
    own, inherited = [], []
    for name, path, size in own_inputs:
        raw = read_file(path, size, m, "source", expected_bytes=size)
        need(m.trace["pending_file"]["file_identity"]
             == snapshot["files"]["own:"+name]["version"], "SAME_OWN_SOURCE_OPEN")
        own.append(dict(path=name, bytes=size, sha256=m.trace["pending_file"]["sha256"]))
    for name, path, size, sha in inherited_inputs:
        read_file(path, size, m, "source", sha, size)
        need(m.trace["pending_file"]["file_identity"]
             == snapshot["files"][name]["version"], "SAME_INHERITED_SOURCE_OPEN")
        inherited.append(dict(module=name, bytes=size, sha256=sha))
    def seal():
        generation = digest(canonical(own))
        need(generation == expected_generation, "BANK_SOURCE_GENERATION")
        row = dict(generation=generation, own=own, inherited=inherited,
                   observation="complete source read")
        m.trace["source_passes"].append(row)
        m.trace["_source_snapshot"], m.trace["_source_public"] = snapshot, row
        return row
    return m.step("source_manifest", 32768, seal)


def middle_sources(expected_generation, m):
    previous, first = m.trace.get("_source_snapshot"), m.trace.get("_source_public")
    def check():
        need(previous is not None and first is not None
             and first["generation"] == expected_generation
             and len(m.trace["source_passes"]) == 1, "FIRST_FULL_SOURCE_REQUIRED")
        current = assert_continuity(previous, allow_new=True, meter=m)
        present = {name for name in PINS if name in sys.modules}
        old = {row["module"] for row in first["inherited"]}
        need(present-old == ADDED_PINS and old <= present, "EXACT_TWO_NEW_PINNED_MODULES")
        need(all(name in sys.modules for name in REQUIRED+MODEL_MODULES),
             "COMPLETE_MODEL_MODULES")
        entries = []
        for name in sorted(ADDED_PINS):
            module, (size, sha) = sys.modules[name], PINS[name]
            path = getattr(module, "__file__", None)
            need(type(path) is str and regular_version(path)[2] == size,
                 "NEW_PINNED_MODULE_PATH_LENGTH")
            entries.append((name, module, path, size, sha, regular_version(path), symbols(module)))
        return current, entries
    current, entries = m.step("source_manifest", 65536, check)
    inherited, files = list(first["inherited"]), dict(previous["files"])
    for name, module, path, size, sha, version, names in entries:
        read_file(path, size, m, "source", sha, size)
        need(m.trace["pending_file"]["file_identity"] == version, "SAME_NEW_SOURCE_OPEN")
        files[name] = dict(path=path, version=version, module=module, symbols=names)
        inherited.append(dict(module=name, bytes=size, sha256=sha))
    def seal():
        need(sum(len(row["symbols"]) for row in files.values()) <= MAX_SYMBOLS,
             "COMPLETE_SOURCE_SYMBOL_CAP")
        row = dict(generation=expected_generation, own=first["own"],
            inherited=sorted(inherited, key=lambda r:r["module"]),
            observation="same first full versions plus exact two newly loaded modules")
        m.trace["source_passes"].append(row)
        m.trace["_source_snapshot"] = dict(files=files, loaded_names=current)
        m.trace["_source_public"] = row
        return row
    return m.step("source_manifest", 32768, seal)
