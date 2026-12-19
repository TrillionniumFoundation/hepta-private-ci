"""Resume only publication/decision and eight retained-development trees after a recorded endpoint-parser failure.
The completed inverse and sixteen training trees are never executed again.
"""
import argparse
import array
from fractions import Fraction as F
import hashlib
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
READS = {}
REPORT = {"schema": "audio-bias-inverse-recovery-verification.v1", "complete": False,
          "committed": False, "deployment_accepted": False, "original_job_succeeded": False,
          "inverse_calls_this_job": 0, "training_forward_calls_this_job": 0,
          "training_interval_engine_calls_this_job": 0, "autograd_calls": 0, "encoder_calls": 0}


def check():
    need(time.monotonic()-START < 156 and time.process_time()-CPU_START < 120,
         "shared recovery work window")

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



def alarm(signum, frame):
    raise TimeoutError("bounded publication alarm")



def lower_limit(kind, soft, hard):
    old_soft, old_hard = resource.getrlimit(kind)
    def cap(old, proposed):
        return proposed if old == resource.RLIM_INFINITY else min(old, proposed)
    new_hard = cap(old_hard, hard)
    resource.setrlimit(kind, (min(cap(old_soft, soft), new_hard), new_hard))
    return list(resource.getrlimit(kind))



def resource_state():
    need(sys.platform == "linux" and sys.version_info[:3] == (3, 12, 3)
         and sys.byteorder == "little", "fixed Linux CPython3.12.3 little-endian")
    groups = [x[3:] for x in Path("/proc/self/cgroup").read_text().splitlines() if x.startswith("0::/")]
    need(len(groups) == 1 and ".." not in Path(groups[0]).parts, "cgroup v2 identity")
    cg = Path("/sys/fs/cgroup")/groups[0].lstrip("/")
    memory = (cg/"memory.max").read_text().strip()
    cpu = (cg/"cpu.max").read_text().split()
    need(memory.isdecimal() and 0 < int(memory) <= 1 << 30, "observed hard MemoryMax <=1GiB")
    need(len(cpu) == 2 and all(x.isdecimal() for x in cpu)
         and 0 < int(cpu[0]) <= int(cpu[1]), "observed <= one CPU quota")
    need(os.nice(0) <= 15, "nice cannot be raised")
    os.nice(15-os.nice(0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    limits = {"cpu": lower_limit(resource.RLIMIT_CPU, 120, 121),
              "core": lower_limit(resource.RLIMIT_CORE, 0, 0),
              "file": lower_limit(resource.RLIMIT_FSIZE, 4 << 20, 4 << 20),
              "nofile": lower_limit(resource.RLIMIT_NOFILE, 128, 128),
              "address_space_unchanged": list(resource.getrlimit(resource.RLIMIT_AS))}
    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, 174-(time.monotonic()-START)))
    return {"memory_max_bytes": int(memory), "cpu_max": cpu,
            "affinity": sorted(os.sched_getaffinity(0)), "nice": os.nice(0),
            "rlimits": limits, "python": sys.version, "platform": sys.platform}



