"""One private legacy-terminal payload; one observer, owner, and science child.

The inline ZIP includes original closed-prefix bytes and the fixed existing ELF.
The loader opens no Dataset file, decodes no private numerical array, imports no
numerical module, and executes no ELF. It only stages whole-pinned original bytes.
"""
import time
START_WALL = time.monotonic()
import base64
import hashlib
import importlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import resource
import stat
import sys
import traceback
import zipfile

REQUEST_ID = "wsp-fresh5-legacy-terminal235-retained32-4cbd-v1"
STUDY_ID = "wsp-fresh5-retained32-numpy235-exp235-legacy-compat-4cbd-v1"
WORK_ROOT = Path("/tmp/hepta_fresh5_legacy_terminal235_4cbd_v1")
EXPORT_ROOT = Path("/kaggle/working/fresh5_legacy_terminal235_v1")
MANIFEST_NAME = "fresh5_legacy_terminal235_v1/EXECUTION_MANIFEST.json"
MAX_BUNDLE = 1 << 20
MAX_EXPORT = 72 << 20


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def sync(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def create(path, raw):
    with path.open("xb") as stream:
        if stream.write(raw) != len(raw):
            raise OSError("short source/export write")
        stream.flush()
        os.fsync(stream.fileno())
    sync(path.parent)
    return pin(raw)


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def read_regular(path, limit, expected=None):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                or before.st_size > limit):
            raise ValueError("bounded regular retained file")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(limit + 1)
        after = os.fstat(fd)
        fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        if len(raw) > limit or any(getattr(before, k) != getattr(after, k) for k in fields):
            raise ValueError("retained file changed")
        if expected is not None and pin(raw) != expected:
            raise ValueError("whole retained file identity")
        return raw
    finally:
        os.close(fd)


def mount_metadata(candidate, expected_files):
    """Only directory resolution and lstat: no file open, hashes or decoding."""
    out = {"candidate": str(candidate), "eligible": False, "files": {}}
    fields = ("st_dev", "st_ino", "st_mode", "st_size", "st_mtime_ns", "st_ctime_ns", "st_nlink")
    try:
        canonical = candidate.resolve(strict=True)
        relative = canonical.relative_to(Path("/kaggle/input"))
        if not relative.parts:
            raise ValueError("Dataset root must be strictly beneath /kaggle/input")
        out["canonical"] = str(canonical)
        directory = canonical.lstat()
        out["directory"] = {k: getattr(directory, k) for k in fields}
        if not stat.S_ISDIR(directory.st_mode):
            raise ValueError("canonical mount is an ordinary directory")
        good = True
        for name, expected in sorted(expected_files.items()):
            try:
                observed = (canonical / name).lstat()
                item = {k: getattr(observed, k) for k in fields}
                item["eligible"] = bool(stat.S_ISREG(observed.st_mode)
                                        and observed.st_size == expected["bytes"])
                good = good and item["eligible"]
                out["files"][name] = item
            except OSError as exc:
                good = False
                out["files"][name] = {"eligible": False, "error_type": type(exc).__name__,
                                      "errno": exc.errno}
        out["eligible"] = good
    except (OSError, ValueError, RuntimeError) as exc:
        out["error"] = {"type": type(exc).__name__, "message": str(exc)[:1024]}
    return out


def mount_identity(observation):
    # Two predeclared aliases count once only if they resolve to the same
    # directory object and the same six ordinary file objects/metadata.
    directory = observation["directory"]
    return (directory["st_dev"], directory["st_ino"], directory["st_mode"],
            tuple((name, tuple(item[k] for k in ("st_dev", "st_ino", "st_mode", "st_size",
                                               "st_mtime_ns", "st_ctime_ns", "st_nlink")))
                  for name, item in sorted(observation["files"].items())))


