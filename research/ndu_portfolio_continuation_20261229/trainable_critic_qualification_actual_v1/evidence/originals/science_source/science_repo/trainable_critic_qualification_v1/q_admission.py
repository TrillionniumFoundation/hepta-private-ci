"""Exact frozen bytes and nominal module origins; no candidate work here."""

import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys
from types import FunctionType, ModuleType

from .q_contract import (
    CORE_MODULES, FIXTURE_NAME, FIXTURE_PATH, QUALIFICATION_MODULES,
    REFERENCE_NAME, REFERENCE_PATH, SOURCE_FILES,
)
from .q_evidence import read_bytes
from .q_wire import require


def _json_pairs(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("DUPLICATE_METADATA_KEY")
        value[key] = item
    return value


def source_path(root, relative):
    path = root
    for part in relative.split("/"):
        if part in ("", ".", ".."):
            raise ValueError("SOURCE_RELATIVE_PATH")
        path = path / part
        if path.is_symlink():
            raise ValueError("SOURCE_SYMLINK")
    require(path.resolve(strict=True).is_relative_to(root), "SOURCE_ESCAPE")
    return path


def identity(path, clock):
    raw = read_bytes(path, clock=clock)
    return raw, {"bytes": len(raw), "lines": len(raw.splitlines()),
                 "sha256": hashlib.sha256(raw).hexdigest(),
                 "git_blob_sha1": hashlib.sha1(
                     b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw
                 ).hexdigest()}


class Admission:
    def __init__(self, root, freeze_path, expected_sha256, clock):
        self.root = Path(root).resolve(strict=True)
        require(self.root.is_dir(), "SOURCE_ROOT_DIRECTORY")
        require(re.fullmatch("[A-Za-z0-9_./-]{1,512}", str(self.root)) is not None,
                "FIXED_SOURCE_ROOT_PATH_DOMAIN")
        require(re.fullmatch("[0-9a-f]{64}", expected_sha256) is not None,
                "SOURCE_FREEZE_PIN")
        self.freeze_path = Path(freeze_path).absolute()
        require(self.freeze_path == self.root / "SOURCE_FREEZE_V1.json",
                "FREEZE_MUST_BE_IN_SOURCE_ROOT")
        require(not self.freeze_path.is_symlink(), "FREEZE_SYMLINK")
        raw, pin = identity(self.freeze_path, clock)
        require(pin["sha256"] == expected_sha256, "SOURCE_FREEZE_IDENTITY")
        parsed = json.loads(raw, object_pairs_hook=_json_pairs)
        require(parsed["schema"] == "hepta.trainable-critic-qualification-freeze.v1",
                "SOURCE_FREEZE_SCHEMA")
        rows = parsed["files"]
        require(type(rows) is list and len(rows) == len(SOURCE_FILES),
                "SOURCE_FREEZE_COUNT")
        require({row["path"] for row in rows} == SOURCE_FILES
                and len({row["path"] for row in rows}) == len(rows),
                "SOURCE_FREEZE_PATH_SET")
        self.rows = tuple(rows)
        self.freeze_identity = pin
        self.modules = {}
        self.module_paths = {}
        self.clock = clock

    def snapshot_sources(self):
        require(sys.dont_write_bytecode is True, "BYTECODE_WRITES_NOT_DISABLED")
        for directory in ("science_repo", "qualification_reference"):
            require(not any((self.root / directory).rglob("*.pyc")),
                    "BYTECODE_CACHE_NOT_ALLOWED")
        rows = []
        for row in self.rows:
            self.clock.check()
            _, actual = identity(source_path(self.root, row["path"]), self.clock)
            require(all(actual[key] == row[key] for key in actual),
                    "SOURCE_FILE_IDENTITY:" + row["path"])
            rows.append({"path": row["path"], **actual})
        _, now = identity(self.freeze_path, self.clock)
        require(now == self.freeze_identity, "FREEZE_CHANGED")
        return {"freeze": self.freeze_identity, "files": rows}

    def _remember_module(self, name, module, relative):
        require(name not in self.modules, "MODULE_ALREADY_REGISTERED")
        self.modules[name] = module
        self.module_paths[name] = relative

    def own_modules(self):
        for short in QUALIFICATION_MODULES:
            name = ("trainable_critic_qualification_v1" if short == "__init__"
                    else "trainable_critic_qualification_v1." + short)
            module = sys.modules.get(name)
            require(type(module) is ModuleType, "QUALIFICATION_MODULE_MISSING:" + name)
            self._remember_module(
                name, module, "science_repo/trainable_critic_qualification_v1/" + short + ".py")

    def _load(self, name, relative, package=False):
        self.clock.check()
        require(name not in sys.modules, "PREEXISTING_FIXED_MODULE:" + name)
        path = source_path(self.root, relative)
        kwargs = {"submodule_search_locations": [str(path.parent)]} if package else {}
        spec = importlib.util.spec_from_file_location(name, path, **kwargs)
        require(spec is not None and spec.loader is not None, "MODULE_SPEC")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        self.clock.check()
        return module

    def load_core_and_fixtures(self):
        require(not any(name == "joint_mass_trainable_critic_v1"
                        or name.startswith("joint_mass_trainable_critic_v1.")
                        for name in sys.modules), "PREEXISTING_CANDIDATE_PACKAGE")
        self.reference_absent()
        api = self._load("joint_mass_trainable_critic_v1",
                         CORE_MODULES["joint_mass_trainable_critic_v1"], package=True)
        for name, relative in CORE_MODULES.items():
            module = sys.modules.get(name)
            require(type(module) is ModuleType, "CORE_MODULE_MISSING")
            self._remember_module(name, module, relative)
        contract = sys.modules["joint_mass_trainable_critic_v1.contract"]
        core = sys.modules["joint_mass_trainable_critic_v1.core"]
        work = sys.modules["joint_mass_trainable_critic_v1.work"]
        for name in ("JointDirection", "BranchResult", "SensitivityResult"):
            require(getattr(api, name) is getattr(contract, name), "NOMINAL_CONTRACT_ALIAS")
        for name in ("WorkSnapshot", "SensitivityError", "SensitivityDeadline"):
            require(getattr(api, name) is getattr(work, name), "NOMINAL_WORK_ALIAS")
        require(api.directional_moments is core.directional_moments, "CORE_ALIAS")
        fixtures = self._load(FIXTURE_NAME, FIXTURE_PATH)
        self._remember_module(FIXTURE_NAME, fixtures, FIXTURE_PATH)
        self.snapshot_modules()
        return api, fixtures

    def reference_absent(self):
        require(REFERENCE_NAME not in sys.modules
                and "qualification_reference.polynomial_reference" not in sys.modules,
                "REFERENCE_IMPORTED_BEFORE_SEAL")

    def load_reference(self, evidence, seal_rows):
        self.clock.check()
        evidence.verify(seal_rows, self.clock)
        self.reference_absent()
        module = self._load(REFERENCE_NAME, REFERENCE_PATH)
        self._remember_module(REFERENCE_NAME, module, REFERENCE_PATH)
        self.snapshot_modules()
        return module

    def snapshot_modules(self):
        rows = []
        for name, module in self.modules.items():
            self.clock.check()
            path = source_path(self.root, self.module_paths[name])
            require(sys.modules.get(name) is module, "MODULE_OBJECT_CHANGED")
            require(Path(module.__file__).resolve(strict=True) == path,
                    "MODULE_FILE_ORIGIN")
            require(module.__spec__ is not None
                    and Path(module.__spec__.origin).resolve(strict=True) == path,
                    "MODULE_SPEC_ORIGIN")
            if hasattr(module, "__path__"):
                require(tuple(Path(p).resolve(strict=True) for p in module.__path__)
                        == (path.parent,), "MODULE_PACKAGE_PATH")
            local_functions = []
            for key, function in vars(module).items():
                if type(function) is FunctionType and function.__module__ == name:
                    require(Path(function.__code__.co_filename).resolve(strict=True) == path,
                            "FUNCTION_CODE_ORIGIN")
                    local_functions.append(key)
            _, pin = identity(path, self.clock)
            rows.append({"module": name, "path": self.module_paths[name], **pin,
                         "local_functions": sorted(local_functions)})
        return rows
