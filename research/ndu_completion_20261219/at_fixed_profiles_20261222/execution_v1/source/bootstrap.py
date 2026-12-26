"""Small stdlib-only first gate; no local helper is loaded before its frozen bytes."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys


def need(ok, name):
    if not ok:
        raise ValueError(name)


def identity(path):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path, "canonical_file:" + str(path))
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "single_link_file:" + str(path))
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1048576), b""):
            h.update(block)
    after = path.lstat()
    need(all(getattr(before, k) == getattr(after, k) for k in
             ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")), "stable_file")
    return dict(bytes=after.st_size, sha256=h.hexdigest())


def inventory(root):
    need(root.is_absolute() and root.resolve(strict=True) == root, "canonical_tree")
    rows = {}
    for path in sorted(root.rglob("*")):
        need(not path.is_symlink() and (path.is_file() or path.is_dir()), "ordinary_closed_tree")
        if path.is_file():
            rows[str(path.relative_to(root))] = identity(path)
    return rows


def save(path, value):
    with path.open("x", encoding="utf-8") as f:
        json.dump(value, f, sort_keys=True, separators=(",", ":"), allow_nan=False)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())


def load(name, path):
    need(name not in sys.modules, "first_named_import:" + name)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def initialize_cache(expected):
    need(__debug__ and sys.flags.optimize == 0 and sys.flags.isolated == sys.flags.no_site == 1
         and sys.flags.dont_write_bytecode == 1 and sys.byteorder == "little", "fixed_startup_flags")
    need(sys.pycache_prefix == str(expected) and expected.is_absolute() and not expected.exists()
         and not expected.is_symlink() and expected.parent.resolve(strict=True) == expected.parent, "fresh_declared_cache")
    expected.mkdir()


def frozen(root, freeze_sha, publication, receipt, receipt_sha):
    fid = identity(root / "SOURCE_FREEZE.json")
    need(fid["sha256"] == freeze_sha, "freeze_sha")
    f = json.loads((root / "SOURCE_FREEZE.json").read_bytes())
    need(f["schema"] == "hepta.root-law-bias.freeze.v1" and f["locations"]["frozen_root"] == str(root), "freeze_root")
    actual = inventory(root)
    need(actual == f["files"] | {"SOURCE_FREEZE.json": fid}, "exact_frozen_inventory")
    need(identity(receipt)["sha256"] == receipt_sha, "receipt_sha")
    p = json.loads(receipt.read_bytes())
    need(p["schema"] == "hepta.root-law-bias.publication.v1" and p["commit"] == publication
         and len(publication) == 40 and all(c in "0123456789abcdef" for c in publication)
         and p["files"] == actual and p["source_freeze_sha256"] == freeze_sha
         and p["all_content_and_blob_equal"] is True
         and p["actual_ref"]["provider"] == "github_connector"
         and p["actual_ref"]["observed_commit"] == publication
         and p["actual_ref"]["verified_ref_update_succeeded"] is True
         and p["actual_ref"]["normal_ref_full_content_and_blob_equal"] is True, "actual_source_publication")
    return f, dict(files=actual, publication=publication, receipt=identity(receipt))
