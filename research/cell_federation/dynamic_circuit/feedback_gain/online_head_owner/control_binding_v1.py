"""Static closure and actual loaded Python source checks; no model work."""
import hashlib
import json
from pathlib import Path
import sys

MAX_SOURCE_BYTES = 67108864


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def record(path, maximum=MAX_SOURCE_BYTES):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), "regular_frozen_input:"+str(path))
    before = path.stat()
    require(0 <= before.st_size <= maximum, "bounded_frozen_input")
    with path.open("rb") as handle:
        raw = handle.read(maximum+1)
    after = path.stat()
    key = lambda row:(row.st_dev, row.st_ino, row.st_size, row.st_mtime_ns, row.st_ctime_ns)
    require(len(raw) <= maximum and len(raw) == after.st_size
            and key(before) == key(after), "stable_frozen_input:"+str(path))
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def manifest(path, expected):
    path = Path(path)
    binding = record(path, 1048576)
    require(binding["sha256"] == expected, "frozen_control_manifest")
    raw = path.read_bytes()
    require(len(raw) == binding["bytes"] and hashlib.sha256(raw).hexdigest() == expected,
            "manifest_changed_on_parse_read")
    value = json.loads(raw)
    require(value["schema"] == "hepta.editable-feedback.control-sources.v1"
            and value["optimize"] == 0 and value["registered_controls"] == ["W01", "W02", "W03"]
            and value["unknown_dynamic_imports"] == [], "finite_control_source_scope")
    require(len(value["bound_files"]) <= 1024
            and len({row["path"] for row in value["bound_files"]}) == len(value["bound_files"]),
            "unique_bounded_closure")
    return value


def frozen(value):
    require(sys.flags.optimize == 0, "nonoptimized_controls_required")
    actual, errors = [], []
    for row in value["bound_files"]:
        try:
            found = record(row["path"])
            actual.append(found)
            if found != {key:row[key] for key in ("path", "bytes", "sha256")}:
                errors.append(dict(path=row["path"], reason="input_bytes_changed"))
        except BaseException as exc:
            actual.append(dict(path=row["path"], error_type=type(exc).__name__, error=str(exc)))
            errors.append(dict(path=row["path"], reason="input_unreadable"))
    return dict(records=actual, errors=errors, unchanged=not errors)


def loaded(value):
    repository, risk = Path(value["repository"]), Path(value["risk_source_directory"])
    known = {row["path"]:row for row in value["bound_files"]}
    result = []
    for name, module in tuple(sys.modules.items()):
        require(name != "torch" and not name.startswith("torch.")
                and not name.startswith("tools.hcsn.direct_stem_20261227.upstream"),
                "forbidden_unregistered_model_import")
        source = getattr(module, "__file__", None)
        if source is None:
            continue
        path = Path(source).absolute()
        if not (path.is_relative_to(repository) or path.is_relative_to(risk)):
            continue
        require(path.suffix == ".py" and str(path) in known, "loaded_project_module_not_frozen:"+name)
        found = record(path)
        require(found == {key:known[str(path)][key] for key in ("path", "bytes", "sha256")},
                "actual_loaded_source_bytes_changed:"+name)
        result.append(dict(module=name, **found))
    return sorted(result, key=lambda row:(row["path"], row["module"]))
