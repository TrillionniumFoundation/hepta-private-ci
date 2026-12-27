"""Prepared bounded saved-TRAIN event scan; finalize all source/input pins before use.

No model, new threshold, RN, fitting, TEST, native execution or parameter writes.
Seven numerical modules are unchanged; the legal-index parser repair passed the fixed 15/72 and saved-world structure menus.
"""
from collections import Counter
from fractions import Fraction
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import resource
import signal
import stat
import sys
import time
import traceback
import types
import zipfile
import zlib

TASK = 'wsp3b67-local-e6-event-sweep-v2-q1'
FINALIZED_INPUT_IDENTITIES = True
SOURCE_ZIP = {'bytes': 96558, 'sha256': 'f64d64a4574cf9f249161f81e11c62e85fe84b59ef0ef789fc0a8ea8ae623d71'}
SOURCE_MANIFEST = {'bytes': 1897, 'sha256': '8451b08bae5ead788132ca9ac1925505d31f70dbdb80d30783e25bbe932579ee'}
DATA_ZIP = {"bytes":2225206,"sha256":"1fc5ff7789b9b2a4b85b34cb926222e3eb1fd686db79afb13dab0a380cd9d4cd"}
DATA_MANIFEST = {"bytes":93582,"sha256":"1ede3729cba873b2d06aa49ec8d19abe37267688c470ac5040e811ed662302cc"}
CAP = 4 << 20
INPUT_ZIP_CAP = 8 << 20
TOTAL_INPUT_CAP = 64 << 20
RAW_OUTPUT_CAP = 128 << 20
ARTIFACT_BUDGET = 7 << 20
MODULES = ("source_graph", "antichain_exact", "composite", "events", "saved",
           "adapter_io", "adapter_join", "adapter")
WORLDS = tuple(f"{i:04}" for i in range(128))
SOURCE_NAMES = {n + ".py" for n in MODULES} | {
    "KNOWN_ORIGINS.private.json", "INPUT_BINDING.json",
    "ADAPTER_TINY_RESULT.json", "ADAPTER_TINY_OUTER_RESULT.json"}
DATA_NAMES = {f"worlds/{w}.{ext}" for w in WORLDS for ext in ("json.gz", "fees.json")}
DATA_NAMES |= {f"actions/{w}.e6_actions.npy" for w in WORLDS}
DATA_NAMES |= {f"baseline/{w}.json" for w in WORLDS}
DATA_NAMES |= {f"thresholds/{w}.jsonl.gz" for w in WORLDS}
DATA_NAMES |= {"POOLED_BASELINE.json", "EVENT_PACKAGE_MANIFEST.json",
               "THRESHOLD_ROWS_MANIFEST.json", "THRESHOLD_RESULT.json"}
ADAPTER_FREEZE = {'bytes': 4356, 'sha256': '319d897e2c42e8103b7d5a915c250b51506b0c67dad9cfdfdbb5732e9f7d4197'}
TINY_RESULT = {'bytes': 17289, 'sha256': 'd30e04345b96464ebfb55d32f77ac3a17099f68b4bbf012901b007980cc31a65'}
TINY_OUTER_RESULT = {'bytes': 7444, 'sha256': '5a9de08d3ec7cc36156ab4f260748afc14dbffebed6cd201b4d49cb082040ade'}


