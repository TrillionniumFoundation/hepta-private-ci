"""Actions-only installed metadata gate. Does not import any scientific package."""
import argparse
import csv
import email.parser
import email.policy
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import re
import stat
import sys
import sysconfig
import time
import zipfile

RESULT = {"schema": "pft.rankone.actions-installed-metadata.v1", "completed": False,
          "errors": [], "io": {"bytes_returned": 0, "reads_attempted": 0,
          "reads_returned": 0, "reads_validated": 0}, "distributions": [],
          "class_files": [], "package_imports": 0, "model_loads": 0,
          "actual_class_alias_resolution": "pending unchanged scientific pre-model gate"}

def need(ok, code):
    if not ok:
        raise ValueError(code)

def encoded(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=True, allow_nan=False,
                       separators=(",", ":")) + "\n").encode("ascii")

def parse(raw):
    def pairs(items):
        out = {}
        for k, v in items:
            need(k not in out, "DUPLICATE_JSON")
            out[k] = v
        return out
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: need(False, "NONFINITE_JSON"))

def read(path, cap):
    RESULT["io"]["reads_attempted"] += 1
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_size <= cap, "READ_TYPE_SIZE")
        data = bytearray()
        while True:
            part = os.read(fd, min(65536, cap - len(data) + 1))
            RESULT["io"]["reads_returned"] += 1
            RESULT["io"]["bytes_returned"] += len(part)
            if not part:
                break
            data.extend(part)
            need(len(data) <= cap, "READ_CAP")
        after = os.fstat(fd)
        key = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        need(key(before) == key(after) and len(data) == before.st_size, "READ_CHANGED")
        raw = bytes(data)
        pin = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        RESULT["io"]["reads_validated"] += 1
        return raw, pin
    finally:
        os.close(fd)

def write_new(path, raw):
    need(len(raw) <= 1 << 20, "RECEIPT_CAP")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(raw)
        while view:
            n = os.write(fd, view)
            need(n > 0, "SHORT_WRITE")
            view = view[n:]
        os.fsync(fd)
    finally:
        os.close(fd)
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def msg(raw):
    value = email.parser.BytesParser(policy=email.policy.default).parsebytes(raw)
    need(not value.defects and len(value.get_all("Name", [])) == 1 and
         len(value.get_all("Version", [])) == 1, "METADATA_FIELDS")
    return value

def norm(value):
    return re.sub(r"[-_.]+", "-", value).lower()

