"""Finite file/module continuity, not an installation attestation."""
import os
from pathlib import Path
import stat
import sys
import threading
import types

from .contract import need

ATTRS = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
NEW_MODULES = frozenset(("natural_text_frozen_hcsn",
    "natural_text_frozen_hcsn.config", "natural_text_frozen_hcsn.model"))
MAX_SYMBOLS = 8192


def regular_version(path):
    value = Path(path)
    need(value.is_absolute() and value.resolve(strict=True) == value,
         "CANONICAL_SOURCE_PATH")
    state = os.stat(value, follow_symlinks=False)
    need(stat.S_ISREG(state.st_mode) and 0 < state.st_size <= 65536,
         "REGULAR_FINITE_SOURCE")
    return tuple(getattr(state, key) for key in ATTRS)


def symbols(module):
    rows = []
    namespace = vars(module)
    need(len(namespace) <= 512, "SOURCE_NAMESPACE_CAP")
    for name, value in sorted(namespace.items()):
        need(len(rows) < MAX_SYMBOLS, "SOURCE_SYMBOL_CAP")
        if isinstance(value, types.FunctionType):
            rows.append((name, value, value.__code__))
        elif isinstance(value, type):
            rows.append((name, value, None))
            if value.__module__ != module.__name__:
                continue
            fields = vars(value)
            need(len(fields) <= 256, "SOURCE_CLASS_FIELD_CAP")
            for key, item in sorted(fields.items()):
                if isinstance(item, (staticmethod, classmethod)):
                    item = item.__func__
                if isinstance(item, types.FunctionType):
                    rows.append((name+"."+key, item, item.__code__))
                else:
                    rows.append((name+"."+key, None, None))
        elif isinstance(value, types.ModuleType):
            rows.append((name, value, None))
        else:
            rows.append((name, None, None))
    need(len(rows) <= MAX_SYMBOLS, "SOURCE_SYMBOL_CAP")
    return tuple(rows)


def loaded_names():
    need(threading.active_count() == 1 and len(sys.modules) <= 8192,
         "SINGLE_PYTHON_THREAD_FROZEN_MODULE_PROFILE")
    names = frozenset(sys.modules)
    need(all(type(x) is str and len(x) <= 512 for x in names), "MODULE_NAME_CAP")
    return names


def assert_continuity(snapshot, allow_new=False, *, meter=None):
    current = loaded_names()
    previous = snapshot["loaded_names"]
    try:
        need(previous <= current and current-previous <= (NEW_MODULES if allow_new else set()),
             "UNDECLARED_NEW_OR_REMOVED_MODULE")
    except BaseException as primary:
        if (meter is not None and type(primary) is ValueError
                and primary.args == ("UNDECLARED_NEW_OR_REMOVED_MODULE",)):
            _retain_module_rejection(snapshot, previous, current, allow_new, meter, primary)
        raise
    total = 0
    for key, old in snapshot["files"].items():
        need(regular_version(old["path"]) == old["version"], "SOURCE_FILE_VERSION_CHANGED")
        module = old["module"]
        if module is not None:
            need(sys.modules.get(module.__name__) is module
                 and getattr(module, "__file__", None) == old["path"],
                 "LOADED_MODULE_OBJECT_OR_PATH_CHANGED")
            actual = symbols(module)
            total += len(actual)
            need(total <= MAX_SYMBOLS and actual == old["symbols"],
                 "FROZEN_SOURCE_CALLABLES_CHANGED")
    return current

_DIAGNOSTIC_ROWS = 64
_DIAGNOSTIC_BYTES = 4 << 20
_DIAGNOSTIC_INSPECTION_UNITS = 65536


def _diagnostic_path(path, version, origin):
    row = dict(path=None, version=None, origin=origin, status="metadata_unavailable")
    if type(path) is not str or not 0 < len(path) <= 4096 or "\0" in path:
        row["status"] = "path_not_in_finite_domain"
        return row
    row["path"] = path
    if (type(version) is tuple and len(version) == 5
            and all(type(x) is int and x.bit_length() <= 128 for x in version)):
        row["version"], row["status"] = list(version), "observed"
    return row


