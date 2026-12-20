"""One frozen two-stage index3 policy: actual Torch on 72 saved inputs.

ROOT alone launches this caller. It loads the full incumbent677d checkpoint,
changes only 115 policy words once, and records continuous, fine64 and legacy
Hamilton16 laws. No generator, codec scoring, training, sampling or adoption.
"""
import array
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import platform
import resource
import signal
import stat
import struct
import sys
import time
import zipfile
from fractions import Fraction as F

SCHEMA = "hepta.two-stage-index3.actual-torch.saved-nodes.v1"
CHECKPOINT = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
FLOOR = "95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2"
BUNDLE_SHA = "74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d"
LAYOUT_SHA = "d7ff3867518113ab94144a158ef32ce6be66f216003dc2011bdda343b1a63b77"
POLICY_SHA = "dc100bc72193e2615e83e28b01e9ea1767b5ca745df17eab45087453cc52965d"
Q32 = 1 << 32
MODES = ("text", "image", "audio", "video")
SELECTED_INDEX = 3
LABELS = ("incumbent_677d", "two_stage_index3")
PROFILES = ("mean", "recursive_mean_variance", "implicit_cubic_q8over9")
LAW_KINDS = ("continuous_q", "fine64_q", "legacy_hamilton16")
FINE_N = 1 << 60
FINE_DENOMINATOR = 1 << 64
ORIGIN_KIND = "root_selected_two_stage_index3_f32_v1"
CANDIDATE_SCHEMA = "hepta.two-stage-policy-f32.candidate.v1"
FIXED_ORIGINALS = {
    "producer_source": (26717, "b6e57c94cfb953a7966a78c328c6a4262a7195d382e1979b884c9f04f8ac7365"),
    "producer_candidates": (209280, "44b0108d7d47f8b6e39765926ba87043f003f3cd4ca09c35e33d0e3848770bb0"),
    "producer_result": (870, "d4bb2816dad4cb4d388627cd88de6916aa9ddb6cdfde9be99792f210ac91b4b7"),
    "producer_normal": (9835, "19677af76c2c710ffc21eb7256087584c8e0b4f0dd96016e7cf5e060253899ec"),
    "independent_report": (22377, "160584df5ea1b0cc8cb3751e5775198a2aa6026c422ba422574e4005bdd31e91"),
    "independent_final": (471, "11063a6149bdf9790c0db082d4e17883b394532a7bb302cc6e14a9b55dad9d8c"),
    "runtime_lock": (2971, "d42873ef856eb4d4d3f338895f590e834944a0db43547caa62407efc1078f623")}
CANDIDATE_ROLES = ("candidate_record", "candidate_words", "constructor_source")
MODULES = {
    "codec": ("neural_media_codecs", 11489,
              "628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36"),
    "model": ("neural_media_model", 42699,
              "4a171e8563d4b87ebf1557560a1a6c6b737e8ee1908a8d7685bb9f99c63d61f8"),
    "tree": ("neural_media_tree", 24665,
             "d16dfa15cbf24f548c3d83e1c9339c80585230cd53c4a472a749c68138e5f97d"),
    "adjoint": ("hepta_saved_node_value_reference", 8999,
                "25d681e27beee037425d150c673ba8d55958024747765be8e7d212cdb7737b71")}
OUTPUT_CAPS = {"ADMISSION.json": 131072, "POLICY_WORDS.json": 262144,
               "COUNTS_AND_DIFFERENCES.json": 524288, "QUALITY_AND_NDU.json": 1048576,
               "RUNTIME.json": 131072, "RESULT.json": 65536, "ARTIFACT_MANIFEST.json": 65536}
COUNTERS = {"checks": 0, "policy_entered": 0, "policy_returned": 0,
            "hamilton_returned": 0, "fine64_allocations": 0, "recursive_root_evaluations": 0,
            "recursive_local_evaluations": 0, "implicit_local_evaluations": 0}
START = time.monotonic()
BIRTH = None
OUT = None
WRITTEN = {}
READS = {}
RUNTIME = {}
SPEC = None
TRACE_SEQUENCE = 0
TRACE_BYTES = 0


class Limited(RuntimeError):
    pass


class BaselineMismatch(RuntimeError):
    pass


def need(ok, why):
    COUNTERS["checks"] += 1
    if not ok:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def parse(raw):
    def unique(rows):
        result = {}
        for key, value in rows:
            need(key not in result, "duplicate_json_key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda s: (_ for _ in ()).throw(ValueError(s)))


def pair(q):
    return [str(q.numerator), str(q.denominator)]


def rational(value):
    need(type(value) is list and len(value) == 2
         and all(type(v) is str and len(v) <= 160 for v in value), "rational_pair")
    a, b = map(int, value)
    need(b > 0 and max(abs(a).bit_length(), b.bit_length()) <= 512, "rational_input_bits")
    return F(a, b)


def kept(q):
    if max(abs(q.numerator).bit_length(), q.denominator.bit_length()) > 1024:
        raise Limited("rational_result_bits")
    return q


def words(text, n):
    need(type(text) is str and len(text) == 8*n, "f32_hex_length")
    raw = bytes.fromhex(text)
    values = struct.unpack("<" + str(n) + "f", raw)
    need(all(math.isfinite(v) for v in values), "finite_f32_words")
    return raw, values


def elapsed():
    return (time.clock_gettime(time.CLOCK_BOOTTIME) - BIRTH
            if BIRTH is not None else time.monotonic() - START)


def budget(publication=False):
    if time.process_time() > (29.0 if publication else 26.0) or elapsed() > (80.0 if publication else 75.0):
        raise Limited("single_shared_cpu_or_wall_budget")
    if (COUNTERS["policy_entered"] > 144 or COUNTERS["hamilton_returned"] > 144
            or COUNTERS["fine64_allocations"] > 144 or COUNTERS["recursive_root_evaluations"] > 144):
        raise Limited("fixed_call_budget")


def alarm(signum, frame):
    raise Limited("self_alarm85_not_outer_watchdog")


def trace_stage(label):
    global TRACE_SEQUENCE, TRACE_BYTES
    sequence = TRACE_SEQUENCE + 1
    record = {"schema": "hepta.two-stage-index3.observability.v2",
              "sequence": sequence, "stage": label,
              "whole_wall_seconds": elapsed(), "process_cpu_seconds": time.process_time(),
              "checks": COUNTERS["checks"],
              "policy_entered": COUNTERS["policy_entered"],
              "policy_returned": COUNTERS["policy_returned"]}
    raw = b"HEPTA_STAGE " + canonical(record)
    if sequence > 32 or len(raw) > 1024 or TRACE_BYTES + len(raw) > 16384:
        raise Limited("bounded_stage_stdout")
    if os.write(1, raw) != len(raw):
        raise OSError("short_bounded_stage_stdout_write")
    TRACE_SEQUENCE = sequence
    TRACE_BYTES += len(raw)


def physical(path):
    p = Path(path)
    need(p.is_absolute() and ".." not in p.parts
         and not any(x.is_symlink() for x in (p, *p.parents)), "absolute_nofollow_path")
    return p


def read_raw(path, cap):
    p = physical(path)
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 <= before.st_size <= cap, "bounded_regular_input")
        raw = stream.read(cap+1)
        after = os.fstat(stream.fileno())
    final = p.stat(follow_symlinks=False)
    need(len(raw) == before.st_size <= cap and
         all(getattr(before, k) == getattr(after, k) == getattr(final, k)
             for k in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")),
         "unchanged_input_during_read")
    return raw


def read_pin(role, pin, cap):
    need(type(pin) is dict and set(pin) == {"path", "bytes", "sha256"}
         and type(pin["bytes"]) is int and 0 <= pin["bytes"] <= cap
         and type(pin["sha256"]) is str and len(pin["sha256"]) == 64, "complete_input_pin_" + role)
    raw = read_raw(pin["path"], cap)
    need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "input_identity_" + role)
    READS[role] = {"pin": pin, "raw": raw}
    return raw