def inspect(args):
    root, base, prefix = Path(args.env_root), Path(args.base_python), Path(args.base_prefix)
    venv = root / "venv"
    need(root.is_absolute() and root.resolve() == root and not root.is_symlink(), "ROOT")
    need(base.is_absolute() and base.resolve() == base and
         prefix.is_absolute() and prefix.resolve() == prefix, "BASE_PATH")
    need(sys.platform == "linux" and platform.machine() == "x86_64" and
         platform.python_implementation() == "CPython" and
         platform.python_version() == "3.13.18" and sys.byteorder == "little" and
         sys.flags.isolated == 1 and sys.flags.no_site == 1 and sys.dont_write_bytecode,
         "EXACT_INTERPRETER_FLAGS")
    need(sysconfig.get_config_var("Py_GIL_DISABLED") != 1 and
         str(sysconfig.get_config_var("SOABI")).startswith("cpython-313-"), "CP313_GIL_ABI")
    need(Path(sys.executable).absolute() == venv / "bin/python" and
         Path(sys.base_prefix).resolve() == prefix, "EXECUTABLE_PREFIX")
    lock_raw, lock_pin = read(Path(__file__).resolve().parent / "ENVIRONMENT_SUPPLY_LOCK_V1.json", 262144)
    need(lock_pin == {"bytes": args.lock_bytes, "sha256": args.lock_sha}, "LOCK_PIN")
    lock = parse(lock_raw)
    _, base_pin = read(base, 64 << 20)
    _, installed_pin = read(venv / "bin/python", 64 << 20)
    need(base_pin == installed_pin, "COPIED_INTERPRETER")
    RESULT["runtime"] = {"python": platform.python_version(), "machine": platform.machine(),
        "byteorder": sys.byteorder, "implementation": platform.python_implementation(),
        "SOABI": sysconfig.get_config_var("SOABI"), "Py_GIL_DISABLED": sysconfig.get_config_var("Py_GIL_DISABLED"),
        "base_executable": str(base), "base_prefix": str(prefix), "executable": sys.executable,
        "base_executable_identity": base_pin, "venv_executable_identity": installed_pin,
        "official_release_archive_download_observed": False,
        "old_colab_python_binary_identity_claimed": False}
    cfg_raw, cfg_pin = read(venv / "pyvenv.cfg", 65536)
    cfg = {}
    for line in cfg_raw.decode("utf-8").splitlines():
        if line.strip():
            k, sep, v = line.partition("=")
            need(sep and k.strip() not in cfg, "VENV_CONFIG_FORMAT")
            cfg[k.strip()] = v.strip()
    need(cfg.get("version") == "3.13.18" and cfg.get("include-system-site-packages") == "false" and
         cfg.get("home") == str(base.parent), "VENV_CONFIG")
    RESULT["venv_config_identity"] = cfg_pin
    site = venv / "lib/python3.13/site-packages"
    need(site.is_dir() and site.resolve() == site, "SITE_PATH")
    expected = {x["name"]: x["version"] for x in lock["wheels"]}
    need(len(expected) == 39 and "pip" not in expected, "EXPECTED_ROSTER")
    folders = []
    for p in site.iterdir():
        if p.name.endswith(".dist-info"):
            need(p.is_dir() and not p.is_symlink(), "DIST_TYPE")
            folders.append(p)
        need(len(folders) <= 64, "DIST_COUNT")
    seen, total, rows = set(), 0, 0
    for p in sorted(folders):
        cursor = {"dist_info_basename": p.name, "validated": False}
        RESULT["metadata_cursor"] = cursor
        raw, mp = read(p / "METADATA", 1 << 20)
        cursor["metadata"] = mp
        m = msg(raw)
        name, version = norm(str(m["Name"])), str(m["Version"])
        need(name in expected and name not in seen and version == expected[name], "DIST_NAME_VERSION")
        record, rp = read(p / "RECORD", 4 << 20)
        cursor.update(name=name, version=version, record=rp)
        total += len(raw) + len(record)
        need(total <= 32 << 20, "METADATA_TOTAL")
        count = 0
        for row in csv.reader(io.StringIO(record.decode("utf-8"), newline="")):
            need(len(row) == 3, "RECORD_ROW")
            rel, digest, size = row
            need(rel and not Path(rel).is_absolute() and "\\" not in rel and "\x00" not in rel and
                 (site / rel).resolve(strict=False).is_relative_to(venv), "RECORD_SCOPE")
            need(not digest or re.fullmatch(r"sha256=[A-Za-z0-9_-]+", digest), "RECORD_DIGEST")
            need(not size or (size.isascii() and size.isdigit()), "RECORD_SIZE")
            count += 1
            rows += 1
            need(rows <= 100000, "RECORD_ROWS")
        RESULT["distributions"].append({"name": name, "version": version, "metadata": mp,
            "record": rp, "record_rows": count})
        seen.add(name)
        cursor["validated"] = True
    need(seen == set(expected) and len(RESULT["distributions"]) == 39, "ALL_39_INSTALLED")
    RESULT.update(metadata_record_total_bytes=total, record_rows_examined=rows,
                  RECORD_target_files_exhaustively_hashed=False, pip_installed_in_venv=False)
    bootstrap = Path(args.bootstrap_pip)
    need(bootstrap.parent == root / "source/Python-3.13.18/Lib/ensurepip/_bundled" and
         bootstrap.name.startswith("pip-") and bootstrap.name.endswith(".whl"), "BOOTSTRAP_PATH")
    raw, bp = read(bootstrap, 8 << 20)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        members = z.infolist()
        need(len(members) <= 10000, "BOOTSTRAP_MEMBERS")
        items = [x for x in members if x.filename.endswith(".dist-info/METADATA")]
        roots = [x for x in items if x.filename.count("/") == 1 and
                 len(x.filename.split("/", 1)[0]) > len(".dist-info")]
        selection = {"all_dist_info_metadata_paths": [x.filename for x in items],
                     "root_dist_info_metadata_paths": [x.filename for x in roots],
                     "nested_dist_info_metadata_count": len(items) - len(roots),
                     "metadata_path_inventory_complete": True}
        RESULT["bootstrap_metadata_selection"] = selection
        need(len(roots) == 1 and 0 < roots[0].file_size <= 1 << 20, "BOOTSTRAP_METADATA")
        selection["selected_metadata_path"] = roots[0].filename
        pmsg = msg(z.read(roots[0]))
        need(norm(str(pmsg["Name"])) == "pip", "BOOTSTRAP_NAME")
        RESULT["bootstrap_pip"] = {"basename": bootstrap.name, **bp, "version": str(pmsg["Version"]),
                                  "scope": "executed directly from the pinned official CPython source wheel"}
    for cls, digest in sorted(lock["original_software_lock"]["official_class_source_sha256"].items()):
        rel = cls.rsplit(".", 1)[0].replace(".", "/") + ".py"
        need(rel.startswith("transformers/models/gpt_neox/") and ".." not in rel, "CLASS_PATH")
        _, pin = read(site / rel, 8 << 20)
        RESULT["class_files"].append({"declared_class": cls, "relative": rel, **pin,
                                     "expected_sha256": digest})
        need(pin["sha256"] == digest, "ORIGINAL_CLASS_SHA")
    need(len(RESULT["class_files"]) == 3, "CLASS_ROSTER")
    RESULT["original_five_versions"] = {k: expected[k] for k in lock["original_software_lock"]["packages"]}
    need(RESULT["original_five_versions"] == lock["original_software_lock"]["packages"],
         "ORIGINAL_FIVE_VERSIONS")
    RESULT["lock_identity"] = lock_pin
    RESULT["completed"] = True

def main():
    parser = argparse.ArgumentParser()
    for name in ("env-root", "base-python", "base-prefix", "bootstrap-pip", "out", "lock-sha"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--lock-bytes", type=int, required=True)
    args = parser.parse_args()
    start, cpu = time.monotonic(), time.process_time()
    try:
        inspect(args)
    except BaseException as error:
        RESULT["completed"] = False
        item = {"type": type(error).__name__}
        if isinstance(error, ValueError):
            item["code"] = str(error)[:128]
        if isinstance(error, OSError):
            item["errno"] = error.errno
        RESULT["errors"].append(item)
    RESULT["compute_cutoff"] = {"wall_seconds": time.monotonic() - start,
                               "self_cpu_seconds": time.process_time() - cpu}
    RESULT["cost_scope"] = "Before final output; owning wait4 covers all process execution."
    raw = encoded(RESULT)
    try:
        write_new(Path(args.out), raw)
    except BaseException as error:
        RESULT["completed"] = False
        RESULT["errors"].append({"stage": "receipt_write", "type": type(error).__name__})
        raw = encoded(RESULT)
    need(len(raw) <= 1 << 20, "FINAL_RECEIPT_CAP")
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()
    return 0 if RESULT["completed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