def output_caps():
    caps = {"source.original.py":65536,"input.original.json":65536,"failed_manifest.original.json":131072,"failed_terminal.original.json":4096,"failed_verification.original.json":16384,"failed_receipt.original.json":32768,"admission.json":131072,"source_execution_mapping.json":32768,"method_invariants.json":262144,"quality_measures.json":131072,"decision.json":65536,"functional_models.json":32768,"checkpoints/retained.f32le":3308492,"checkpoints/retained.layout.json":16384,"development_observation.json":131072,"runtime_resources.json":16384,"verification.json":262144,"recovery_receipt.json":131072,"ARTIFACT_MANIFEST.json":131072,"source_originals/failed_worker.py":65536,"source_originals/codec.py":65536,"source_originals/legacy_model.py":65536,"source_originals/tree.py":65536,"source_originals/interval.py":65536,"source_originals/worker_helpers.py":65536,"retained_dev/tree_00.json":196608,"retained_dev/tree_00.payloads.bin":2490368,"retained_dev/tree_01.json":196608,"retained_dev/tree_01.payloads.bin":2490368,"retained_dev/tree_02.json":196608,"retained_dev/tree_02.payloads.bin":2490368,"retained_dev/tree_03.json":196608,"retained_dev/tree_03.payloads.bin":2490368,"retained_dev/tree_04.json":196608,"retained_dev/tree_04.payloads.bin":2490368,"retained_dev/tree_05.json":196608,"retained_dev/tree_05.payloads.bin":2490368,"retained_dev/tree_06.json":196608,"retained_dev/tree_06.payloads.bin":2490368,"retained_dev/tree_07.json":196608,"retained_dev/tree_07.payloads.bin":2490368,"retained_dev/interval_input.json":196608,"retained_dev/interval.json":65536,"retained_dev/content.json":4096}
    need(len(caps) == 44 and sum(caps.values()) == 27122636, "exact recovery44 caps")
    return caps


class Output:
    # Frozen W.Output create-only/cap/reserve contract plus exact names and full readback.
    def __init__(self, root):
        self.root = plain_path(root)
        self.root.mkdir(parents=True, exist_ok=False, mode=0o700)
        self.deadline, self.bytes, self.files = START+156, 0, []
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
        need(set(names) == set(out.caps), "complete exact44 recovery output namespace")




def take_failed_prefix(spec, out):
    manifest_raw = read_fixed(spec["failed_manifest"], "failed_manifest", 131072)
    terminal_raw = read_fixed(spec["failed_terminal"], "failed_terminal", 4096)
    terminal, manifest = parse(terminal_raw), parse(manifest_raw)
    need(spec["schema"] == "hepta.audio-bias-inverse-recovery.v1"
         and spec["expected_prefix_files"] == 59 and spec["expected_prefix_bytes"] == 23352245
         and spec["output_caps"] == output_caps(), "fixed recovery input and prefix")
    need(terminal["job_id"] == spec["failed_job_id"] == "1a290260670-774e-9c4d"
         and terminal["state"] == "failed" and terminal["exit_code"] == 1
         and terminal["output_complete"] is True and terminal["output_durable"] is True
         and terminal["terminal_publication_confirmed"] is True
         and not terminal["timed_out"] and not terminal["cancelled"] and not terminal["automatic_retry"],
         "original normal failed job is preserved and terminal")
    need(manifest["schema"] == "audio-bias-inverse-artifact-manifest.v1"
         and manifest["complete"] is False and manifest["manifest_excludes_itself"] is True
         and len(manifest["files"]) == 58, "actual fixed failure58 plus manifest")
    root = plain_path(spec["failed_root"])
    data, names = {"ARTIFACT_MANIFEST.json": manifest_raw}, set()
    for item in manifest["files"]:
        name = item["name"]
        need(type(name) is str and name not in names and not name.startswith("/")
             and all(p not in ("", ".", "..") for p in name.split("/")), "unique fixed prefix name")
        names.add(name)
        data[name] = read_fixed({"path": str(root/name), "bytes": item["bytes"],
                                "sha256": item["sha256"]}, "prefix:"+name)
    need(sum(len(x) for x in data.values()) == 23352245
         and manifest["total_before_manifest"] == 23344295, "complete original failure byte sum")
    actual = set()
    for base, dirs, files in os.walk(root, followlinks=False):
        for name in dirs:
            need(not (Path(base)/name).is_symlink(), "original prefix no symlink directories")
        for name in files:
            path = Path(base)/name
            need(stat.S_ISREG(path.lstat().st_mode) and path.lstat().st_nlink == 1,
                 "original prefix only regular single-link files")
            actual.add(path.relative_to(root).as_posix())
    need(actual == set(data), "exact physical59 prefix; no undisclosed failed file")
    need("method_invariants.json" not in data and "decision.json" not in data
         and not any(x.startswith("retained_dev/") for x in data), "known predecision failure boundary")
    old_report, old_receipt = parse(data["verification.json"]), parse(data["process_receipt.json"])
    need(old_report["complete"] is False and old_report["committed"] is False
         and old_report["program_exit_code"] == 1 and old_report["inverse_calls"] == 1
         and old_report["inverse_returned"] is True and old_report["inverse_head_returns"] == 5472
         and old_report["fresh_head_returns"] == 1216 and old_report["fresh_initial_returns"] == 16
         and old_report["exception_type"] == "ValueError"
         and old_report["exception"] == "invalid literal for int() with base 10: 'numerator'"
         and old_receipt["complete"] is False and old_receipt["program_exit_code"] == 1,
         "only this complete inverse16-tree endpoint-parser failure may resume")
    need(sha(data["source.original.py"]) == spec["expected_original_worker"]["sha256"]
         == old_report["source_sha256"] == "e8162d6aa08baa748a67c63341f9813485f9a09e2b61fd9c3e21a03fbb23c0e1"
         and sha(data["input.original.json"]) == spec["expected_original_input"]["sha256"]
         == old_report["input_sha256"] == "d3379dc91cb6b43567ab5d24e4057dc99d932e8fd414b07ab40d3c2b5c9a00d7",
         "exact original scientific source/input retained")
    for name, body in (("failed_manifest.original.json", manifest_raw),
                       ("failed_terminal.original.json", terminal_raw),
                       ("failed_verification.original.json", data["verification.json"]),
                       ("failed_receipt.original.json", data["process_receipt.json"])):
        out.write(name, body, out.caps[name])
    return data, old_report


