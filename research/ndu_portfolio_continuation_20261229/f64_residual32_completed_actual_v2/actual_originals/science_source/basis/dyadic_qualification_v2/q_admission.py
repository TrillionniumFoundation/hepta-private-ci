"""Source, module and process admission; no quantizer or reference invocation."""
import json
import os
from pathlib import Path
import resource
import sys
from .q_contract import ADDRESS_SPACE, CORE_FREEZE_SHA, FILE_LIMIT, FREEZE_SCHEMA, META_NAMES
from .q_io import identity, read_bytes, require

CORE_PREFIXES = ("dyadic_endpoint_v1", "joint_mass_trainable_critic_v1")
CHECKERS = ("q_checker", "q_decode", "q_semantics", "q_anchors")
PACKAGE = "dyadic_endpoint_qualification_v2"
FIXTURE_NAME = "dyadic_fixed_fixtures_v2"


def checker_absent():
    return not any(PACKAGE + "." + name in sys.modules for name in CHECKERS)


def exact_source_names(root):
    paths = list(root.rglob("*"))
    require(len(paths) <= 768, "SOURCE_TREE_COUNT")
    require(all(not p.is_symlink() for p in paths), "SOURCE_SYMLINK")
    return {p.relative_to(root).as_posix() for p in paths if not p.is_dir()}


def source_snapshot(root, freeze, checkpoint):
    names = sorted({row["relative_path"] for row in freeze["payload"]} | META_NAMES)
    require(len(names) <= 512, "SOURCE_FILE_COUNT")
    rows, total = [], 0
    for name in names:
        checkpoint()
        rel = Path(name)
        require(not rel.is_absolute() and ".." not in rel.parts, "SOURCE_RELATIVE_PATH")
        pin = identity(root / rel)
        total += pin["bytes"]
        require(total <= 16 * 1024 * 1024, "SOURCE_TOTAL_BYTES")
        rows.append({"path": name, **pin})
    require(exact_source_names(root) == set(names), "SOURCE_EXACT_FILE_SET")
    return rows


def source_admission(root, freeze_path, expected_sha, checkpoint):
    require(root.is_absolute() and root.resolve() == root, "SOURCE_ROOT_CANONICAL")
    require(freeze_path == root / "SOURCE_FREEZE_V2.json", "SOURCE_FREEZE_PATH")
    require(type(expected_sha) is str and len(expected_sha) == 64
            and all(x in "0123456789abcdef" for x in expected_sha), "SOURCE_FREEZE_SHA_FORMAT")
    require(identity(freeze_path)["sha256"] == expected_sha, "SOURCE_FREEZE_SHA")
    value = json.loads(read_bytes(freeze_path))
    require(value["schema"] == FREEZE_SCHEMA, "SOURCE_FREEZE_SCHEMA")
    names = [row["relative_path"] for row in value["payload"]]
    require(names == sorted(set(names)) and len(names) <= 508, "SOURCE_PAYLOAD_ORDER")
    rows = source_snapshot(root, value, checkpoint)
    actual = {r["path"]: r for r in rows}
    for row in value["payload"]:
        checkpoint()
        require(all(actual[row["relative_path"]][k] == row[k] for k in ("bytes", "sha256")),
                "SOURCE_PAYLOAD_IDENTITY")
    require(identity(root / "core/SOURCE_FREEZE_V3.json")["sha256"] == CORE_FREEZE_SHA,
            "CORE_SOURCE_FREEZE_PIN")
    require(not any(n == p or n.startswith(p + ".") for n in sys.modules for p in CORE_PREFIXES),
            "CORE_ALREADY_LOADED_BEFORE_SOURCE_ADMISSION")
    require(checker_absent(), "CHECKER_ALREADY_LOADED_BEFORE_SEAL")
    return value, rows


def configure_resources():
    require(sys.platform.startswith("linux") and sys.version_info[:2] == (3, 12),
            "LINUX_PYTHON_3_12_REQUIRED")
    require(sys.dont_write_bytecode is True, "PYTHON_B_REQUIRED")
    prior = sorted(os.sched_getaffinity(0))
    require(bool(prior), "CPU_AFFINITY_NONEMPTY")
    os.sched_setaffinity(0, {prior[0]})
    resource.setrlimit(resource.RLIMIT_AS, (ADDRESS_SPACE, ADDRESS_SPACE))
    resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_LIMIT, FILE_LIMIT))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    row = resource_snapshot()
    row["affinity_before_entry"] = prior
    require(len(row["affinity"]) == 1 and row["rlimit_as"] == [ADDRESS_SPACE, ADDRESS_SPACE]
            and row["rlimit_fsize"] == [FILE_LIMIT, FILE_LIMIT], "RESOURCE_LIMITS")
    return row


def resource_snapshot():
    usage = resource.getrusage(resource.RUSAGE_SELF)
    return {"python": sys.version, "executable": sys.executable, "pid": os.getpid(),
            "affinity": sorted(os.sched_getaffinity(0)),
            "rlimit_as": list(resource.getrlimit(resource.RLIMIT_AS)),
            "rlimit_fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            "maxrss_native_units": usage.ru_maxrss, "self_user_seconds_repr": repr(usage.ru_utime),
            "self_system_seconds_repr": repr(usage.ru_stime), "aggregate_memory_verified": False,
            "host_work": None, "physical_calibration": None}


def module_bindings(root, freeze, include_checker):
    expected = {}
    for row in freeze["payload"]:
        rel = row["relative_path"]
        for prefix in ("core/science_repo/", "science_repo/"):
            if rel.startswith(prefix) and rel.endswith(".py"):
                name = rel[len(prefix):-3].replace("/", ".").removesuffix(".__init__")
                require(name not in expected, "DUPLICATE_MODULE_SOURCE")
                expected[name] = (root / rel, row)
        if rel == "core/fixtures/fixed_cases.py":
            expected[FIXTURE_NAME] = (root / rel, row)
    require(include_checker or checker_absent(), "PRESEAL_CHECKER_IMPORT")
    rows = []
    for name in sorted(sys.modules):
        if not (name == FIXTURE_NAME or name.startswith(CORE_PREFIXES + (PACKAGE,))):
            continue
        require(name in expected, "UNDECLARED_LOCAL_MODULE:" + name)
        path, pin = expected[name]
        module = sys.modules[name]
        require(Path(module.__file__).resolve() == path and module.__spec__ is not None
                and Path(module.__spec__.origin).resolve() == path, "MODULE_ORIGIN:" + name)
        require(identity(path) == {k: pin[k] for k in ("bytes", "sha256")}, "MODULE_BYTES")
        functions = []
        for key, value in vars(module).items():
            if getattr(value, "__module__", None) == name and hasattr(value, "__code__"):
                require(Path(value.__code__.co_filename).resolve() == path, "FUNCTION_CODE_FILE")
                functions.append(key)
        rows.append({"module": name, "path": path.relative_to(root).as_posix(),
                     "sha256": pin["sha256"], "function_code_files_checked": sorted(functions)})
    required = set(CORE_PREFIXES) | {p + ".contract" for p in CORE_PREFIXES}
    required |= {"dyadic_endpoint_v1.quantizer", "dyadic_endpoint_v1.bounded",
                 "dyadic_endpoint_v1.wire", "joint_mass_trainable_critic_v1.core",
                 "joint_mass_trainable_critic_v1.work", FIXTURE_NAME}
    if include_checker:
        required |= {PACKAGE + "." + name for name in CHECKERS}
    require(required <= {r["module"] for r in rows}, "REQUIRED_IMPORTED_MODULES")
    return rows