def reread_inputs():
    budget(publication=True)
    for role, entry in READS.items():
        need(read_raw(entry["pin"]["path"], entry["pin"]["bytes"]) == entry["raw"],
             "final_original_unchanged_" + role)
    return {role: entry["pin"] for role, entry in READS.items()}


def save(name, value):
    budget(publication=True)
    need(OUT is not None and name in OUTPUT_CAPS and name not in WRITTEN, "fresh_output_name")
    body = canonical(value)
    if len(body) > OUTPUT_CAPS[name] or sum(v["bytes"] for v in WRITTEN.values()) + len(body) > 3 << 20:
        raise Limited("output_bytes")
    path = OUT / name
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        need(stream.write(body) == len(body), "short_output_write")
        stream.flush()
        os.fsync(stream.fileno())
    need(read_raw(path, OUTPUT_CAPS[name]) == body, "full_output_readback")
    WRITTEN[name] = {"bytes": len(body), "sha256": sha(body)}


def load_module(role, body, path):
    name, size, digest = MODULES[role]
    need(len(body) == size and sha(body) == digest and name not in sys.modules,
         "fixed_fresh_module_" + role)
    module_spec = importlib.util.spec_from_file_location(name, path)
    need(module_spec is not None and module_spec.loader is not None, "module_spec")
    module = importlib.util.module_from_spec(module_spec)
    sys.modules[name] = module
    module_spec.loader.exec_module(module)
    need(read_raw(path, size) == body, "module_after_import_" + role)
    return module


def proc_text(path, limit):
    with open(path, "rb") as stream:
        raw = stream.read(limit+1)
    need(len(raw) <= limit, "bounded_proc_text")
    return raw.decode("utf-8", "strict")


def resource_snapshot():
    rows = proc_text("/proc/self/cgroup", 16384).splitlines()
    unified = [s.split(":", 2)[2] for s in rows if s.startswith("0::")]
    need(len(unified) == 1 and unified[0].startswith("/") and ".." not in Path(unified[0]).parts,
         "one_unified_cgroup")
    root = Path("/sys/fs/cgroup") / unified[0].lstrip("/")
    observed = {name: proc_text(root/name, 4096).strip()
                for name in ("memory.max", "memory.swap.max", "cpu.max")}
    return {"cgroup_path": unified[0], "limits": observed,
            "rlimits": {name: list(resource.getrlimit(getattr(resource, "RLIMIT_"+name)))
                        for name in ("CPU", "AS", "FSIZE", "NOFILE", "CORE")},
            "affinity": sorted(os.sched_getaffinity(0)), "nice": os.nice(0),
            "pid": os.getpid(), "parent_pid": os.getppid(),
            "process_birth_boottime": BIRTH, "kernel": platform.release()}


def admit_runtime(profile):
    global BIRTH
    need(type(profile) is dict and profile["kind"] == "reviewed_linux_cgroup_torch_v1",
         "runtime_profile_not_frozen")
    need(sys.platform == "linux" and sys.implementation.name == "cpython"
         and list(sys.version_info[:3]) == profile["python_version"], "exact_python_runtime")
    exe = read_pin("runtime_executable", profile["executable"], 32 << 20)
    need(sys.executable == profile["invoked_executable"]
         and Path(sys.executable).resolve() == Path(profile["executable"]["path"]).resolve(),
         "exact_invoked_venv_and_resolved_interpreter")
    need(sys.flags.isolated == 1 and sys.dont_write_bytecode and not sys.flags.no_site,
         "torch_I_B_without_S")
    fields = proc_text("/proc/self/stat", 8192).rsplit(") ", 1)[1].split()
    BIRTH = int(fields[19]) / os.sysconf("SC_CLK_TCK")
    need(0 <= elapsed() <= 75.0, "whole_process_age")
    os.umask(0o077)
    for name, bounds in {"CPU": (30, 31), "FSIZE": (4 << 20, 4 << 20),
                         "NOFILE": (128, 128), "CORE": (0, 0)}.items():
        kind = getattr(resource, "RLIMIT_"+name)
        soft, hard = resource.getrlimit(kind)
        nh = bounds[1] if hard == resource.RLIM_INFINITY else min(hard, bounds[1])
        ns = min(bounds[0], nh, soft if soft != resource.RLIM_INFINITY else bounds[0])
        resource.setrlimit(kind, (ns, nh))
    # Do not raise/replace an AS limit to make Torch import succeed.
    before = resource_snapshot()
    need(before["limits"] == {"memory.max": "1073741824", "memory.swap.max": "0",
                              "cpu.max": "100000 100000"}, "actual_science_cgroup_limits")
    need(len(before["affinity"]) == 1 and before["nice"] >= 15
         and before["rlimits"]["AS"] == profile["observed_as_required"],
         "actual_affinity_nice_as")
    return {"python": sys.version, "executable": sys.executable, "executable_sha256": sha(exe),
            "before": before, "profile": profile,
            "aggregate_outer_process_memory_claimed": False}


def torch_snapshot(torch):
    def observed(path):
        value = torch
        try:
            for part in path.split("."):
                value = getattr(value, part)
            return value if type(value) in (str, int, float, bool, type(None)) else str(value)
        except (AttributeError, RuntimeError) as exc:
            return {"unavailable": type(exc).__name__}
    maps = proc_text("/proc/self/maps", 2 << 20)
    libraries = sorted(set(line.split()[-1] for line in maps.splitlines()
                           if line.split() and any(s in line.lower()
                               for s in ("torch", "blas", "mkl", "dnnl", "openmp", "libomp", "libgomp"))))
    need(len(libraries) <= 512, "loaded_library_path_count")
    return {"version": torch.__version__, "num_threads": torch.get_num_threads(),
            "num_interop_threads": torch.get_num_interop_threads(),
            "deterministic_algorithms": torch.are_deterministic_algorithms_enabled(),
            "cpu_capability": torch.backends.cpu.get_cpu_capability(),
            "grad_enabled_outside_queries": torch.is_grad_enabled(),
            "build_configuration": torch.__config__.show(),
            "loaded_library_paths": libraries,
            "flags": {k: observed(k) for k in ("backends.fp32_precision",
                "backends.cpu.fp32_precision", "backends.mkldnn.enabled",
                "backends.mkldnn.fp32_precision", "backends.mkldnn.matmul.fp32_precision",
                "backends.cuda.matmul.allow_tf32", "backends.cuda.matmul.fp32_precision")},
            "float32_matmul_precision": torch.get_float32_matmul_precision(),
            "backend_equivalence_to_prior_run_claimed": False}