def load_dependencies(data, out):
    table = (("failed_worker", "failed_audio_inverse_definitions", "source.original.py"),
             ("codec", "neural_media_codecs", "source_originals/codec.py"),
             ("legacy_model", "neural_media_model", "source_originals/legacy_model.py"),
             ("tree", "neural_media_tree", "source_originals/tree.py"),
             ("interval", "empirical_entropic_interval", "source_originals/interval.py"),
             ("worker_helpers", "frozen_audio_recovery_worker_helpers", "source_originals/worker_helpers.py"))
    modules = {}
    for key, name, path in table:
        body = data[path]
        if key != "failed_worker":
            need(sha(body) == modules["failed_worker"].SOURCE_SHA[key], "dependency SHA before import")
        module = types.ModuleType(name)
        module.__file__ = "verified-failed-prefix/"+path
        sys.modules[name] = module
        exec(compile(body, module.__file__, "exec"), module.__dict__)
        modules[key] = module
        out.write("source_originals/"+key+".py", body, 65536)
    old = modules["failed_worker"]
    for key in ("codec", "legacy_model", "tree", "interval", "worker_helpers"):
        need(sha(data["source_originals/"+key+".py"]) == old.SOURCE_SHA[key], "original dependency SHA")
    need(sha(data["source_originals/audio_bias_inverse.py"]) == old.SOURCE_SHA["audio_bias_inverse"],
         "original core identity retained, not imported or invoked by recovery")
    old.check, old.READS = check, READS
    return modules


def strict_saved(records, input_raw, report_raw, T):
    atoms = [{"count": l["count"], "reward_q32_raw": l["reward_q32_raw"],
              "continuation_f64_bits": T.ZERO_BITS}
             for r in records for l in r["leaves"] if l["count"] > 0]
    raw = json.dumps({"eta_f64_bits": T.ONE_BITS, "atoms": atoms},
                     sort_keys=True, separators=(",", ":")).encode("ascii")
    report = parse(report_raw)
    need(len(records) == 8 and 1 <= len(atoms) <= 584 and sum(x["count"] for x in atoms) == 8192
         and raw == input_raw and report["input_sha256"] == sha(raw)
         and report["atom_count"] == len(atoms) and report["total_count"] == 8192,
         "stored strict law fully reconstructed as data, including positive-mass FAIL")
    need(T.rational(report["ce_interval"]["lower"]) <= T.rational(report["ce_interval"]["upper"]),
         "CE endpoints are explicit numerator/denominator objects")
    return report


