"""Bounded original-head2_b inverse experiment over a fixed training menu.
No optimizer, encoder, policy search, autograd, initializer or old main/propose.
Twenty-four fresh full trees; development read only after the training decision.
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
CHECKPOINT = "95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2"
FUNCTIONAL = "6d982f3218a6da6edd5dc5d185b3fd4f2d3aa05f74a6b5d64e25d139dca6c664"
POLICY_SHA = "dc100bc72193e2615e83e28b01e9ea1767b5ca745df17eab45087453cc52965d"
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
    "audio_bias_inverse": "a3f82bcc1a54949f61cd7e04344521b89e6e04c7978a11df4f8d94c4e55b7414",
}
REPORT = {"schema": "neural-media-audio-bias-inverse-verification.v1",
          "complete": False, "committed": False, "deployment_accepted": False,
          "inverse_calls": 0, "inverse_returned": False,
          "inverse_head_entries": 0, "inverse_head_returns": 0,
          "BP_or_autograd_calls": 0, "encoder_calls": 0, "policy_search_candidates": 0,
          "initializer_calls": 0, "scientific_retry_count": 0,
          "natural_population_improvement_established": False,
          "exhaustive_infeasibility_claimed": False,
          "parameter_R8_constraint_applied": False}
READS = {}
DECIDED = False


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
    limits = {"cpu": lower_limit(resource.RLIMIT_CPU, 480, 481),
              "core": lower_limit(resource.RLIMIT_CORE, 0, 0),
              "file": lower_limit(resource.RLIMIT_FSIZE, 4 << 20, 4 << 20),
              "nofile": lower_limit(resource.RLIMIT_NOFILE, 128, 128),
              "address_space_unchanged": list(resource.getrlimit(resource.RLIMIT_AS))}
    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, 590-(time.monotonic()-START)))
    return {"memory_max_bytes": int(memory), "cpu_max": cpu,
            "affinity": sorted(os.sched_getaffinity(0)), "nice": os.nice(0),
            "rlimits": limits, "python": sys.version, "platform": sys.platform}


def output_caps():
    caps = {"source.original.py": 65536, "input.original.json": 65536, "source_manifest.json": 65536,
            "input_admission.json": 131072, "runtime_resources.json": 16384,
            "functional_models.json": 32768, "occurrence_binding.json": 131072,
            "inverse_queries.json": 524288, "head2_bias_changes.json": 131072,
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
    need(len(caps) == 85 and sum(caps.values()) == 77931364 < LIMIT, "exact output schedule")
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
             "audio_bias_inverse": "audio_bias_inverse"}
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
        "worker_main_or_propose_invoked": False, "inverse_core_modified": False}, 65536)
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
    need(spec["schema"] == "hepta.audio-bias-inverse-run.v1"
         and spec["accepted_checkpoint_sha256"] == CHECKPOINT
         and spec["accepted_functional_id"] == FUNCTIONAL
         and tuple(spec["train_contexts"]) == TRAIN
         and spec["output_caps"] == output_caps(), "fixed input scientific domain")
    need(spec["limits"] == {
        "whole_seconds": 600, "work_wall_seconds": 576, "cpu_soft_seconds": 480,
        "cpu_hard_seconds": 481, "memory_bytes": 1073741824, "cpu_quota_percent": 100,
        "nice": 15, "output_bytes": 100663296, "reserve_bytes": 524288,
        "per_file_bytes": 4194304, "inverse_absolute_wall_offset": 480,
        "inverse_absolute_cpu_offset": 400, "head_call_cap": 57152}, "fixed finite resources")
    roles = spec["roles"]
    expected = {"outer_manifest", "parent_receipt", "normal_terminal", "bank_manifest", "run_bound",
                "incumbent_checkpoint", "incumbent_layout", "selector_result", "selector_search",
                "selector_admission", "selector_manifest", "selector_sse", "selector_residual",
                "selector_terminal"}
    expected |= {f"{kind}_{i:02d}" for kind in ("tree", "bundle", "target", "dev_tree") for i in range(8)}
    expected |= {p+"_"+n for p in ("baseline", "dev") for n in ("interval_input", "interval", "content")}
    need(set(roles) == expected and len(roles) == 52
         and sum(r["bytes"] for r in roles.values()) == 12817650, "52 pinned original roles")
    out_path = plain_path(spec["output_root"])
    for item in list(roles.values())+list(spec["sources"].values()):
        path = plain_path(item["path"])
        need(path != out_path and out_path not in path.parents and path not in out_path.parents,
             "output separated from every input/source")
    incoming = {}
    for key, item in roles.items():
        if not key.startswith("dev_"):
            incoming[key] = read_fixed(item, "role:"+key)
    terminal_ok(parse(incoming["normal_terminal"]), "1a28ff2e54b-774e-9a10")
    terminal_ok(parse(incoming["selector_terminal"]), "1a2900ec013-774e-9b43")
    parent = parse(incoming["parent_receipt"])
    need(parent["passed"] is True and parent["child_started"] is True
         and parent["group_absent"] is True and parent["all_admitted_originals_after_verified"] is True
         and parent["child_result"]["committed"] is False, "latest completed scientific HOLD")
    identity = functional(CHECKPOINT)
    models = parent["child_result"]["complete_functional_models"]
    need(identity["identity_sha256"] == FUNCTIONAL
         and models["incumbent"] == models["retained"] == identity, "full original incumbent identity")
    outer = parse(incoming["outer_manifest"])
    need(outer["schema"] == "hepta.neural-media.memory-generator-law-floor.parent-artifacts.v1"
         and outer["manifest_excludes_itself"] is True and len(outer["files"]) == 100,
         "fixed original101 manifest")
    prefix = spec["original_run_root"]+"/"
    for key, item in roles.items():
        if item["path"].startswith(prefix) and key != "outer_manifest":
            name = item["path"][len(prefix):]
            need(outer["files"][name] == {"bytes": item["bytes"], "sha256": item["sha256"]},
                 "every run original including future dev bound by actual manifest")
    run = parse(incoming["run_bound"])
    need(run["bank_root"] == spec["bank_root"]
         and run["bank_manifest"]["sha256"] == roles["bank_manifest"]["sha256"],
         "same frozen bank and run")
    floor = run["generator_continuation"]["quality_floors"]
    need(floor["checkpoint_sha256"] == CHECKPOINT
         and floor["accepted_functional_identity"] == FUNCTIONAL and len(floor["rows"]) == 8,
         "same predeclared32 conditional floors")
    selector = parse(incoming["selector_result"])
    search, admission = parse(incoming["selector_search"]), parse(incoming["selector_admission"])
    manifest = parse(incoming["selector_manifest"])
    need(selector["complete"] is True and selector["postread_complete"] is True
         and selector["scan_complete"] is True and selector["complete_pairs"] == 82110
         and selector["selected_pairs"] == 64 and selector["scientific_adoption"] is False
         and selector["old_accepted_checkpoint_sha256"] == CHECKPOINT
         and selector["old_accepted_functional_id"] == FUNCTIONAL, "fixed successful selector output")
    need(manifest["complete"] is True and manifest["manifest_excludes_itself"] is True
         and len(manifest["files"]) == 7, "selector full8 original manifest")
    for role, name in (("selector_result", "RESULT.json"), ("selector_search", "SEARCH.json"),
                       ("selector_admission", "ADMISSION.json"), ("selector_sse", "SSE_DELTAS.json"),
                       ("selector_residual", "RESIDUAL.i16le")):
        need(manifest["files"][name] == {"bytes": roles[role]["bytes"], "sha256": roles[role]["sha256"]},
             "consumed selector artifacts bound by actual manifest")
    for role, original in admission["roles"].items():
        need(original["path"] == roles[role]["path"] and original["bytes"] == roles[role]["bytes"]
             and original["sha256"] == roles[role]["sha256"], "identical selector original data")
    need(search["complete_scan"] is True and search["development_used"] is False
         and search["menu_pairs"] == 82110 and search["occurrence_count"] == 152
         and len(search["normalized_pairs"]) == 64, "one original fixed train-only menu")
    z = array.array("h")
    z.frombytes(incoming["selector_residual"])
    expected_z, used = [0]*16000, set()
    for p in search["normalized_pairs"]:
        need(set(p) == {"i", "j", "sign", "d"} and all(type(v) is int for v in p.values())
             and p["sign"] in (-1, 1) and 1 <= p["d"] <= 1024
             and any(a <= p["i"] < p["j"] < b for a, b in BINS)
             and p["i"] not in used and p["j"] not in used, "64 disjoint same-bin pairs")
        used.update((p["i"], p["j"]))
        expected_z[p["i"]], expected_z[p["j"]] = p["sign"]*p["d"], -p["sign"]*p["d"]
    need(list(z) == expected_z and sum(x*x for x in z) == selector["residual_pcm_norm_squared"],
         "selector original residual agrees with actual pairs")
    need(sha(incoming["incumbent_checkpoint"]) == CHECKPOINT
         and sha(incoming["incumbent_checkpoint"][57088:57548]) == POLICY_SHA,
         "complete checkpoint and115 actual policy words")
    return incoming, floor, search["normalized_pairs"], identity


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
    selector_rows = parse(incoming["selector_sse"])["rows"]
    for k, (record, packet) in enumerate(zip(baseline_records, training)):
        out.check()
        old = parse(incoming[f"tree_{k:02d}"])
        need(W.comparable_record(record) == W.comparable_record(old)
             and record["video_id"] == TRAIN[k] and old["failure_probability_count"] == 0
             and all(p["decoded_valid"] and p["structural_complete"] for p in old["payloads"])
             and all(l["structural_complete"] for l in old["leaves"]),
             "fresh complete baseline equals pinned complete tree")
        bodies = split_payloads(old, incoming[f"bundle_{k:02d}"])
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
            previous = selector_rows[s]
            need(previous["occurrence"] == s and previous["context_index"] == k
                 and previous["video_id"] == TRAIN[k] and previous["payload_index"] == j
                 and previous["old_wav_sha256"] == sha(raw) and previous["old_sse"] == old_sse
                 and previous["target_wav_sha256"] == packet["target_sha256"][2],
                 "selector and actual inverse occurrence domains identical")
            occurrences.append((h, sigma)); pcm.append(audio)
            evidence.append({"occurrence": s, "context_index": k, "video_id": TRAIN[k],
                "payload_index": j, "innovation": sigma, "h_before_innovation_f32_hex": words.hex(),
                "old_wav_sha256": sha(raw), "target_wav_sha256": packet["target_sha256"][2],
                "old_sse": old_sse, "old_bin_sums": [sum(audio[a:b]) for a, b in BINS],
                "feedback_f64_hex": item["feedback_f64_hex"]})
    need(len(occurrences) == len(pcm) == len(evidence) == len(selector_rows) == 152, "all152 occurrences")
    out.json("occurrence_binding.json", {"schema": "audio-bias-fixed-training-occurrences.v1",
        "rows": evidence, "targets_used_only_for_training_evaluation": True,
        "core_inputs_have_no_target_or_context_features": True,
        "original_private_feature_is_not_reapplied": True}, 131072)
    tensor = torch.tensor([list(x) for x in pcm], dtype=torch.int32, device="cpu")
    return occurrences, tensor, pcm, targets, evidence


class TracedModel:
    def __init__(self, model, mode):
        self.model, self.weights, self.mode = model, model.weights, mode

    def _call(self, name, *args):
        check()
        if self.mode == "inverse":
            need(name == "head" and time.monotonic()-START < 480
                 and time.process_time()-CPU_START < 400, "inverse finite subwindow")
            REPORT["inverse_head_entries"] += 1
            value = self.model.head(*args)
            REPORT["inverse_head_returns"] += 1
            return value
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
        need(i in allowed, "only coordinates from fully realized pairs may change")
        delta = units(struct.unpack("<I", b)[0])-units(struct.unpack("<I", a)[0])
        squared += delta*delta
        rows.append({"coordinate": i, "byte_offset": BIAS_START+4*i,
                     "old_f32_hex": a.hex(), "new_f32_hex": b.hex()})
    return {"schema": "audio-bias-full-checkpoint-diff.v1", "old_sha256": sha(before),
        "candidate_sha256": sha(after), "all_other_parameter_bytes_unchanged": True,
        "frozen_policy_sha256": sha(after[57088:57548]), "changed_F32_words": len(rows),
        "rows": rows, "squared_norm_integer": str(squared), "squared_norm_scale_exponent": -298,
        "parameter_box": [-4, 4], "R8_enforced": False,
        "PCM_residual_norm_is_not_a_parameter_norm": True}


def verify_method(out, incoming, baseline_records, candidate_records, pcm, targets, evidence, inverse):
    z, found = inverse["residual_pcm"], inverse["found_pairs"]
    need(len(z) == 16000 and all(type(x) is int and abs(x) <= 1024 for x in z)
         and all(sum(z[a:b]) == 0 for a, b in BINS), "common bounded zero-bin residual")
    expected, used = [0]*16000, set()
    for p in found:
        need(p["i"] not in used and p["j"] not in used and any(a <= p["i"] < p["j"] < b for a, b in BINS)
             and p["sign"] in (-1, 1) and 1 <= p["d"] <= 1024, "complete realized pairs")
        used.update((p["i"], p["j"]))
        expected[p["i"]], expected[p["j"]] = p["sign"]*p["d"], -p["sign"]*p["d"]
    need(expected == z, "realized normalized pairs and residual identical")
    rows, context_rows, pair_minima = [], [], [None]*len(found)
    valid, s = True, 0
    for k, (old, new) in enumerate(zip(baseline_records, candidate_records)):
        out.check()
        bundle_path = out.root/f"train_candidate/tree_{k:02d}.payloads.bin"
        fd = os.open(plain_path(str(bundle_path)), os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, "rb") as stream:
            raw = stream.read(76*32768+1)
        need(len(raw) <= 76*32768, "bounded actual candidate bundle read")
        bodies = split_payloads(new, raw)
        context_ok = (old["video_id"] == new["video_id"] == TRAIN[k]
            and old["targets_sha256"] == new["targets_sha256"]
            and old["encoder_memory"] == new["encoder_memory"]
            and old["requested_modalities"] == new["requested_modalities"]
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
                non_audio.append(a == b)
                continue
            observation, old_pcm, target = evidence[s], pcm[s], targets[k]
            need(observation["context_index"] == k and observation["payload_index"] == j,
                 "same complete canonical audio ordering")
            values = wav_pcm(body)
            unchanged_fields = ("mode", "bytes", "decoded_valid", "decode_status", "structural_complete",
                "feedback_f64_hex", "emission_public_state_f32_hex",
                "model_head_argument_state_f32_hex", "text_uses_encoder_memory")
            same = all(a[x] == b[x] for x in unchanged_fields)
            same = same and all(y+shift == v for y, shift, v in zip(old_pcm, z, values))
            same = same and all(-32767 <= v <= 32767 for v in values)
            same = same and [sum(values[l:r]) for l, r in BINS] == observation["old_bin_sums"]
            same = same and b["feedback_f64_hex"] == feedback_hex(values)
            new_sse = sum((int(t)-int(v))**2 for t, v in zip(target, values))
            gain = observation["old_sse"]-new_sse
            pair_gains = []
            for pi, p in enumerate(found):
                i, j2, sign, d = (p[x] for x in ("i", "j", "sign", "d"))
                g = (int(target[i])-int(old_pcm[i]))-(int(target[j2])-int(old_pcm[j2]))
                delta = 2*d*(sign*g-d)
                pair_gains.append(delta)
                pair_minima[pi] = delta if pair_minima[pi] is None else min(pair_minima[pi], delta)
            same = same and gain == sum(pair_gains) and gain % 2 == 0
            same = same and all(g > 0 for g in pair_gains) and (gain > 0 if found else gain == 0)
            same = same and F(*map(int, b["quality"])) == 1-F(new_sse, QUALITY_DEN)
            audio.append(same)
            rows.append({**observation, "new_wav_sha256": sha(body), "new_sse": new_sse,
                "old_minus_new_sse": gain, "quality_before": qpair(1-F(observation["old_sse"], QUALITY_DEN)),
                "quality_after": qpair(1-F(new_sse, QUALITY_DEN)), "all_method_checks_passed": same})
            s += 1
        context_ok = context_ok and all(node_same+branch_same+leaf_same+non_audio+audio)
        valid = valid and context_ok
        context_rows.append({"video_id": TRAIN[k], "all_method_checks_passed": context_ok,
            "nine_h_policy_count_fields_equal_excluding_history_digest": node_same,
            "eight_branch_fields_equal_excluding_raw_public_key": branch_same,
            "all73_path_count_fee_completion_equal": all(leaf_same),
            "all57_non_audio_payload_fields_identical": len(non_audio) == 57 and all(non_audio),
            "all19_audio_actual_residual_and_feedback_checks": len(audio) == 19 and all(audio)})
    need(s == len(rows) == 152 and len(context_rows) == 8, "full method-check domain")
    minimum = min(r["old_minus_new_sse"] for r in rows)
    score_sum = sum(pair_minima)
    valid = valid and score_sum <= minimum and all(x > 0 for x in pair_minima)
    delta = F(minimum, 8*QUALITY_DEN)
    return {"schema": "audio-bias-fresh-tree-method-invariants.v1",
        "passed": valid, "contexts": context_rows, "SSE_rows": rows, "D_min": minimum,
        "realized_pair_minima": pair_minima, "sum_realized_pair_minima": score_sum,
        "selector_original_D_min_not_inherited": True, "realized_pairs": len(found),
        "residual_support": sum(x != 0 for x in z), "residual_PCM_squared_norm": sum(x*x for x in z),
        "conditional_unquantized_CE_gain_lower": qpair(delta),
        "conditional_Q32_CE_gain_lower": qpair(delta-F(1, 1 << 32)),
        "ideal_zero_width_preflight": delta > F(1, 1 << 31),
        "bound_requires_all_recorded_method_invariants": True,
        "raw_history_digest_identity_claimed": False,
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
        need(set(names) == set(out.caps), "complete exact85 output namespace")


def full_postread(spec, bank_records, W):
    for key, item in spec["roles"].items():
        need(not key.startswith("dev_") or DECIDED, "development remains after decision")
        read_fixed(item, "role:"+key)
    for key, item in spec["sources"].items():
        read_fixed(item, "source:"+key, 65536)
    W.unchanged(Path(spec["bank_root"]), bank_records)
    REPORT["all_originals_sources_and_bank_payloads_postread"] = True
    REPORT["input_snapshot_atomicity_claimed"] = False


def run(spec, out, resources):
    global DECIDED
    incoming, floor, pairs, incumbent_id = admit(spec)
    need(Path(sys.executable) == Path(spec["python"]["path"]), "fixed executable entry")
    executable = {**spec["python"]["resolved_file"], "path": str(Path(sys.executable).resolve())}
    read_fixed(executable, "resolved_python", 16*1024*1024)
    read_fixed({**spec["runtime_lock"]["identity"], "path": spec["runtime_lock"]["path"]},
               "runtime_lock", 65536)
    modules, source_bytes = import_fixed(spec, out)
    codec, M, T, core, W, inverse_api = [modules[k] for k in
        ("codec", "legacy_model", "tree", "interval", "worker_helpers", "audio_bias_inverse")]
    torch = M.torch
    need(M.PARAMETERS == 827123 and torch.__version__ == "2.14.1+cpu"
         and torch.get_default_dtype() == torch.float32, "fixed actual CPU F32 model runtime")
    torch.set_num_threads(1); torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    resources.update(torch_version=torch.__version__, torch_threads=torch.get_num_threads(),
        torch_interop_threads=torch.get_num_interop_threads(), deterministic_algorithms=True,
        numerical_backend_modes_changed=False,
        functional_identity_is_not_cross_environment_float_equivalence=True)
    out.json("runtime_resources.json", resources, 16384)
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
    out.json("input_admission.json", {"schema": "audio-bias-inverse-admission.v1",
        "originals": spec["roles"], "source_originals": spec["sources"],
        "before_decision_reads": dict(READS), "original_role_count": 52,
        "original_role_bytes": 12817650, "selected_menu": pairs,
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
    need(base_floor["passed"] and all(F(*map(int, r["difference"])) == 0 for r in base_floor["rows"])
         and base_content["quality_means"][0] == ["1", "1"],
         "fresh32 exact floor equality and old strict-B text saturation")
    occurrences, tensor, pcm, targets, evidence = bind_occurrences(
        incoming, base_records, training, torch, W, out)
    REPORT["fresh_baseline_and_floors_verified"] = True
    REPORT["inverse_calls"] += 1
    inverse_start, inverse_cpu = time.monotonic(), time.process_time()
    inverse = inverse_api.invert_audio_pairs(TracedModel(candidate, "inverse"),
        occurrences, tensor, pairs, absolute_deadline=START+480)
    REPORT["inverse_returned"] = True
    REPORT["inverse_wall_seconds"] = time.monotonic()-inverse_start
    REPORT["inverse_cpu_seconds"] = time.process_time()-inverse_cpu
    need(inverse["actual_head_calls"] == REPORT["inverse_head_returns"] <= 57152
         and inverse["all_2432000_PCM_words_checked"] is True
         and inverse["all_feedback_integer_sums_zero"] is True
         and inverse["nonselected_audio_bias_words_unchanged"] is True,
         "one original inverse call with full actual PCM endpoint verification")
    for found in inverse["found_pairs"]:
        matches = [p for p in pairs if p["i"] == found["i"] and p["j"] == found["j"]]
        need(len(matches) == 1 and found["sign"] == matches[0]["sign"]
             and found["d"] == max(1, matches[0]["d"] >> found["level"])
             and 0 <= found["level"] < 11, "only original fixed pairs and declared shrink levels")
    out.json("inverse_queries.json", inverse, 524288)
    del occurrences, tensor
    proposed, proposed_layout, proposed_item = checkpoint(candidate, "proposed")
    changes = bias_change(original, proposed, inverse["found_pairs"])
    need(changes["frozen_policy_sha256"] == POLICY_SHA, "policy unchanged through inverse")
    out.json("head2_bias_changes.json", changes, 131072)
    new_trees, new_records, new_interval, new_content = W.fresh_batch(
        TracedModel(candidate, "fresh"), training, "train_candidate", out, T, core, codec, text_memory=True)
    del new_trees
    method = verify_method(out, incoming, base_records, new_records, pcm, targets, evidence, inverse)
    old_width = F(*map(int, base_interval["ce_interval"]["upper"]))-F(*map(int, base_interval["ce_interval"]["lower"]))
    new_width = F(*map(int, new_interval["ce_interval"]["upper"]))-F(*map(int, new_interval["ce_interval"]["lower"]))
    method.update(actual_old_interval_width=qpair(old_width), actual_new_interval_width=qpair(new_width),
        actual_width_adjusted_sufficient_preflight=(method["passed"] and
            F(*map(int, method["conditional_unquantized_CE_gain_lower"])) >
            F(1, 1 << 31)+old_width+new_width))
    out.json("method_invariants.json", method, 262144)
    new_metrics = W.cohort_metrics(new_records)
    ce_gate = T.improvement(base_interval, new_interval)
    floor_gate = W.law_floor_gate(new_metrics, floor)
    old_B = T.content_improvement(base_content, new_content)
    need(old_B["content_gate_passed"] is False, "historical strict-all-B not silently relaxed")
    realized = bool(inverse["found_pairs"]) and changes["changed_F32_words"] > 0
    committed = bool(realized and method["passed"] and ce_gate["strictly_accepted"] and floor_gate["passed"])
    candidate_id = functional(proposed_item["sha256"])
    retained, retained_id = (candidate, candidate_id) if committed else (accepted, incumbent_id)
    out.json("quality_measures.json", {"schema": "audio-bias-training-quality.v1",
        "fixed_floors": floor, "baseline": base_metrics, "candidate": new_metrics,
        "fresh_baseline_floor_equality": base_floor, "candidate_actual_law_floor_gate": floor_gate,
        "historical_uniform_strict_B": old_B, "CE_and_floors_share_candidate_own_complete_law": True}, 131072)
    decision = {"schema": "audio-bias-inverse-training-decision.v1", "committed": committed,
        "decision": "COMMIT" if committed else "HOLD", "nonempty_actual_weight_edit": realized,
        "found_pairs": len(inverse["found_pairs"]), "method_invariants_passed": method["passed"],
        "strict_CE": ce_gate, "conditional32_floor_passed": floor_gate["passed"],
        "conditional32_floor": floor_gate, "historical_strict_B": old_B,
        "scientific_acceptance_protocol": "actual-audio-invariants-and-strict-CE-and32-law-floors-v1",
        "incumbent": incumbent_id, "candidate": candidate_id, "retained": retained_id,
        "development_used_for_selection": False, "deployment_accepted": False,
        "valid_only_with_complete_verification_and_normal_exit_zero": True,
        "new_structure_postquantized_residual_used": False,
        "parameter_R8_enforced": False, "same_original_parameter_box": [-4, 4],
        "query_failure_or_empty_result_is_not_infeasibility": True}
    out.json("decision.json", decision, 65536)
    DECIDED = True
    REPORT.update(committed=committed, decision=decision["decision"], realized_pairs=len(inverse["found_pairs"]),
        candidate_checkpoint_sha256=proposed_item["sha256"], realized_D_min=method["D_min"],
        method_invariants_passed=method["passed"], strict_CE_passed=ce_gate["strictly_accepted"],
        floor32_passed=floor_gate["passed"], historical_strict_B_passed=False)
    retained_raw, retained_layout, retained_item = checkpoint(retained, "retained")
    need(retained_raw == (proposed if committed else original), "complete checkpoint COMMIT or rollback")
    out.json("functional_models.json", {"incumbent": incumbent_id, "candidate": candidate_id,
        "retained": retained_id, "same_old_M_class_used_for_all_three": True,
        "inverse_algorithm_source_sha256": SOURCE_SHA["audio_bias_inverse"],
        "whole_worker_source_is_an_explicit_new_algorithm_identity": True,
        "numeric_runtime_and_layout_bound_separately": True}, 32768)


    # Development originals and model-facing targets are opened only after decision.json exists.
    need(DECIDED, "fixed decision precedes every development read")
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
             and (out.root/"retained_dev/interval_input.json").read_bytes() == dev_raw["dev_interval_input"],
             "HOLD retains complete old class/weights/route and reproduces existing dev")
    def interval_difference(before, after):
        low = F(*map(int, after["ce_interval"]["lower"]))-F(*map(int, before["ce_interval"]["upper"]))
        high = F(*map(int, after["ce_interval"]["upper"]))-F(*map(int, before["ce_interval"]["lower"]))
        return {"quantized_lower": qpair(low), "quantized_upper": qpair(high),
                "unquantized_lower": qpair(low-F(1, 1 << 32)),
                "unquantized_upper": qpair(high+F(1, 1 << 32))}
    out.json("development_observation.json", {"schema": "audio-bias-postdecision-development.v1",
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
    read_fixed({**spec["runtime_lock"]["identity"], "path": spec["runtime_lock"]["path"]},
               "runtime_lock", 65536)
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
    REPORT.update(fresh_work={key: W.REPORT[key] for key in counters},
        current_accepted_functional_model_before=incumbent_id,
        current_accepted_functional_model_after=retained_id,
        train_bank=train_bank, development_bank=dev_bank,
        original_role_count=52, original_role_bytes=12817650,
        all_115_policy_words_unchanged=True, all_non_head2_b_words_unchanged=True,
        all_584_train_paths_present=True, no_RNG_change=True,
        same_old_model_class=True, parameter_box=[-4, 4], finite_query_menu_only=True,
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
        source = read_fixed(source_item, "worker_source", 65536)
        out = Output(spec["output_root"])
        out.write("source.original.py", source, 65536)
        out.write("input.original.json", stdin, 65536)
        REPORT.update(source_sha256=sha(source), input_sha256=sha(stdin),
                      normal_resources=resources, single_process=True,
                      old_BP_parent_validator_used=False)
        run(spec, out, resources)
        read_fixed(source_item, "worker_source", 65536)
        need(set(x["name"] for x in out.files) == set(out.caps)-{
            "verification.json", "process_receipt.json", "ARTIFACT_MANIFEST.json"},
            "all82 scientific/source artifacts complete before publication")
        check_output_inventory(out, False)
        REPORT["complete"] = True
        exit_code = 0
    except BaseException as exc:
        REPORT.update(complete=False, exception_type=type(exc).__name__, exception=str(exc)[:2048],
                      traceback=traceback.format_exc()[-8192:],
                      incomplete_prefix_is_not_adoption=True,
                      inverse_attempt_table_may_be_unavailable_on_exception=True,
                      in_memory_candidate_is_not_a_persisted_complete_checkpoint=True)
    finally:
        REPORT.update(wall_seconds=time.monotonic()-START, cpu_seconds=time.process_time()-CPU_START,
            peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
            program_exit_code=exit_code, external_normal_terminal_independently_required=True,
            actual_scientific_source_was_not_retried=True)
        try:
            if out is not None:
                out.json("verification.json", REPORT, 262144, final=True)
                receipt = {"schema": "audio-bias-inverse-single-process-receipt.v1",
                    "complete": REPORT["complete"], "program_exit_code": exit_code,
                    "committed": REPORT["committed"], "normal_outer_terminal_embedded": False,
                    "deployment_accepted": False, "single_process": True,
                    "wall_seconds": time.monotonic()-START, "cpu_seconds": time.process_time()-CPU_START,
                    "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                    "output_limit_bytes": LIMIT, "expected_success_files_including_manifest": 85,
                    "bytes_before_receipt": out.bytes, "completed_before_receipt": list(out.files),
                    "prefix_is_not_complete_on_any_failure": True, "atomic_snapshot_claimed": False}
                out.json("process_receipt.json", receipt, 131072, final=True)
                manifest = {"schema": "audio-bias-inverse-artifact-manifest.v1",
                    "complete": REPORT["complete"], "files": list(out.files),
                    "manifest_excludes_itself": True, "total_before_manifest": out.bytes,
                    "verification_sha256": next(x["sha256"] for x in out.files if x["name"] == "verification.json"),
                    "expected_success_file_count_including_manifest": 85,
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
                          "deployment_accepted": False}, sort_keys=True), flush=True)
    raise SystemExit(exit_code)


if __name__ == "__main__":
    main()
