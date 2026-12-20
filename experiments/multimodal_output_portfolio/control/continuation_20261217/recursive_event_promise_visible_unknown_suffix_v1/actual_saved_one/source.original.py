"""Prepared saved-event compiler/replay carrier. No Torch or media generation.
One bounded local stdlib process; no subprocess, network, random source or adoption.
Only ROOT may execute this prepared source after complete input reception.
"""
from pathlib import Path
from fractions import Fraction as F
from types import ModuleType
import gc
import gzip
import hashlib
import io
import json
import lzma
import os
import resource
import signal
import stat
import sys
import time
import zipfile
import zlib

SCHEMA = "hepta.fixed677d.promise-saved-driver.v3"
PREPARATION_PROFILE = "hepta.fixed677d.promise-dataset-preparation.v1"
ADAPTER_REUSE_PROFILE = "hepta.fixed677d.promise-replay-adapter-reuse.v1"
COMPLETION_RESOURCE_PROFILE = {'id': 'hepta.fixed677d.promise-local-completion-budget.v1', 'work_cpu_seconds': 80, 'work_wall_seconds': 90, 'publication_cpu_seconds_from_same_start': 85, 'publication_wall_seconds_from_same_start': 96, 'cpu_rlimit_seconds': [90, 91], 'self_hard_exit_seconds': 98, 'unchanged_D_and_R_wall_guard_seconds': 100, 'allowed_execution_profile': 'local_cpython31216'}
PYTHON_PROFILES = {"local_cpython31216": (3, 12, 16), "colab_cpython31318": (3, 13, 18)}
MODULES = (
    "dyadic64_controller", "episode_policy_adapter", "recursive_event_ndu",
    "promise_event_compiler", "promise_event_adapter", "promise_event_replay")
VISIBILITIES = ("hidden_J", "J_visible_at_first_continuation")
MODES = ("declared_exact", "unknown_preaction_error_rate")
SUFFIX_PROFILE = "hepta.fixed677d.promise-visible-unknown-suffix.v1"
RUN_VISIBILITIES = ("J_visible_at_first_continuation",)
RUN_MODES = ("unknown_preaction_error_rate",)
CHECKPOINT = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
PLAN = "5134783afdd839794434024af0771bb0d59fca6b"
AUDIT = "b460be3b18021b5272352b6216726839f1e74013"
GRAPH_SHA = "13d760370ecf277fb6e59fef863695f84656a33250f9c8059982ad0aac16033d"
JOINT_OUTPUT_CAP = 28 << 20
BULK_DECODED_CAP = 12 << 20
INNER_TOTAL = 47311025
CAPS = {
    "source.original.py": 65536, "input.original.json": 65536,
    "input_admission.json": 131072,
    "source_originals/dyadic64_controller.py": 65536,
    "source_originals/episode_policy_adapter.py": 32768,
    "source_originals/recursive_event_ndu.py": 32768,
    "source_originals/promise_event_compiler.py": 65536,
    "source_originals/promise_event_adapter.py": 32768,
    "source_originals/promise_event_replay.py": 16384,
    "RESULT.json": 262144, "RECEIPT.json": 65536, "ARTIFACT_MANIFEST.json": 65536}
CAPS["prior_catalog_comparison.json"] = 65536
for _v in RUN_VISIBILITIES:
    for _p in ("p64", "all_A"):
        CAPS["catalog_" + _v + "_" + _p + ".json.gz"] = 4 << 20
    for _m in RUN_MODES:
        CAPS["replay_" + _v + "_" + _m + ".json.gz"] = 4 << 20
STATE = {"phase": "admission", "checks": 0, "aggregate_entered": 0,
         "aggregate_returned": 0, "catalogs_entered": 0, "catalogs_returned": 0,
         "replays_entered": 0, "replays_returned": 0, "replayed_events": 0,
         "public_alias_comparisons": 0, "compiler_checks": 0,
         "bulk_files_written": 0, "bulk_decoded_bytes": 0, "bulk_physical_bytes": 0,
         "dataset_preparations_entered": 0, "dataset_preparations_returned": 0,
         "adapter_preparations_entered": 0, "adapter_preparations_returned": 0,
         "adapter_after_checks": 0, "catalog_byte_comparisons": 0, "phase_timings": {},
         "source_start": None, "cpu_start": None}
EXTERNAL_COUNTERS = {}


class Limited(Exception):
    pass


def budget():
    if STATE["source_start"] is None:
        return
    wall = time.monotonic() - STATE["source_start"]
    cpu = time.process_time() - STATE["cpu_start"]
    maximum_wall, maximum_cpu = (96, 85) if STATE["phase"] == "publication" else (90, 80)
    if wall > maximum_wall or cpu > maximum_cpu:
        raise Limited("shared_work_or_publication_budget")
    counted = STATE["checks"] + STATE["compiler_checks"]
    counted += sum(getattr(module, name) for module, name in EXTERNAL_COUNTERS.values())
    if counted > 5000000:
        raise Limited("shared_check_budget_at_cooperative_boundaries")