def run(spec, out, resources):
    data, failed_report = take_failed_prefix(spec, out)
    modules = load_dependencies(data, out)
    O, codec, M, T, core, W = [modules[k] for k in
        ("failed_worker", "codec", "legacy_model", "tree", "interval", "worker_helpers")]
    original_spec = parse(data["input.original.json"])
    incoming, floor, pairs, incumbent_id = O.admit(original_spec)
    need(Path(sys.executable) == Path(original_spec["python"]["path"]), "same accepted CPU interpreter")
    python = {**original_spec["python"]["resolved_file"], "path": str(Path(sys.executable).resolve())}
    read_fixed(python, "resolved_python", 16*1024*1024)
    read_fixed({**original_spec["runtime_lock"]["identity"], "path": original_spec["runtime_lock"]["path"]},
               "runtime_lock", 65536)
    torch = M.torch
    need(torch.__version__ == "2.14.1+cpu" and torch.get_default_dtype() == torch.float32,
         "same actual F32 CPU runtime")
    torch.set_num_threads(1); torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    resources.update(torch_version=torch.__version__, torch_threads=1, torch_interop_threads=1,
                     numerical_backend_modes_changed=False)
    out.json("runtime_resources.json", resources, 16384)
    inverse = parse(data["inverse_queries.json"])
    need(inverse["actual_head_calls"] == spec["expected_full_inverse_head_returns"] == 5472
         and inverse["all_2432000_PCM_words_checked"] is True
         and inverse["all_feedback_integer_sums_zero"] is True
         and inverse["nonselected_audio_bias_words_unchanged"] is True
         and len(inverse["found_pairs"]) == spec["expected_selector_pairs"] == 64
         and len(inverse["attempts"]) == 64, "complete fixed core return table, no rerun")
    for p, found in zip(pairs, inverse["found_pairs"]):
        need(all(found[k] == p[k] for k in ("i", "j", "sign", "d")) and found["level"] == 0,
             "actual64 original-amplitude complete pairs")
    original, proposed = data["checkpoints/incumbent.f32le"], data["checkpoints/proposed.f32le"]
    need(original == incoming["incumbent_checkpoint"] and sha(proposed) == spec["expected_candidate_sha256"],
         "original two complete checkpoints")
    changes = O.bias_change(original, proposed, inverse["found_pairs"])
    need(changes == parse(data["head2_bias_changes.json"]) and changes["changed_F32_words"] == 128,
         "all128 exact bias words, whole nonbias identity and exact distance")
    baseline = [parse(data[f"train_baseline/tree_{k:02d}.json"]) for k in range(8)]
    candidate = [parse(data[f"train_candidate/tree_{k:02d}.json"]) for k in range(8)]
    evidence = parse(data["occurrence_binding.json"])["rows"]
    need(len(evidence) == 152, "full saved occurrence mapping")
    pcm, targets, s = [], [], 0
    for k in range(8):
        check()
        old = parse(incoming[f"tree_{k:02d}"])
        need(W.comparable_record(baseline[k]) == W.comparable_record(old)
             and data[f"train_baseline/tree_{k:02d}.payloads.bin"] == incoming[f"bundle_{k:02d}"],
             "inherited baseline equals original accepted complete media")
        bodies = O.split_payloads(baseline[k], data[f"train_baseline/tree_{k:02d}.payloads.bin"])
        O.split_payloads(candidate[k], data[f"train_candidate/tree_{k:02d}.payloads.bin"])
        target = O.wav_pcm(incoming[f"target_{k:02d}"])
        targets.append(target)
        for j, (item, raw) in enumerate(zip(baseline[k]["payloads"], bodies)):
            if item["mode"] != "audio":
                continue
            values, row = O.wav_pcm(raw), evidence[s]
            need(row["occurrence"] == s and row["context_index"] == k and row["payload_index"] == j
                 and row["video_id"] == baseline[k]["video_id"]
                 and row["old_wav_sha256"] == sha(raw)
                 and row["target_wav_sha256"] == sha(incoming[f"target_{k:02d}"])
                 and row["old_sse"] == sum((int(t)-int(y))**2 for t, y in zip(target, values))
                 and row["feedback_f64_hex"] == O.feedback_hex(values),
                 "saved original target/PCM/SSE mapping, no codec or head")
            pcm.append(values); s += 1
    need(s == 152, "all152 original audio rows")
    class ExistingTrainView:
        root = Path(spec["failed_root"])
        def check(self):
            check()
    method = O.verify_method(ExistingTrainView(), incoming, baseline, candidate, pcm, targets, evidence, inverse)
    base_interval = strict_saved(baseline, data["train_baseline/interval_input.json"],
                                 data["train_baseline/interval.json"], T)
    new_interval = strict_saved(candidate, data["train_candidate/interval_input.json"],
                                data["train_candidate/interval.json"], T)
    need(data["train_baseline/interval.json"] == incoming["baseline_interval"]
         and data["train_baseline/interval_input.json"] == incoming["baseline_interval_input"]
         and data["train_baseline/content.json"] == incoming["baseline_content"],
         "fixed baseline intervals and content from accepted state")
    # Endpoint dictionaries use T.rational; quality/floor pairs keep their original array schema.
    old_width = T.rational(base_interval["ce_interval"]["upper"])-T.rational(base_interval["ce_interval"]["lower"])
    new_width = T.rational(new_interval["ce_interval"]["upper"])-T.rational(new_interval["ce_interval"]["lower"])
    method.update(actual_old_interval_width=qpair(old_width), actual_new_interval_width=qpair(new_width),
        actual_width_adjusted_sufficient_preflight=(method["passed"] and
            F(*map(int, method["conditional_unquantized_CE_gain_lower"])) >
            F(1, 1 << 31)+old_width+new_width))
    out.json("method_invariants.json", method, 262144)
    base_metrics, new_metrics = W.cohort_metrics(baseline), W.cohort_metrics(candidate)
    base_floor, new_floor = W.law_floor_gate(base_metrics, floor), W.law_floor_gate(new_metrics, floor)
    need(base_floor["passed"] and all(F(*map(int, r["difference"])) == 0 for r in base_floor["rows"]),
         "inherited accepted actual-law32 values exactly equal frozen floor")
    ce = T.improvement(base_interval, new_interval)
    old_B = T.content_improvement(parse(data["train_baseline/content.json"]),
                                  parse(data["train_candidate/content.json"]))
    need(old_B["content_gate_passed"] is False, "old strict-all-B unchanged and saturated")
    committed = bool(method["passed"] and ce["strictly_accepted"] and new_floor["passed"]
                     and inverse["found_pairs"] and changes["changed_F32_words"] > 0)
    candidate_id = O.functional(sha(proposed))
    retained_id, retained_raw = (candidate_id, proposed) if committed else (incumbent_id, original)
    retained_layout = parse(data["checkpoints/proposed.layout.json" if committed
                                 else "checkpoints/incumbent.layout.json"])
    out.json("quality_measures.json", {"fixed_floors": floor, "baseline": base_metrics,
        "candidate": new_metrics, "baseline32_exact_equality": base_floor,
        "candidate32_actual_law_floor": new_floor, "historical_uniform_strict_B": old_B,
        "same_candidate_law_used_for_CE_and_floor": True,
        "training_media_and_intervals_inherited_not_reexecuted": True}, 131072)
    decision = {"schema": "audio-bias-inverse-recovery-decision.v1",
        "decision": "COMMIT" if committed else "HOLD", "committed": committed,
        "strict_CE": ce, "conditional32_floor": new_floor, "method_invariants_passed": method["passed"],
        "historical_strict_B": old_B, "actual_nonempty_weight_edit": True,
        "incumbent": incumbent_id, "candidate": candidate_id, "retained": retained_id,
        "source_failed_job": spec["failed_job_id"], "source_failed_job_remains_failed": True,
        "source_failure_was_before_decision": True, "inverse_or_training_science_replayed": False,
        "named_dev_roles_and_model_facing_dev_not_read_before_decision": True,
        "existing_parent_summaries_are_not_used_for_selection": True,
        "independent_final_test_claimed": False, "parameter_R8_enforced": False,
        "valid_only_with_complete_recovery_and_normal_exit_zero": True, "deployment_accepted": False}
    out.json("decision.json", decision, 65536)
    REPORT.update(committed=committed, decision=decision["decision"], method_passed=method["passed"],
                  floor32_passed=new_floor["passed"], strict_CE_passed=ce["strictly_accepted"],
                  original_job_id=spec["failed_job_id"], original_failure_preserved=True)
    out.json("functional_models.json", {"incumbent": incumbent_id, "candidate": candidate_id,
        "retained": retained_id, "same_original_model_and_memory_route": True,
        "numeric_runtime_and_layout_bound_separately": True}, 32768)
    out.json("source_execution_mapping.json", {"original_worker": spec["expected_original_worker"],
        "original_input": spec["expected_original_input"], "old_failed_prefix_manifest": spec["failed_manifest"],
        "old_interval_parser_bug_preserved_in_original_source": True,
        "recovery_calls_only_named_pure_data_helpers_and_fresh_retained_dev": True,
        "new_inverse_calls": 0, "new_training_tree_calls": 0, "new_training_enclosures": 0,
        "new_development_trees": 8, "new_development_enclosures": 1,
        "original_functional_inference_sources_unchanged": True}, 32768)


    # This is the first read of the named dev originals and model-facing dev payloads.
    dev_raw = {key: read_fixed(item, "role:"+key) for key, item in original_spec["roles"].items()
               if key.startswith("dev_")}
    development, dev_inputs, dev_bank = W.load_bank(
        Path(original_spec["bank_root"]), original_spec["roles"]["bank_manifest"]["sha256"],
        codec, torch, "eval")
    cached_dev = [parse(dev_raw[f"dev_tree_{i:02d}"]) for i in range(8)]
    need([r["video_id"] for r in cached_dev] == [p["video_id"] for p in development]
         and all(r["targets_sha256"] == p["target_sha256"] for r, p in zip(cached_dev, development)),
         "exact postdecision development cohort")
    rng_before = bytes(torch.get_rng_state().tolist())
    retained = M.from_checkpoint(retained_raw, retained_layout)
    for parameter in retained.parameters():
        parameter.requires_grad_(False)
    out.write("checkpoints/retained.f32le", retained_raw, 3308492)
    out.json("checkpoints/retained.layout.json", retained_layout, 16384)
    counters = ("canonical_tree_payload_bytes", "canonical_tree_payloads_saved",
                "canonical_tree_payload_bundle_files", "actual_tree_count", "strict_batch_count",
                "strict_positive_atoms", "content_summary_count")
    for key in counters:
        W.REPORT[key] = 0
    trees, records, interval, content = W.fresh_batch(
        O.TracedModel(retained, "fresh"), development, "retained_dev", out, T, core, codec, text_memory=True)
    del trees
    old_interval, old_content = parse(dev_raw["dev_interval"]), parse(dev_raw["dev_content"])
    if not committed:
        need(all(W.comparable_record(a) == W.comparable_record(b) for a, b in zip(cached_dev, records))
             and interval == old_interval and content == old_content
             and (out.root/"retained_dev/interval_input.json").read_bytes() == dev_raw["dev_interval_input"],
             "HOLD exact old class, weights, memory route and complete dev reproduction")
    low = T.rational(interval["ce_interval"]["lower"])-T.rational(old_interval["ce_interval"]["upper"])
    high = T.rational(interval["ce_interval"]["upper"])-T.rational(old_interval["ce_interval"]["lower"])
    out.json("development_observation.json", {"schema": "audio-bias-recovery-postdecision-dev.v1",
        "original_accepted": W.cohort_metrics(cached_dev), "retained": W.cohort_metrics(records),
        "original_interval": old_interval, "retained_interval": interval,
        "difference": {"quantized_lower": qpair(low), "quantized_upper": qpair(high),
                       "unquantized_lower": qpair(low-F(1, 1 << 32)),
                       "unquantized_upper": qpair(high+F(1, 1 << 32))},
        "uniform_content_comparison": T.content_improvement(old_content, content),
        "selection_complete_before_named_dev_reads": True,
        "negative_development_results_preserved": True, "not_an_independent_final_test": True,
        "no_training_or_inverse_reexecution": True, "retained_functional_model": retained_id}, 131072)
    W.unchanged(Path(original_spec["bank_root"]), dev_inputs)
    for label, item in list(READS.items()):
        read_fixed(item, label, 16*1024*1024)
    need(retained.checkpoint() == (retained_raw, retained_layout)
         and bytes(torch.get_rng_state().tolist()) == rng_before, "retained full bytes and RNG unchanged")
    need(W.REPORT["actual_tree_count"] == 8 and W.REPORT["canonical_tree_payloads_saved"] == 608
         and W.REPORT["canonical_tree_payload_bundle_files"] == 8
         and W.REPORT["strict_batch_count"] == W.REPORT["content_summary_count"] == 1
         and O.REPORT["fresh_initial_returns"] == 8 and O.REPORT["fresh_head_returns"] == 608
         and O.REPORT["fresh_policy_returns"] == 72 and O.REPORT["fresh_advance_returns"] == 64
         and O.REPORT["inverse_calls"] == 0, "only eight new retained-dev trees executed")
    out.json("admission.json", {"schema": "audio-bias-recovery-input-admission.v1",
        "inherited_prefix_manifest": spec["failed_manifest"], "inherited_prefix_files": 59,
        "inherited_prefix_bytes": 23352245, "original_failed_terminal": spec["failed_terminal"],
        "original_job_success_claimed": False, "read_versions": READS, "postread_complete": True,
        "atomic_snapshot_claimed": False, "bank_dev_receipt": dev_bank,
        "original_inverse_evidence_not_replayed": True,
        "recovery_does_not_replace_the_failed_originals": True}, 131072)
    REPORT.update(original_prefix_files=59, original_prefix_bytes=23352245,
        original_inverse_returns=5472, original_training_trees=16, original_training_payloads=1216,
        new_development_work={k: W.REPORT[k] for k in counters},
        new_initial_calls=8, new_head_calls=608, new_policy_calls=72, new_advance_calls=64,
        new_bank_codec_decodes=64, new_tree_codec_decodes=608, new_interval_engine_calls=1,
        actual_training_decision=decision, all_input_postreads=True, no_RNG_change=True,
        retained_functional_model=retained_id, original_failure=failed_report,
        input_snapshot_atomicity_claimed=False, scientific_search_costs_not_erased=True,
        prior_job_cpu_seconds=failed_report["cpu_seconds"], prior_job_wall_seconds=failed_report["wall_seconds"])


