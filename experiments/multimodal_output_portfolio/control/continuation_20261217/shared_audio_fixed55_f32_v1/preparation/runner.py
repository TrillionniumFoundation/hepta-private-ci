"""One fixed55 saved-word audio-bias proposal from accepted 677d.
The old exact64 UNKNOWN/HOLD is preserved. Install only the 110 words selected by
both saved 152-coordinate match flags; nine rejected pairs keep original bias.
No inverse search is repeated. Fresh complete PCM/law/invariants, strict CE and
all original 32 own-law floors determine acceptance. Negative local gains are allowed.
No optimizer, encoder, policy search, initializer, retry or radius acceptance gate.
The dedicated desktop service retains zero-swap and full-baseline admission.
"""
import argparse
import array
from fractions import Fraction as F
import hashlib
import io
import lzma
import platform
import zipfile
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import struct
import sys
import time
import traceback
import types

START, CPU_START = time.monotonic(), time.process_time()
LIMIT, RESERVE = 96*1024*1024, 512*1024
CHECKPOINT = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
FUNCTIONAL = "c836a1be573d0fca8623ee02feaba025ad17cb27e0d7ecae7c19ef24e26cfca1"
FLOOR_CHECKPOINT = "95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2"
FLOOR_FUNCTIONAL = "6d982f3218a6da6edd5dc5d185b3fd4f2d3aa05f74a6b5d64e25d139dca6c664"
TASK = "/home/qian-qi/HeptaRuntimeTasks/ndu-shared-audio-fixed55-f32-desktop-20261218-v1"
UNIT = "hepta-shared-audio-fixed55-f32-desktop-20261218-v1.service"
PYTHON = "/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python"
PYTHON_SHA = "665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a"
RUNTIME_LOCK_SHA = "d42873ef856eb4d4d3f338895f590e834944a0db43547caa62407efc1078f623"
POLICY_SHA = "dc100bc72193e2615e83e28b01e9ea1767b5ca745df17eab45087453cc52965d"
FIXED55_CHECKPOINT = "583913b24b215bbd8e1ddf2d618f58926f23b46d60dfb6ff3b0f85ff276496d5"
FIXED55_PLAN_SHA = "b2db6c478e0750d4deccacbcf8825c1c1666bdb72d8332c0aee587c2400bc6de"
FIXED55_RESIDUAL_SHA = "738d8c9efe569e81f0f3c22695ff7c4370794dadfcccfa67edf9382025c8a5ef"
PRIOR_QUERY_SHA = "a51793378ac32710a74fb6e123488339b9345d600c018f4789fe63484262c3e3"
REJECTED_PAIRS = (1, 2, 16, 20, 25, 34, 36, 50, 52)
BIAS_START, BIAS_END = 2408908, 2472908
N_AUDIO, QUALITY_DEN = 16000, 16000*65535**2
BINS = tuple((16000*k//15, 16000*(k+1)//15) for k in range(15))
TRAIN = ("P06_02", "P09_01", "P14_03", "P08_25", "P15_11", "P16_02", "P12_05", "P22_105")
SOURCE_SHA = {
    "codec": "628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36",
    "legacy_model": "4a171e8563d4b87ebf1557560a1a6c6b737e8ee1908a8d7685bb9f99c63d61f8",
    "tree": "d16dfa15cbf24f548c3d83e1c9339c80585230cd53c4a472a749c68138e5f97d",
    "interval": "bedcbc9ffecc0da83bcee840ff1539509535de3c15562415ad62790574afa87a",
    "worker_helpers": "069d711801229621e14fe8fea7483cba9ca2fd274276c44fbc6f00a88e26f165",
    "audio_bias_exact": "807522648f78fbc9a107cb256c11be9396032b88bb2de0c26eb0041558d36339",
}
REPORT = {"schema": "hepta.shared-audio-fixed55-f32-desktop-verification.v1",
          "complete": False, "committed": False, "deployment_accepted": False,
          "inverse_calls": 0, "inverse_returned": False,
          "inverse_head_entries": 0, "inverse_head_returns": 0,
          "fixed_word_installations": 0, "new_inverse_search_performed": False,
          "prior_exact64_status_preserved": "UNKNOWN_EXACT_MENU_NOT_REALIZED/HOLD",
          "BP_or_autograd_calls": 0, "encoder_calls": 0, "policy_search_candidates": 0,
          "initializer_calls": 0, "scientific_retry_count": 0,
          "natural_population_improvement_established": False,
          "exhaustive_infeasibility_claimed": False,
          "parameter_R8_constraint_applied": False}
READS = {}
DECIDED = False
INSTALLATION_PROGRESS = {}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


def parse(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def qpair(value):
    return [str(value.numerator), str(value.denominator)]


def stamp(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns,
            info.st_mode, info.st_nlink)


def plain_path(path):
    value = Path(path)
    need(value.is_absolute() and str(value) == path and ".." not in value.parts,
         "canonical absolute path")
    current = Path("/")
    for part in value.parts[1:]:
        current /= part
        need(not current.is_symlink(), "no source/input/output symlink")
    return value


def read_fixed(item, label, cap=4*1024*1024):
    check()
    need(type(item["bytes"]) is int and 0 <= item["bytes"] <= cap, "fixed input cap")
    path = plain_path(item["path"])
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_size == item["bytes"],
             "regular input exact byte count")
        data = stream.read(item["bytes"]+1)
        after = os.fstat(stream.fileno())
    need(stamp(before) == stamp(after) == stamp(path.lstat()), "input stable across full read")
    need(len(data) == item["bytes"] and sha(data) == item["sha256"], "complete input SHA")
    if item.get("git_blob") is not None:
        need(hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
             == item["git_blob"], "input Git blob identity")
    entry = {"path": str(path), "bytes": len(data), "sha256": sha(data),
             "before_after_version": list(map(str, stamp(after)))}
    previous = READS.setdefault(label, entry)
    need(previous == entry, "fixed input version unchanged since first read")
    return data


def check():
    need(time.monotonic()-START < 576, "shared scientific wall budget")
    need(time.process_time()-CPU_START < 480, "shared scientific CPU budget")


def alarm(signum, frame):
    raise TimeoutError("bounded publication alarm")


def lower_limit(kind, soft, hard):
    old_soft, old_hard = resource.getrlimit(kind)
    def cap(old, proposed):
        return proposed if old == resource.RLIM_INFINITY else min(old, proposed)
    new_hard = cap(old_hard, hard)
    resource.setrlimit(kind, (min(cap(old_soft, soft), new_hard), new_hard))
    return list(resource.getrlimit(kind))


def cgroup_snapshot():
    rows = Path("/proc/self/cgroup").read_text().splitlines()
    groups = [x[3:] for x in rows if x.startswith("0::/")]
    need(len(groups) == 1 and ".." not in Path(groups[0]).parts
         and Path(groups[0]).name == UNIT, "observed dedicated cgroup-v2 service")
    cg = Path("/sys/fs/cgroup")/groups[0].lstrip("/")
    memory = (cg/"memory.max").read_text().strip()
    swap = (cg/"memory.swap.max").read_text().strip()
    cpu = (cg/"cpu.max").read_text().split()
    need(memory.isdecimal() and 0 < int(memory) <= 1 << 30, "hard cgroup memory limit <=1GiB")
    need(swap == "0", "observed zero additional swap")
    need(len(cpu) == 2 and all(x.isdecimal() for x in cpu)
         and 0 < int(cpu[0]) <= int(cpu[1]), "hard cgroup CPU quota <=1 CPU")
    result = {"path": groups[0], "memory_max_bytes": int(memory), "swap_max_bytes": 0,
              "cpu_max": cpu, "control_group_is_not_RLIMIT_AS": True}
    for name in ("memory.current", "memory.peak", "memory.events", "cpu.stat", "cgroup.procs"):
        path = cg/name
        if path.exists():
            result[name] = path.read_text()[:8192]
    return result


def resource_state():
    need(sys.platform == "linux" and sys.version_info[:3] == (3, 12, 3)
         and sys.byteorder == "little" and platform.machine() == "x86_64",
         "explicit original-desktop Linux CPython3.12.3 x86_64 little-endian environment")
    group = cgroup_snapshot()  # Before every scientific dependency import.
    need(os.nice(0) <= 15, "nice cannot be raised")
    os.nice(15-os.nice(0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    limits = {"cpu": lower_limit(resource.RLIMIT_CPU, 480, 481),
              "core": lower_limit(resource.RLIMIT_CORE, 0, 0),
              "file": lower_limit(resource.RLIMIT_FSIZE, 4 << 20, 4 << 20),
              "nofile": lower_limit(resource.RLIMIT_NOFILE, 128, 128),
              "address_space_unchanged": list(resource.getrlimit(resource.RLIMIT_AS))}
    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, 590-(time.monotonic()-START)))
    return {"cgroup_initial": group, "memory_max_bytes": group["memory_max_bytes"],
            "cpu_max": group["cpu_max"], "affinity": sorted(os.sched_getaffinity(0)),
            "nice": os.nice(0), "rlimits": limits, "python": sys.version,
            "platform": platform.platform(), "libc": platform.libc_ver(),
            "same_version_does_not_prove_old_backend_bit_identity": True}

def output_caps():
    caps = {"source.original.py": 98304, "input.original.json": 65536, "source_manifest.json": 65536,
            "input_admission.json": 131072, "runtime_resources.json": 65536,
            "baseline_admission.json": 131072, "cgroup_final.json": 16384,
            "functional_models.json": 32768, "occurrence_binding.json": 131072,
            "fixed55_installation.json": 262144, "head2_bias_changes.json": 131072,
            "quality_measures.json": 131072, "method_invariants.json": 262144,
            "decision.json": 65536, "development_observation.json": 131072,
            "verification.json": 262144, "process_receipt.json": 131072,
            "ARTIFACT_MANIFEST.json": 131072}
    for key in SOURCE_SHA:
        caps["source_originals/"+key+".py"] = 65536
    for label in ("incumbent", "proposed", "retained"):
        caps["checkpoints/"+label+".f32le"] = 3308492
        caps["checkpoints/"+label+".layout.json"] = 16384
    for cohort in ("train_baseline", "train_candidate", "retained_dev"):
        for index in range(8):
            name = f"{cohort}/tree_{index:02d}"
            caps[name+".json"] = 196608
            caps[name+".payloads.bin"] = 76*32768
        caps[cohort+"/interval_input.json"] = 196608
        caps[cohort+"/interval.json"] = 65536
        caps[cohort+"/content.json"] = 4096
    need(len(caps) == 87 and sum(caps.values()) == 77898596
         and sum(caps.values())+RESERVE < LIMIT, "exact output schedule plus final reserve")
    return caps


class Output:
    # Frozen W.Output create-only/cap/reserve contract plus exact names and full readback.
    def __init__(self, root):
        self.root = plain_path(root)
        self.root.mkdir(parents=True, exist_ok=False, mode=0o700)
        self.deadline, self.bytes, self.files = START+576, 0, []
        self.caps = output_caps()

    def check(self):
        check()

    def write(self, name, raw, cap, final=False):
        if not final:
            self.check()
        need(name in self.caps and type(raw) is bytes and len(raw) <= cap <= self.caps[name],
             "exact output namespace and per-file cap")
        need(name not in {x["name"] for x in self.files}, "create-only output exactly once")
        need(self.bytes+len(raw) <= (LIMIT if final else LIMIT-RESERVE), "whole output cap")
        path = plain_path(str(self.root/name))
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            actual = stream.read(cap+1)
        need(actual == raw and stat.S_ISREG(info.st_mode) and info.st_nlink == 1
             and stamp(info) == stamp(path.lstat()), "complete output byte readback")
        item = {"name": name, "bytes": len(raw), "sha256": sha(raw)}
        self.bytes += len(raw); self.files.append(item)
        return item

    def json(self, name, value, cap=262144, final=False):
        return self.write(name, canonical(value), cap, final)


def import_fixed(spec, out):
    names = {"codec": "neural_media_codecs", "legacy_model": "neural_media_model",
             "tree": "neural_media_tree", "interval": "empirical_entropic_interval",
             "worker_helpers": "frozen_audio_inverse_worker_helpers",
             "audio_bias_exact": "audio_bias_exact"}
    need(set(spec["sources"]) == set(SOURCE_SHA), "six frozen dependencies")
    loaded, bodies = {}, {}
    for key, name in names.items():
        item = spec["sources"][key]
        need(item["sha256"] == SOURCE_SHA[key], "unchanged source identity")
        raw = read_fixed(item, "source:"+key, 65536)
        out.write("source_originals/"+key+".py", raw, 65536)
        module = types.ModuleType(name)
        module.__file__ = item["path"]
        sys.modules[name] = module
        exec(compile(raw, item["path"], "exec"), module.__dict__)
        loaded[key], bodies[key] = module, raw
    out.json("source_manifest.json", {"sources": spec["sources"],
        "worker_main_or_propose_invoked": False, "inverse_core_modified": False,
        "inverse_core_called": False, "fixed_saved_words_are_not_prior_full_PCM_validation": True}, 65536)
    return loaded, bodies


def terminal_ok(value, job):
    need(value["job_id"] == job and value["state"] == "succeeded" and value["exit_code"] == 0
         and value["output_complete"] is True and value["output_durable"] is True
         and value["terminal_publication_confirmed"] is True
         and not value["automatic_retry"] and not value["cancelled"] and not value["timed_out"],
         "fixed normal successful upstream terminal")


def functional(checkpoint_sha):
    value = {"schema": "neural-media-functional-model.v1", "checkpoint_sha256": checkpoint_sha,
             "model_source_sha256": SOURCE_SHA["legacy_model"], "codec_source_sha256": SOURCE_SHA["codec"],
             "tree_route_source_sha256": SOURCE_SHA["tree"],
             "tree_entrypoint": "build_tree_text_memory", "route": "text-initial-memory-v1"}
    return {**value, "identity_sha256": sha(canonical(value))}


def admit(spec):
    need(spec["schema"] == "hepta.shared-audio-fixed55-f32-desktop-run.v1"
         and spec["accepted_checkpoint_sha256"] == CHECKPOINT
         and spec["accepted_functional_id"] == FUNCTIONAL
         and spec["task_root"] == TASK and spec["output_root"] == TASK+"/run_01"
         and spec["source_path"] == TASK+"/runner.py" and spec["bank_root"] == TASK+"/bank"
         and tuple(spec["train_contexts"]) == TRAIN and spec["output_caps"] == output_caps()
         and spec["parameter_R8_enforced"] is False, "fixed current center and exact domain")
    need(spec["python"] == {"path": PYTHON, "version": [3, 12, 3], "torch": "2.14.1+cpu",
         "resolved": {"path": PYTHON, "bytes": 8014048, "sha256": PYTHON_SHA}}
         and spec["environment_report"] == TASK+"/environment.json"
         and spec["runtime_lock"] == {"path": TASK+"/evidence/runtime_lock.original.json",
              "bytes": 2971, "sha256": RUNTIME_LOCK_SHA}, "fixed desktop environment provenance")
    need(spec["limits"] == {
        "whole_seconds": 600, "work_wall_seconds": 576, "cpu_soft_seconds": 480,
        "cpu_hard_seconds": 481, "memory_bytes": 1073741824, "cpu_quota_percent": 100,
        "nice": 15, "output_bytes": 100663296, "reserve_bytes": 524288,
        "per_file_bytes": 4194304, "new_inverse_head_call_cap": 0,
        "fixed_bias_word_count": 110}, "fixed finite resources")
    need(spec["science_evaluation_schedule"] == {
        "fresh_baseline_trees": 8, "fresh_candidate_trees": 8, "postdecision_dev_trees": 8,
        "fresh_head_calls": 1824, "exact_query_head_calls_max": 0, "combined_head_calls_max": 1824,
        "policy_calls": 216, "advance_calls": 192, "initial_calls": 24}, "one finite proposal schedule")
    roles = spec["roles"]
    expected = {"failed_manifest", "failed_verification", "failed_receipt", "bank_manifest", "run_bound",
        "incumbent_checkpoint", "incumbent_layout", "recovery_manifest", "recovery_decision",
        "recovery_quality", "recovery_functional", "recovery_terminal", "shared_candidate",
        "shared_coefficients", "shared_baseline", "shared_result", "shared_admission", "shared_residual",
        "prior_exact64_manifest", "prior_exact64_verification", "prior_exact64_queries", "fixed55_words"}
    expected |= {f"{kind}_{i:02d}" for kind in ("tree", "bundle", "target", "dev_tree", "dev_bundle") for i in range(8)}
    expected |= {p+"_"+n for p in ("baseline", "dev") for n in ("interval_input", "interval", "content")}
    need(set(roles) == expected and len(roles) == 68
         and sum(x["bytes"] for x in roles.values()) == 20294471, "all68 fixed original roles")
    for item in list(roles.values())+list(spec["sources"].values())+list(spec["archives"].values()):
        path = plain_path(item["path"])
        out_path = Path(spec["output_root"])
        need(Path(TASK) in path.parents and out_path not in path.parents and path != out_path,
             "fixed private task inputs separated from output")
    incoming = {key: read_fixed(item, "role:"+key) for key, item in roles.items()
                if not key.startswith("dev_")}
    # Hashing the compressed transport does not inspect development bodies.
    for key, item in spec["archives"].items():
        read_fixed(item, "archive:"+key, 8 << 20)
    terminal_ok(parse(incoming["recovery_terminal"]), "1a29038a7a0-774e-9d1a")
    failed = parse(incoming["failed_manifest"])
    need(failed["complete"] is False and len(failed["files"]) == 58
         and parse(incoming["failed_verification"])["complete"] is False
         and parse(incoming["failed_receipt"])["program_exit_code"] == 1,
         "old failed59 remains an immutable failed prefix")
    oldmap = {x["name"]: {"bytes": x["bytes"], "sha256": x["sha256"]} for x in failed["files"]}
    recovered = parse(incoming["recovery_manifest"])
    need(recovered["complete"] is True and recovered["manifest_excludes_itself"] is True
         and len(recovered["files"]) == 43, "separate completed44 recovery")
    recmap = {x["name"]: {"bytes": x["bytes"], "sha256": x["sha256"]} for x in recovered["files"]}
    for key, item in roles.items():
        if item["carrier"] in ("failed59", "recovery44") and item["member"] != "ARTIFACT_MANIFEST.json":
            mapping = oldmap if item["carrier"] == "failed59" else recmap
            need(mapping[item["member"]] == {"bytes": item["bytes"], "sha256": item["sha256"]},
                 "each consumed original tied to its own actual manifest")
    for key, name in (("recovery_decision", "decision.json"), ("recovery_quality", "quality_measures.json"),
                      ("recovery_functional", "functional_models.json")):
        need(recmap[name] == {"bytes": roles[key]["bytes"], "sha256": roles[key]["sha256"]},
             "copied recovery training metadata matches recovery44")
    identity = functional(CHECKPOINT)
    decision, models = parse(incoming["recovery_decision"]), parse(incoming["recovery_functional"])
    need(identity["identity_sha256"] == FUNCTIONAL and decision["committed"] is True
         and decision["decision"] == "COMMIT" and decision["source_failed_job_remains_failed"] is True
         and decision["candidate"] == decision["retained"] == models["candidate"] == models["retained"] == identity,
         "accepted complete677d weights/class/route inherited from completed recovery")
    run = parse(incoming["run_bound"])
    need(run["bank_manifest"]["sha256"] == roles["bank_manifest"]["sha256"], "original frozen bank identity")
    floor = run["generator_continuation"]["quality_floors"]
    need(floor["checkpoint_sha256"] == FLOOR_CHECKPOINT
         and floor["accepted_functional_identity"] == FLOOR_FUNCTIONAL and len(floor["rows"]) == 8
         and floor == parse(incoming["recovery_quality"])["fixed_floors"],
         "same predeclared32 floors remain separate from current677d")
    shared, coeff = parse(incoming["shared_candidate"]), parse(incoming["shared_coefficients"])
    baseline, result, admission = [parse(incoming["shared_"+k]) for k in ("baseline", "result", "admission")]
    need(shared["available"] is True and shared["nonempty"] is True and shared["adoption"] is False
         and shared["baseline_checkpoint"] == CHECKPOINT and shared["actual_bias_realization"] is None
         and coeff["available"] is True and coeff["normalized_pairs"] == shared["normalized_pairs"]
         and result["complete"] is True and result["candidate_available"] is True
         and result["development_payload_reads"] == 0 and admission["passed"] is True
         and admission["baseline"] == identity and baseline["checkpoint_sha256"] == CHECKPOINT
         and baseline["functional_identity"] == FUNCTIONAL, "fixed saved train-only shared proposal")
    pairs = coeff["normalized_pairs"]
    z = array.array("h"); z.frombytes(incoming["shared_residual"])
    expected_z, used = [0]*16000, set()
    need(len(pairs) == 64 and len(shared["occurrences"]) == 152 and len(z) == 16000, "fixed complete menu")
    for p in pairs:
        need(set(p) == {"i", "j", "sign", "d"} and all(type(v) is int for v in p.values())
             and p["sign"] in (-1, 1) and 1 <= p["d"] <= 1024
             and any(a <= p["i"] < p["j"] < b for a, b in BINS)
             and p["i"] not in used and p["j"] not in used, "fixed64 disjoint same-bin full amplitudes")
        used.update((p["i"], p["j"]))
        expected_z[p["i"]], expected_z[p["j"]] = p["sign"]*p["d"], -p["sign"]*p["d"]
    need(list(z) == expected_z and sha(incoming["shared_residual"]) == shared["PCM_residual_sha256"]
         and sum(x*x for x in z) == shared["PCM_residual_norm_squared"], "all16000 frozen residual words")
    need(sha(incoming["incumbent_checkpoint"]) == CHECKPOINT
         and sha(incoming["incumbent_checkpoint"][57088:57548]) == POLICY_SHA,
         "complete current677d checkpoint and115 frozen policy words")
    plan = fixed55_plan(incoming, pairs)
    return incoming, floor, plan["pairs"], identity, plan


def fixed55_plan(incoming, original_pairs):
    """Validate the immutable saved-query selection; no model or target query."""
    need(sha(incoming["fixed55_words"]) == FIXED55_PLAN_SHA
         and sha(incoming["prior_exact64_queries"]) == PRIOR_QUERY_SHA, "frozen saved55 input bytes")
    pm, pv, query, words = [parse(incoming[k]) for k in (
        "prior_exact64_manifest", "prior_exact64_verification", "prior_exact64_queries", "fixed55_words")]
    need(pm["complete"] is True and pm["manifest_excludes_itself"] is True
         and len(pm["files"]) == 86, "old exact64 complete artifact set, not scientific acceptance")
    pmap = {x["name"]: x for x in pm["files"]}
    need(len(pmap) == 86, "unique old exact64 namespace")
    for role, name in (("prior_exact64_verification", "verification.json"),
                       ("prior_exact64_queries", "inverse_queries.json")):
        need(pmap[name]["bytes"] == len(incoming[role]) and pmap[name]["sha256"] == sha(incoming[role]),
             "prior raw query and verification tied to their own manifest")
    need(pv["complete"] is True and pv["program_exit_code"] == 0 and pv["committed"] is False
         and pv["decision"] == "HOLD" and pv["method_invariants_passed"] is False
         and pv["candidate_checkpoint_sha256"] == CHECKPOINT
         and pv["inverse_calls"] == 1 and pv["inverse_returned"] is True
         and pv["inverse_head_entries"] == pv["inverse_head_returns"] == 5320
         and query["status"] == "UNKNOWN_EXACT_MENU_NOT_REALIZED" and query["applied"] is False
         and query["adoption"] is False and query["bias_restored_on_return_or_exception"] is True
         and query["all_2432000_PCM_words_checked"] is False
         and query["head_attempts"] == query["head_returns"] == 5320,
         "original exact64 UNKNOWN/HOLD and no full PCM proof remain unchanged")
    need(query["requested_pairs"] == original_pairs and len(query["pair_checks"]) == 64
         and query["amplitude_levels"] == 1 and words["baseline_checkpoint_sha256"] == CHECKPOINT
         and words["original_query_sha256"] == PRIOR_QUERY_SHA
         and words["parameter_R8_enforced"] is False, "fixed current center and saved full-amplitude menu")
    selected, rejected, changes, z = [], [], [], [0]*16000
    expected_checkpoint = bytearray(incoming["incumbent_checkpoint"])
    for pi, (pair, observed) in enumerate(zip(original_pairs, query["pair_checks"])):
        need(observed["pair_index"] == pi and all(observed[k] == pair[k] for k in ("i", "j", "sign", "d")),
             "original pair ordering and exact signed amplitude")
        flags = observed["all152_exact_coordinate_matches"]
        need(type(flags) is list and len(flags) == 2 and all(type(v) is bool for v in flags)
             and type(observed["complete_pair_found"]) is bool
             and observed["complete_pair_found"] == all(flags), "two recorded coordinate flags")
        if not all(flags):
            rejected.append(pi)
            continue
        selected.append(pi)
        for side, coordinate in enumerate((pair["i"], pair["j"])):
            raw = bytes.fromhex(observed["bias_f32_le_hex"][side])
            need(len(raw) == 4, "one saved F32 word")
            word, value = struct.unpack("<I", raw)[0], struct.unpack("<f", raw)[0]
            key = (~word & 0xffffffff) if word >> 31 else (word ^ 0x80000000)
            need(math.isfinite(value) and abs(value) <= 4 and key == observed["coordinate_keys"][side],
                 "saved exact word and ordered key in original box")
            offset, shift = BIAS_START+4*coordinate, pair["sign"]*pair["d"]*(1 if side == 0 else -1)
            need(expected_checkpoint[offset:offset+4] != raw, "each selected bias word changes")
            expected_checkpoint[offset:offset+4] = raw
            z[coordinate] = shift
            changes.append({"pair_index": pi, "coordinate": coordinate, "checkpoint_byte_offset": offset,
                "candidate_f32_le_hex": raw.hex(), "ordered_key": key, "residual_pcm": shift,
                "saved_all152_coordinate_matches": True})
    need(len(selected) == 55 and tuple(rejected) == REJECTED_PAIRS and len(changes) == 110
         and len({x["coordinate"] for x in changes}) == 110 and changes == words["changes"]
         and rejected == words["rejected_pair_indices"], "exact fixed55 selection, no new search")
    signed = [p["sign"]*p["d"] if i in selected else 0 for i, p in enumerate(original_pairs)]
    raw_z = struct.pack("<16000h", *z)
    need(signed == words["signed_coefficients55"] and sha(raw_z) == FIXED55_RESIDUAL_SHA
         and sha(raw_z) == words["residual_i16le_sha256"] and sum(x*x for x in z) == 4137146
         and all(sum(z[a:b]) == 0 for a, b in BINS), "fixed55 residual and zero integer bin sums")
    need(sha(bytes(expected_checkpoint)) == FIXED55_CHECKPOINT
         and words["candidate_full_checkpoint_sha256_reported_by_completed_local_byte_reader"]
             == FIXED55_CHECKPOINT
         and expected_checkpoint[57088:57548] == incoming["incumbent_checkpoint"][57088:57548],
         "pure-byte candidate identity and frozen policy; not a PCM realization result")
    return {"pairs": [original_pairs[i] for i in selected], "pair_indices": selected,
            "rejected_pair_indices": rejected, "changes": changes, "z": z,
            "checkpoint_bytes": bytes(expected_checkpoint), "residual_sha256": sha(raw_z)}


def install_fixed55(model, original, plan, torch, progress):
    """Install saved words once; full fresh-tree realization remains a later gate."""
    need(not progress and model.checkpoint()[0] == original, "fresh unchanged candidate before installation")
    progress.update(schema="hepta.audio-bias.fixed55-saved-word-installation.v1", installed=False,
        status="INSTALLING_FIXED110_WORDS", adoption=False, new_inverse_queries=0,
        prior_exact64_status="UNKNOWN_EXACT_MENU_NOT_REALIZED", prior_queries_reexecuted=False,
        pair_indices=plan["pair_indices"], rejected_pair_indices=plan["rejected_pair_indices"],
        original_baseline_checkpoint_sha256=CHECKPOINT, expected_candidate_checkpoint_sha256=FIXED55_CHECKPOINT,
        requested_pairs=55, planned_word_count=110, words_installed=0,
        full_PCM_realization_checked_here=False, parameter_R8_enforced=False)
    bias, complete = model.weights["head2_b"], False
    backup = bias.detach().clone()
    try:
        with torch.no_grad():
            for row in plan["changes"]:
                check()
                bias[row["coordinate"]] = struct.unpack("<f", bytes.fromhex(row["candidate_f32_le_hex"]))[0]
                progress["words_installed"] += 1
        actual = model.checkpoint()[0]
        need(actual == plan["checkpoint_bytes"] and sha(actual) == FIXED55_CHECKPOINT,
             "complete candidate equals the exact110-word patch")
        complete = True
        progress.update(installed=True, status="INSTALLED_FIXED110_WORDS_UNVERIFIED_PCM",
            actual_candidate_checkpoint_sha256=sha(actual), every_other_parameter_byte_unchanged=True,
            failed_pairs_keep_original_bias_not_literal_zero=True, changes=plan["changes"])
        return progress
    except BaseException as exc:
        progress.update(status="INSTALLATION_EXCEPTION", exception_type=type(exc).__name__[:128],
                        failure=str(exc)[:512])
        raise
    finally:
        if not complete:
            with torch.no_grad():
                bias.copy_(backup)
            restored = model.checkpoint()[0] == original
            progress["full_candidate_rollback_verified"] = restored
            need(restored, "installation exception restores the complete candidate checkpoint")


def load_development_archive(spec):
    need(DECIDED, "development archive decoded only after durable decision")
    item = spec["archives"]["recovery44"]
    compressed = read_fixed(item, "archive:recovery44", 8 << 20)
    decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=64 << 20)
    raw = decoder.decompress(compressed, max_length=item["zip_bytes"]+1)
    need(decoder.eof and not decoder.unused_data and len(raw) == item["zip_bytes"]
         and sha(raw) == item["zip_sha256"], "fixed single-stream44 XZ and complete ZIP")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        need(len(infos) == len({x.filename for x in infos}) == 44
             and {x.filename for x in infos} == set(item["files"]), "exact44 ZIP namespace")
        for info in infos:
            check()
            name = info.filename
            need(not info.is_dir() and not name.startswith("/") and ".." not in Path(name).parts
                 and "\\" not in name and not info.flag_bits & 1
                 and info.compress_type == zipfile.ZIP_STORED and not info.extra
                 and not info.comment and not stat.S_ISLNK(info.external_attr >> 16), "regular STORED input")
            pin = item["files"][name]
            need(info.file_size == pin["bytes"] <= 4 << 20, "bounded original44 member")
            body = archive.read(info)  # zipfile checks the stored CRC.
            need(len(body) == pin["bytes"] and sha(body) == pin["sha256"], "complete44 member identity")
            for role, target in spec["roles"].items():
                if role.startswith("dev_") and target["member"] == name:
                    path = plain_path(target["path"])
                    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
                    with os.fdopen(fd, "wb") as stream:
                        stream.write(body); stream.flush(); os.fsync(stream.fileno())
                    read_fixed(target, "role:"+role)
    REPORT["development_archive_decoded_after_decision"] = True

def wav_pcm(raw):
    header = (b"RIFF"+struct.pack("<I", 32036)+b"WAVEfmt "
              +struct.pack("<IHHIIHH", 16, 1, 1, 16000, 32000, 2, 16)
              +b"data"+struct.pack("<I", 32000))
    need(len(raw) == 32044 and raw[:44] == header, "fixed mono16000 PCM16 WAV")
    values = array.array("h")
    values.frombytes(raw[44:])
    need(values.itemsize == 2 and len(values) == 16000, "16000 little-endian PCM words")
    return values


def feedback_hex(values):
    return struct.pack("<16d", *(sum(values[a:b])/32768.0/(b-a) for a, b in BINS), 1.0).hex()


def split_payloads(record, bundle):
    storage, cursor, result = record["payload_storage"], 0, []
    need(record["schema"] == "neural-media-complete-tree-payload-v1"
         and record["source_record_schema"] == "neural-media-actual-tree-text-initial-memory-v1"
         and record["payloads_fully_saved"] is True and len(record["payloads"]) == 76
         and storage["schema"] == "concatenated-codec-bytes.v1"
         and storage["count"] == 76 and storage["deduplicated"] is False
         and len(storage["offsets"]) == 76
         and storage["bundle"]["bytes"] == len(bundle)
         and storage["bundle"]["sha256"] == sha(bundle), "complete original tree bundle")
    for item, offset in zip(record["payloads"], storage["offsets"]):
        need(type(item["bytes"]) is int and 0 < item["bytes"] <= 32768 and offset == cursor,
             "complete contiguous raw payload partition")
        raw = bundle[cursor:cursor+item["bytes"]]
        need(len(raw) == item["bytes"] and sha(raw) == item["sha256"], "original payload full SHA")
        result.append(raw); cursor += len(raw)
    need(cursor == len(bundle), "no unbound bundle tail")
    return result


def bind_occurrences(incoming, baseline_records, training, torch, W, out):
    schedule = [(m, 0) for m in range(4)]
    for b in range(8):
        schedule.append((b//2, (-1, 1)[b%2]))
        schedule.extend((m, s) for m in range(4) for s in (-1, 1))
    occurrences, pcm, evidence, targets = [], [], [], []
    shared_rows = parse(incoming["shared_candidate"])["occurrences"]
    for k, (record, packet) in enumerate(zip(baseline_records, training)):
        out.check()
        old = parse(incoming[f"tree_{k:02d}"])
        need(W.comparable_record(record) == W.comparable_record(old)
             and record["video_id"] == TRAIN[k] and old["failure_probability_count"] == 0
             and all(p["decoded_valid"] and p["structural_complete"] for p in old["payloads"])
             and all(l["structural_complete"] for l in old["leaves"]),
             "fresh complete baseline equals pinned complete tree")
        bodies = split_payloads(old, incoming[f"bundle_{k:02d}"])
        fresh = (out.root/f"train_baseline/tree_{k:02d}.payloads.bin").read_bytes()
        need(fresh == incoming[f"bundle_{k:02d}"], "all76 fresh baseline payload bodies byte-identical")
        target = wav_pcm(incoming[f"target_{k:02d}"])
        need(tuple(target) == packet["targets"][2][1], "same exact train target PCM")
        targets.append(target)
        for j, (item, raw, (mode, sigma)) in enumerate(zip(old["payloads"], bodies, schedule)):
            need(item["mode"] == ("text", "image", "audio", "video")[mode], "fixed canonical76 order")
            if mode != 2:
                continue
            words = bytes.fromhex(item["model_head_argument_state_f32_hex"])
            need(len(words) == 64 and item["model_head_argument_state_f32_hex"]
                 == item["emission_public_state_f32_hex"] and not item["text_uses_encoder_memory"],
                 "audio h16 before innovation, never the private tanh output")
            values = struct.unpack("<16f", words)
            need(all(math.isfinite(x) for x in values), "finite stored public h16")
            h = torch.tensor(values, dtype=torch.float32, device="cpu")
            audio = wav_pcm(raw)
            need(all(-32767 <= x <= 32767 for x in audio)
                 and item["feedback_f64_hex"] == feedback_hex(audio), "original reachable PCM / feedback")
            old_sse = sum((int(t)-int(y))**2 for t, y in zip(target, audio))
            need(F(*map(int, item["quality"])) == 1-F(old_sse, QUALITY_DEN), "stored audio quality exact")
            s = len(pcm)
            previous = shared_rows[s]
            need(previous["occurrence"] == s and previous["video_id"] == TRAIN[k]
                 and previous["payload_id"] == j and previous["SSE_before"] == old_sse
                 and F(*map(int, previous["quality_before"])) == 1-F(old_sse, QUALITY_DEN),
                 "shared residual uses exactly the current677d training occurrence")
            occurrences.append((h, sigma)); pcm.append(audio)
            evidence.append({"occurrence": s, "context_index": k, "video_id": TRAIN[k],
                "payload_index": j, "innovation": sigma, "h_before_innovation_f32_hex": words.hex(),
                "old_wav_sha256": sha(raw), "target_wav_sha256": packet["target_sha256"][2],
                "old_sse": old_sse, "old_bin_sums": [sum(audio[a:b]) for a, b in BINS],
                "feedback_f64_hex": item["feedback_f64_hex"]})
    need(len(occurrences) == len(pcm) == len(evidence) == len(shared_rows) == 152, "all152 occurrences")
    out.json("occurrence_binding.json", {"schema": "shared-audio-current677d-training-occurrences.v1",
        "rows": evidence, "targets_used_only_for_training_evaluation": True,
        "core_inputs_have_no_target_or_context_features": True,
        "original_private_feature_is_not_reapplied": True}, 131072)
    return occurrences, pcm, targets, evidence


class TracedModel:
    def __init__(self, model, mode):
        self.model, self.weights, self.mode = model, model.weights, mode

    def _call(self, name, *args):
        check()
        need(self.mode == "fresh", "only explicitly scheduled fresh trees may call the model")
        key = "fresh_"+name+"_entries"
        REPORT[key] = REPORT.get(key, 0)+1
        value = getattr(self.model, name)(*args)
        key = "fresh_"+name+"_returns"
        REPORT[key] = REPORT.get(key, 0)+1
        return value

    def initial(self, *args):
        return self._call("initial", *args)

    def policy(self, *args):
        return self._call("policy", *args)

    def head(self, *args):
        return self._call("head", *args)

    def advance(self, *args):
        return self._call("advance", *args)


def bias_change(before, after, found):
    need(len(before) == len(after) == 3308492
         and before[:BIAS_START] == after[:BIAS_START] and before[BIAS_END:] == after[BIAS_END:],
         "all complete non-head2_b checkpoint words unchanged")
    allowed = {p[k] for p in found for k in ("i", "j")}
    def units(word):
        sign, exponent, mantissa = word >> 31, (word >> 23) & 255, word & 8388607
        need(exponent != 255, "finite bias word")
        value = mantissa if exponent == 0 else (8388608+mantissa) << (exponent-1)
        return -value if sign else value
    rows, squared = [], 0
    for i in range(16000):
        a, b = before[BIAS_START+4*i:BIAS_START+4*i+4], after[BIAS_START+4*i:BIAS_START+4*i+4]
        av, bv = struct.unpack("<f", a)[0], struct.unpack("<f", b)[0]
        need(math.isfinite(av) and math.isfinite(bv) and abs(av) <= 4 and abs(bv) <= 4,
             "old and new whole16000 bias words in original box")
        if a == b:
            continue
        need(i in allowed, "only the predeclared fixed55 coordinates may change; realization is checked later")
        delta = units(struct.unpack("<I", b)[0])-units(struct.unpack("<I", a)[0])
        squared += delta*delta
        rows.append({"coordinate": i, "byte_offset": BIAS_START+4*i,
                     "old_f32_hex": a.hex(), "new_f32_hex": b.hex()})
    return {"schema": "audio-bias-full-checkpoint-diff.v1", "old_sha256": sha(before),
        "candidate_sha256": sha(after), "all_other_parameter_bytes_unchanged": True,
        "frozen_policy_sha256": sha(after[57088:57548]), "changed_F32_words": len(rows),
        "rows": rows, "squared_norm_integer": str(squared), "squared_norm_scale_exponent": -298,
        "parameter_box": [-4, 4], "R8_enforced": False, "parameter_R8_enforced": False,
        "norm_center_checkpoint_sha256": CHECKPOINT,
        "all_parameter_displacements_exact_because_every_other_word_is_unchanged": True,
        "PCM_residual_norm_is_not_a_parameter_norm": True}


def verify_method(out, incoming, baseline_records, candidate_records, pcm, targets, evidence, installation, plan):
    z, found = plan["z"], plan["pairs"]
    need(len(z) == 16000 and len(found) == 55 and len(baseline_records) == len(candidate_records) == 8
         and all(type(x) is int and abs(x) <= 1024 for x in z)
         and all(sum(z[a:b]) == 0 for a, b in BINS), "fixed55 residual and eight complete contexts")
    expected, used = [0]*16000, set()
    for p in found:
        need(p["i"] not in used and p["j"] not in used and any(a <= p["i"] < p["j"] < b for a, b in BINS)
             and p["sign"] in (-1, 1) and 1 <= p["d"] <= 1024, "fixed55 full amplitudes")
        used.update((p["i"], p["j"]))
        expected[p["i"]], expected[p["j"]] = p["sign"]*p["d"], -p["sign"]*p["d"]
    need(expected == z, "fixed55 normalized pairs and requested residual identical")
    rows, context_rows, pair_minima = [], [], [None]*len(found)
    valid, s, pcm_checked, pcm_mismatches = installation.get("installed") is True, 0, 0, 0
    for k, (old, new) in enumerate(zip(baseline_records, candidate_records)):
        out.check()
        bundle_path = out.root/f"train_candidate/tree_{k:02d}.payloads.bin"
        fd = os.open(plain_path(str(bundle_path)), os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, "rb") as stream:
            raw = stream.read(76*32768+1)
        need(len(raw) <= 76*32768, "bounded actual candidate bundle read")
        bodies = split_payloads(new, raw)
        original_bodies = split_payloads(old, incoming[f"bundle_{k:02d}"])
        context_ok = (old["video_id"] == new["video_id"] == TRAIN[k]
            and old["targets_sha256"] == new["targets_sha256"]
            and old["encoder_memory"] == new["encoder_memory"]
            and old["requested_modalities"] == new["requested_modalities"]
            and old["integer_total"] == new["integer_total"] == 1024
            and old["failure_probability_count"] == new["failure_probability_count"] == 0
            and len(old["first_branches"]) == len(new["first_branches"]) == 8
            and len(old["policy_nodes"]) == len(new["policy_nodes"]) == 9
            and len(old["leaves"]) == len(new["leaves"]) == 73)
        node_same = []
        for a, b in zip(old["policy_nodes"], new["policy_nodes"]):
            # Raw-history digests may change, though h, p, legal menu and counts must not.
            node_same.append({x: y for x, y in a.items() if x != "public_history_sha256"}
                             == {x: y for x, y in b.items() if x != "public_history_sha256"})
        branch_same = [
            {x: y for x, y in a.items() if x != "public_key"}
            == {x: y for x, y in b.items() if x != "public_key"}
            for a, b in zip(old["first_branches"], new["first_branches"])]
        leaf_same = []
        for a, b in zip(old["leaves"], new["leaves"]):
            leaf_same.append(all(a[name] == b[name] for name in (
                "payload_ids", "count", "depth", "path", "fee", "structural_complete", "terminal_status")))
        non_audio, audio = [], []
        for j, (a, b, body) in enumerate(zip(old["payloads"], new["payloads"], bodies)):
            if a["mode"] != "audio":
                non_audio.append(a == b and body == original_bodies[j])
                continue
            observation, old_pcm, target = evidence[s], pcm[s], targets[k]
            need(observation["context_index"] == k and observation["payload_index"] == j,
                 "same complete canonical audio ordering")
            values = wav_pcm(body)
            unchanged_fields = ("mode", "bytes", "decoded_valid", "decode_status", "structural_complete",
                "feedback_f64_hex", "emission_public_state_f32_hex",
                "model_head_argument_state_f32_hex", "text_uses_encoder_memory")
            # Count every PCM comparison even when an earlier field mismatched.
            mismatches = sum(int(y)+shift != int(v) for y, shift, v in zip(old_pcm, z, values))
            pcm_checked += len(values)
            pcm_mismatches += mismatches
            bounded = all(-32767 <= v <= 32767 for v in values)
            bin_same = [sum(values[l:r]) for l, r in BINS] == observation["old_bin_sums"]
            feedback_same = b["feedback_f64_hex"] == feedback_hex(values)
            same = (all(a[x] == b[x] for x in unchanged_fields) and mismatches == 0
                    and bounded and bin_same and feedback_same)
            new_sse = sum((int(t)-int(v))**2 for t, v in zip(target, values))
            gain = observation["old_sse"]-new_sse
            pair_gains = []
            for pi, p in enumerate(found):
                i, j2, sign, d = (p[x] for x in ("i", "j", "sign", "d"))
                g = (int(target[i])-int(old_pcm[i]))-(int(target[j2])-int(old_pcm[j2]))
                delta = 2*d*(sign*g-d)
                pair_gains.append(delta)
                pair_minima[pi] = delta if pair_minima[pi] is None else min(pair_minima[pi], delta)
            predicted_sse = observation["old_sse"]-sum(pair_gains)
            same = same and gain == sum(pair_gains) and gain % 2 == 0 and new_sse == predicted_sse
            # No old full64 SSE target or per-occurrence positive-gain requirement.
            same = same and F(*map(int, b["quality"])) == 1-F(new_sse, QUALITY_DEN)
            audio.append(same)
            rows.append({**observation, "new_wav_sha256": sha(body), "new_sse": new_sse,
                "fixed55_predicted_sse": predicted_sse, "PCM_words_checked": len(values),
                "PCM_mismatch_count": mismatches, "old_minus_new_sse": gain, "quality_before": qpair(1-F(observation["old_sse"], QUALITY_DEN)),
                "quality_after": qpair(1-F(new_sse, QUALITY_DEN)), "all_method_checks_passed": same})
            s += 1
        context_ok = (context_ok and len(non_audio) == 57 and len(audio) == 19
                      and all(node_same+branch_same+leaf_same+non_audio+audio))
        valid = valid and context_ok
        context_rows.append({"video_id": TRAIN[k], "all_method_checks_passed": context_ok,
            "nine_h_policy_count_fields_equal_excluding_history_digest": node_same,
            "eight_branch_fields_equal_excluding_raw_public_key": branch_same,
            "all73_path_count_fee_completion_equal": all(leaf_same),
            "all57_non_audio_payload_fields_identical": len(non_audio) == 57 and all(non_audio),
            "all19_audio_actual_residual_and_feedback_checks": len(audio) == 19 and all(audio)})
    need(s == len(rows) == 152 and len(context_rows) == 8 and pcm_checked == 2432000,
         "full method domain and all PCM comparisons completed")
    minimum = min(r["old_minus_new_sse"] for r in rows)
    score_sum = sum(pair_minima)
    valid = valid and score_sum <= minimum and pcm_mismatches == 0
    # A negative per-occurrence minimum is not a positive CE lower-bound certificate.
    return {"schema": "shared-audio-fixed55-fresh-tree-method-invariants.v1",
        "passed": valid, "contexts": context_rows, "SSE_rows": rows, "D_min": minimum,
        "actual_fresh_candidate_D_min": minimum,
        "prior_full64_proposal_D_min": parse(incoming["shared_candidate"])["D_min"],
        "fixed110_bias_words_installed": installation.get("installed") is True,
        "requested_fixed55_pair_minima": pair_minima, "sum_requested_fixed55_pair_minima": score_sum,
        "pair_minima_are_not_realized_gains_without_method_pass": True,
        "old_selector95899_SSE_not_used": True, "requested_pairs": 55,
        "realized_pairs": 55 if valid else 0, "rejected_prior_pair_indices": list(REJECTED_PAIRS),
        "every_occurrence_or_pair_positive_gain_required": False,
        "residual_support": sum(x != 0 for x in z), "residual_PCM_squared_norm": sum(x*x for x in z),
        "all_2432000_PCM_words_checked": True, "PCM_mismatch_count": pcm_mismatches,
        "all_2432000_PCM_words_equal_requested": pcm_mismatches == 0,
        "conditional_unquantized_CE_gain_lower": None,
        "conditional_Q32_CE_gain_lower": None, "min_based_positive_CE_gate_used": False,
        "actual_fresh_strict_interval_is_the_CE_gate": True,
        "raw_history_digest_identity_claimed": False, "path_correspondence_is_action_innovation_only": True,
        "head_weight_realization_rechecked_by_fresh_trees": True,
        "all_zero_count_and_failure_paths_retained": True}


def check_output_inventory(out, complete):
    names = []
    for base, dirs, files in os.walk(out.root, followlinks=False):
        for name in dirs:
            directory = Path(base)/name
            rel_dir = directory.relative_to(out.root).as_posix()+"/"
            need(not directory.is_symlink() and any(k.startswith(rel_dir) for k in out.caps),
                 "no unexpected or symlink output directories")
        for name in files:
            path = Path(base)/name
            rel = path.relative_to(out.root).as_posix()
            info = path.lstat()
            need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and rel in out.caps,
                 "only allowed regular output files")
            matching = [x for x in out.files if x["name"] == rel]
            need(len(matching) == 1 and info.st_size == matching[0]["bytes"], "registered output bytes")
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
            with os.fdopen(fd, "rb") as stream:
                raw = stream.read(out.caps[rel]+1)
            need(len(raw) == matching[0]["bytes"] and sha(raw) == matching[0]["sha256"]
                 and stamp(info) == stamp(path.lstat()), "full final output identity readback")
            names.append(rel)
    need(set(names) == {x["name"] for x in out.files}, "physical prefix equals completed registry")
    if complete:
        need(set(names) == set(out.caps), "complete exact87 output namespace")


def full_postread(spec, bank_records, W):
    for key, item in spec["roles"].items():
        need(not key.startswith("dev_") or DECIDED, "development remains after decision")
        read_fixed(item, "role:"+key)
    for key, item in spec["sources"].items():
        read_fixed(item, "source:"+key, 65536)
    for key, item in spec["archives"].items():
        read_fixed(item, "archive:"+key, 8 << 20)
    W.unchanged(Path(spec["bank_root"]), bank_records)
    REPORT["all_originals_sources_and_bank_payloads_postread"] = True
    REPORT["input_snapshot_atomicity_claimed"] = False


def run(spec, out, resources):
    global DECIDED
    incoming, floor, pairs, incumbent_id, plan = admit(spec)
    need(Path(sys.executable) == Path(spec["python"]["path"]), "fixed executable entry")
    resolved = Path(sys.executable).resolve()
    with resolved.open("rb") as stream:
        executable_bytes = stream.read((16 << 20)+1)
    need(len(executable_bytes) <= 16 << 20, "bounded existing Python executable")
    executable = {"path": str(resolved), "bytes": len(executable_bytes), "sha256": sha(executable_bytes)}
    read_fixed(executable, "resolved_python", 16 << 20)
    need(executable == spec["python"]["resolved"], "actual original-desktop executable full byte identity")
    lock_raw = read_fixed(spec["runtime_lock"], "runtime_lock", 4096)
    lock = parse(lock_raw)
    need(lock["schema"] == "hepta.encoder.environment-lock.v1" and lock["python"] == "3.12.3"
         and lock["python_executable"] == PYTHON and lock["packages"]["torch"] == "2.14.1+cpu",
         "historical environment-lock provenance; not a full current backend certificate")
    environment_path = plain_path(spec["environment_report"])
    environment_size = environment_path.lstat().st_size
    need(0 < environment_size <= 65536, "bounded existing-runtime preparation receipt")
    with environment_path.open("rb") as stream:
        environment_raw = stream.read(environment_size+1)
    environment_item = {"path": str(environment_path), "bytes": environment_size,
                        "sha256": sha(environment_raw)}
    environment = parse(read_fixed(environment_item, "environment", 65536))
    need(environment["schema"] == "hepta.shared-audio-fixed55-existing-desktop-runtime.v1"
         and environment["complete"] is True and environment["python_resolved"] == executable
         and environment["runner_sha256"] == REPORT["source_sha256"]
         and environment["input_sha256"] == REPORT["input_sha256"]
         and environment["runtime_lock_sha256"] == RUNTIME_LOCK_SHA
         and environment["installation_performed"] is False
         and environment["model_imports_or_queries"] == 0,
         "existing interpreter and saved provenance; no new installation or float equivalence claim")
    modules, source_bytes = import_fixed(spec, out)
    codec, M, T, core, W, inverse_api = [modules[k] for k in
        ("codec", "legacy_model", "tree", "interval", "worker_helpers", "audio_bias_exact")]
    torch = M.torch
    need(M.PARAMETERS == 827123 and torch.__version__ == "2.14.1+cpu"
         and torch.get_default_dtype() == torch.float32, "fixed actual CPU F32 model runtime")
    torch.set_num_threads(1); torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    resources.update(torch_version=torch.__version__, torch_threads=torch.get_num_threads(),
        torch_interop_threads=torch.get_num_interop_threads(), deterministic_algorithms=True,
        old_numeric_backend_modes_not_assumed=True,
        functional_identity_is_not_cross_environment_float_equivalence=True)
    cpuinfo = Path("/proc/cpuinfo").read_bytes()
    need(len(cpuinfo) <= 4 << 20, "bounded CPU identity record")
    resources.update(existing_desktop_environment=environment,
        torch_build_configuration=torch.__config__.show(),
        cpuinfo_sha256=sha(cpuinfo), cpuinfo_prefix=cpuinfo[:8192].decode("ascii", "replace"),
        machine=platform.machine(), kernel=platform.release(),
        fresh_baseline_required_before_saved_word_installation=True, old_backend_byte_identity_presumed=False)
    out.json("runtime_resources.json", resources, 65536)
    rng_before = bytes(torch.get_rng_state().tolist())
    training, train_inputs, train_bank = W.load_bank(
        Path(spec["bank_root"]), spec["roles"]["bank_manifest"]["sha256"], codec, torch, "train")
    need(tuple(p["video_id"] for p in training) == TRAIN, "same eight training contexts")
    accepted = M.from_checkpoint(incoming["incumbent_checkpoint"], parse(incoming["incumbent_layout"]))
    candidate = M.from_checkpoint(incoming["incumbent_checkpoint"], parse(incoming["incumbent_layout"]))
    for model in (accepted, candidate):
        for parameter in model.parameters():
            parameter.requires_grad_(False)
    shape_rows = parse(incoming["incumbent_layout"])["layout"]
    need([x for x in shape_rows if x["name"] == "head2_b"] ==
         [{"name": "head2_b", "shape": [16000], "offset": BIAS_START, "bytes": BIAS_END-BIAS_START}],
         "actual head2_b byte range")
    counters = ("canonical_tree_payload_bytes", "canonical_tree_payloads_saved",
                "canonical_tree_payload_bundle_files", "actual_tree_count", "strict_batch_count",
                "strict_positive_atoms", "content_summary_count")
    for key in counters:
        W.REPORT[key] = 0
    def checkpoint(model, label):
        raw, layout = model.checkpoint()
        need(raw[57088:57548] == incoming["incumbent_checkpoint"][57088:57548], "all115 policy words fixed")
        item = out.write("checkpoints/"+label+".f32le", raw, 3308492)
        out.json("checkpoints/"+label+".layout.json", layout, 16384)
        return raw, layout, item
    original, old_layout, old_item = checkpoint(accepted, "incumbent")
    need(original == incoming["incumbent_checkpoint"] and old_layout == parse(incoming["incumbent_layout"])
         and candidate.checkpoint()[0] == original, "full original checkpoint loader roundtrip")
    out.json("input_admission.json", {"schema": "shared-audio-fixed55-input-admission.v1",
        "originals": spec["roles"], "source_originals": spec["sources"],
        "before_decision_reads": dict(READS), "original_role_count": 68,
        "original_role_bytes": 20294471, "selected_menu": pairs,
        "selected_original_pair_indices": plan["pair_indices"],
        "prior_exact64_unknown_hold_preserved": True, "new_inverse_search": False,
        "development_originals_read_before_decision": False, "bank_train_receipt": train_bank,
        "accepted_functional_model": incumbent_id,
        "byte_pins_do_not_independently_authenticate_remote_job_provenance": True}, 131072)
    base_trees, base_records, base_interval, base_content = W.fresh_batch(
        TracedModel(accepted, "fresh"), training, "train_baseline", out, T, core, codec, text_memory=True)
    del base_trees
    need(base_interval == parse(incoming["baseline_interval"])
         and base_content == parse(incoming["baseline_content"])
         and (out.root/"train_baseline/interval_input.json").read_bytes()
             == incoming["baseline_interval_input"], "fresh baseline strict-law and content exact")
    base_metrics = W.cohort_metrics(base_records)
    base_floor = W.law_floor_gate(base_metrics, floor)
    recovered_quality = parse(incoming["recovery_quality"])
    need(base_metrics == recovered_quality["candidate"]
         and base_floor == recovered_quality["candidate32_actual_law_floor"] and base_floor["passed"]
         and sum(F(*map(int, r["difference"])) > 0 for r in base_floor["rows"]) == 8
         and sum(F(*map(int, r["difference"])) == 0 for r in base_floor["rows"]) == 24
         and base_content["quality_means"][0] == ["1", "1"],
         "current677d exact own-law means:8 positive audio margins and24 original ties")
    occurrences, pcm, targets, evidence = bind_occurrences(
        incoming, base_records, training, torch, W, out)
    REPORT["fresh_baseline_and_floors_verified"] = True
    out.json("baseline_admission.json", {"schema": "shared-audio-fixed55-fresh-baseline.v1",
        "passed": True, "checkpoint_sha256": CHECKPOINT, "functional_identity": FUNCTIONAL,
        "same608_full_payload_bytes": True, "same152_public_preinnovation_head_arguments": True,
        "same76_head_output_hashes_per_context": True, "same72_policy_nodes_and584_leaves": True,
        "same_interval_input_bytes_and_strict_interval": True, "same_original32_floor_computation": True,
        "original_private_feature_bodies_available": False, "new_cgroup": resources["cgroup_initial"],
        "no_cross_backend_uniform_error_claim": True, "inverse_calls_so_far": REPORT["inverse_calls"]}, 131072)
    REPORT["fixed_word_installations"] += 1
    install_start, install_cpu = time.monotonic(), time.process_time()
    try:
        installation = install_fixed55(candidate, original, plan, torch, INSTALLATION_PROGRESS)
    finally:
        REPORT["fixed_word_installation_wall_seconds"] = time.monotonic()-install_start
        REPORT["fixed_word_installation_cpu_seconds"] = time.process_time()-install_cpu
        if INSTALLATION_PROGRESS:
            out.json("fixed55_installation.json", INSTALLATION_PROGRESS, 262144, final=True)
    need(installation is INSTALLATION_PROGRESS and installation["installed"] is True
         and installation["words_installed"] == 110
         and REPORT["inverse_calls"] == REPORT["inverse_head_entries"] == REPORT["inverse_head_returns"] == 0,
         "one saved-word installation and zero repeated inverse/model queries")
    del occurrences
    proposed, proposed_layout, proposed_item = checkpoint(candidate, "proposed")
    need(proposed == plan["checkpoint_bytes"] and sha(proposed) == FIXED55_CHECKPOINT,
         "full fixed110 candidate checkpoint saved before fresh evaluation")
    changes = bias_change(original, proposed, pairs)
    need(changes["frozen_policy_sha256"] == POLICY_SHA and changes["changed_F32_words"] == 110,
         "all115 policy words fixed and exactly110 bias words changed")
    out.json("head2_bias_changes.json", changes, 131072)
    new_trees, new_records, new_interval, new_content = W.fresh_batch(
        TracedModel(candidate, "fresh"), training, "train_candidate", out, T, core, codec, text_memory=True)
    del new_trees
    method = verify_method(out, incoming, base_records, new_records, pcm, targets, evidence, installation, plan)
    old_width = T.rational(base_interval["ce_interval"]["upper"])-T.rational(base_interval["ce_interval"]["lower"])
    new_width = T.rational(new_interval["ce_interval"]["upper"])-T.rational(new_interval["ce_interval"]["lower"])
    method.update(actual_old_interval_width=qpair(old_width), actual_new_interval_width=qpair(new_width),
                  old_failed59_endpoint_dict_bug_reused=False)
    out.json("method_invariants.json", method, 262144)
    new_metrics = W.cohort_metrics(new_records)
    ce_gate = T.improvement(base_interval, new_interval)
    floor_gate = W.law_floor_gate(new_metrics, floor)
    old_B = T.content_improvement(base_content, new_content)
    need(old_B["content_gate_passed"] is False, "historical strict-all-B not silently relaxed")
    nonempty_edit = installation["installed"] is True and changes["changed_F32_words"] == 110
    realized = nonempty_edit and method["passed"]
    committed = bool(realized and ce_gate["strictly_accepted"] and floor_gate["passed"])
    candidate_id = functional(proposed_item["sha256"])
    retained, retained_id = (candidate, candidate_id) if committed else (accepted, incumbent_id)
    out.json("quality_measures.json", {"schema": "shared-audio-fixed55-training-quality.v1",
        "fixed_floors": floor, "baseline": base_metrics, "candidate": new_metrics,
        "current677d_baseline_floor_gate": base_floor, "candidate_actual_law_floor_gate": floor_gate,
        "historical_uniform_strict_B": old_B, "CE_and_floors_share_candidate_own_complete_law": True}, 131072)
    decision = {"schema": "shared-audio-fixed55-training-decision.v1", "committed": committed,
        "decision": "COMMIT" if committed else "HOLD", "nonempty_actual_weight_edit": nonempty_edit,
        "realization_status": "REALIZED_FIXED55_FULL_PCM" if realized else "UNKNOWN_FIXED55_FULL_PCM_NOT_REALIZED",
        "requested_pairs": 55, "realized_pairs": 55 if realized else 0, "method_invariants_passed": method["passed"],
        "prior_exact64_result_preserved": "UNKNOWN_EXACT_MENU_NOT_REALIZED/HOLD",
        "rejected_prior_pair_indices": list(REJECTED_PAIRS), "new_inverse_queries": 0,
        "strict_CE": ce_gate, "conditional32_floor_passed": floor_gate["passed"],
        "conditional32_floor": floor_gate, "historical_strict_B": old_B,
        "scientific_acceptance_protocol": "fixed55-saved110-words-full-PCM-feedback-law-strict-CE-and32-original-floors-v1",
        "incumbent": incumbent_id, "candidate": candidate_id, "retained": retained_id,
        "development_used_for_selection": False, "deployment_accepted": False,
        "valid_only_with_complete_verification_and_normal_exit_zero": True,
        "new_structure_postquantized_residual_used": False,
        "parameter_R8_enforced": False, "same_original_parameter_box": [-4, 4],
        "fixed_candidate_miss_is_not_infeasibility": True}
    out.json("decision.json", decision, 65536)
    DECIDED = True
    REPORT.update(committed=committed, decision=decision["decision"], realized_pairs=55 if realized else 0,
        candidate_checkpoint_sha256=proposed_item["sha256"], realized_D_min=method["D_min"],
        method_invariants_passed=method["passed"], strict_CE_passed=ce_gate["strictly_accepted"],
        floor32_passed=floor_gate["passed"], historical_strict_B_passed=False)
    retained_raw, retained_layout, retained_item = checkpoint(retained, "retained")
    need(retained_raw == (proposed if committed else original), "complete checkpoint COMMIT or rollback")
    out.json("functional_models.json", {"incumbent": incumbent_id, "candidate": candidate_id,
        "retained": retained_id, "same_old_M_class_used_for_all_three": True,
        "prior_inverse_algorithm_source_sha256": SOURCE_SHA["audio_bias_exact"],
        "prior_inverse_algorithm_called_in_this_run": False,
        "whole_worker_source_is_an_explicit_new_algorithm_identity": True,
        "numeric_runtime_and_layout_bound_separately": True}, 32768)


    # Development originals and model-facing targets are opened only after decision.json exists.
    need(DECIDED, "fixed decision precedes every development read")
    load_development_archive(spec)
    dev_raw = {key: read_fixed(item, "role:"+key) for key, item in spec["roles"].items()
               if key.startswith("dev_")}
    development, dev_inputs, dev_bank = W.load_bank(
        Path(spec["bank_root"]), spec["roles"]["bank_manifest"]["sha256"], codec, torch, "eval")
    cached_dev = [parse(dev_raw[f"dev_tree_{i:02d}"]) for i in range(8)]
    need([r["video_id"] for r in cached_dev] == [p["video_id"] for p in development]
         and all(r["targets_sha256"] == p["target_sha256"] for r, p in zip(cached_dev, development)),
         "postdecision original development binding")
    dev_trees, dev_records, dev_interval, dev_content = W.fresh_batch(
        TracedModel(retained, "fresh"), development, "retained_dev", out, T, core, codec, text_memory=True)
    del dev_trees
    old_dev_interval, old_dev_content = parse(dev_raw["dev_interval"]), parse(dev_raw["dev_content"])
    if not committed:
        need(all(W.comparable_record(a) == W.comparable_record(b) for a, b in zip(cached_dev, dev_records))
             and dev_interval == old_dev_interval and dev_content == old_dev_content
             and (out.root/"retained_dev/interval_input.json").read_bytes() == dev_raw["dev_interval_input"]
             and all((out.root/f"retained_dev/tree_{i:02d}.payloads.bin").read_bytes()
                     == dev_raw[f"dev_bundle_{i:02d}"] for i in range(8)),
             "HOLD retains current677d class/weights/route and every existing dev payload")
    def interval_difference(before, after):
        low = T.rational(after["ce_interval"]["lower"])-T.rational(before["ce_interval"]["upper"])
        high = T.rational(after["ce_interval"]["upper"])-T.rational(before["ce_interval"]["lower"])
        return {"quantized_lower": qpair(low), "quantized_upper": qpair(high),
                "unquantized_lower": qpair(low-F(1, 1 << 32)),
                "unquantized_upper": qpair(high+F(1, 1 << 32))}
    out.json("development_observation.json", {"schema": "shared-audio-fixed55-postdecision-development.v1",
        "selection_complete_before_any_development_payload_read": True,
        "retained_functional_model": retained_id, "original_accepted": W.cohort_metrics(cached_dev),
        "retained": W.cohort_metrics(dev_records), "original_interval": old_dev_interval,
        "retained_interval": dev_interval, "difference": interval_difference(old_dev_interval, dev_interval),
        "uniform_content_comparison": T.content_improvement(old_dev_content, dev_content),
        "negative_results_preserved": True, "used_to_change_candidate_or_thresholds": False,
        "hold_exact_reproduction_required": not committed}, 131072)
    combined_inputs = dict(train_inputs)
    for key, value in dev_inputs.items():
        need(key not in combined_inputs or combined_inputs[key] == value, "unique bank input identity")
        combined_inputs[key] = value
    full_postread(spec, combined_inputs, W)
    read_fixed(executable, "resolved_python", 16*1024*1024)
    read_fixed(environment_item, "environment", 65536)
    read_fixed(spec["runtime_lock"], "runtime_lock", 4096)
    final_group = cgroup_snapshot()
    need(all(final_group[k] == resources["cgroup_initial"][k]
             for k in ("path", "memory_max_bytes", "swap_max_bytes", "cpu_max")),
         "same observed bounded service and limits at completion")
    out.json("cgroup_final.json", final_group, 16384)
    need(bytes(torch.get_rng_state().tolist()) == rng_before, "no random-state change")
    need(accepted.checkpoint()[0] == original and candidate.checkpoint()[0] == proposed
         and retained.checkpoint()[0] == retained_raw, "all three model objects final exact checkpoint bytes")
    need(W.REPORT["actual_tree_count"] == 24 and W.REPORT["canonical_tree_payloads_saved"] == 1824
         and W.REPORT["canonical_tree_payload_bundle_files"] == 24
         and W.REPORT["strict_batch_count"] == W.REPORT["content_summary_count"] == 3,
         "exact three fresh batches, no reused media for actual candidate")
    need(REPORT["fresh_initial_returns"] == 24 and REPORT["fresh_head_returns"] == 1824
         and REPORT["fresh_policy_returns"] == 216 and REPORT["fresh_advance_returns"] == 192,
         "exact fresh inference call schedule")
    need(REPORT["fixed_word_installations"] == 1
         and REPORT["inverse_calls"] == REPORT["inverse_head_entries"] == REPORT["inverse_head_returns"] == 0,
         "no repeated inverse search or hidden model query")
    REPORT.update(fresh_work={key: W.REPORT[key] for key in counters},
        current_accepted_functional_model_before=incumbent_id,
        current_accepted_functional_model_after=retained_id,
        train_bank=train_bank, development_bank=dev_bank,
        original_role_count=68, original_role_bytes=20294471,
        all_115_policy_words_unchanged=True, all_non_head2_b_words_unchanged=True,
        all_584_train_paths_present=True, no_RNG_change=True,
        same_old_model_class=True, parameter_box=[-4, 4], one_fixed_saved_word_candidate_only=True,
        final_normal_exit_zero_and_complete_artifact_reception_required=True,
        actual_uniform_float_backend_error_bound=None,
        input_versions=READS, scientific_search_CPU_not_in_path_reward=True)


def main():
    out, spec, source, stdin, exit_code = None, None, b"", b"", 1
    try:
        parser = argparse.ArgumentParser()
        parser.add_argument("--source-sha256", required=True)
        parser.add_argument("--input-sha256", required=True)
        args = parser.parse_args()
        resources = resource_state()
        stdin = sys.stdin.buffer.read(65537)
        need(len(stdin) <= 65536 and sha(stdin) == args.input_sha256, "complete frozen stdin SHA")
        spec = parse(stdin)
        need(sys.argv[0] == spec["source_path"], "frozen worker source entry")
        source_path = plain_path(spec["source_path"])
        source_item = {"path": str(source_path), "bytes": source_path.lstat().st_size,
                       "sha256": args.source_sha256}
        source = read_fixed(source_item, "worker_source", 98304)
        out = Output(spec["output_root"])
        out.write("source.original.py", source, 98304)
        out.write("input.original.json", stdin, 65536)
        REPORT.update(source_sha256=sha(source), input_sha256=sha(stdin),
                      normal_resources=resources, single_process=True,
                      single_process_scope="scientific runner only; separate normal H/user-unit carrier",
                      old_BP_parent_validator_used=False)
        run(spec, out, resources)
        read_fixed(source_item, "worker_source", 98304)
        need(set(x["name"] for x in out.files) == set(out.caps)-{
            "verification.json", "process_receipt.json", "ARTIFACT_MANIFEST.json"},
            "all84 scientific/source artifacts complete before publication")
        check_output_inventory(out, False)
        REPORT["complete"] = True
        exit_code = 0
    except BaseException as exc:
        REPORT.update(complete=False, exception_type=type(exc).__name__, exception=str(exc)[:2048],
                      traceback=traceback.format_exc()[-8192:],
                      incomplete_prefix_is_not_adoption=True,
                      installation_prefix_saved_when_output_and_publication_budget_allow=True,
                      in_memory_candidate_is_not_a_persisted_complete_checkpoint=True)
    finally:
        REPORT.update(wall_seconds=time.monotonic()-START, cpu_seconds=time.process_time()-CPU_START,
            peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
            program_exit_code=exit_code, external_normal_terminal_independently_required=True,
            actual_scientific_source_was_not_retried=True)
        try:
            if out is not None:
                out.json("verification.json", REPORT, 262144, final=True)
                receipt = {"schema": "shared-audio-fixed55-single-process-receipt.v1",
                    "complete": REPORT["complete"], "program_exit_code": exit_code,
                    "committed": REPORT["committed"], "normal_outer_terminal_embedded": False,
                    "deployment_accepted": False, "single_process": True,
                    "single_process_scope": "scientific runner only",
                    "outer_launcher_is_separate_process_and_cgroup": True,
                    "wall_seconds": time.monotonic()-START, "cpu_seconds": time.process_time()-CPU_START,
                    "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                    "output_limit_bytes": LIMIT, "expected_success_files_including_manifest": 87,
                    "bytes_before_receipt": out.bytes, "completed_before_receipt": list(out.files),
                    "prefix_is_not_complete_on_any_failure": True, "atomic_snapshot_claimed": False}
                out.json("process_receipt.json", receipt, 131072, final=True)
                manifest = {"schema": "shared-audio-fixed55-artifact-manifest.v1",
                    "complete": REPORT["complete"], "files": list(out.files),
                    "manifest_excludes_itself": True, "total_before_manifest": out.bytes,
                    "verification_sha256": next(x["sha256"] for x in out.files if x["name"] == "verification.json"),
                    "expected_success_file_count_including_manifest": 87,
                    "external_originals_excluded": True}
                out.json("ARTIFACT_MANIFEST.json", manifest, 131072, final=True)
                check_output_inventory(out, REPORT["complete"])
        except BaseException as exc:
            exit_code = 2
            print(json.dumps({"publication_error": type(exc).__name__+": "+str(exc)[:512],
                              "complete": False, "partial_output_retained": True}), flush=True)
        signal.setitimer(signal.ITIMER_REAL, 0)
        print(json.dumps({"schema": REPORT["schema"], "complete": REPORT["complete"] and exit_code == 0,
                          "committed": REPORT["committed"], "program_exit_code": exit_code,
                          "deployment_accepted": False, "failure_type": REPORT.get("exception_type"),
                          "failure_reason": REPORT.get("exception", "")[:1024]}, sort_keys=True), flush=True)
    raise SystemExit(exit_code)


if __name__ == "__main__":
    main()