def bind_mount(binding, export):
    owner, slug = binding["canonical_ref"].split("/")
    candidates = [Path("/kaggle/input") / slug,
                  Path("/kaggle/input/datasets") / owner / slug]
    observed = [mount_metadata(path, binding["files"]) for path in candidates]
    export("MOUNT_METADATA.original.json", encoded({
        "schema": "hepta-fresh5-legacy-terminal235-predeclared-mount-observation-v1",
        "candidates": observed, "file_content_reads": 0, "recursive_search": False,
        "metadata_does_not_prove_file_bytes_or_provider_version": True}))
    eligible = {}
    for item in observed:
        if item["eligible"]:
            eligible.setdefault(mount_identity(item), []).append(item)
    if len(eligible) != 1:
        raise ValueError("exactly one eligible canonical Dataset identity required")
    aliases = next(iter(eligible.values()))
    chosen = aliases[0]  # Fixed declared order; never a content/numerical selector.
    canonical = Path(chosen["canonical"])
    recheck = mount_metadata(canonical, binding["files"])
    export("MOUNT_RECHECK.original.json", encoded(recheck))
    if not recheck["eligible"] or mount_identity(recheck) != mount_identity(chosen):
        raise ValueError("selected mount changed before the single child")
    link = WORK_ROOT / "input"
    os.symlink(str(canonical), str(link), target_is_directory=True)
    sync(WORK_ROOT)
    if not stat.S_ISLNK(link.lstat().st_mode) or os.readlink(link) != str(canonical):
        raise ValueError("one create-only directory transport binding")
    export("MOUNT_BINDING.json", encoded({
        "canonical": str(canonical), "aliases": [x["candidate"] for x in aliases],
        "selected_metadata": chosen, "symlink": str(link),
        "last_component_O_NOFOLLOW_only": True,
        "parent_directory_symlink_is_predeclared_transport_binding": True,
        "full_six_file_SHA_check_remains_in_the_one_scientific_child": True}))