def _diagnostic_previous(snapshot, name):
    files = snapshot["files"]
    need(type(files) is dict and len(files) <= 84, "DIAGNOSTIC_PRIOR_FILE_CAP")
    for key, old in files.items():
        if key.startswith("own:"):
            local = key[4:]
            original_name = (__package__ if local == "__init__.py"
                             else __package__ + "." + local[:-3])
        else:
            original_name = key
        if original_name == name:
            return _diagnostic_path(old["path"], old["version"],
                                    "original_pinned_source_snapshot")
    return dict(path=None, version=None, origin="original_loaded_name_only",
                status="prior_path_and_version_not_recorded")


def _diagnostic_current(name, m):
    module = sys.modules.get(name)
    if type(module) is not types.ModuleType:
        return dict(path=None, version=None, origin="current_module_observation",
                    status="missing_or_nonstandard_module_value")
    path = vars(module).get("__file__")
    if path is None:
        return dict(path=None, version=None, origin="current_module_observation",
                    status="module_has_no_file_field")
    row = _diagnostic_path(path, None, "current_module_observation")
    if row["path"] is None:
        return row
    if not path.startswith("/"):
        row["status"] = "nonabsolute_path_not_probed"
        return row
    try:
        value = os.stat(path, follow_symlinks=False)
        version = tuple(getattr(value, key) for key in ATTRS)
        row = _diagnostic_path(path, version, "current_nofollow_stat")
        row["regular"], row["symlink"] = stat.S_ISREG(value.st_mode), stat.S_ISLNK(value.st_mode)
    except BaseException as secondary:
        row["status"] = "stat_failed"
        m.fail(secondary)
    return row


def _diagnostic_document(snapshot, previous, current, allow_new, m, event):
    added, removed = current - previous, previous - current
    document = dict(schema="hepta.bank-module-difference.v1",
        scope="rejected_same_guard_frozen_name_sets",
        previous_count=len(previous), current_count=len(current),
        added_count=len(added), removed_count=len(removed), allow_new=allow_new,
        name_rows=[], names_complete=False, current_name=None,
        row_limit=_DIAGNOSTIC_ROWS, metadata_is_source_authentication=False,
        private_module_paths=True, status="collecting")
    event["document"] = document
    if len(added) + len(removed) > _DIAGNOSTIC_ROWS:
        document["status"] = "difference_row_cap_exceeded"
        return document
    for direction, names in (("added", added), ("removed", removed)):
        for name in sorted(names):
            document["current_name"] = name
            m.work.check()
            detail = (_diagnostic_current(name, m) if direction == "added"
                      else _diagnostic_previous(snapshot, name))
            document["name_rows"].append(dict(direction=direction, name=name,
                allowed_added=direction == "added" and allow_new and name in NEW_MODULES,
                file=detail))
    document["current_name"] = None
    document["names_complete"], document["status"] = True, "name_difference_complete"
    return document


def _retain_module_rejection(snapshot, previous, current, allow_new, m, primary):
    """Best-effort evidence of this rejection; never replace its first exception."""
    event = None
    try:
        m.fail(primary)
        need("module_continuity_diagnostic" not in m.trace,
             "ONE_MODULE_REJECTION_DIAGNOSTIC")
        event = dict(retention_attempted=False, retention_returned=False,
                     document=None, failure=None, work_units_before=m.work.units)
        m.trace["module_continuity_diagnostic"] = event
        document = m.step("continuity", _DIAGNOSTIC_INSPECTION_UNITS,
            lambda: _diagnostic_document(snapshot, previous, current, allow_new, m, event))
        event["retention_attempted"] = True
        m.encode("continuity", "module-continuity-rejection", document, _DIAGNOSTIC_BYTES)
        event["retention_returned"] = True
    except BaseException as secondary:
        try:
            if event is not None:
                event["failure"] = secondary
            if (secondary is not primary
                    and not any(item[0] is secondary for item in m.trace["secondary"])):
                m.fail(secondary)
        except BaseException:
            pass