FIXED_RUNTIME_IDENTITIES = {'ADAPTER_TINY_OUTER_RESULT.json': {'bytes': 7444, 'sha256': '5a9de08d3ec7cc36156ab4f260748afc14dbffebed6cd201b4d49cb082040ade'}, 'ADAPTER_TINY_RESULT.json': {'bytes': 17289, 'sha256': 'd30e04345b96464ebfb55d32f77ac3a17099f68b4bbf012901b007980cc31a65'}, 'KNOWN_ORIGINS.private.json': {'bytes': 78787, 'sha256': '942816856374d97e30144240fe77b2a0724535a17313fb536a66a9f8ab2c0f08'}, 'adapter.py': {'bytes': 10122, 'sha256': 'cf5d6153d885d6327b8c2e52ec59be30e55312472af28d2598386b345c5e9428'}, 'adapter_io.py': {'bytes': 14732, 'sha256': 'daadcfde93e4d51a7f2fa96c1bc6bfd497e237a432ec4e6196dd701d8ddea949'}, 'adapter_join.py': {'bytes': 12244, 'sha256': '61cc830e447b1ee3c08f992c856b226a0c8160dda75fccc32dfc07f244091374'}, 'antichain_exact.py': {'bytes': 16894, 'sha256': '9478581b4509884a6b3445f148e907143aa09f3ee58294c1eba46a5aa6cf8f3e'}, 'composite.py': {'bytes': 11098, 'sha256': 'd4c3ecc00737071bcf048512592865b339f82e926460ca3f504aaf4b4871b05b'}, 'events.py': {'bytes': 13259, 'sha256': '12d4845e1abd2ddcb01c2962360b98fa5afe26a5d60b6f7ed8ad5d99e539ea14'}, 'saved.py': {'bytes': 8082, 'sha256': '367cc7622cfe566c0ddd4e723f2c8c304cb3f7aeaa5be2c8fd41888ed07c841b'}, 'source_graph.py': {'bytes': 9924, 'sha256': '029b68cf4d50e3ed54f8d3512c74eb23d124eeba90a643e1f8ecc9dbcb2fbde3'}}

def need(value, text):
    if not value:
        raise ValueError(text)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def exact_json(value):
    if type(value) is Fraction:
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    raise TypeError(type(value).__name__)

def wire(value, compact=False):
    return (json.dumps(value, default=exact_json, sort_keys=True, ensure_ascii=True, allow_nan=False,
                       **({"separators": (",", ":")} if compact else {"indent": 2})) + "\n").encode("ascii")

def document(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, "DUPLICATE_JSON_KEY")
            out[key] = value
        return out
    def bad(_):
        raise ValueError("NONFINITE_JSON")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)

def version(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_mode, s.st_nlink)

def read(path, cap, expected=None, old_version=None):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path, "BOUND_REGULAR_PATH")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        first = os.fstat(fd)
        need(stat.S_ISREG(first.st_mode) and first.st_nlink == 1 and 0 <= first.st_size <= cap,
             "REGULAR_SINGLE_LINK_CAP")
        parts, left = [], first.st_size
        while left:
            chunk = os.read(fd, min(left, 65536))
            need(bool(chunk), "SHORT_READ")
            parts.append(chunk)
            left -= len(chunk)
        need(os.read(fd, 1) == b"", "FILE_GREW")
        last = os.fstat(fd)
    finally:
        os.close(fd)
    raw = b"".join(parts)
    need(version(first) == version(last) == version(path.lstat()), "FILE_CHANGED_DURING_READ")
    need(old_version is None or old_version == version(first), "FILE_VERSION_CHANGED")
    need(expected is None or pin(raw) == expected, "FILE_CONTENT_IDENTITY")
    return raw, version(first)

def put(path, raw):
    need(len(raw) <= CAP, "ARTIFACT_FILE_CAP")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    read(path, CAP, pin(raw))
    return pin(raw)

def no_models():
    forbidden = ("numpy", "torch", "scipy", "hepta", "tensorflow", "transformers")
    need(not any(n == p or n.startswith(p + ".") for n in sys.modules for p in forbidden), "NO_MODEL_IMPORTS")

def limit(kind, soft, hard):
    old_soft, old_hard = resource.getrlimit(kind)
    cap = lambda old, new: new if old == resource.RLIM_INFINITY else min(old, new)
    new_hard = cap(old_hard, hard)
    resource.setrlimit(kind, (min(cap(old_soft, soft), new_hard), new_hard))



def identity(value):
    need(type(value) is dict and set(value) == {"bytes", "sha256"}
         and type(value["bytes"]) is int and 0 <= value["bytes"] <= TOTAL_INPUT_CAP
         and type(value["sha256"]) is str and len(value["sha256"]) == 64
         and all(c in "0123456789abcdef" for c in value["sha256"]), "FINAL_EXACT_PIN")
    return value