def admit_bundle(raw, expected):
    if len(raw) > MAX_BUNDLE or pin(raw) != expected:
        raise ValueError("whole source-only bundle")
    members = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        if len(infos) != 35 or sum(i.file_size for i in infos) > MAX_BUNDLE:
            raise ValueError("fixed 35 source/config/cache/ELF members")
        for item in infos:
            path = PurePosixPath(item.filename)
            if (item.filename in members or item.is_dir() or path.is_absolute()
                    or ".." in path.parts or str(path) != item.filename
                    or item.flag_bits & 1 or item.file_size > (MAX_BUNDLE if path.parts[0] in ("cache","native") else 131072)
                    or stat.S_IFMT(item.external_attr >> 16) not in (0, stat.S_IFREG)):
                raise ValueError("bounded ordinary source ZIP member")
            body = archive.read(item)
            if len(body) != item.file_size:
                raise ValueError("complete source member")
            members[item.filename] = body
    bundle = json.loads(members["BUNDLE.json"])
    if (bundle.get("schema") != "hepta-fresh5-legacy-terminal235-inline-source-v1"
            or bundle.get("status") != "FROZEN_FOR_ONE_LEGACY_TERMINAL_COMPAT_QUALIFICATION"
            or bundle.get("request_id") != REQUEST_ID
            or bundle.get("study_identity") != STUDY_ID):
        raise ValueError("DRAFT or different request cannot execute")
    if bundle.get("files") != {n: pin(b) for n, b in members.items() if n != "BUNDLE.json"}:
        raise ValueError("complete inline source manifest")
    required = {"source/PROTOCOL.json", "INPUT_MANIFEST.json", "OWNER_REQUEST.json",
                "DATASET_BINDING.private.json", "BUNDLE.json"}
    protocol = json.loads(members["source/PROTOCOL.json"])
    source_files = protocol["source_files"]
    cache_names = {"cache/" + n for n in protocol["cache_prefix"]["files"]}
    native_name = "native/hepta-renewal-exp235-terminal"
    required |= cache_names | {native_name}
    if len(source_files) != 25 or len(cache_names) != 4 or set(members) != required | {"source/" + n for n in source_files}:
        raise ValueError("exact reviewed source closure")
    for name, expected_source in source_files.items():
        if pin(members["source/" + name]) != expected_source:
            raise ValueError("whole scientific source")
    if (protocol["status"] != "FROZEN_FOR_ONE_LEGACY_TERMINAL_COMPAT_QUALIFICATION"
            or protocol["study_identity"] != STUDY_ID
            or protocol["input_manifest"] != pin(members["INPUT_MANIFEST.json"])):
        raise ValueError("frozen numerical protocol and manifest")
    for name, expected_cache in protocol["cache_prefix"]["files"].items():
        if pin(members["cache/" + name]) != expected_cache:
            raise ValueError("fixed original closed prefix bytes")
    native = members[native_name]
    if (pin(native) != protocol["native_terminal"]["elf"] or native[:6] != b"\x7fELF\x02\x01"
            or int.from_bytes(native[18:20], "little") != 62):
        raise ValueError("existing whole x86-64 ELF identity")
    binding = json.loads(members["DATASET_BINDING.private.json"])
    ref = binding["canonical_ref"]
    if (not isinstance(ref, str) or ref.count("/") != 1
            or binding.get("private") is not True or binding.get("observed_version") != 1
            or binding.get("provider_version_parameter_locked") is not False
            or binding.get("authority") != "external_authenticated_whole_readback"):
        raise ValueError("original private v1 content provenance")
    owner, slug = ref.split("/")
    if (not owner or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for c in owner)
            or not slug or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in slug)):
        raise ValueError("fixed Dataset owner and basename")
    inputs = json.loads(members["INPUT_MANIFEST.json"])
    expected_inputs = {n: str(WORK_ROOT / "input" / protocol["input_member_names"][n])
                       for n in protocol["whole_inputs"]}
    expected_files = {protocol["input_member_names"][n]: p
                      for n, p in protocol["whole_inputs"].items()}
    if (len(inputs) != 6 or inputs != expected_inputs or binding["files"] != expected_files
            or bundle.get("dataset_binding") != pin(members["DATASET_BINDING.private.json"])):
        raise ValueError("fixed six content-pinned transport paths")
    request = json.loads(members["OWNER_REQUEST.json"])
    expected_request = {
        "schema": "hepta-fresh5-legacy-terminal-compat-owner-request-v1", "study_identity": STUDY_ID,
        "source_root": str(WORK_ROOT / "source"),
        "protocol_sha256": pin(members["source/PROTOCOL.json"])["sha256"],
        "inputs": str(WORK_ROOT / "INPUT_MANIFEST.json"), "output": str(WORK_ROOT / "owner"),
        "cache_root": str(WORK_ROOT / "cache"),
        "native_executable": str(WORK_ROOT / "native/hepta-renewal-exp235-terminal"),
    }
    if request != expected_request or bundle.get("owner_request") != pin(members["OWNER_REQUEST.json"]):
        raise ValueError("fixed one-owner invocation")
    if bundle.get("resources") != {
        "whole_cpu_seconds": 320, "whole_wall_seconds": 390,
        "bootstrap_inherited_cpu": [480, 485], "address_space_bytes": 2147483648,
        "file_size_bytes": 67108864, "export_bytes_max": MAX_EXPORT,
    }:
        raise ValueError("whole accounting and inherited resource profile")
    return members, bundle, protocol, request