def timed_phase(label, function, *args, **kwargs):
    """Account elapsed work, including a failed call, without a new/reset budget."""
    row = STATE["phase_timings"].setdefault(label, {
        "entered": 0, "returned": 0, "cpu_seconds": 0.0, "wall_seconds": 0.0})
    row["entered"] += 1
    started_cpu, started_wall = time.process_time(), time.monotonic()
    try:
        value = function(*args, **kwargs)
        row["returned"] += 1
        return value
    finally:
        row["cpu_seconds"] += time.process_time() - started_cpu
        row["wall_seconds"] += time.monotonic() - started_wall


def need(ok, reason):
    STATE["checks"] += 1
    budget()
    if not ok:
        raise ValueError(reason)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def pairs(rows):
    result = {}
    for k, v in rows:
        need(k not in result, "duplicate_key")
        result[k] = v
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def stable_tuple(value):
    return tuple(getattr(value, k) for k in
                 ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_mode"))


def read_pin(path, pin, cap):
    need(path.is_absolute() and ".." not in path.parts and not path.is_symlink(), "regular_input_path")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as handle:
        before = os.fstat(handle.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_size == pin["bytes"] <= cap, "input_size")
        raw = handle.read(cap + 1)
        after = os.fstat(handle.fileno())
    need(stable_tuple(before) == stable_tuple(after) == stable_tuple(path.lstat()), "input_stable")
    need(identity(raw) == {k: pin[k] for k in ("bytes", "sha256", "git_blob")}, "input_identity")
    return raw, stable_tuple(before)


def configure():
    STATE["source_start"], STATE["cpu_start"] = time.monotonic(), time.process_time()
    signal.signal(signal.SIGALRM, lambda *_: os._exit(124))
    signal.alarm(98)
    signal.signal(signal.SIGXCPU, lambda *_: (_ for _ in ()).throw(Limited("CPU_soft_limit")))
    limits = {}
    for name, kind, soft, hard in (
        ("AS", resource.RLIMIT_AS, 1 << 30, 1 << 30),
        ("CPU", resource.RLIMIT_CPU, 90, 91),
        ("FSIZE", resource.RLIMIT_FSIZE, 4 << 20, 4 << 20),
        ("NOFILE", resource.RLIMIT_NOFILE, 48, 48),
        ("CORE", resource.RLIMIT_CORE, 0, 0)):
        old_s, old_h = resource.getrlimit(kind)
        hh = hard if old_h == resource.RLIM_INFINITY else min(hard, old_h)
        ss = min(soft, hh) if old_s == resource.RLIM_INFINITY else min(soft, old_s, hh)
        resource.setrlimit(kind, (ss, hh))
        limits[name] = list(resource.getrlimit(kind))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    os.setpriority(os.PRIO_PROCESS, 0, max(15, os.getpriority(os.PRIO_PROCESS, 0)))
    return {"python": sys.version, "executable": sys.executable,
            "limits": limits, "affinity": sorted(os.sched_getaffinity(0)),
            "nice": os.getpriority(os.PRIO_PROCESS, 0),
            "process_scope": "this single application process", "child_processes_created": 0,
            "external_watchdog_enforced": False, "cgroup_enforced": False,
            "self_hard_exit_seconds": 98, "parent_or_cloud_resources_not_claimed": True,
            "completion_resource_profile": dict(COMPLETION_RESOURCE_PROFILE),
             "Python_patch_and_backend_equivalence_not_claimed": True,
             "python_flags": {"isolated": sys.flags.isolated, "no_site": sys.flags.no_site,
                              "dont_write_bytecode": sys.flags.dont_write_bytecode}}


class Output:
    def __init__(self, path):
        need(path.is_absolute() and path.parent.resolve() == path.parent
             and not path.exists() and not path.is_symlink(), "fresh_physical_output")
        path.mkdir(mode=0o700)
        (path / "source_originals").mkdir(mode=0o700)
        self.path, self.rows, self.total = path, {}, 0

    def save(self, name, raw):
        need(name in CAPS and name not in self.rows and type(raw) is bytes
             and len(raw) <= CAPS[name], "bounded_create_only_output")
        need(self.total + len(raw) <= JOINT_OUTPUT_CAP, "cumulative_output_budget")
        path = self.path / name
        with path.open("xb") as handle:
            need(handle.write(raw) == len(raw), "full_write")
            handle.flush()
            os.fsync(handle.fileno())
        need(path.read_bytes() == raw, "output_readback")
        self.rows[name] = identity(raw)
        self.total += len(raw)

    def json(self, name, value):
        self.save(name, canonical(value))

    def bulk_json(self, name, value):
        need(name.endswith(".json.gz") and STATE["bulk_files_written"] < 3, "three_suffix_bulk_outputs")
        encoder = json.JSONEncoder(sort_keys=True, separators=(",", ":"),
                                   ensure_ascii=True, allow_nan=False)
        decoded = bytearray()
        budget()
        for piece in encoder.iterencode(value, _one_shot=True):
            budget()
            if len(piece) > BULK_DECODED_CAP-1-len(decoded):
                raise Limited("decoded_bulk_exceeds_declared_12MiB_cap")
            decoded.extend(piece.encode())
        piece = None  # Release a potentially whole-document encoder chunk.
        decoded.extend(b"\n")
        payload = bytes(decoded)
        del decoded
        compressed = gzip.compress(payload, compresslevel=1, mtime=0)
        need(len(compressed) <= CAPS[name] and compressed[:2] == b"\x1f\x8b"
             and compressed[4:8] == b"\0"*4, "gzip_level1_mtime0_physical_cap")
        decoder = zlib.decompressobj(31)
        roundtrip = decoder.decompress(compressed, BULK_DECODED_CAP+1)
        need(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail
             and roundtrip == payload, "single_gzip_crc_and_complete_original_roundtrip")
        self.save(name, compressed)
        self.rows[name].update({
            "decoded": identity(payload), "decoded_cap_bytes": BULK_DECODED_CAP,
            "encoding": {"format": "gzip", "compresslevel": 1, "mtime": 0,
                         "single_member": True, "full_original_roundtrip_equal": True}})
        STATE["bulk_files_written"] += 1
        STATE["bulk_decoded_bytes"] += len(payload)
        STATE["bulk_physical_bytes"] += len(compressed)

    def finish(self, complete):
        self.json("ARTIFACT_MANIFEST.json", {
            "schema": SCHEMA + ".manifest", "complete": complete,
            "execution_unit_profile": SUFFIX_PROFILE, "complete_scope": "suffix_unit_only",
            "original_one_shot_status_changed": False,
            "files": [{"name": n, **p} for n, p in sorted(self.rows.items())],
            "manifest_excludes_itself": True, "caps": CAPS,
            "success_file_count_including_manifest": len(CAPS),
            "total_before_manifest": self.total, "sum_individual_caps_bytes": sum(CAPS.values()),
             "joint_output_cap_bytes": JOINT_OUTPUT_CAP})
        actual = set()
        for parent, dirs, names in os.walk(self.path, followlinks=False):
            for name in dirs:
                need(not (Path(parent) / name).is_symlink(), "output_directory_not_symlink")
            for name in names:
                p = Path(parent) / name
                need(not p.is_symlink() and p.is_file(), "output_regular")
                actual.add(str(p.relative_to(self.path)))
        need(actual == set(self.rows), "complete_actual_namespace")
        if complete:
            need(set(self.rows) == set(CAPS), "all_success_files_present")


def load_module(name, raw, filename):
    need(name in MODULES and name not in sys.modules, "explicit_module_registration")
    module = ModuleType(name)
    module.__file__ = str(filename)
    sys.modules[name] = module
    exec(compile(raw, str(filename), "exec"), module.__dict__)
    need("torch" not in sys.modules, "no_model_module")
    return module


def checked_replay_bundle(replays, monitor):
    views, descriptions, aliases, rows = {}, {}, {}, []
    for replay in replays:
        events = []
        for record in replay["events"]:
            view = record["public_view"]
            need(set(view) == set(monitor.PUBLIC_FIELDS)
                 and not any(k in view for k in monitor.PRIVATE_FIELDS_NEVER_PUBLIC),
                 "serialized_public_whitelist")
            key = (replay["domain"], replay["policy_root_key_hex"], record["kind"],
                   record["public_event_sha256"], record["action"], view["revealed_column_id"])
            body = canonical(view)
            previous = aliases.setdefault(key, body)
            need(previous == body, "same_public_information_has_same_export_across_J")
            STATE["public_alias_comparisons"] += 1
            token = identity(body)["sha256"]
            old = descriptions.setdefault(token, body)
            need(old == body, "public_view_hash_is_only_unambiguous_index")
            views[token] = view
            event = {k: v for k, v in record.items() if k != "public_view"}
            event["public_view_id"] = token
            events.append(event)
        item = {k: v for k, v in replay.items() if k != "events"}
        item["events"] = events
        rows.append(item)
    return {"schema": SCHEMA + ".replays", "record_visibility": "private_audit_only",
            "public_views": views, "columns": rows, "new_model_or_entropy_calls": 0}


def dataset_from_archive(data, spec, originals):
    """Read one explicitly declared application archive; never extract or execute it."""
    pin = spec["bundle_pin"]
    need(type(pin) is dict and set(pin) == {"xz", "stored_zip", "inner_count", "expanded_bytes"}
         and pin["inner_count"] == 25 and pin["expanded_bytes"] == INNER_TOTAL,
         "complete_frozen_bundle_identity_required")
    need(pin["xz"]["path"] == "originals.zip.xz" and data.name == pin["xz"]["path"]
         and pin["stored_zip"]["bytes"] <= 64 << 20, "declared_bundle_path_and_raw_cap")
    compressed, before = read_pin(data, pin["xz"], 4 << 20)
    originals.append((data, pin["xz"], 4 << 20, before))
    decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=64 << 20)
    plain, first = bytearray(), True
    while not decoder.eof:
        budget()
        chunk = decoder.decompress(compressed if first else b"", max_length=65536)
        first = False
        plain.extend(chunk)
        need(len(plain) <= pin["stored_zip"]["bytes"], "bounded_xz_expansion")
        need(decoder.eof or not decoder.needs_input, "one_complete_xz_stream")
    need(not decoder.unused_data and decoder.check == lzma.CHECK_CRC64,
         "single_crc64_xz_stream_no_trailing_data")
    raw = bytes(plain)
    del plain
    need(identity(raw) == pin["stored_zip"], "complete_stored_zip_identity")
    pins = {row["path"]: row for row in list(spec["metadata"].values()) + spec["graphs"]}
    need(len(pins) == 25 and sum(p["bytes"] for p in pins.values()) == INNER_TOTAL,
         "same_original_25_member_bytes")
    result = {}
    with zipfile.ZipFile(io.BytesIO(raw), "r") as archive:
        infos = archive.infolist()
        need(len(infos) == 25 and [i.filename for i in infos] == sorted(pins)
             and not archive.comment, "exact_sorted_archive_namespace")
        need(len(raw) == INNER_TOTAL + 22 + sum(76+2*len(n.encode()) for n in pins),
             "canonical_stored_zip_size_no_hidden_prefix_or_tail")
        for info in infos:
            budget()
            expected = pins[info.filename]
            need(info.compress_type == zipfile.ZIP_STORED and info.flag_bits == 0
                 and info.create_system == 3 and stat.S_ISREG(info.external_attr >> 16)
                 and not info.is_dir() and not info.extra and not info.comment
                 and info.file_size == info.compress_size == expected["bytes"],
                 "stored_regular_member")
            member = archive.read(info)
            need(identity(member) == {k: expected[k] for k in ("bytes", "sha256", "git_blob")},
                 "crc_and_original_member_identity")
            result[info.filename] = member
    return result, {"mode": "single_declared_xz_application_data",
                    "xz": identity(compressed), "stored_zip": identity(raw),
                    "inner_originals": 25, "inner_original_bytes": INNER_TOTAL,
                    "no_extraction_or_embedded_code_execution": True}