def closed_zip(raw, manifest_name, expected_manifest, expected_names):
    need(len(raw) <= INPUT_ZIP_CAP, "INPUT_ZIP_COMPRESSED_CAP")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        need(len(infos) == len(expected_names) + 1
             and {x.filename for x in infos} == set(expected_names) | {manifest_name},
             "EXACT_CLOSED_ZIP_NAMESPACE")
        need(not archive.comment and sum(x.file_size for x in infos) <= TOTAL_INPUT_CAP,
             "BOUNDED_EXPANDED_ZIP")
        for item in infos:
            name = PurePosixPath(item.filename)
            need(str(name) == item.filename and not name.is_absolute() and ".." not in name.parts
                 and not item.is_dir() and not item.flag_bits & 1
                 and item.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                 and 0 <= item.file_size <= 32 << 20
                 and stat.S_IFMT(item.external_attr >> 16) in (0, stat.S_IFREG), "REGULAR_ZIP_MEMBER")
        manifest_raw = archive.read(manifest_name)
        need(pin(manifest_raw) == identity(expected_manifest), "INPUT_MANIFEST_IDENTITY")
        manifest = document(manifest_raw)
        need(type(manifest.get("files")) is dict and set(manifest["files"]) == set(expected_names),
             "ALL_MANIFEST_MEMBERS")
        payloads = {}
        for name in sorted(expected_names):
            member = archive.read(name)
            need(pin(member) == identity(manifest["files"][name]), "MEMBER_CRC_AND_SHA")
            payloads[name] = member
        need(type(manifest.get("payload_bytes")) is int
             and sum(map(len, payloads.values())) == manifest["payload_bytes"], "EXPANDED_PAYLOAD_TOTAL")
        return manifest, payloads


def inherited_menu_gate(source):
    need(pin(source["ADAPTER_TINY_RESULT.json"]) == TINY_RESULT
         and pin(source["ADAPTER_TINY_OUTER_RESULT.json"]) == TINY_OUTER_RESULT,
         "EXACT_PREVIOUS_SYNTHETIC_RECEIPTS")
    tiny = document(source["ADAPTER_TINY_RESULT.json"])
    outer = document(source["ADAPTER_TINY_OUTER_RESULT.json"])
    need(tiny["passed"] is True and tiny["source_after_equal"] is True and not tiny["after_errors"]
         and wire(tiny["source_before"], compact=True) == wire(tiny["source_after"], compact=True),
         "INHERITED_SYNTHETIC_AFTER_GATE")
    menu = tiny["menu"]
    need(menu["passed"] is True and type(menu["methods"]) is int and menu["methods"] == 15
         and wire(menu["api"], compact=True) == wire({"attempts": 72, "returns": 17, "expected_refusals": 55}, compact=True)
         and type(menu["independent_synthetic_root_forwards"]) is int
         and menu["independent_synthetic_root_forwards"] == 4, "EXACT_REPAIRED_15_72_MENU")
    structure = tiny["structure"]
    need(structure["passed"] is True and structure["world"] == "0000"
         and structure["physical_states"] == 554 and structure["augmented_states"] == 569
         and structure["original_rows"] == 9 and structure["continuation_assignments"] == 6
         and structure["join_attempts"] == 2 and structure["join_returns"] == 1
         and structure["expected_refusals"] == 1 and structure["original_data_mutated"] is False
         and structure["new_event_calls"] == structure["new_threshold_RN_calls"] == 0
         and structure["new_model_calls"] == structure["new_PMF_decode_or_forward_calls"] == 0,
         "FIXED_REAL_FIRST_WORLD_WIRE_RECOVERY_PASSED")
    for name in MODULES:
        need(pin(source[name + ".py"]) == menu["same_byte_source_pins"][name + ".py"],
             "RUNTIME_SAME_BYTES_AS_QUALIFIED_ADAPTER")
    need(outer["passed"] is True and type(outer["inner_exit_code"]) is int and outer["inner_exit_code"] == 0
         and outer["error"] is None and outer["all_before_mappings_unchanged"] is True
         and outer["stdlib_after_equal"] is True, "PINNED_PRIOR_OUTER_RESULT")
    return {"reused_without_rerun": True, "tiny": TINY_RESULT, "outer": TINY_OUTER_RESULT,
            "new_synthetic_invocations": 0}