def main(source_zip_b64, expected_bundle):
    os.umask(0o077)
    if not isinstance(source_zip_b64, str) or len(source_zip_b64) > (MAX_BUNDLE * 4 // 3 + 8):
        raise ValueError("bounded inline source")
    raw = base64.b64decode(source_zip_b64, validate=True)
    members, bundle, protocol, request = admit_bundle(raw, expected_bundle)
    # An existing root is spent, including failed/unknown executions. No cleanup,
    # replacement, new identity, alternate mount, or second observation is tried.
    WORK_ROOT.mkdir(mode=0o700, exist_ok=False)
    sync(WORK_ROOT.parent)
    EXPORT_ROOT.mkdir(mode=0o700, exist_ok=False)
    sync(EXPORT_ROOT.parent)
    exported = {}
    total = 0

    def export(name, body):
        nonlocal total
        if (name in exported or "/" in name or name in ("", ".", "..")
                or len(exported) >= 16 or total + len(body) > MAX_EXPORT):
            raise ValueError("bounded complete export")
        exported[name] = create(EXPORT_ROOT / name, body)
        total += len(body)

    result = {
        "schema": "hepta-fresh5-legacy-terminal235-notebook-final-v1", "request_id": REQUEST_ID,
        "study_identity": STUDY_ID, "status": "FAILED", "qualified": False,
        "source_bundle": expected_bundle, "external_returned": False,
        "complete_writer_cleanup": False, "whole_cpu_seconds": None,
        "no_automatic_retry": True, "fresh_entropy": 0, "provider_writes_by_payload": 0,
        "whole_clock_includes_bootstrap_and_export": True,
        "unmeasured_tail": "Final summary/manifest writes, Python exit and provider finalization; not reported as zero.",
    }
    external = None
    code = None
    try:
        export("SOURCE_BUNDLE.original.zip", raw)
        export("START.json", encoded({"request_id": REQUEST_ID, "source_bundle": expected_bundle,
            "owner_request": bundle["owner_request"], "dataset_binding": bundle["dataset_binding"],
            "mount_selection": "two predeclared metadata-only roots; one canonical identity; no recursive search",
            "provider_version_parameter_locked": False, "private_array_decodes_by_loader": 0}))
        parents = {WORK_ROOT}
        for name in sorted(members):
            target = WORK_ROOT / name
            if target.parent not in parents:
                target.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
                current = target.parent
                while current != WORK_ROOT:
                    parents.add(current)
                    current = current.parent
            create(target, members[name])
        for directory in sorted(parents, key=lambda p: len(p.parts), reverse=True):
            sync(directory)
        native_path = WORK_ROOT / "native/hepta-renewal-exp235-terminal"
        read_regular(native_path, 1 << 20, protocol["native_terminal"]["elf"])
        fd = os.open(native_path, os.O_RDONLY | os.O_NOFOLLOW)
        try:
            os.fchmod(fd, 0o700)
            os.fsync(fd)
            if stat.S_IMODE(os.fstat(fd).st_mode) != 0o700:
                raise ValueError("fixed native executable permission")
        finally:
            os.close(fd)
        sync(native_path.parent)
        export("NATIVE_STAGE.json", encoded({"elf": protocol["native_terminal"]["elf"],
            "mode": "0700", "executed": False,
            "closed_cache_files": protocol["cache_prefix"]["files"],
            "private_array_decodes": 0}))
        bind_mount(json.loads(members["DATASET_BINDING.private.json"]), export)
        hard = resource.getrlimit(resource.RLIMIT_CPU)[1]
        if hard != resource.RLIM_INFINITY and hard < 485:
            raise ValueError("original supervisor requires inherited hard CPU485")
        resource.setrlimit(resource.RLIMIT_CPU, (480, 485))
        resource.setrlimit(resource.RLIMIT_AS, (2147483648, 2147483648))
        resource.setrlimit(resource.RLIMIT_FSIZE, (67108864, 67108864))
        source = WORK_ROOT / "source"
        if "external_wait" in sys.modules:
            raise ValueError("fresh original observer import")
        sys.path.insert(0, str(source))
        observer = importlib.import_module("external_wait")
        if Path(observer.__file__).resolve() != source / "external_wait.py":
            raise ValueError("original observer origin")
        saved_argv = sys.argv
        sys.argv = [str(source / "external_wait.py"), str(WORK_ROOT / "OWNER_REQUEST.json"),
                    bundle["owner_request"]["sha256"], str(WORK_ROOT / "external")]
        try:
            code = observer.main()
            result["external_returned"] = True
            result["external_exit_code"] = code
        finally:
            sys.argv = saved_argv
        external_raw = read_regular(WORK_ROOT / "external" / "EXTERNAL_WAIT4.json", 1 << 20)
        external = json.loads(external_raw)
        export("EXTERNAL_WAIT4.original.json", external_raw)
        if external.get("request_sha256") != bundle["owner_request"]["sha256"]:
            raise ValueError("original observer result identity")
        clean = (external.get("owner_reaped") is True
                 and external.get("complete_writer_cleanup") is True
                 and external.get("whole_cost_complete") is True)
        result["complete_writer_cleanup"] = clean
        if clean:
            # Only the reaped writer's fixed, whole-pinned artifacts are read.
            # Unknown ownership does not authorize scanning or packaging paths.
            owner_raw = read_regular(WORK_ROOT / "owner" / "OWNER_FINAL.json", 1 << 20,
                                     external["owner_final"])
            owner = json.loads(owner_raw)
            if owner.get("request_sha256") != bundle["owner_request"]["sha256"]:
                raise ValueError("original owner result identity")
            export("OWNER_FINAL.original.json", owner_raw)
            result["scientific_status"] = owner.get("scientific_status")
            if owner.get("archive") is not None:
                archive_pin = {k: owner["archive"][k] for k in ("bytes", "sha256")}
                export("RESULTS.original.zip", read_regular(WORK_ROOT / "owner" / "RESULTS.zip",
                                                             64 << 20, archive_pin))
            for name in ("STDOUT.log", "STDERR.log"):
                export("EXTERNAL_" + name, read_regular(WORK_ROOT / "external" / name,
                                                       1 << 20, external["streams"][name]))
        else:
            result["status"] = "UNKNOWN_CLEANUP"
        result["qualified"] = bool(clean and code == 0 and external.get("qualified") is True)
    except BaseException as exc:
        result["error"] = {"type": type(exc).__name__, "message": str(exc)[:2048]}
        try:
            export("NOTEBOOK_FAILURE.txt", traceback.format_exc().encode()[:65536])
        except BaseException as retention:
            result["failure_retention_error"] = type(retention).__name__
        result["qualified"] = False
        if external is None and (WORK_ROOT / "external").exists():
            result["status"] = "UNKNOWN_OWNER"
    finally:
        own = resource.getrusage(resource.RUSAGE_SELF)
        self_cpu = own.ru_utime + own.ru_stime
        result["notebook_self_cpu_seconds"] = self_cpu
        result["wall_seconds"] = time.monotonic() - START_WALL
        if external is not None and result["complete_writer_cleanup"]:
            waited = external["waited_owner_and_waited_descendants_cpu_seconds"]
            result["waited_owner_and_waited_descendants_cpu_seconds"] = waited
            # external observer runs in this process: do not add its reported
            # self CPU again. The wait4 child usage includes the owner's children.
            result["whole_cpu_seconds"] = self_cpu + waited
        if result["qualified"]:
            result["qualified"] = bool(result["whole_cpu_seconds"] is not None
                and result["whole_cpu_seconds"] <= 320 and result["wall_seconds"] <= 390)
            result["status"] = "COMPLETE" if result["qualified"] else "FAILED_WHOLE_BUDGET"
        result["exports_before_final"] = dict(exported)
        export("NOTEBOOK_FINAL.json", encoded(result))
        files = [{"path": "fresh5_legacy_terminal235_v1/" + n, **q}
                 for n, q in sorted(exported.items())]
        manifest = {"schema": "hepta-artifact-manifest-v1", "request_id": REQUEST_ID, "files": files}
        create(EXPORT_ROOT / "EXECUTION_MANIFEST.json", encoded(manifest))
    print(json.dumps({"request_id": REQUEST_ID, "status": result["status"],
        "qualified": result["qualified"], "whole_cpu_seconds": result["whole_cpu_seconds"],
        "wall_seconds": result["wall_seconds"], "artifact_manifest": MANIFEST_NAME}, sort_keys=True), flush=True)
    return 0 if result["qualified"] else 1