def unpack_bundle(raw):
    need(len(raw) == 670503 and sha(raw) == BUNDLE_SHA, "original_training_bundle")
    expected = {"INPUT_CONTRACT.json", "audit.json", "controller.json", "mapping.json",
                "policy_original.f32le", "checkpoint.layout.json",
                "neural_media_model.original.py", "neural_media_tree.original.py"}
    expected.update("tree_%02d.json" % c for c in range(8))
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        need(len(infos) == len({i.filename for i in infos}) == 16
             and {i.filename for i in infos} == expected
             and sum(i.file_size for i in infos) == 2903455, "complete_fixed_zip")
        need(all(not i.is_dir() and not i.flag_bits & 1 and i.file_size <= 2 << 20
                 and stat.S_IFMT(i.external_attr >> 16) == stat.S_IFREG for i in infos),
             "regular_zip_members")
        members = {i.filename: archive.read(i) for i in infos}
        need(all(len(members[i.filename]) == i.file_size for i in infos), "whole_member_crc_reads")
    contract = parse(members["INPUT_CONTRACT.json"])
    need(contract["current_checkpoint"] == CHECKPOINT and contract["floor_checkpoint"] == FLOOR
         and contract["development_used"] is False and contract["training_only"] is True,
         "fixed_catalog_scope")
    need(set(contract["original_files"]) == expected - {"INPUT_CONTRACT.json"}, "member_pin_namespace")
    for name, pin in contract["original_files"].items():
        need(len(members[name]) == pin["bytes"] and sha(members[name]) == pin["sha256"],
             "inner_original_" + name)
    need(sha(members["checkpoint.layout.json"]) == LAYOUT_SHA
         and sha(members["policy_original.f32le"]) == POLICY_SHA, "layout_and_policy_pins")
    return members, contract