def gzip_lines(rows, output_counts, tag):
    buffer = io.BytesIO()
    count = total = 0
    with gzip.GzipFile(fileobj=buffer, mode="wb", mtime=0, compresslevel=6) as stream:
        for row in rows:
            raw = wire(row, compact=True)
            need(len(raw) <= 1 << 20, "ONE_EXACT_OUTPUT_ROW_CAP")
            total += len(raw)
            need(total <= RAW_OUTPUT_CAP
                 and output_counts["all_decoded_output_bytes"] + len(raw) <= RAW_OUTPUT_CAP,
                 "ALL_EXACT_OUTPUT_BYTES_CAP")
            output_counts["all_decoded_output_bytes"] += len(raw)
            stream.write(raw)
            need(buffer.tell() <= CAP, "GZIP_ARTIFACT_CAP_DURING_WRITE")
            count += 1
    raw = buffer.getvalue()
    need(len(raw) <= CAP, "GZIP_ARTIFACT_FINAL_CAP")
    output_counts[tag + "_rows"] = count
    output_counts[tag + "_decoded_bytes"] = total
    output_counts[tag + "_gzip_bytes"] = len(raw)
    return raw


def event_rows(world_events, worlds):
    for world, item in zip(worlds, world_events):
        for word, changes in sorted(item["events"].items()):
            yield {"kind": "endpoint", "world": world, "parameter_word": word,
                   "parameter_word_hex": f"{word:016x}", "term_count": len(changes)}
            for (reward, calls), delta in sorted(changes.items()):
                yield {"kind": "delta", "world": world, "parameter_word": word,
                       "reward": reward, "calls": calls, "mass_change": delta}


def pooled_rows(events):
    for word, changes in sorted(events.items()):
        yield {"kind": "endpoint", "parameter_word": word,
               "parameter_word_hex": f"{word:016x}", "term_count": len(changes)}
        for (reward, calls), delta in sorted(changes.items()):
            yield {"kind": "delta", "parameter_word": word, "reward": reward,
                   "calls": calls, "mass_change": delta}


def evidence_zip(payloads):
    need(type(payloads) is dict and set(payloads) == {"WORLD_EVENTS.jsonl.gz", "POOLED_EVENTS.jsonl.gz",
         "WORLD_DIAGNOSTICS.json", "INPUT_BINDING.json"}
         and all(type(v) is bytes for v in payloads.values()), "FIXED_FLAT_EVIDENCE_NAMESPACE")
    manifest = {"schema": "hepta.e6.event-sweep.private-evidence.v1",
                "files": {name: pin(raw) for name, raw in sorted(payloads.items())}}
    complete = dict(payloads, MANIFEST=wire(manifest))
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_STORED, allowZip64=False) as archive:
        for name, raw in sorted(complete.items()):
            item = zipfile.ZipInfo("MANIFEST.json" if name == "MANIFEST" else name,
                                   date_time=(1980, 1, 1, 0, 0, 0))
            item.create_system = 3
            item.external_attr = (stat.S_IFREG | 0o600) << 16
            archive.writestr(item, raw)
            need(buffer.tell() <= CAP, "PRIVATE_EVIDENCE_ZIP_CAP")
    raw = buffer.getvalue()
    need(len(raw) <= CAP, "CLOSED_EVIDENCE_ZIP_CAP")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        need(len(archive.infolist()) == len(payloads) + 1, "OUTPUT_ZIP_MEMBERS")
        for name, expected in manifest["files"].items():
            need(pin(archive.read(name)) == expected, "OUTPUT_ZIP_CRC_AND_SHA")
        need(archive.read("MANIFEST.json") == wire(manifest), "OUTPUT_ZIP_MANIFEST")
    return raw