def admit_prior_prefix(spec, originals, observed):
    """Only immutable comparison/provenance input; no old partial state is resumed."""
    old = spec["prior_prefix"]
    root = Path(old["root"])
    need(root.is_absolute() and root.resolve() == root and root.is_dir()
         and old["normal_exit_code_as_observed_by_ROOT"] == 2,
         "fixed_terminated_prior_prefix")
    pins = old["files"]
    need(type(pins) is list and len(pins) == 19
         and len({p["path"] for p in pins}) == 19
         and sum(p["bytes"] for p in pins) == 5087709, "prior_exact19_originals")
    files, directories = set(), set()
    for parent, dirs, names in os.walk(root, followlinks=False):
        for name in dirs:
            path = Path(parent)/name
            need(not path.is_symlink(), "prior_namespace_no_symlink")
            directories.add(str(path.relative_to(root)))
        for name in names:
            files.add(str((Path(parent)/name).relative_to(root)))
    need(files == {p["path"] for p in pins} and directories == {"source_originals"},
         "prior_exact_terminated_namespace")
    kept, all_pins = {}, {p["path"]: p for p in pins}
    for pin in pins:
        name = pin["path"]
        need(not Path(name).is_absolute() and ".." not in Path(name).parts, "prior_relative_member")
        path = root/name
        raw, before = read_pin(path, pin, 4 << 20)
        originals.append((path, pin, 4 << 20, before))
        observed.append({"role": "prior_prefix/"+name, **identity(raw)})
        if name in ("ARTIFACT_MANIFEST.json", "RESULT.json", "RECEIPT.json", "input.original.json") or name.startswith("catalog_J_visible_"):
            kept[name] = raw
    manifest = parse(kept["ARTIFACT_MANIFEST.json"])
    rows = {r["name"]: r for r in manifest["files"]}
    need(manifest["complete"] is False and len(rows) == len(manifest["files"]) == 18
         and set(rows) == files-{"ARTIFACT_MANIFEST.json"}
         and manifest["total_before_manifest"]+len(kept["ARTIFACT_MANIFEST.json"]) == 5087709,
         "prior_failed_manifest_not_relabelled_success")
    for name, row in rows.items():
        need({k: row[k] for k in ("bytes", "sha256", "git_blob")} ==
             {k: all_pins[name][k] for k in ("bytes", "sha256", "git_blob")}, "prior_all_manifest_pins")
    need(all_pins["ARTIFACT_MANIFEST.json"]["git_blob"] == "c2e4e4f635a9d52035c7241863426337fc8593cf"
         and all_pins["source.original.py"]["git_blob"] == "341c3f19fcc418f8364ecb9c146b7dcec7cf8065"
         and all_pins["input.original.json"]["git_blob"] == "ab8ace9687676d934b7f893ddfbc0a56e3733175",
         "exact_completed_partial_source_input_manifest")
    previous = parse(kept["input.original.json"])
    comparable = dict(spec)
    comparable.pop("prior_prefix")
    comparable.pop("suffix_profile")
    comparable["output_caps"] = previous["output_caps"]
    need(comparable == previous, "same_scientific_data_six_modules_and_resource_profile")
    for name, pin in spec["modules"].items():
        need({k: all_pins["source_originals/"+name+".py"][k] for k in ("bytes", "sha256", "git_blob")} ==
             {k: pin[k] for k in ("bytes", "sha256", "git_blob")}, "same_six_executed_module_bytes")
    result, receipt = parse(kept["RESULT.json"]), parse(kept["RECEIPT.json"])
    need(result["complete"] is False and result["status"] == "UNKNOWN_PARTIAL"
         and result["error"] == {"type": "Limited", "message": "shared_work_or_publication_budget"}
         and receipt["complete"] is False and receipt["program_exit_code"] == 2,
         "old_exit2_and_resource_partial_preserved")
    counts = result["counters"]
    need(counts["catalogs_returned"] == 4 and counts["replays_returned"] == 70
         and counts["replayed_events"] == 8890 and counts["bulk_files_written"] == 7
         and counts["public_alias_comparisons"] == 8382, "old70_returned_only66_published")
    names = {"catalog_J_visible_at_first_continuation_"+p+".json.gz" for p in ("p64", "all_A")}
    need(names <= kept.keys(), "both_original_visible_catalog_bytes")
    return {name: kept[name] for name in names}, rows


