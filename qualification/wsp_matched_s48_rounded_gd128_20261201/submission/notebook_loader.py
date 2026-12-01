"""Private inline transport for one unchanged rounded exact-gradient GD128.

Two separately pinned archives contain public source and five old input byte
objects. This loader does not decode NPY arrays or import scientific modules.
"""
import base64
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path, PurePosixPath
import resource
import stat
import sys
import time
import traceback
import zipfile

REQUEST_ID = "wsp-matched-s48-gd128-4cbd-kaggle-v1"
STUDY_ID = "wsp-fit53-matched-s48-rounded-exact-gradient-gd128-20261201-4cbd-v1"
ROOT = Path("/tmp/hepta_matched_s48_gd128_4cbd_v1")
EXPORT = Path("/kaggle/working/matched_s48_gd128_v1")
MAX_SOURCE = 1048576
MAX_INPUT = 524288
MAX_EXPORT = 41943040
MANIFEST_RESERVE = 65536
OWNER_SHA = "9bc0f7b69d57c948f9a05f4b87b1303016ec5897c9cfee61a377b69b664ba214"
INPUT_NAMES = {"matrix": "matrix.npz", "vectors": "vectors.npz", "rhs": "rhs.npz",
               "system": "system.json", "original_result": "original_result.json"}


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def sync(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def create(path, raw):
    with path.open("xb") as stream:
        if stream.write(raw) != len(raw):
            raise OSError("INLINE_SHORT_WRITE")
        stream.flush(); os.fsync(stream.fileno())
    sync(path.parent)
    if read(path, len(raw)) != raw:
        raise ValueError("INLINE_SAVED_BYTES")
    return pin(raw)


def read(path, cap, expected=None):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        a = os.fstat(fd)
        if not stat.S_ISREG(a.st_mode) or a.st_nlink != 1 or a.st_size > cap:
            raise ValueError("INLINE_REGULAR_FILE_CAP")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(cap + 1)
        b = os.fstat(fd)
        keys = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        if len(raw) > cap or any(getattr(a, k) != getattr(b, k) for k in keys):
            raise ValueError("INLINE_FILE_CHANGED")
        if expected is not None and pin(raw) != expected:
            raise ValueError("INLINE_WHOLE_FILE_PIN")
        return raw
    finally:
        os.close(fd)


def unzip(raw, expected, cap, count):
    if len(raw) > cap or pin(raw) != expected:
        raise ValueError("INLINE_ARCHIVE_PIN")
    members = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        if len(infos) != count or sum(x.file_size for x in infos) > cap:
            raise ValueError("INLINE_ARCHIVE_EXTENT")
        for info in infos:
            name, path = info.filename, PurePosixPath(info.filename)
            if (name in members or info.is_dir() or path.is_absolute()
                    or ".." in path.parts or str(path) != name or "\\" in name
                    or info.flag_bits & 1 or info.file_size > 262144
                    or stat.S_IFMT(info.external_attr >> 16) not in (0, stat.S_IFREG)):
                raise ValueError("INLINE_MEMBER_DOMAIN")
            body = archive.read(info)
            if len(body) != info.file_size:
                raise ValueError("INLINE_MEMBER_LENGTH")
            members[name] = body
    return members


def admit_source(raw, expected):
    members = unzip(raw, expected, MAX_SOURCE, 18)
    bundle = json.loads(members["BUNDLE.json"])
    if (bundle.get("schema") != "hepta-matched-gd128-private-inline-source-v1"
            or bundle.get("status") != "FROZEN_FOR_ONE_PRIVATE_GD128_REQUEST"
            or bundle.get("request_id") != REQUEST_ID
            or bundle.get("scientific_identity") != STUDY_ID):
        raise ValueError("INLINE_DRAFT_OR_OTHER_IDENTITY")
    if bundle.get("files") != {n: pin(b) for n, b in members.items() if n != "BUNDLE.json"}:
        raise ValueError("INLINE_COMPLETE_SOURCE_MANIFEST")
    science = json.loads(members["science_source/PROTOCOL.json"])
    owner = json.loads(members["owner_source/PROTOCOL.json"])
    fixed = {"BUNDLE.json", "notebook_loader.py", "external_wait.py", "INPUTS.json",
             "OWNER_REQUEST.json", "science_source/PROTOCOL.json",
             "owner_source/PROTOCOL.json", "owner_source/run.py", "owner_source/owned_process.py"}
    if (len(science["source_files"]) != 9
            or set(members) != fixed | {"science_source/" + n for n in science["source_files"]}):
        raise ValueError("INLINE_REVIEWED_SOURCE_CLOSURE")
    for n, p in science["source_files"].items():
        if pin(members["science_source/" + n]) != p:
            raise ValueError("INLINE_UNCHANGED_SCIENCE_SOURCE")
    if (science["status"] != "FROZEN_FOR_ONE_ORIGINAL_ROUNDED_EXACT_GRADIENT_GD128"
            or science["scientific_identity"] != STUDY_ID
            or science["input_manifest"] != pin(members["INPUTS.json"])
            or owner["status"] != "FROZEN_FOR_ONE_LOCAL_STUDY"
            or owner["scientific_protocol"] != pin(members["science_source/PROTOCOL.json"])
            or set(owner["source_files"]) != {"owned_process.py", "run.py"}
            or pin(members["owner_source/owned_process.py"])["sha256"] != OWNER_SHA):
        raise ValueError("INLINE_SEPARATE_SCIENTIFIC_AND_OWNER_CONTRACTS")
    for n, p in owner["source_files"].items():
        if pin(members["owner_source/" + n]) != p:
            raise ValueError("INLINE_ORIGINAL_OWNER_CLOSURE")
    checker = json.loads(members["science_source/ORIGINAL_CHECKER_PROTOCOL.json"])
    if (set(bundle["whole_inputs"]) != set(INPUT_NAMES)
            or bundle["whole_inputs"] != checker["input_files"]
            or sum(p["bytes"] for p in bundle["whole_inputs"].values()) != 205880):
        raise ValueError("INLINE_ORIGINAL_FIVE_INPUT_PINS")
    expected_inputs = {n: str(ROOT / "inputs" / f) for n, f in INPUT_NAMES.items()}
    if json.loads(members["INPUTS.json"]) != expected_inputs:
        raise ValueError("INLINE_EXACT_FIVE_PATHS")
    expected_request = {"schema": "hepta-single-python-owned-request-v1",
        "source_root": str(ROOT / "owner_source"),
        "protocol_sha256": pin(members["owner_source/PROTOCOL.json"])["sha256"],
        "inputs": str(ROOT / "INPUTS.json"), "output": str(ROOT / "owner")}
    if (json.loads(members["OWNER_REQUEST.json"]) != expected_request
            or bundle["owner_request"] != pin(members["OWNER_REQUEST.json"])):
        raise ValueError("INLINE_ONCE_OWNER_REQUEST")
    if bundle["resources"] != {"whole_cpu_seconds": 120, "whole_wall_seconds": 150,
            "inherited_cpu_soft_hard": [480, 485], "inherited_as_bytes": 2147483648,
            "inherited_fsize_bytes": 67108864, "export_bytes_max": MAX_EXPORT,
            "minimum_disk_bytes": 67108864}:
        raise ValueError("INLINE_UNCHANGED_WHOLE_BUDGET")
    return members, bundle


def main(source_b64, source_pin, input_b64, input_pin, started):
    wall0, cpu0 = started
    if (not isinstance(wall0, float) or not isinstance(cpu0, float)
            or wall0 > time.monotonic() or cpu0 > time.process_time()):
        raise ValueError("INLINE_BOOTSTRAP_CLOCK")
    os.umask(0o077)
    sys.dont_write_bytecode = True
    if not isinstance(source_b64, str) or len(source_b64) > MAX_SOURCE * 4 // 3 + 8:
        raise ValueError("INLINE_SOURCE_BASE64_CAP")
    source_raw = base64.b64decode(source_b64, validate=True)
    members, bundle = admit_source(source_raw, source_pin)
    # All DRAFT/status/source gates precede decoding the private ZIP bytes.
    if (input_pin != bundle["private_input_archive"] or not isinstance(input_b64, str)
            or len(input_b64) > MAX_INPUT * 4 // 3 + 8):
        raise ValueError("INLINE_PRIVATE_ARCHIVE_BINDING")
    if ROOT.exists() or EXPORT.exists():
        raise ValueError("INLINE_IDENTITY_SPENT_NO_RETRY")
    for path, need in ((ROOT.parent, 67108864), (EXPORT.parent, MAX_EXPORT)):
        space = os.statvfs(path)
        if space.f_bavail * space.f_frsize < need:
            raise OSError("INLINE_DISK_ADMISSION")
    ROOT.mkdir(mode=0o700, exist_ok=False); sync(ROOT.parent)
    EXPORT.mkdir(mode=0o700, exist_ok=False); sync(EXPORT.parent)
    exported, total = {}, 0

    def export(name, raw):
        nonlocal total
        if (Path(name).name != name or name in ("", ".", "..") or name in exported
                or len(exported) >= 20 or total + len(raw) > MAX_EXPORT - MANIFEST_RESERVE):
            raise ValueError("INLINE_EXPORT_CAP")
        exported[name] = create(EXPORT / name, raw)
        total += len(raw)

    final = {"schema": "hepta-matched-gd128-kaggle-final-v1", "request_id": REQUEST_ID,
             "scientific_identity": STUDY_ID, "status": "FAILED", "qualified": False,
             "source_bundle": source_pin, "private_input_archive": input_pin,
             "external_returned": False, "complete_writer_cleanup": False,
             "whole_cpu_seconds": None, "loader_private_array_decodes": 0,
             "provider_calls_by_payload": 0, "no_automatic_retry": True,
             "production_adoption": False, "fresh_quality_claim": False,
             "tail": "Final receipt/manifest writes, interpreter exit and provider finalization remain separately unmeasured."}
    external = None
    try:
        export("SOURCE_BUNDLE.original.zip", source_raw)
        export("START.json", encode({"request_id": REQUEST_ID, "source_bundle": source_pin,
            "private_input_archive": input_pin, "original_input_bytes": 205880,
            "owner_request": bundle["owner_request"], "scientific_code_changed": False}))
        parents = {ROOT}
        for name in sorted(members):
            target = ROOT / name
            if target.parent not in parents:
                target.parent.mkdir(mode=0o700, exist_ok=False)
                parents.add(target.parent); sync(ROOT)
            create(target, members[name])
        for name in ("bridge", "inputs"):
            (ROOT / name).mkdir(mode=0o700, exist_ok=False); sync(ROOT)
        private_raw = base64.b64decode(input_b64, validate=True)
        objects = unzip(private_raw, input_pin, MAX_INPUT, 5)
        if set(objects) != set(INPUT_NAMES.values()):
            raise ValueError("INLINE_PRIVATE_EXACT_MEMBERS")
        for logical, name in INPUT_NAMES.items():
            if pin(objects[name]) != bundle["whole_inputs"][logical]:
                raise ValueError("INLINE_PRIVATE_WHOLE_PIN")
        # These are raw byte copies only. The unchanged authenticated adapter
        # later performs the sole NPY/F64 semantic decode and scientific call.
        for name, raw in objects.items():
            create(ROOT / "inputs" / name, raw)
        export("PRIVATE_INPUTS.original.zip", private_raw)
        export("INPUT_BYTE_AUTHENTICATION.json", encode({"files": bundle["whole_inputs"],
            "all_five_crc_and_sha": True, "array_or_value_decode": False}))
        hard = resource.getrlimit(resource.RLIMIT_CPU)[1]
        if hard != resource.RLIM_INFINITY and hard < 485:
            raise ValueError("INLINE_INHERITED_CPU_HARD485")
        resource.setrlimit(resource.RLIMIT_CPU, (480, 485))
        resource.setrlimit(resource.RLIMIT_AS, (2147483648, 2147483648))
        resource.setrlimit(resource.RLIMIT_FSIZE, (67108864, 67108864))
        if "matched_gd_external_wait" in sys.modules:
            raise ValueError("INLINE_FRESH_EXTERNAL_MODULE")
        path = ROOT / "external_wait.py"
        spec = importlib.util.spec_from_file_location("matched_gd_external_wait", path)
        observer = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = observer
        spec.loader.exec_module(observer)
        if Path(observer.__file__).resolve() != path:
            raise ValueError("INLINE_EXTERNAL_MODULE_ORIGIN")
        external = observer.observe(bundle["owner_request"]["sha256"], float(wall0 + 150))
        final["external_returned"] = True
        external_raw = read(ROOT / "external" / "EXTERNAL_WAIT4.json", 262144)
        if json.loads(external_raw) != external:
            raise ValueError("INLINE_EXTERNAL_RECEIPT_READBACK")
        export("EXTERNAL_WAIT4.original.json", external_raw)
        clean = external["complete_writer_cleanup"] is True and external["owner_reaped"] is True
        final["complete_writer_cleanup"] = clean
        if clean:
            owner_raw = read(ROOT / "owner" / "OWNED_FINAL.json", 1048576, external["owner_final"])
            owner = json.loads(owner_raw)
            export("OWNED_FINAL.original.json", owner_raw)
            export("PROCESS_RESULT.original.json", read(ROOT / "owner" / "PROCESS_RESULT.json", 1048576))
            if owner.get("archive") is not None:
                p = {k: owner["archive"][k] for k in ("bytes", "sha256")}
                export("RESULTS.original.zip", read(ROOT / "owner" / "RESULTS.zip", 33554432, p))
            for n in ("STDOUT.log", "STDERR.log"):
                export("OWNER_" + n, read(ROOT / "owner" / n, 1048576))
                export("EXTERNAL_" + n, read(ROOT / "external" / n, 1048576, external["streams"][n]))
            for n in ("PYTHON_BEFORE.json", "BRIDGE_FINAL.json"):
                if (ROOT / "bridge" / n).exists():
                    export(n, read(ROOT / "bridge" / n, 65536))
            final["scientific_complete"] = owner.get("scientific_complete")
            final["qualified"] = external["qualified_owner"] is True
        else:
            final["status"] = "UNKNOWN_CLEANUP"
    except BaseException as exc:
        final["qualified"] = False
        final["error"] = {"type": type(exc).__name__, "message": str(exc)[:2048]}
        if external is None and (ROOT / "external").exists():
            final["status"] = "UNKNOWN_OWNER"
        try:
            export("LOADER_FAILURE.txt", traceback.format_exc().encode()[:65536])
        except BaseException as retention:
            final["retention_error"] = type(retention).__name__
    finally:
        final["payload_self_cpu_seconds"] = time.process_time() - cpu0
        final["wall_seconds"] = time.monotonic() - wall0
        if external is not None and external["whole_cost_complete"] is True:
            waited = external["waited_owner_and_waited_descendants_cpu_seconds"]
            final["owner_wait4_inclusive_cpu_seconds"] = waited
            final["whole_cpu_seconds"] = final["payload_self_cpu_seconds"] + waited
        if final["qualified"]:
            final["qualified"] = bool(final["whole_cpu_seconds"] is not None
                and final["whole_cpu_seconds"] <= 120 and final["wall_seconds"] <= 150)
            final["status"] = "COMPLETE" if final["qualified"] else "FAILED_WHOLE_BUDGET"
        final["exports_before_final"] = dict(exported)
        export("NOTEBOOK_FINAL.json", encode(final))
        manifest = encode({"schema": "hepta-artifact-manifest-v1", "request_id": REQUEST_ID,
            "files": [{"path": "matched_s48_gd128_v1/" + n, **p} for n, p in sorted(exported.items())]})
        if len(manifest) > MANIFEST_RESERVE or total + len(manifest) > MAX_EXPORT:
            raise ValueError("INLINE_MANIFEST_RESERVE")
        create(EXPORT / "EXECUTION_MANIFEST.json", manifest)
    print(json.dumps({"request_id": REQUEST_ID, "status": final["status"],
        "qualified": final["qualified"], "whole_cpu_seconds": final["whole_cpu_seconds"],
        "wall_seconds": final["wall_seconds"],
        "artifact_manifest": "matched_s48_gd128_v1/EXECUTION_MANIFEST.json"}, sort_keys=True), flush=True)
    return 0 if final["qualified"] else 1