def main():
    out, spec, exit_code = None, None, 1
    try:
        parser = argparse.ArgumentParser()
        parser.add_argument("--source-sha256", required=True)
        parser.add_argument("--input-sha256", required=True)
        args = parser.parse_args()
        resources = resource_state()
        stdin = sys.stdin.buffer.read(65537)
        need(len(stdin) <= 65536 and sha(stdin) == args.input_sha256, "frozen recovery stdin")
        spec = parse(stdin)
        need(sys.argv[0] == spec["source_path"] and spec["limits"] == {
            "outer_seconds": 180, "work_seconds": 156, "cpu_soft_seconds": 120,
            "cpu_hard_seconds": 121, "publication_alarm_seconds": 174,
            "memory_bytes": 1073741824, "cpu_quota_percent": 100, "nice": 15,
            "output_bytes": 100663296, "file_bytes": 4194304}, "fixed recovery entry and limits")
        source_path = plain_path(spec["source_path"])
        source_item = {"path": str(source_path), "bytes": source_path.lstat().st_size,
                       "sha256": args.source_sha256}
        source = read_fixed(source_item, "recovery_source", 65536)
        out = Output(spec["output_root"])
        need(out.root != plain_path(spec["failed_root"])
             and out.root not in plain_path(spec["failed_root"]).parents
             and plain_path(spec["failed_root"]) not in out.root.parents, "independent new output namespace")
        out.write("source.original.py", source, 65536)
        out.write("input.original.json", stdin, 65536)
        REPORT.update(source_sha256=sha(source), input_sha256=sha(stdin), observed_resources=resources)
        run(spec, out, resources)
        need(set(x["name"] for x in out.files) == set(out.caps)-{
            "verification.json", "recovery_receipt.json", "ARTIFACT_MANIFEST.json"},
            "all41 recovery data files complete before final publication")
        check_output_inventory(out, False)
        REPORT["complete"] = True
        exit_code = 0
    except BaseException as exc:
        REPORT.update(complete=False, exception_type=type(exc).__name__, exception=str(exc)[:2048],
                      traceback=traceback.format_exc()[-8192:], partial_is_not_adoption=True)
    finally:
        REPORT.update(program_exit_code=exit_code, wall_seconds=time.monotonic()-START,
            cpu_seconds=time.process_time()-CPU_START,
            peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
            normal_terminal_and_full_reception_required=True, old_failure_not_rewritten=True)
        try:
            if out is not None:
                out.json("verification.json", REPORT, 262144, final=True)
                out.json("recovery_receipt.json", {"schema": "audio-bias-recovery-receipt.v1",
                    "complete": REPORT["complete"], "program_exit_code": exit_code,
                    "committed": REPORT["committed"], "original_job_succeeded": False,
                    "original_job_id": "1a290260670-774e-9c4d", "new_inverse_calls": 0,
                    "new_training_tree_calls": 0, "new_training_enclosures": 0,
                    "completed_before_receipt": list(out.files), "bytes_before_receipt": out.bytes,
                    "new_development_trees": REPORT.get("new_development_work", {}).get("actual_tree_count"),
                    "whole_output_limit_bytes": LIMIT, "expected_success_files": 44,
                    "normal_outer_terminal_embedded": False, "deployment_accepted": False}, 131072, final=True)
                out.json("ARTIFACT_MANIFEST.json", {"schema": "audio-bias-recovery-artifact-manifest.v1",
                    "complete": REPORT["complete"], "files": list(out.files),
                    "manifest_excludes_itself": True, "total_before_manifest": out.bytes,
                    "expected_success_file_count_including_manifest": 44,
                    "inherited_failed_prefix_is_external_and_preserved": True,
                    "original_failed_manifest_sha256": None if spec is None else spec["failed_manifest"]["sha256"]},
                    131072, final=True)
                check_output_inventory(out, REPORT["complete"])
        except BaseException as exc:
            exit_code = 2
            print(json.dumps({"publication_error": type(exc).__name__+": "+str(exc)[:512],
                              "complete": False, "partial_output_retained": True}), flush=True)
        signal.setitimer(signal.ITIMER_REAL, 0)
        print(json.dumps({"schema": REPORT["schema"], "complete": REPORT["complete"] and exit_code == 0,
                          "committed": REPORT["committed"], "program_exit_code": exit_code,
                          "original_job_succeeded": False, "deployment_accepted": False},
                         sort_keys=True), flush=True)
    raise SystemExit(exit_code)


if __name__ == "__main__":
    main()