def verify_catalog_postimage(writer, name, prior_raw, prior_rows):
    raw = (writer.path/name).read_bytes()
    need(raw == prior_raw[name], "recomputed_visible_catalog_complete_bytes_equal_prior")
    need(writer.rows[name] == {k: v for k, v in prior_rows[name].items() if k != "name"},
         "recomputed_catalog_physical_decoded_identity_and_encoding_equal")
    STATE["catalog_byte_comparisons"] += 1
    return {"name": name, "complete_physical_bytes_equal": True,
            "physical": identity(raw), "decoded": writer.rows[name]["decoded"],
            "fresh_full_roundtrip_passed": True}


def main():
    runtime = configure()
    writer, error, complete, loaded, result = None, None, False, {}, {}
    originals, source, input_raw, observed = [], None, None, []
    adapter_records = []
    try:
        need(len(sys.argv) == 6, "argv_sourceSHA_inputSHA_dataRoot_output")
        source_path = Path(__file__).resolve()
        base = source_path.parent
        source = source_path.read_bytes()
        input_path = base / "INPUT.json"
        input_raw = input_path.read_bytes()
        need(len(source) <= 65536 and len(input_raw) <= 65536
             and identity(source)["sha256"] == sys.argv[1]
             and identity(input_raw)["sha256"] == sys.argv[2], "source_and_input_identity")
        spec = parse(input_raw)
        need(spec["runtime_profile"] in PYTHON_PROFILES
             and sys.implementation.name == "cpython"
             and sys.version_info[:3] == PYTHON_PROFILES[spec["runtime_profile"]],
             "one_exact_predeclared_CPython_patch_profile")
        runtime["declared_python_profile"] = spec["runtime_profile"]
        need(spec["schema"] == SCHEMA + ".input" and spec["checkpoint_sha256"] == CHECKPOINT
             and spec["scientific_modes"] == list(MODES)
             and spec["visibilities"] == list(VISIBILITIES)
             and spec["source_files_are_data_except_six_pinned_modules"] is True
             and spec["preparation_profile"] == PREPARATION_PROFILE
             and spec["replay_adapter_profile"] == ADAPTER_REUSE_PROFILE
             and spec["completion_resource_profile"] == COMPLETION_RESOURCE_PROFILE
             and spec["runtime_profile"] == "local_cpython31216"
             and spec["suffix_profile"] == SUFFIX_PROFILE,
             "frozen_scope")
        need(spec["output_caps"] == CAPS and spec["joint_output_cap_bytes"] == JOINT_OUTPUT_CAP
             and spec["bulk_decoded_cap_bytes"] == BULK_DECODED_CAP
             and spec["new_model_or_entropy_or_optimizer_calls"] == 0, "frozen_caps_and_scope")
        data = Path(sys.argv[3])
        output = Path(sys.argv[4])
        need(sys.argv[5] == "SAVED_ONLY_NO_MODEL" and data.is_absolute()
             and data.resolve() == data and spec["transport_mode"] in ("directory", "single_xz"),
             "physical_input_and_explicit_mode")
        writer = Output(output)
        writer.save("source.original.py", source)
        writer.save("input.original.json", input_raw)
        prior_catalog_raw, prior_rows = admit_prior_prefix(spec, originals, observed)
        module_raw = {}
        need(set(spec["modules"]) == set(MODULES), "six_reviewed_dependencies")
        for name in MODULES:
            pin = spec["modules"][name]
            need(pin["path"] == name + ".py", "fixed_module_path")
            path = base / pin["path"]
            raw, before = read_pin(path, pin, 65536)
            module_raw[name] = raw
            originals.append((path, pin, 65536, before))
            observed.append({"role": name, **identity(raw)})
            writer.save("source_originals/" + name + ".py", raw)
        archive_members = None
        transport = {"mode": "directory", "compressed_size_not_claimed": True}
        if spec["transport_mode"] == "single_xz":
            archive_members, transport = dataset_from_archive(data, spec, originals)
        else:
            need(data.is_dir() and spec["bundle_pin"] is None, "explicit_directory_input")

        def data_read(pin, cap):
            if archive_members is not None:
                body = archive_members[pin["path"]]
                need(len(body) <= cap, "member_role_cap")
                return body
            path = data / pin["path"]
            body, before = read_pin(path, pin, cap)
            originals.append((path, pin, cap, before))
            return body

        metadata = {}
        need(set(spec["metadata"]) == {"controller", "audit", "real_tree_manifest"}, "three_fixed_metadata")
        for role, pin in spec["metadata"].items():
            need(pin["path"] == role + ".json", "metadata_path")
            raw = data_read(pin, 2 << 20)
            metadata[role] = raw
            observed.append({"role": role, **identity(raw)})
        need(identity(metadata["controller"])["git_blob"] == PLAN
             and identity(metadata["audit"])["git_blob"] == AUDIT
             and identity(metadata["real_tree_manifest"])["sha256"] == GRAPH_SHA, "fixed_actual_catalog")
        manifest = parse(metadata["real_tree_manifest"])
        need(manifest["complete"] is True and len(manifest["files"]) == 37
             and manifest["expected_success_file_count_including_manifest"] == 38,
             "complete_original_real_tree_manifest")
        manifest_rows = {row["name"]: row for row in manifest["files"]}
        expected_names = ["graphs/column_" + str(i).zfill(2) + ".json" for i in range(22)]
        need(len(spec["graphs"]) == 22 and [p["path"] for p in spec["graphs"]] == expected_names,
             "exact_22_graph_order")
        graph_inputs = []
        for pin in spec["graphs"]:
            row = manifest_rows[pin["path"]]
            need({k: pin[k] for k in ("bytes", "sha256", "git_blob")} ==
                 {k: row[k] for k in ("bytes", "sha256", "git_blob")}, "actual_manifest_graph_identity")
            raw = data_read(pin, 4 << 20)
            graph_inputs.append((raw, pin))
            observed.append({"role": pin["path"], **identity(raw)})
        need(sum(p["bytes"] for _, p in graph_inputs) == spec["graph_total_bytes"],
             "whole_graph_byte_sum")
        writer.json("input_admission.json", {
            "schema": SCHEMA + ".admission", "source": identity(source), "input": identity(input_raw),
            "files": observed, "all_complete_bytes_verified": True, "transport": transport,
            "transport_preparation_snapshot": spec["transport_preparation_snapshot"],
            "graph_git_ids_are_computed_member_identities_not_publication_claims": True})
        for name in MODULES:
            loaded[name] = load_module(name, module_raw[name], base / spec["modules"][name]["path"])
        D, A, R, C, M, P = (loaded[name] for name in MODULES)
        need(P.ADAPTER_REUSE_PROFILE == ADAPTER_REUSE_PROFILE, "same_replay_reuse_profile")
        D.START = R.START = STATE["source_start"]
        EXTERNAL_COUNTERS.update({"dyadic": (D, "COUNTS"), "recursive": (R, "CHECKS")})

        def compiler_guard():
            STATE["compiler_checks"] += 1
            budget()

        C.WORK_GUARD = compiler_guard
        original_aggregate = R.aggregate

        def aggregate(rows, profile):
            STATE["aggregate_entered"] += 1
            need(STATE["aggregate_entered"] <= 2304, "finite_aggregate_menu")
            value = original_aggregate(rows, profile)
            STATE["aggregate_returned"] += 1
            return value

        R.aggregate = aggregate
        STATE["phase"] = "saved_compilation_and_replay"
        catalog_summaries, replay_summaries = [], []
        carrier_bindings = {"driver": identity(source), "input": identity(input_raw),
                            "real_tree_manifest": identity(metadata["real_tree_manifest"])}
        carrier_bindings.update({name: identity(raw) for name, raw in module_raw.items()})
        STATE["dataset_preparations_entered"] += 1
        prepared = timed_phase("dataset_preparation", C.prepare_catalog_inputs,
                               metadata["controller"], metadata["audit"], graph_inputs, carrier_bindings)
        STATE["dataset_preparations_returned"] += 1
        preparation_record = C.prepared_record(prepared)
        need(preparation_record["schema"] == PREPARATION_PROFILE
             and preparation_record["columns"] == 22
             and len(preparation_record["carrier_bindings"]) == 9, "complete_bound_preparation")
        graph_domains = {}
        for family in prepared.families.values():
            for column in family.columns:
                graph_sha = dict(column.input_identity)["sha256"]
                need(graph_sha not in graph_domains, "one_original_graph_in_one_domain")
                graph_domains[graph_sha] = family.domain
        need(len(graph_domains) == 22
             and set(graph_domains) == {pin["sha256"] for _, pin in graph_inputs},
             "complete_verified_graph_domain_dispatch")
        catalog_comparisons = []
        for visibility in RUN_VISIBILITIES:
            STATE["catalogs_entered"] += 1
            lower = timed_phase("catalog_compilation", C.compile_prepared_catalog, prepared, visibility)
            STATE["catalogs_returned"] += 1
            timed_phase("bulk_publication", writer.bulk_json, "catalog_" + visibility + "_p64.json.gz",
                        timed_phase("catalog_serialization", C.catalog_record, lower))
            catalog_comparisons.append(timed_phase("catalog_postimage_comparison",
                verify_catalog_postimage, writer, "catalog_"+visibility+"_p64.json.gz",
                prior_catalog_raw, prior_rows))
            high_probabilities = {key: ["1", "1"] for key in lower.families}
            STATE["catalogs_entered"] += 1
            high = timed_phase("catalog_compilation", C.compile_prepared_catalog,
                               prepared, visibility, high_probabilities)
            STATE["catalogs_returned"] += 1
            timed_phase("bulk_publication", writer.bulk_json, "catalog_" + visibility + "_all_A.json.gz",
                        timed_phase("catalog_serialization", C.catalog_record, high))
            catalog_comparisons.append(timed_phase("catalog_postimage_comparison",
                verify_catalog_postimage, writer, "catalog_"+visibility+"_all_A.json.gz",
                prior_catalog_raw, prior_rows))
            writer.json("prior_catalog_comparison.json", {
                "schema": SUFFIX_PROFILE+".catalog-comparison", "complete": True,
                "prior_manifest_git": "c2e4e4f635a9d52035c7241863426337fc8593cf",
                "rows": catalog_comparisons, "prior_one_shot_exit_code": 2,
                "prior_prefix_used_only_as_comparison_not_replay_state": True})
            catalog_summaries.extend([dict(lower.summary), dict(high.summary)])
            for mode in RUN_MODES:
                replays, adapters = [], {}
                for domain in ("public_history", "actor_feature"):
                    STATE["adapter_preparations_entered"] += 1
                    need(STATE["adapter_preparations_entered"] <= 2, "two_suffix_adapter_keys")
                    adapters[domain] = timed_phase("adapter_preparation", P.prepare_replay_adapter,
                        prepared.identity, metadata["controller"], domain, lower, mode,
                        high if mode == "unknown_preaction_error_rate" else None)
                    STATE["adapter_preparations_returned"] += 1
                for raw, pin in graph_inputs:
                    STATE["replays_entered"] += 1
                    need(STATE["replays_entered"] <= 22, "finite_suffix_replay_menu")
                    replay = timed_phase("column_replay", P.replay_saved_column,
                        lower, metadata["controller"], raw, pin, probability_mode=mode,
                        all_A_catalog=high if mode == "unknown_preaction_error_rate" else None,
                        prepared_adapter=adapters[graph_domains[pin["sha256"]]])
                    STATE["replays_returned"] += 1
                    STATE["replayed_events"] += len(replay["events"])
                    need(len(replay["events"]) == 127, "complete_saved_event_replay")
                    replays.append(replay)
                for domain in ("public_history", "actor_feature"):
                    adapter_records.append(timed_phase("adapter_after_check",
                        P.verify_replay_adapter_after, adapters[domain]))
                    STATE["adapter_after_checks"] += 1
                timed_phase("bulk_publication", writer.bulk_json,
                            "replay_" + visibility + "_" + mode + ".json.gz",
                            timed_phase("public_bundle_validation", checked_replay_bundle, replays, M))
                replay_summaries.append({"visibility": visibility, "probability_mode": mode,
                                         "columns": len(replays), "events": 127*len(replays)})
                del replays, adapters
            del lower, high, high_probabilities
            gc.collect()
        need(STATE["dataset_preparations_entered"] == STATE["dataset_preparations_returned"] == 1
             and STATE["catalogs_returned"] == 2 and STATE["replays_returned"] == 22
             and STATE["replayed_events"] == 2794 and STATE["bulk_files_written"] == 3
             and STATE["adapter_preparations_entered"] == STATE["adapter_preparations_returned"] == 2
             and STATE["adapter_after_checks"] == len(adapter_records) == 2
             and STATE["catalog_byte_comparisons"] == 2
             and STATE["public_alias_comparisons"] == 2794,
             "complete_suffix_menu_only")
        need(C.prepared_record(prepared) == preparation_record, "prepared_identity_and_shape_after_all_consumers")
        for path, pin, cap, before in originals:
            raw, after = read_pin(path, pin, cap)
            need(before == after, "all_input_stat_and_bytes_unchanged")
        need(source_path.read_bytes() == source and input_path.read_bytes() == input_raw,
             "source_input_after")
        result = {"catalogs": catalog_summaries, "replays": replay_summaries,
                  "catalog_byte_comparisons": catalog_comparisons,
                  "preparation": preparation_record,
                  "all_input_bytes_and_stats_unchanged": True,
                  "bulk_outputs": {n: p for n, p in writer.rows.items() if n.endswith(".json.gz")}}
        complete = True
    except (Exception, MemoryError) as exc:
        error = {"type": type(exc).__name__, "message": str(exc)[:2048]}
    STATE["phase"] = "publication"
    try:
        if writer is None:
            print(json.dumps({"complete": False, "error": error, "no_output_namespace_claimed": True}))
            return 2
        result.update({
            "schema": SCHEMA + ".result", "complete": complete,
            "status": "SUFFIX_SAVED_EVENT_BRIDGE_VERIFIED" if complete else "UNKNOWN_PARTIAL",
            "execution_unit_profile": SUFFIX_PROFILE, "complete_scope": "suffix_unit_only",
            "original_one_shot_status_changed": False,
            "original_prefix_plus_suffix_menu_requires_independent_assembly": True,
            "error": error, "counters": dict(STATE),
            "replay_adapter_profile": ADAPTER_REUSE_PROFILE,
            "verified_adapter_postimages": adapter_records,
            "phase_timings_are_diagnostics_not_extra_or_reset_budgets": True,
            "reused_module_checks": {key: getattr(module, name)
                                    for key, (module, name) in EXTERNAL_COUNTERS.items()},
            "unknown_rate_public_point_claimed": False,
            "public_view_whitelist_consumed_by_replay": True if complete else None,
            "actual_T_model_caller_executed": False, "source_entropy_law_verified": False,
            "actual_terminal_quality_observed": False,
            "new_model_exp_log_sampling_or_optimization_calls": 0,
            "adoption_or_production": False, "runtime": runtime})
        writer.json("RESULT.json", result)
        writer.json("RECEIPT.json", {
            "schema": SCHEMA + ".receipt", "complete": complete,
            "execution_unit_profile": SUFFIX_PROFILE, "complete_scope": "suffix_unit_only",
            "program_exit_code": 0 if complete else 2,
            "cpu_seconds": time.process_time()-STATE["cpu_start"],
            "wall_seconds": time.monotonic()-STATE["source_start"],
            "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "runtime": runtime, "counters_pre_final_publication": dict(STATE),
            "new_model_or_remote_calls": 0, "final_namespace_requires_normal_exit_and_stdout": True})
        writer.finish(complete)
        print(json.dumps({"complete": complete, "files": len(writer.rows),
                          "bytes": writer.total, "checks": STATE["checks"],
                          "namespace_verified": True, "error": error}, sort_keys=True))
        return 0 if complete else 2
    except (Exception, MemoryError) as exc:
        print(json.dumps({"complete": False, "publication_error": type(exc).__name__,
                          "prefix_only": True, "normal_terminal_and_full_manifest_required": True}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