def independent_hamilton(values):
    need(len(values) == 5 and all(math.isfinite(v) and v > 0 for v in values), "positive_reference_p")
    p = [F.from_float(v) for v in values]
    normalized = [v/sum(p) for v in p]
    quota = [11*v for v in normalized]
    counts = [v.numerator//v.denominator for v in quota]
    for j in sorted(range(5), key=lambda j: (-(quota[j]-counts[j]), j))[:11-sum(counts)]:
        counts[j] += 1
    return [v+1 for v in counts], normalized


def fine64_weights(p):
    need(len(p) == 5 and min(p) > 0 and sum(p) == 1, "normalized_positive_softmax_law")
    quota = [FINE_N*x for x in p]
    floors = [v.numerator//v.denominator for v in quota]
    remaining = FINE_N-sum(floors)
    need(0 <= remaining <= 4, "fine64_remainder_count")
    order = sorted(range(5), key=lambda j: (-(quota[j]-floors[j]), j))
    weights = list(floors)
    for j in order[:remaining]:
        weights[j] += 1
    need(sum(weights) == FINE_N and all(0 <= w <= FINE_N for w in weights),
         "fine64_weight_partition")
    q = [(1+11*x)/16 for x in p]
    fine = [F(FINE_N+11*w,FINE_DENOMINATOR) for w in weights]
    need(sum(q) == sum(fine) == 1 and min(fine) >= F(1,16),
         "fine64_action_marginal_not_rounded_q")
    tv = sum(abs(a-b) for a,b in zip(q,fine))/2
    need(tv <= F(33,40*FINE_N), "fine64_exact_TV_bound")
    COUNTERS["fine64_allocations"] += 1
    return weights, q, fine, tv


def leaf_law(action_rows):
    need(len(action_rows) == 9 and all(len(row) == 5 and sum(row) == 1
         and min(row) >= F(1,16) for row in action_rows), "complete_action_law")
    result = [action_rows[0][4]]
    for i in range(1,73):
        n, j = 1+(i-1)//9, (i-1)%9
        a, b = (n-1)//2, (4 if j == 0 else (j-1)//2)
        result.append(kept(action_rows[0][a]*action_rows[n][b]/(2 if j == 0 else 4)))
    need(len(result) == 73 and sum(result) == 1 and min(result) > 0,
         "complete_positive_law_with_original_physical_chance")
    return result


def masses(counts):
    need(len(counts) == 9 and all(len(r) == 5 and sum(r) == 16
         and all(type(v) is int and 1 <= v <= 12 for v in r) for r in counts), "D16_complete_counts")
    result = [F(counts[0][4], 16)]
    for i in range(1, 73):
        n, j = 1+(i-1)//9, (i-1)%9
        a, b = (n-1)//2, (4 if j == 0 else (j-1)//2)
        result.append(F(counts[0][a]*counts[n][b], 512 if j == 0 else 1024))
    need(sum(result) == 1 and min(result) > 0, "complete_73_positive_leaf_law")
    return result


def admit_catalog(members):
    mapping, controller = parse(members["mapping.json"]), parse(members["controller.json"])
    need(mapping["schema"] == "hepta.frozen677d.same-Q32-CE.occupancy-mapping.v1"
         and mapping["Q"] == Q32 and rational(mapping["global_context_probability"]) == F(1, 8)
         and len(mapping["leaves"]) == 584, "fixed_occupancy_mapping")
    need(controller["generator_checkpoint_sha256"] == CHECKPOINT
         and controller["original_floor_checkpoint_sha256"] == FLOOR
         and set(controller["domains"]) == {"public_history", "actor_feature"},
         "fixed_observation_domains")
    floor_rows = [r for r in mapping["greater_equal_inequalities"] if r["kind"] == "quality"]
    need(len(floor_rows) == 32, "original_32_floor_rows")
    floors = {(r["context"], r["modality"]): rational(r["rhs"]) for r in floor_rows}
    need(set(floors) == {(c, m) for c in range(8) for m in range(4)}, "floor_keys")
    problems, seen = [], {}
    for c in range(8):
        budget()
        tree = parse(members["tree_%02d.json" % c])
        need(tree["schema"] == "neural-media-complete-tree-payload-v1"
             and tree["decoder_route"] == "text-initial-memory-v1"
             and tree["all_canonical_paths_constructed"] is True
             and tree["integer_total"] == 1024 and tree["failure_probability_count"] == 0
             and tree["requested_modalities"] == [True]*4
             and len(tree["policy_nodes"]) == 9 and len(tree["leaves"]) == 73
             and len(tree["first_branches"]) == 8 and len(tree["payloads"]) == 76,
             "complete_saved_physical_catalog")
        nodes = tree["policy_nodes"]
        root_state, _ = words(nodes[0]["state_f32_hex"], 16)
        root_key = (len(root_state).to_bytes(8, "big")+root_state
                    +(16).to_bytes(8, "big")+struct.pack("<4f", *([1.0]*4))).hex()
        public = controller["domains"]["public_history"][root_key]["observations"]
        feature = controller["domains"]["actor_feature"][root_key]["observations"]
        need(len(public) == len(feature) == 9 and public[0] == root_key, "separate_observation_shapes")
        counts = []
        for n, node in enumerate(nodes):
            raw, h = words(node["state_f32_hex"], 16)
            remaining = 2 if n == 0 else 1
            need(node["remaining_refines"] == remaining
                 and node["legal_actions"] == list(range(5))
                 and node["completed_modalities"] == [True]*4, "saved_policy_input")
            fraw = struct.pack("<22f", *(h+(remaining/2, (2-remaining)/2)+(1.0,)*4))
            need(feature[n] == fraw.hex()
                 and len(public[n]) <= 131072
                 and sha(bytes.fromhex(public[n])) == node["public_history_sha256"],
                 "public_frame_and_actor_feature_independent_binding")
            signature = (raw.hex(), remaining, feature[n])
            need(seen.setdefault(public[n], signature) == signature, "same_public_same_feature")
            _, represented = words(node["policy_f32_hex"], 5)
            k, q = independent_hamilton(represented)
            need(k == node["integer_counts"]
                 and [pair(v) for v in q] == node["normalized_represented_probabilities"],
                 "saved_probability_and_count_binding")
            counts.append(k)
        law, quality, phi, groups = masses(counts), [], [], {}
        for n, branch in enumerate(tree["first_branches"], 1):
            need(branch["first_action"] == (n-1)//2 and branch["stop_leaf"] == 1+9*(n-1)
                 and branch["refine_leaves"] == [[2+9*(n-1)+2*j, 3+9*(n-1)+2*j] for j in range(4)]
                 and branch["public_key"] == nodes[n]["public_history_sha256"], "canonical_branch")
            groups.setdefault(public[n], []).extend(range(1+9*(n-1), 1+9*n))
        need(len(groups) == 7 and sorted(i for g in groups.values() for i in g) == list(range(1,73)),
             "fixed_seven_public_continuations")
        for i, leaf in enumerate(tree["leaves"]):
            if i == 0:
                expected_path, depth = ["STOP"], 0
            else:
                n, j = 1+(i-1)//9, (i-1)%9
                a, s = (n-1)//2, (-1 if (n-1)%2 == 0 else 1)
                expected_path = [a,s,"STOP"] if j == 0 else [a,s,(j-1)//2,(-1 if (j-1)%2 == 0 else 1)]
                depth = 1 if j == 0 else 2
            ids = leaf["payload_ids"]
            need(leaf["path"] == expected_path and leaf["depth"] == depth
                 and leaf["structural_complete"] is True and leaf["terminal_status"] == "complete"
                 and F(leaf["count"],1024) == law[i] and len(ids) == 4
                 and all(type(k) is int and 0 <= k < 76 for k in ids), "canonical_saved_leaf")
            payloads = [tree["payloads"][k] for k in ids]
            q = tuple(rational(p["quality"]) for p in payloads)
            need([p["mode"] for p in payloads] == list(MODES)
                 and all(p["structural_complete"] is True for p in payloads)
                 and all(0 <= v <= 1 for v in q), "saved_quality_source")
            mapped = mapping["leaves"][73*c+i]
            need(mapped["context"] == c and mapped["leaf"] == i
                 and mapped["path"] == expected_path
                 and [rational(v) for v in mapped["quality"]] == list(q)
                 and mapped["reward_q32_raw"] == leaf["reward_q32_raw"], "same_frozen_leaf_mapping")
            reward = sum(q)/8+min(q)/2-F((10,15,19)[depth],64)
            raw = leaf["reward_q32_raw"]
            need(type(raw) is int and 0 <= raw <= Q32 and rational(leaf["reward"]) == reward
                 and abs(F(raw,Q32)-reward) <= F(1,2*Q32), "saved_net_reward_no_extra_fee")
            quality.append(q)
            phi.append(raw/Q32)
        kappa = [floors[c,m] for m in range(4)]
        baseline_means = [kept(sum(law[i]*quality[i][m] for i in range(73))) for m in range(4)]
        need(all(v >= k for v,k in zip(baseline_means,kappa)), "incumbent_all_original_floors")
        problems.append({"context": c, "video_id": tree["video_id"], "nodes": nodes,
                         "public": public, "feature": feature, "groups": list(groups.values()),
                         "quality": quality, "phi": phi, "kappa": kappa,
                         "saved_counts": counts, "saved_means": baseline_means})
    need(len(problems) == 8 and len(seen) == 64, "eight_roots_and_public_aliases")
    return problems


def admit_index3(origin, bodies, profile):
    need(type(origin) is dict and origin["kind"] == ORIGIN_KIND
         and origin["selected_index"] == SELECTED_INDEX, "one_fixed_new_origin")
    for role, (size, digest) in FIXED_ORIGINALS.items():
        need(len(bodies[role]) == size and sha(bodies[role]) == digest, "fixed_original_" + role)
    result = parse(bodies["producer_result"])
    source_records = parse(bodies["producer_candidates"])
    normal = parse(bodies["producer_normal"])
    independent = parse(bodies["independent_report"])
    independent_final = parse(bodies["independent_final"])
    need(result["schema"] == "hepta.two-stage-head-search.final-result.v1"
         and result["status"] == "BOUNDED_TWO_STAGE_HEAD_MENU_COMPLETE"
         and result["exit_code"] == 0 and result["result"]["best_exact_tau_index"] == 3,
         "fixed_completed_two_stage_search")
    need(normal["terminal"]["exit_code"] == 0
         and parse(normal["terminal"]["output"].splitlines()[-1])["publication_complete"] is True,
         "normal_producer_complete_original")
    need(independent["selected_index"] == 3 and independent_final["passed"] is True
         and independent_final["exit_code"] == 0
         and independent_final["solver_model_exp_log_rank_calls"] == 0,
         "independent_saved_witness_passed")
    need(source_records["schema"] == "hepta.two-stage-head-search.candidates.v1"
         and len(source_records["records"]) == 6, "fixed_six_search_records")
    selected = source_records["records"][SELECTED_INDEX]
    need(selected["original_floor_feasible"] is True
         and selected["exact_binary64_margin_feasible"] is True
         and selected["actual_F32_weights_or_Torch_law"] is None,
         "real_witness_not_an_actual_Torch_claim")
    target_p = [[rational(x) for x in selected[phase+"_p"]] for phase in ("root","child")]
    target_q = [[rational(x) for x in selected[phase+"_q"]] for phase in ("root","child")]
    for p, q in zip(target_p, target_q):
        need(len(p) == len(q) == 5 and sum(p) == sum(q) == 1 and min(p) > 0
             and q == [(1+11*x)/16 for x in p], "two_stage_exact_target_probabilities")
    candidate = parse(bodies["candidate_record"])
    raw = bodies["candidate_words"]
    need(candidate["schema"] == CANDIDATE_SCHEMA and candidate["selected_index"] == 3
         and candidate["base_checkpoint_sha256"] == CHECKPOINT
         and candidate["policy_f32le_bytes"] == len(raw) == 460
         and candidate["policy_f32le_sha256"] == sha(raw), "candidate_file_and_fixed_center")
    word_list = candidate["words_le_hex"]
    need(type(word_list) is list and len(word_list) == 115
         and all(type(x) is str and len(x) == 8 for x in word_list)
         and b"".join(bytes.fromhex(x) for x in word_list) == raw, "all_115_candidate_words")
    _, values = words(raw.hex(), 115)
    need(all(abs(v) <= 4 for v in values), "same_policy_parameter_box")
    for action in range(5):
        row = [raw[4*(22*action+j):4*(22*action+j+1)] for j in range(22)]
        need(all(row[j] == b"\0"*4 for j in range(22) if j not in (16,17))
             and struct.unpack("<I",row[17])[0] == (struct.unpack("<I",row[16])[0] ^ 0x80000000),
             "only_remaining_columns_and_exact_sign_opposite")
    for phase in ("root","child"):
        need(candidate[phase+"_q"] == selected[phase+"_q"]
             and candidate[phase+"_p"] == selected[phase+"_p"], "same_index3_exact_stage_" + phase)
    need(origin["candidate_record_sha256"] == sha(bodies["candidate_record"])
         and origin["candidate_words_sha256"] == sha(raw)
         and origin["constructor_source_sha256"] == sha(bodies["constructor_source"]),
         "frozen_construction_byte_origin")
    lock = parse(bodies["runtime_lock"])
    need(lock["schema"] == "hepta.encoder.environment-lock.v1"
         and lock["python"] == ".".join(map(str,profile["python_version"]))
         and lock["packages"]["torch"] == profile["torch_version"]
         and lock["python_executable"] == profile["invoked_executable"],
         "historical_lock_matches_requested_profile_not_current_execution")
    return {"label":LABELS[1],"raw":raw,"policy_sha256":sha(raw),
            "target_p":target_p,"target_q":target_q,
            "origin":{"kind":ORIGIN_KIND,"selected_index":3,
                      "producer_source_sha256":sha(bodies["producer_source"]),
                      "candidate_record_sha256":sha(bodies["candidate_record"]),
                      "candidate_words_sha256":sha(raw),
                      "constructor_source_sha256":sha(bodies["constructor_source"]),
                      "constructor_not_imported":True,"candidate_reselected":False,
                      "actual_Torch_law_not_assumed":True}}


def full_parameter_check(model, M, checkpoint, policy_raw):
    actual, layout = model.checkpoint()
    need(actual[:57088] == checkpoint[:57088] and actual[57548:] == checkpoint[57548:]
         and actual[57088:57548] == policy_raw and M.policy_words(model) == policy_raw
         and len(actual) == 3308492, "all_827008_generator_words_unchanged")
    return {"checkpoint_sha256":sha(actual),"policy_sha256":sha(policy_raw),
            "generator_word_count":827008,"generator_changed_words":0,
            "changed_policy_word_indices":[i for i in range(115) if policy_raw[4*i:4*i+4]
                != checkpoint[57088+4*i:57088+4*i+4]],
            "checkpoint_published":False,"actual_total_words":827123}


def query_law(model, M, T, torch, problems, label, reference=None, target=None):
    all_counts, records, mismatches = [], [], []
    action_laws = {kind:[] for kind in LAW_KINDS}
    public_seen, feature_seen = {}, {}
    for c, problem in enumerate(problems):
        local = []
        local_laws = {kind:[] for kind in LAW_KINDS}
        for n,node in enumerate(problem["nodes"]):
            budget()
            raw,h = words(node["state_f32_hex"],16)
            h_tensor = torch.tensor(h,dtype=torch.float32,device="cpu")
            mask = torch.ones(4,dtype=torch.float32,device="cpu")
            need(M.tensor_words(h_tensor) == raw and M.tensor_words(mask) == struct.pack("<4f",*([1.0]*4)),
                 "exact_saved_tensor_inputs")
            COUNTERS["policy_entered"] += 1
            with torch.no_grad():
                need(torch.is_grad_enabled() is False, "same_no_grad_query_context")
                p = model.policy(h_tensor,node["remaining_refines"],mask)
            COUNTERS["policy_returned"] += 1
            need(tuple(p.shape) == (5,) and p.dtype == torch.float32
                 and p.device.type == "cpu" and bool(torch.isfinite(p).all()) and bool((p>0).all()),
                 "actual_finite_positive_policy")
            actual_raw = M.tensor_words(p)
            k,normalized = T.integer_policy(p,tuple(node["legal_actions"]))
            COUNTERS["hamilton_returned"] += 1
            independent_k,exact_p = independent_hamilton(struct.unpack("<5f",actual_raw))
            need(independent_k == k and normalized == [pair(v) for v in exact_p],
                 "actual_original_Hamilton")
            weights,q,fine,tv = fine64_weights(exact_p)
            rows = {"continuous_q":q,"fine64_q":fine,"legacy_hamilton16":[F(v,16) for v in k]}
            for kind in LAW_KINDS:
                local_laws[kind].append([pair(v) for v in rows[kind]])
            record = {"context":c,"node":n,"remaining_refines":node["remaining_refines"],
                      "public_history_sha256":node["public_history_sha256"],
                      "actor_feature_sha256":sha(bytes.fromhex(problem["feature"][n])),
                      "actual_probability_f32_hex":actual_raw.hex(),"actual_counts":k,
                      "actual_normalized_p":normalized,"continuous_q":[pair(v) for v in q],
                      "fine64_weights_N2p60":[str(w) for w in weights],
                      "fine64_action_numerators_2p64":[str(FINE_N+11*w) for w in weights],
                      "fine64_q":[pair(v) for v in fine],"fine64_TV_from_continuous_q":pair(tv)}
            if reference is not None:
                reference_raw = bytes.fromhex(reference["words"][c][n])
                reference_k = reference["counts"][c][n]
                dw = [j for j in range(5) if actual_raw[4*j:4*j+4] != reference_raw[4*j:4*j+4]]
                dk = [j for j in range(5) if k[j] != reference_k[j]]
                record.update({"reference_probability_f32_hex":reference_raw.hex(),
                               "reference_counts":reference_k,"different_word_indices":dw,
                               "different_count_indices":dk})
                if dw or dk:
                    mismatches.append({"context":c,"node":n,"word_indices":dw,"count_indices":dk})
            if target is not None:
                phase = 0 if n == 0 else 1
                record["selected_exact_stage_q"] = [pair(v) for v in target["target_q"][phase]]
                record["actual_continuous_q_minus_selected_stage_q"] = [
                    pair(kept(x-y)) for x,y in zip(q,target["target_q"][phase])]
            signature = (actual_raw.hex(),tuple(k),tuple(tuple(v) for v in normalized))
            need(public_seen.setdefault(problem["public"][n],signature) == signature,
                 "same_public_actor_consistency")
            need(feature_seen.setdefault(problem["feature"][n],signature) == signature,
                 "same_actor_feature_consistency")
            records.append(record); local.append(k)
        all_counts.append(local)
        for kind in LAW_KINDS:
            action_laws[kind].append(local_laws[kind])
    return {"label":label,"counts":all_counts,"records":records,"mismatches":mismatches,
            "action_probabilities":action_laws,
            "unique_public_inputs":len(public_seen),"unique_actor_features":len(feature_seen),
            "root_unique_probability_words":len({r["actual_probability_f32_hex"] for r in records if r["node"]==0}),
            "child_unique_probability_words":len({r["actual_probability_f32_hex"] for r in records if r["node"]!=0})}


def recursive_value(problem, law, profile, A):
    COUNTERS["recursive_root_evaluations"] += 1
    values, weights, residuals = [problem["phi"][0]],[float(law[0])],[]
    for group in problem["groups"]:
        COUNTERS["recursive_local_evaluations"] += 1
        if profile.cubic:
            COUNTERS["implicit_local_evaluations"] += 1
        local = A.local_value([problem["phi"][i] for i in group],
                              [float(law[i]) for i in group],profile)
        values.append(local.value); weights.append(float(sum(law[i] for i in group)))
        residuals.append(abs(local.implicit_residual))
    COUNTERS["recursive_local_evaluations"] += 1
    if profile.cubic:
        COUNTERS["implicit_local_evaluations"] += 1
    root = A.local_value(values,weights,profile)
    residuals.append(abs(root.implicit_residual))
    return {"value":root.value,"f64_hex":struct.pack("<d",root.value).hex(),
            "max_implicit_residual":max(residuals),"local_count":len(values),
            "same_root_and_first_public_observation_information":True}


def assess(problems, action_probabilities, label, law_kind, A):
    profiles = {"mean":A.Profile(),"recursive_mean_variance":A.Profile(alpha=0.25),
                "implicit_cubic_q8over9":A.Profile(alpha=0.25,beta=1.0,cubic=0.125,dt=0.125)}
    rows, averages = [], {p:[] for p in PROFILES}
    need(law_kind in LAW_KINDS and len(action_probabilities) == 8, "one_complete_cohort_law")
    for c,problem in enumerate(problems):
        budget()
        action_rows = [[rational(x) for x in row] for row in action_probabilities[c]]
        law = leaf_law(action_rows)
        means = [kept(sum(law[i]*problem["quality"][i][m] for i in range(73))) for m in range(4)]
        quality = {MODES[m]:{"mean":pair(means[m]),"kappa":pair(problem["kappa"][m]),
                            "margin":pair(kept(means[m]-problem["kappa"][m])),
                            "pass":means[m]>=problem["kappa"][m]} for m in range(4)}
        utility = {p:recursive_value(problem,law,profile,A) for p,profile in profiles.items()}
        for p in PROFILES:
            averages[p].append(utility[p]["value"])
        leaf_counts = None
        if law_kind == "legacy_hamilton16":
            need(all((v*1024).denominator == 1 for v in law), "legacy_leaf_integer_mass")
            leaf_counts = [int(v*1024) for v in law]
        rows.append({"context":c,"video_id":problem["video_id"],
                     "leaf_probabilities":[pair(v) for v in law],"leaf_counts_1024":leaf_counts,
                     "quality":quality,"recursive_profiles":utility,
                     "quality_delta_from_saved_original_Hamilton16":{
                         m:pair(kept(means[j]-problem["saved_means"][j])) for j,m in enumerate(MODES)}})
    return {"label":label,"law_kind":law_kind,"roots":rows,
            "all_32_floors_pass":all(x["pass"] for r in rows for x in r["quality"].values()),
            "three_profile_binary64_means":{p:math.fsum(v)/8 for p,v in averages.items()},
            "strict_CE_enclosure_or_adoption_gate":False,
            "recursive_utility_is_binary64_not_certified":True,
            "independent_uniform_fresh_hidden_ticket_condition":law_kind=="fine64_q",
            "actual_entropy_source_or_sampling_called":False}


def main():
    global SPEC, OUT, RUNTIME
    signal.signal(signal.SIGALRM,alarm); signal.alarm(85)
    trace_stage("SOURCE_ENTERED")
    need(len(sys.argv) == 5, "source_sha_input_path_input_sha_output")
    own = read_raw(Path(__file__).absolute(), 65536)
    need(sha(own) == sys.argv[1], "frozen_caller_source")
    spec_raw = read_raw(sys.argv[2], 131072)
    need(sha(spec_raw) == sys.argv[3], "frozen_input_bytes")
    SPEC = parse(spec_raw)
    need(SPEC["schema"] == SCHEMA+".input" and SPEC["state"] == "FROZEN_FOR_ONE_REVIEWED_RUN"
         and SPEC["source_sha256"] == sha(own) and SPEC["candidate_origin"] is not None
         and SPEC["runtime_profile"] is not None, "no_placeholder_dispatch")
    READS["caller_source"] = {"pin":{"path":str(Path(__file__).absolute()),"bytes":len(own),"sha256":sha(own)},"raw":own}
    READS["caller_input"] = {"pin":{"path":str(physical(sys.argv[2])),"bytes":len(spec_raw),"sha256":sha(spec_raw)},"raw":spec_raw}
    RUNTIME = admit_runtime(SPEC["runtime_profile"])
    trace_stage("RUNTIME_ADMITTED")
    need(set(SPEC["inputs"]) == set(MODULES)|set(FIXED_ORIGINALS)
         |{"checkpoint","training_bundle"}|set(CANDIDATE_ROLES), "closed_index3_input_roles")
    caps = {**{r:65536 for r in MODULES},"checkpoint":4<<20,"training_bundle":4<<20,
            **{r:1<<20 for r in FIXED_ORIGINALS},
            "candidate_words":460,"candidate_record":131072,"constructor_source":65536}
    bodies = {r:read_pin(r,p,caps[r]) for r,p in SPEC["inputs"].items()}
    need(sum(len(v) for v in bodies.values()) <= 16<<20, "joint_input_cap")
    members,contract = unpack_bundle(bodies["training_bundle"])
    need(bodies["model"] == members["neural_media_model.original.py"]
         and bodies["tree"] == members["neural_media_tree.original.py"], "same_executed_original_model_tree")
    checkpoint = bodies["checkpoint"]
    need(len(checkpoint) == 3308492 and sha(checkpoint) == CHECKPOINT
         and checkpoint[57088:57548] == members["policy_original.f32le"], "whole_677d_input_checkpoint")
    candidate = admit_index3(SPEC["candidate_origin"],bodies,SPEC["runtime_profile"])
    problems = admit_catalog(members)
    trace_stage("INPUTS_AND_CATALOG_ADMITTED")
    path = physical(sys.argv[4]); need(not path.exists(), "fresh_output_directory")
    trace_stage("BEFORE_OUTPUT_MKDIR")
    path.mkdir(mode=0o700); OUT=path
    trace_stage("AFTER_OUTPUT_MKDIR")
    budget()
    trace_stage("BEFORE_TORCH_IMPORT")
    import torch
    trace_stage("AFTER_TORCH_IMPORT")
    need(torch.__version__ == SPEC["runtime_profile"]["torch_version"], "exact_Torch_version")
    torch.set_num_threads(1); torch.set_num_interop_threads(1); torch.use_deterministic_algorithms(True)
    trace_stage("TORCH_CONFIGURED_BEFORE_FIXED_MODULES")
    C = load_module("codec",bodies["codec"],SPEC["inputs"]["codec"]["path"])
    M = load_module("model",bodies["model"],SPEC["inputs"]["model"]["path"])
    T = load_module("tree",bodies["tree"],SPEC["inputs"]["tree"]["path"])
    A = load_module("adjoint",bodies["adjoint"],SPEC["inputs"]["adjoint"]["path"])
    trace_stage("FIXED_MODULES_LOADED")
    RUNTIME["torch_before_queries"] = torch_snapshot(torch)
    before_import = resource_snapshot()
    need(before_import["cgroup_path"] == RUNTIME["before"]["cgroup_path"]
         and before_import["limits"] == RUNTIME["before"]["limits"], "same_cgroup_after_Torch_import")
    trace_stage("BEFORE_CHECKPOINT_BUILD")
    model = M.from_checkpoint(checkpoint,parse(members["checkpoint.layout.json"]))
    trace_stage("AFTER_CHECKPOINT_BUILD")
    baseline_parameters = full_parameter_check(model,M,checkpoint,members["policy_original.f32le"])
    trace_stage("CHECKPOINT_VERIFIED_BEFORE_ADMISSION_SAVE")
    save("ADMISSION.json",{"schema":SCHEMA+".admission","complete":True,"origin":candidate["origin"],
         "input_pins":{r:v["pin"] for r,v in READS.items()},"runtime":RUNTIME,
         "checkpoint":CHECKPOINT,"floor_checkpoint":FLOOR,
         "original_kappa":[[pair(x) for x in p["kappa"]] for p in problems],
         "selected_index":3,"candidate_selection_not_performed":True,
         "full_tree_or_generator_forward_claimed":False,"policy_only_call_cap":144,
         "action_laws":list(LAW_KINDS),"fine64_N":str(FINE_N),
         "fine64_denominator":str(FINE_DENOMINATOR)})
    trace_stage("ADMISSION_SAVED")
    baseline_ref={"words":[[n["policy_f32_hex"] for n in p["nodes"]] for p in problems],
                  "counts":[p["saved_counts"] for p in problems]}
    trace_stage("BEFORE_BASELINE_POLICY_QUERIES")
    baseline = query_law(model,M,T,torch,problems,LABELS[0],reference=baseline_ref)
    trace_stage("AFTER_BASELINE_POLICY_QUERIES")
    need(baseline_parameters == full_parameter_check(model,M,checkpoint,members["policy_original.f32le"]),
         "baseline_model_after_queries")
    if baseline["mismatches"]:
        save("POLICY_WORDS.json",{"schema":SCHEMA+".policy-prefix","complete":False,"laws":[baseline]})
        raise BaselineMismatch("incumbent_72_policy_words_or_counts_not_equal_no_candidate_queries")
    raw = candidate["raw"]
    trace_stage("BEFORE_CANDIDATE_WORD_INSTALL")
    with torch.no_grad():
        model.weights["policy_w"].copy_(torch.tensor(struct.unpack("<110f",raw[:440]),
            dtype=torch.float32,device="cpu").reshape(5,22))
        model.weights["policy_b"].copy_(torch.tensor(struct.unpack("<5f",raw[440:]),
            dtype=torch.float32,device="cpu"))
    candidate_parameters = full_parameter_check(model,M,checkpoint,raw)
    trace_stage("BEFORE_CANDIDATE_POLICY_QUERIES")
    actual_candidate = query_law(model,M,T,torch,problems,LABELS[1],target=candidate)
    trace_stage("AFTER_CANDIDATE_POLICY_QUERIES")
    need(candidate_parameters == full_parameter_check(model,M,checkpoint,raw),
         "candidate_model_after_queries")
    outputs = [baseline,actual_candidate]
    save("POLICY_WORDS.json",{"schema":SCHEMA+".policy-words","complete":True,
         "original_inputs":[{"context":p["context"],"state_f32_hex":[n["state_f32_hex"] for n in p["nodes"]],
                            "actor_feature_f32_hex":p["feature"]} for p in problems],
         "policies":[{"label":o["label"],"actual_probability_f32_hex":[r["actual_probability_f32_hex"] for r in o["records"]]} for o in outputs],
         "candidate_policy_words":{"selected_index":3,"hex":raw.hex(),"sha256":sha(raw)},
         "parameters":[baseline_parameters,candidate_parameters],"baseline_exact_match":True})
    save("COUNTS_AND_DIFFERENCES.json",{"schema":SCHEMA+".counts","complete":True,"laws":outputs,
         "candidate_vs_incumbent_count_changes":[{"context":c,"node":n,
             "old":baseline["counts"][c][n],"new":actual_candidate["counts"][c][n]}
             for c in range(8) for n in range(9) if baseline["counts"][c][n] != actual_candidate["counts"][c][n]],
         "baseline_exact_match":True,"candidate_compared_with_selected_exact_q":True,
         "fine64_rounds_N_times_p_not_2p64_times_q":True})
    trace_stage("BEFORE_QUALITY_NDU_ASSESSMENT")
    assessments = []
    for output in outputs:
        for kind in LAW_KINDS:
            assessments.append(assess(problems,output["action_probabilities"][kind],output["label"],kind,A))
    trace_stage("AFTER_QUALITY_NDU_ASSESSMENT")
    baseline_assessments = {a["law_kind"]:a for a in assessments if a["label"] == LABELS[0]}
    candidate_assessments = {a["law_kind"]:a for a in assessments if a["label"] == LABELS[1]}
    differences = {kind:{p:candidate_assessments[kind]["three_profile_binary64_means"][p]
                        -baseline_assessments[kind]["three_profile_binary64_means"][p]
                        for p in PROFILES} for kind in LAW_KINDS}
    save("QUALITY_AND_NDU.json",{"schema":SCHEMA+".saved-law-assessment","complete":True,
         "laws":assessments,"candidate_minus_baseline_same_law_binary64":differences,
         "shared_public_filtering_not_actor_feature_filtering":True,
         "physical_quality_from_fixed_saved_payloads":True,"new_media_scored":False,
         "same_frozen_net_Q32_leaf_values":True,"strict_CE_recomputed":False,"adopted":False,
         "fine64_requires_fresh_independent_uniform_hidden_u64_per_decision":True,
         "fine64_random_source_cost_observed":None,"fine64_actual_sampling_executed":False,
         "reported_values_use_original_leaf_costs_only_not_unknown_new_source_cost":True})
    trace_stage("BEFORE_FINAL_INPUT_REREAD_AND_PUBLICATION")
    input_after=reread_inputs()
    RUNTIME["torch_after_queries"]=torch_snapshot(torch); RUNTIME["after"]=resource_snapshot()
    need(RUNTIME["before"]["cgroup_path"] == RUNTIME["after"]["cgroup_path"]
         and RUNTIME["before"]["limits"] == RUNTIME["after"]["limits"], "same_science_cgroup_after")
    need(COUNTERS["policy_entered"] == COUNTERS["policy_returned"] == COUNTERS["hamilton_returned"] == 144
         and COUNTERS["fine64_allocations"] == 144
         and COUNTERS["recursive_root_evaluations"] == 144
         and COUNTERS["recursive_local_evaluations"] == 1152
         and COUNTERS["implicit_local_evaluations"] == 384, "complete_bounded_call_counts")
    save("RUNTIME.json",{"schema":SCHEMA+".runtime","runtime":RUNTIME,"counters":dict(COUNTERS),
         "whole_process_cpu_seconds":time.process_time(),"whole_process_wall_seconds":elapsed(),
         "max_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
         "initial_head_advance_codec_scoring_autograd_optimizer_sampling_calls":0,
         "subprocesses_started_by_source":0,"all_input_originals_after_equal":True,"input_after":input_after})
    save("RESULT.json",{"schema":SCHEMA+".result","complete":True,
         "status":"COMPLETE_INDEX3_SAVED_NODE_TORCH_DIAGNOSTIC_NO_ADOPTION","baseline_exact":True,
         "candidate_origin":candidate["origin"],"candidate_policy_sha256":sha(raw),
         "baseline_original_Hamilton16_all_32_floors_pass":baseline_assessments["legacy_hamilton16"]["all_32_floors_pass"],
         "candidate_action_laws":{kind:{
             "all_32_saved_law_quality_floors_pass":candidate_assessments[kind]["all_32_floors_pass"],
             "three_profile_binary64_means":candidate_assessments[kind]["three_profile_binary64_means"],
             "binary64_delta_from_actual_baseline_same_law":differences[kind]} for kind in LAW_KINDS},
         "counters":dict(COUNTERS),"all_original_inputs_after_equal":True,
         "actual_fresh_encoder_head_or_full_T":False,"generalization_verified":False,"adopted":False,
         "normal_zero_exit_complete_manifest_required":True})
    save("ARTIFACT_MANIFEST.json",{"schema":SCHEMA+".manifest","complete":True,
         "files":dict(WRITTEN),"manifest_excludes_itself":True,
         "total_before_manifest":sum(v["bytes"] for v in WRITTEN.values())})
    need(set(WRITTEN)==set(OUTPUT_CAPS) and set(x.name for x in OUT.iterdir())==set(WRITTEN),
         "complete_seven_output_namespace")
    trace_stage("SEVEN_OUTPUTS_VERIFIED_BEFORE_FINAL_BUDGET")
    budget(publication=True); signal.alarm(0)
    print(json.dumps({"complete":True,"status":"COMPLETE_INDEX3_SAVED_NODE_TORCH_DIAGNOSTIC_NO_ADOPTION",
                      "files":len(WRITTEN),"bytes":sum(v["bytes"] for v in WRITTEN.values()),
                      "pins":WRITTEN,"counters":COUNTERS},sort_keys=True),flush=True)


if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        signal.alarm(0)
        failure={"schema":SCHEMA+".failure","complete":False,
                 "status":("UNKNOWN_RESOURCE_OR_PUBLICATION_PREFIX"
                           if isinstance(error,(Limited,MemoryError,OSError)) else
                           "BASELINE_INCOMPATIBLE_NO_CANDIDATE_QUERIES"
                           if isinstance(error,BaselineMismatch) else "FAILED_INPUT_OR_INVARIANT"),
                 "error_type":type(error).__name__,"reason":str(error)[:240],
                 "counters":dict(COUNTERS),"published_prefix":dict(WRITTEN),"adopted":False,
                 "retry_or_backend_change_performed":False}
        if OUT is not None and "RESULT.json" not in WRITTEN:
            try:
                save("RESULT.json",failure)
            except BaseException:
                pass
        # Failure-only traceback metadata; no scientific path or timer changes.
        # Share the existing 16 KiB trace allowance and retain no frame locals.
        try:
            failure_frames = []
            failure_tb = error.__traceback__
            failure_seen = 0
            while failure_tb is not None and failure_seen < 128:
                failure_code = failure_tb.tb_frame.f_code
                failure_frames.append({
                    "file_suffix": failure_code.co_filename[-256:],
                    "function": failure_code.co_name[:128],
                    "line": failure_tb.tb_lineno})
                if len(failure_frames) > 12:
                    del failure_frames[0]
                failure_seen += 1
                failure_tb = failure_tb.tb_next
            failure_observation = {
                "schema": "hepta.two-stage-index3.failure-trace.proposal.v1",
                "stage_sequence_completed": TRACE_SEQUENCE,
                "whole_wall_seconds": elapsed(),
                "process_cpu_seconds": time.process_time(),
                "error_type": type(error).__name__,
                "python_traceback_not_native_stack": True,
                "frames_order": "outer_to_inner_retained_suffix",
                "frames_visited": failure_seen,
                "walk_truncated": failure_tb is not None,
                "frames_omitted": failure_seen - len(failure_frames),
                "frames": failure_frames}
            failure_cap = min(8192, max(0, 16384 - TRACE_BYTES))
            failure_trace_raw = b"HEPTA_FAILURE_TRACE " + canonical(failure_observation)
            while len(failure_trace_raw) > failure_cap and failure_frames:
                del failure_frames[0]
                failure_observation["frames_omitted"] = failure_seen - len(failure_frames)
                failure_trace_raw = b"HEPTA_FAILURE_TRACE " + canonical(failure_observation)
            if len(failure_trace_raw) <= failure_cap:
                if os.write(1, failure_trace_raw) == len(failure_trace_raw):
                    TRACE_BYTES += len(failure_trace_raw)
        except BaseException:
            pass
        print(json.dumps(failure,sort_keys=True,allow_nan=False),flush=True)
        raise SystemExit(1)
