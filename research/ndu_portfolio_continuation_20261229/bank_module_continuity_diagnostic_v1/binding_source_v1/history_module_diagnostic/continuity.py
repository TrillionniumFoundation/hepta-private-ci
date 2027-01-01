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


def assert_continuity(snapshot, allow_new=False):
    current = loaded_names()
    previous = snapshot["loaded_names"]
    need(previous <= current and current-previous <= (NEW_MODULES if allow_new else set()),
         "UNDECLARED_NEW_OR_REMOVED_MODULE")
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
