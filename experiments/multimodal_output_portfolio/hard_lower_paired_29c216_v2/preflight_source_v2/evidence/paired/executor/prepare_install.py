"""Create-only source installation and AST/compile-only; no candidate import."""
from pathlib import Path, PurePosixPath
import argparse
import ast
import hashlib
import json
import os
import resource
import signal
import stat
import sys
import time
import traceback
import zipfile

MAX_TOTAL = 8 << 20


def pin(raw): return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
def sync_directory(path):
    fd = os.open(Path(path), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try: os.fsync(fd)
    finally: os.close(fd)
def durable_directory(path, *, parents=False, exist_ok=False):
    path = Path(path)
    if parents and not path.parent.exists():
        durable_directory(path.parent, parents=True, exist_ok=True)
    try: path.mkdir()
    except FileExistsError:
        if not exist_ok: raise
        if not stat.S_ISDIR(path.lstat().st_mode):
            raise ValueError("Actual source/report parent directory, not a symlink")
        return
    sync_directory(path); sync_directory(path.parent)
def save(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=True) + "\n").encode()
    durable_directory(path.parent, parents=True, exist_ok=True)
    with path.open("xb") as file: file.write(raw); file.flush(); os.fsync(file.fileno())
    sync_directory(path.parent)
    if path.read_bytes() != raw: raise OSError("Complete installation control readback")
    return pin(raw)


def main(a):
    began = time.monotonic(); reports = Path(a.report_dir); durable_directory(reports, parents=True)
    resource.setrlimit(resource.RLIMIT_CPU, (40, 45))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_TOTAL, MAX_TOTAL))
    def alarm(_s, _f): raise TimeoutError("Source-only installation60s")
    signal.signal(signal.SIGALRM, alarm); signal.alarm(60)
    installed = []; syntax = []; primary = None; package = None; member_pins = {}
    try:
        archive = Path(a.archive)
        if archive.is_symlink() or not archive.is_file() or archive.stat().st_size > MAX_TOTAL:
            raise ValueError("One bounded actual uploaded source archive")
        raw = archive.read_bytes(); package = pin(raw)
        if package != {"bytes": a.archive_bytes, "sha256": a.archive_sha}:
            raise ValueError("Whole immutable source package SHA/EOF")
        save(reports / "REQUEST.original.json", vars(a))
        with zipfile.ZipFile(archive) as z:
            names = z.namelist()
            if len(names) != len(set(names)) or len(names) > 512 or "SOURCE_MANIFEST.json" not in names:
                raise ValueError("Unique complete source members")
            if any(n.endswith("/") or len(n.encode()) > 240 or PurePosixPath(n).is_absolute()
                   or ".." in PurePosixPath(n).parts or "\\" in n for n in names):
                raise ValueError("Confined source member names")
            total = sum(info.file_size for info in z.infolist())
            if total > MAX_TOTAL: raise ValueError("Complete8MiB source byte cap")
            mraw = z.read("SOURCE_MANIFEST.json"); manifest = json.loads(mraw)
            if pin(mraw)["sha256"] != a.source_sha:
                raise ValueError("Actual frozen source manifest, not a template")
            wanted = dict(manifest["files"]); wanted["SOURCE_MANIFEST.json"] = pin(mraw)
            if set(names) != set(wanted): raise ValueError("Whole source membership")
            if pin(Path(__file__).read_bytes()) != wanted["executor/prepare_install.py"]:
                raise ValueError("Installer is the same pinned source")
            for name in names:
                member = z.read(name)
                if pin(member) != wanted[name]: raise ValueError("Complete member SHA/CRC/EOF: " + name)
                member_pins[name] = pin(member)
            save(reports / "UPLOADED_SOURCE_FULL_READBACK.json", {
                "archive": package, "source_manifest_sha256": a.source_sha, "files": member_pins,
                "full_member_EOF_CRC_SHA": True, "candidate_imports": 0})
            destination = Path(a.destination)
            durable_directory(destination, parents=True)
            for name in names:
                path = destination / name; durable_directory(path.parent, parents=True, exist_ok=True)
                member = z.read(name)
                with path.open("xb") as file: file.write(member); file.flush(); os.fsync(file.fileno())
                sync_directory(path.parent)
                actual = pin(path.read_bytes())
                if actual != wanted[name]: raise ValueError("Installed source full readback: " + name)
                installed.append({"name": name, **actual})
            for name in names:
                if name.endswith(".py"):
                    source = (destination / name).read_bytes()
                    node = ast.parse(source, filename=name)
                    compile(node, name, "exec", dont_inherit=True)
                    syntax.append({"name": name, **pin(source), "AST_compile_only": True})
            for name in names:
                path = destination / name; path.chmod(0o444)
                with path.open("rb") as file: os.fsync(file.fileno())
                sync_directory(path.parent)
    except BaseException as exc:
        primary = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    result = {"schema": "ndu.mm4.hard-lower.source-installation.v1", "passed": primary is None,
        "source_manifest_sha256": a.source_sha, "archive": package, "installed": installed,
        "syntax": syntax, "error": primary, "elapsed_seconds": time.monotonic() - began,
        "resources": list(resource.getrusage(resource.RUSAGE_SELF)),
        "candidate_import_model_codec_target_native_gradient_calls": 0,
        "source_only_not_scientific_admission": True, "no_retry_or_overwrite": True}
    save(reports / "RESULT.json", result); signal.alarm(0)
    print(json.dumps({"passed": result["passed"], "output": str(reports),
        "installed_files": len(installed), "AST_only": len(syntax), "error": primary}, sort_keys=True), flush=True)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("archive", "archive-sha", "source-sha", "destination", "report-dir"):
        p.add_argument("--" + name, required=True)
    p.add_argument("--archive-bytes", type=int, required=True)
    raise SystemExit(main(p.parse_args()))