def main():
    started, cpu_started = time.monotonic(), time.process_time()
    os.umask(0o077)
    work = Path.cwd().resolve(strict=True)
    tracked, artifacts, environment, phase_costs = {}, {}, {}, {}
    counts, output_counts = Counter(), Counter()
    component_state, component_result = {}, None
    result = {"schema": "hepta.e6.saved-event-curve-local.result.v1", "task_id": TASK,
              "passed": False, "phase": "preflight", "data_component_started": False,
              "new_worlds": 0, "new_model_Actor_hidden_calls": 0,
              "new_RN_threshold_calls": 0, "Core_calls": 0, "native_calls": 0,
              "fit_calls": 0, "TEST_queries": 0, "parameter_writes": 0,
              "new_synthetic_menu_invocations": 0, "decision": None,
              "candidate_authorized": False, "actual_NumPy_candidate_equivalence": False}
    def checked(path, cap, expected=None):
        path = Path(path)
        need(str(path) not in tracked, "ONE_BEFORE_READ_PER_FILE")
        raw, old = read(path, cap, expected)
        tracked[str(path)] = {"identity": pin(raw), "version": old, "cap": cap}
        return raw
    def publish(name, raw):
        need(name not in artifacts and Path(name).name == name, "FRESH_FLAT_ARTIFACT")
        need(sum(p["bytes"] for p in artifacts.values()) + len(raw) <= ARTIFACT_BUDGET,
             "DECLARED_ARTIFACT_TOTAL_CAP")
        artifacts[name] = put(work / name, raw)
        return artifacts[name]
    try:
        need(sys.implementation.name == "cpython" and sys.version_info >= (3, 11)
             and not sys.flags.optimize and sys.platform == "linux", "LINUX_CPYTHON_STDLIB")
        no_models()
        limit(resource.RLIMIT_CPU, 120, 125)
        limit(resource.RLIMIT_AS, 512 << 20, 512 << 20)
        limit(resource.RLIMIT_FSIZE, CAP, CAP)
        need(resource.getrlimit(resource.RLIMIT_CPU) == (120, 125)
             and resource.getrlimit(resource.RLIMIT_AS) == (512 << 20, 512 << 20)
             and resource.getrlimit(resource.RLIMIT_FSIZE) == (CAP, CAP), "EXACT_INNER_RESOURCE_LIMITS")
        def expire(*_):
            raise TimeoutError("EVENT_SCAN_INNER_ALARM_150_SECONDS")
        signal.signal(signal.SIGALRM, expire)
        def cpu_expire(*_):
            raise TimeoutError("EVENT_SCAN_CPU_SOFT_LIMIT_120_SECONDS")
        signal.signal(signal.SIGXCPU, cpu_expire)
        signal.alarm(150)
        sys.set_int_max_str_digits(100000)
        need(FINALIZED_INPUT_IDENTITIES is True, "PREPARED_TEMPLATE_NOT_EXECUTABLE")
        for value in (SOURCE_ZIP, SOURCE_MANIFEST, DATA_ZIP, DATA_MANIFEST):
            identity(value)
        inputs = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
        need(inputs.is_absolute() and inputs.resolve(strict=True) == inputs
             and {p.name for p in inputs.iterdir()} == {"SOURCE_PAYLOAD.zip", "EVENT_SCAN_INPUTS.private.zip"},
             "EXACT_PRIVATE_INPUT_ROOT")
        need(len(sys.argv) == 3 and sys.flags.isolated and sys.flags.no_site
             and sys.dont_write_bytecode, "ISOLATED_LOCAL_APPROVED_ENTRY")
        request_raw = checked(work.parent / "REQUEST.json", 65536)
        approval_raw = checked(work.parent / "ROOT_APPROVAL.json", 65536)
        need(pin(request_raw)["sha256"] == sys.argv[1]
             and pin(approval_raw)["sha256"] == sys.argv[2], "ORIGINAL_LOCAL_CONTROL_BYTES")
        request, approval = document(request_raw), document(approval_raw)
        own_path = Path(__file__).absolute()
        own_raw = checked(own_path, 262144)
        need(request["schema"] == "hepta.e6.local-event-request.v1"
             and request["operation_key"] == TASK and request["entry"] == pin(own_raw)
             and request["source_zip"] == SOURCE_ZIP and request["data_zip"] == DATA_ZIP
             and approval["authorized"] is True and type(approval["allowed_runs"]) is int
             and approval["allowed_runs"] == 1 and approval["request"] == pin(request_raw)
             and approval["entry"] == pin(own_raw), "ONE_BOUND_LOCAL_SCIENTIFIC_EXECUTION")
        proof_description = request["original_cloud_failure_review"]
        proof_raw = checked(Path(proof_description["path"]), 1 << 20, proof_description["identity"])
        proof = document(proof_raw)
        need(proof["schema"] == "hepta.e6.event-cloud-pre-science-failure-review.v1"
             and proof["passed"] is True
             and proof["source_bound_failure"]["scientific_wrapper_not_reached_by_original_invocation"] is True
             and proof["source_bound_failure"]["partial_upload_absence_inferred"] is False
             and proof["original_controller_terminal"]["exit_code"] == 0
             and proof["original_controller_terminal"]["state"] == "succeeded"
             and proof["original_cloud_history_preserved"] is True,
             "SOURCE_BOUND_PRE_SCIENCE_FAILURE_AND_ENDED_CONTROLLER")
        previous = request["previous_local_failure"]
        previous_result = document(checked(Path(previous["result"]["path"]), 1 << 20,
                                            previous["result"]["identity"]))
        previous_terminal = document(checked(Path(previous["terminal"]["path"]), 1 << 20,
                                              previous["terminal"]["identity"]))
        need(previous_result["task_id"] == "wsp3b67-local-e6-event-sweep-v1-q1"
             and previous_result["passed"] is False
             and previous_result["source_and_inputs_after_equal"] is True
             and previous_result["failure"]["type"] == "ContractError"
             and previous_result["failure"]["message"] == "FULL_SIX_ACTION_MASK"
             and previous_result["component_state"]["completed_worlds"] == 0
             and previous_terminal["state"] == "failed" and previous_terminal["exit_code"] == 1,
             "PRESERVED_ORIGINAL_WIRE_FAILURE_AND_ENDED_LOCAL_PROCESS")
        expected_profile = {"address_space_bytes": 512 << 20, "affinity_count": 1,
            "aggregate_memory_or_CPU_quota_claimed": False, "cgroup_enforced": False,
            "cpu_hard_seconds": 125, "cpu_soft_seconds": 120, "file_bytes": CAP,
            "name": "local-cpu-process-event120-as512m-v1", "nice": 19,
            "scope": "local-scientific-process", "inner_alarm_seconds": 150,
            "outer_wall_seconds": 180, "termination_grace_seconds": 5}
        need(request["resource_contract"] == expected_profile
             and len(os.sched_getaffinity(0)) == 1 and os.getpriority(os.PRIO_PROCESS, 0) == 19,
             "ACTUAL_LOCAL_CPU_AFFINITY_NICE_AND_DECLARED_LIMITS")

        environment = {"schema": "hepta.e6.event-sweep-local.environment.v1",
            "python": sys.version, "python_executable": sys.executable, "implementation": sys.implementation.name,
            "actual_source": pin(own_raw), "local_execution_request": pin(request_raw), "local_process_profile": expected_profile,
            "inner_rlimits_actual": {n: list(resource.getrlimit(getattr(resource, n)))
                                  for n in ("RLIMIT_CPU", "RLIMIT_AS", "RLIMIT_FSIZE")},
            "affinity": sorted(os.sched_getaffinity(0)), "nice": os.getpriority(os.PRIO_PROCESS, 0),
            "float_info": {k: getattr(sys.float_info, k) for k in ("radix", "mant_dig", "min_exp", "max_exp", "rounds")},
            "zlib_compile": zlib.ZLIB_VERSION, "zlib_runtime": zlib.ZLIB_RUNTIME_VERSION,
            "observed_direct_dependencies": {}, "whole_interpreter_closure_attested": False,
            "scope": "local scientific process; outer runtime inventory and finalization separately recorded"}
        need(environment["float_info"] == {"radix": 2, "mant_dig": 53, "min_exp": -1021,
             "max_exp": 1024, "rounds": 1}, "ORIGINAL_BINARY64_JSON_WORD_FORMAT")
        executable = Path(sys.executable).resolve(strict=True)
        environment["executable_identity"] = pin(checked(executable, 128 << 20))
        for module in (gzip, hashlib, io, json, resource, stat, time, zipfile, zlib):
            location = getattr(module, "__file__", None)
            if location:
                location = Path(location).resolve(strict=True)
                if str(location) not in tracked:
                    checked(location, CAP)
                environment["observed_direct_dependencies"][module.__name__] = tracked[str(location)]["identity"]
            else:
                environment["observed_direct_dependencies"][module.__name__] = {"builtin": True}
        source_raw = checked(inputs / "SOURCE_PAYLOAD.zip", INPUT_ZIP_CAP, SOURCE_ZIP)
        source_manifest, source = closed_zip(source_raw, "SOURCE_MANIFEST.json", SOURCE_MANIFEST, SOURCE_NAMES)
        need(source_manifest["schema"] == "hepta.e6.event-sweep.runtime-source.v1"
             and source_manifest["qualified_adapter_freeze"] == ADAPTER_FREEZE,
             "EXACT_QUALIFIED_RUNTIME_SOURCE_BUNDLE")
        for name, expected in FIXED_RUNTIME_IDENTITIES.items():
            need(pin(source[name]) == expected, "IMMUTABLE_QUALIFIED_SOURCE_OR_RECEIPT:" + name)
        result["inherited_synthetic_qualification"] = inherited_menu_gate(source)
        for name in MODULES:
            need(name not in sys.modules, "FRESH_RUNTIME_MODULE_NAMESPACE")
            module = types.ModuleType(name)
            module.__file__ = "<same-byte-source:" + name + ".py>"
            sys.modules[name] = module
            exec(compile(source[name + ".py"], module.__file__, "exec"), module.__dict__)
        phase_costs["source_and_environment_preflight"] = {
            "cpu_seconds": time.process_time() - cpu_started, "wall_seconds": time.monotonic() - started}
        data_raw = checked(inputs / "EVENT_SCAN_INPUTS.private.zip", INPUT_ZIP_CAP, DATA_ZIP)
        data_manifest, data = closed_zip(data_raw, "MANIFEST.json", DATA_MANIFEST, DATA_NAMES)
        need(data_manifest["schema"] == "hepta.e6.event-sweep.inputs.v1"
             and data_manifest["world_ids"] == list(WORLDS)
             and type(data_manifest["payload_count"]) is int and data_manifest["payload_count"] == 644,
             "COMPLETE_FIXED_TRAIN_PACKAGE")
        result.update(phase="qualified_adapter", data_component_started=True)
        before_cpu, before_wall = time.process_time(), time.monotonic()
        component_result = sys.modules["adapter"].run(data, source["INPUT_BINDING.json"],
                                                     source["KNOWN_ORIGINS.private.json"], counts, component_state)
        phase_costs["event_adapter"] = {"cpu_seconds": time.process_time() - before_cpu,
                                      "wall_seconds": time.monotonic() - before_wall}
        summary = component_result["summary"]
        need(summary["arithmetic_passed"] is True and summary["decision"] is None
             and summary["executable_candidate"] is None and summary["adoption_authorized"] is False
             and summary["parameter_writes"] == 0 and summary["all_intervals_retained"] is True,
             "COMPLETE_RESEARCH_ONLY_EVENT_RESULT")
        need(len(component_result["world_events"]) == len(component_result["world_records"]) == 128
             and len(component_result["curve"]) == summary["curve_cells"], "FULL_WORLD_AND_CURVE_OUTPUT")

        result["phase"] = "complete_private_output_serialization"
        before_cpu, before_wall = time.process_time(), time.monotonic()
        curve_raw = gzip_lines(component_result["curve"], output_counts, "curve")
        need(output_counts["curve_rows"] == summary["curve_cells"], "EVERY_CURVE_CELL_SERIALIZED")
        world_raw = gzip_lines(event_rows(component_result["world_events"], WORLDS),
                               output_counts, "world_event_records")
        pooled_raw = gzip_lines(pooled_rows(component_result["pooled_events"]),
                                output_counts, "pooled_event_records")
        diagnostics_raw = wire({"schema": "hepta.e6.event-sweep.world-diagnostics.v1",
            "worlds": component_result["world_records"], "maximum_parameter_word": summary["parameter_last_word"],
            "rank_unproved_rows": summary["rank_unproved_rows"]})
        need(len(diagnostics_raw) <= 1 << 20, "BOUNDED_WORLD_DIAGNOSTICS")
        output_counts["all_decoded_output_bytes"] += len(diagnostics_raw) + len(source["INPUT_BINDING.json"])
        need(output_counts["all_decoded_output_bytes"] <= RAW_OUTPUT_CAP, "ALL_SERIALIZED_RECORDS_CAP")
        private_raw = evidence_zip({"WORLD_EVENTS.jsonl.gz": world_raw,
            "POOLED_EVENTS.jsonl.gz": pooled_raw, "WORLD_DIAGNOSTICS.json": diagnostics_raw,
            "INPUT_BINDING.json": source["INPUT_BINDING.json"]})
        need(len(curve_raw) + len(private_raw) <= 6 << 20, "PAYLOAD_LEAVES_ONE_MIB_CONTROL_RESERVE")
        publish("CURVE.private.jsonl.gz", curve_raw)
        publish("EVENTS.private.zip", private_raw)
        phase_costs["complete_private_output_serialization"] = {
            "cpu_seconds": time.process_time() - before_cpu, "wall_seconds": time.monotonic() - before_wall}
        result.update(phase="pending_outer_after", scientific_component_completed=True)
    except BaseException as exc:
        result["failure"] = {"type": type(exc).__name__, "message": str(exc)[:8192],
                             "traceback": traceback.format_exc(limit=20)[-32768:]}
        result["scientific_component_completed"] = component_result is not None
    finally:
        alarm_remaining = signal.alarm(0)
        cleanup_started, cleanup_cpu = time.monotonic(), time.process_time()
        after, after_errors = {}, []
        for path, before in sorted(tracked.items()):
            try:
                raw, found = read(path, before["cap"], before["identity"], before["version"])
                after[path] = {"identity": pin(raw), "version": found, "cap": before["cap"]}
            except BaseException as exc:
                after_errors.append({"path": path, "type": type(exc).__name__, "message": str(exc)[:4096]})
        try:
            no_models()
        except BaseException as exc:
            after_errors.append({"path": "<sys.modules>", "type": type(exc).__name__, "message": str(exc)})
        complete = (result["phase"] == "pending_outer_after" and "failure" not in result
                    and not after_errors and wire(tracked, compact=True) == wire(after, compact=True)
                    and set(artifacts) == {"CURVE.private.jsonl.gz", "EVENTS.private.zip"})
        result.update(passed=complete, phase="completed" if complete else "failed",
            summary=component_result["summary"] if complete else None,
            component_state=component_state, counters=dict(counts), output_counters=dict(output_counts),
            source_and_inputs_before=tracked, source_and_inputs_after=after,
            source_and_inputs_after_equal=not after_errors and wire(tracked, compact=True) == wire(after, compact=True),
            after_errors=after_errors, automatic_retry=False, inner_alarm_seconds=150,
            inner_alarm_remaining_when_cancelled=alarm_remaining,
            inner_alarm_does_not_cover_final_after_and_reporting=True,
            independent_trusted_original_terminal_and_collection_required=True,
            task_owned_runtime_release_required=False, execution_backend="local", original_cloud_task_not_replayed=True)
        phase_costs["source_and_environment_after"] = {
            "cpu_seconds": time.process_time() - cleanup_cpu, "wall_seconds": time.monotonic() - cleanup_started}
        environment["source_and_inputs_after_equal"] = result["source_and_inputs_after_equal"]
        environment["after_errors"] = after_errors
        environment["maxrss"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        environment["maxrss_unit"] = "KiB on this required Linux process"
        result.update(cpu_seconds=time.process_time() - cpu_started, wall_seconds=time.monotonic() - started,
            phase_costs=phase_costs, maxrss=environment["maxrss"], maxrss_unit=environment["maxrss_unit"],
            timing_scope="process main until immediately before ENVIRONMENT/RESULT serialization and publication")
        try:
            env_raw = wire(environment)
            need(len(env_raw) <= 256 << 10, "ENVIRONMENT_CONTROL_RESERVE")
            publish("ENVIRONMENT.json", env_raw)
            result["artifacts_before_result"] = dict(artifacts)
            result_raw = wire(result)
            need(len(result_raw) <= 768 << 10, "RESULT_CONTROL_RESERVE")
            publish("RESULT.json", result_raw)
        except BaseException as exc:
            result["passed"] = False
            try:
                sys.stderr.write("EVENT_CONTROL_PUBLICATION_FAILED " + type(exc).__name__ + ": " + str(exc)[:2048] + "\n")
            except BaseException:
                pass
        print(wire({"task": TASK, "passed": result["passed"], "artifacts": artifacts,
                    "outer_trusted_terminal_required": True}, compact=True).decode("ascii"), end="")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

