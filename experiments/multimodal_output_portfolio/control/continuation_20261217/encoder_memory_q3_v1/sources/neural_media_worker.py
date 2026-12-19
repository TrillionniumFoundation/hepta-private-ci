"""Q3 encoder-memory text route; unchanged seed weights and original accepted baseline."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import stat
import struct
import sys
import time
import traceback
import types

START = time.monotonic()
LIMIT = 96 * 1024 * 1024
RESERVE = 512 * 1024
CORE_GIT = "e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40"
CANDIDATES = (
    ("P03_26", "eval"), ("P26_30", "eval"), ("P28_23", "eval"), ("P32_07", "eval"),
    ("P02_13", "eval"), ("P11_21", "eval"), ("P04_26", "eval"), ("P07_18", "eval"),
    ("P06_02", "train"), ("P09_01", "train"), ("P14_03", "train"), ("P08_25", "train"),
    ("P15_11", "train"), ("P16_02", "train"), ("P12_05", "train"), ("P22_105", "train"),
)
from fractions import Fraction as F

CONTINUATION_SHA = "6e2ddb08a28f2ec7e7cd8521fe76890506f7a6a9fe44e690f1affe586de89a37"
OLD_TREE_SHA = "8b367e7df7915728b9d5291aadf00daf8a49062934ce06b7baf2605d762bdda9"
OLD_TREE_BYTES = 18204
MODEL_SHA = "4a171e8563d4b87ebf1557560a1a6c6b737e8ee1908a8d7685bb9f99c63d61f8"
ACCEPTED_SHA = "ef11b38c9b2db74c51930b042ece9f682d333faf52c8dfce958d58ab7334fee2"
SEED_SHA = "95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2"
POLICY_SHA = "dc100bc72193e2615e83e28b01e9ea1767b5ca745df17eab45087453cc52965d"
MODULES = ("neural_media_codecs", "neural_media_model", "neural_media_tree")
REPORT = {"schema": "natural-neural-media-encoder-memory-q3-v1", "completed": False,
          "foundation_encoder_trained": False, "pretrained_decoder_used": False,
          "natural_population_improvement_established": False,
          "full_neural_global_optimality_established": False,
          "deployment_accepted": False, "baseline_reexecuted": False}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


def no_duplicates(pairs):
    out = {}
    for k, v in pairs:
        need(k not in out, "duplicate JSON key")
        out[k] = v
    return out


def parse(raw):
    return json.loads(raw, object_pairs_hook=no_duplicates,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def read_relative(root, name, cap):
    need(type(name) is str and name and not name.startswith("/")
         and all(p not in ("", ".", "..") for p in name.split("/")), "relative input path")
    path = root
    for part in name.split("/"):
        path /= part
        need(not path.is_symlink(), "no input symlinks")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        info = os.fstat(f.fileno())
        need(stat.S_ISREG(info.st_mode) and 0 <= info.st_size <= cap, "bounded regular input")
        raw = f.read(cap + 1)
    need(len(raw) <= cap, "bounded input bytes")
    return raw


class Output:
    def __init__(self, root, seconds):
        need(root.is_absolute() and 0 < seconds <= 576 and math.isfinite(seconds),
             "new output root / remaining duration")
        root.mkdir(parents=True, exist_ok=False)
        self.root, self.deadline, self.bytes, self.files = root, time.monotonic()+seconds, 0, []

    def check(self):
        need(time.monotonic() < self.deadline, "cooperative phase deadline")

    def write(self, name, raw, cap, final=False):
        if not final:
            self.check()
        need(type(raw) is bytes and len(raw) <= cap, "output file cap")
        ceiling = LIMIT if final else LIMIT-RESERVE
        need(self.bytes+len(raw) <= ceiling, "total output cap")
        path = self.root/name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        self.bytes += len(raw)
        item = {"name": name, "bytes": len(raw), "sha256": sha(raw)}
        self.files.append(item)
        return item

    def json(self, name, value, cap=262144, final=False):
        return self.write(name, canonical(value), cap, final)


def load_sources(base, expected):
    raw = read_relative(base, "SOURCE_MANIFEST.json", 65536)
    need(sha(raw) == expected, "externally fixed source manifest")
    manifest = parse(raw)
    records = manifest["files"]
    expected_names = {m+".py" for m in MODULES} | {"neural_media_worker.py",
                                                "empirical_entropic_interval.py"}
    need(set(records) == expected_names, "exact source closure")
    sources = {}
    for name in sorted(records):
        data = read_relative(base, name, 65536)
        need(len(data) == records[name]["bytes"] and sha(data) == records[name]["sha256"],
             "source byte identity")
        sources[name] = data
    need(hashlib.sha1(b"blob "+str(len(sources["empirical_entropic_interval.py"])).encode()
                     +b"\0"+sources["empirical_entropic_interval.py"]).hexdigest() == CORE_GIT,
         "unchanged rigorous reference")
    loaded = {}
    for name in (*MODULES, "empirical_entropic_interval"):
        module = types.ModuleType(name)
        module.__file__ = str(base/(name+".py"))
        sys.modules[name] = module
        exec(compile(sources[name+".py"], module.__file__, "exec"), module.__dict__)
        loaded[name] = module
    return loaded, sources, sha(raw)


def load_bank(root, expected, codec, torch):
    raw = read_relative(root, "BANK_MANIFEST.json", 262144)
    need(sha(raw) == expected, "externally fixed natural input bank")
    bank = parse(raw)
    need(bank["schema"] == "epic16-neural-media-bank-v1"
         and bank["candidate_manifest_git"] == "da04c042773e088f0e6a4d17b158d497e5c135c6"
         and bank["model_parameters_changed"] is False
         and len(bank["packets"]) == 16, "bank cohort / frozen encoder")
    expected_text = (
        "put plates on the side", "pick up small pot", "take dish with wraps",
        "open sandwich bread", "pick up tray", "pouring kale", "pick up chillies",
        "pick up plate", "carry bowl", "pick up teapot", "pick up plate",
        "get plate", "stir frying pan contents", "walk into the kitchen",
        "enter kitchen", "open fridge",
    )
    seen, identities, packets, total = set(), {}, [], len(raw)
    def take(record, cap):
        nonlocal total
        need(set(record) == {"name", "bytes", "sha256"}, "input file record")
        data = read_relative(root, record["name"], cap)
        need(type(record["bytes"]) is int and len(data) == record["bytes"]
             and sha(data) == record["sha256"], "input byte identity")
        previous = identities.setdefault(record["name"], dict(record))
        need(previous == record, "one input path / one identity")
        if record["name"] not in seen:
            total += len(data)
            seen.add(record["name"])
        need(total <= 8*1024*1024, "derived input bank cap")
        return data
    for i, (record, (video, split)) in enumerate(zip(bank["packets"], CANDIDATES)):
        need(record["video_id"] == video and record["split"] == split
             and record["participant_id"] == video.split("_")[0]
             and record["mask"] == [1, 1, 1, 1], "fixed participant / split / present mask")
        need(len(record["inputs"]) == len(record["targets"]) == len(record["encoder_rows"]) == 4,
             "four actual modalities")
        target_bytes = [take(r, codec.PAYLOAD_CAP) for r in record["targets"]]
        input_bytes = [take(r, codec.PAYLOAD_CAP) for r in record["inputs"]]
        targets = [codec.decode(m, data) for m, data in enumerate(target_bytes)]
        inputs = [codec.decode(m, data) for m, data in enumerate(input_bytes)]
        need(all(v[0] for v in targets + inputs), "valid finite input / target codecs")
        need(target_bytes[0] == expected_text[i].encode("utf-8"), "frozen narration bytes")
        text = target_bytes[0].decode("utf-8")
        damaged_text = "".join(c if c.isspace() or j % 2 == 0 else "_"
                               for j, c in enumerate(text)).encode("utf-8")
        need(input_bytes[0] == damaged_text, "fixed partial text input")
        for m in (1, 2, 3):
            damaged = list(targets[m][1])
            if m == 1:
                for y in range(8, 24):
                    for x in range(8, 24):
                        damaged[96*y+3*x:96*y+3*x+3] = [128]*3
            elif m == 2:
                damaged[4000:12000] = [0]*8000
            else:
                damaged[3072:3*3072] = [128]*(2*3072)
            need(tuple(damaged) == inputs[m][1], "fixed damaged numeric input")
        vectors = take(record["embedding"], 12288)
        need(len(vectors) == 12288, "four unit768 F32LE bank")
        values = struct.unpack("<3072f", vectors)
        need(all(math.isfinite(v) for v in values), "finite encoder words")
        for m, row in enumerate(record["encoder_rows"]):
            words = vectors[3072*m:3072*(m+1)]
            need(row["modality"] == codec.MODES[m]
                 and row["input_sha256"] == sha(input_bytes[m])
                 and row["unit_f32_sha256"] == sha(words)
                 and type(row["forward_record_sha256"]) is str
                 and len(row["forward_record_sha256"]) == 64
                 and all(c in "0123456789abcdef" for c in row["forward_record_sha256"]),
                 "encoder input / output linkage")
            norm2 = sum(float(v)*float(v) for v in values[768*m:768*(m+1)])
            need(abs(norm2-1) <= 1e-4, "unit bank point-value check")
        packets.append({
            "video_id": video, "split": split,
            "embedding": torch.tensor(values, dtype=torch.float32, device="cpu").reshape(4, 768),
            "mask": torch.ones(4, dtype=torch.float32, device="cpu"), "targets": targets,
            "target_sha256": [sha(x) for x in target_bytes],
            "input_sha256": [sha(x) for x in input_bytes],
        })
    need(len({p["video_id"].split("_")[0] for p in packets}) == 16, "participant disjoint")
    return packets, identities, {
        "manifest_sha256": expected, "derived_input_bytes": total,
        "packet_count": 16, "train_count": 8, "eval_count": 8,
        "original_video_content_rechecked_here": False,
        "encoder_forward_reexecuted": False,
        "encoder_producer_authentication_established_here": False,
        "byte_binding_is_not_external_provenance_authentication": True,
    }


def unchanged(root, records):
    for record in records.values():
        data = read_relative(root, record["name"], record["bytes"])
        need(len(data) == record["bytes"] and sha(data) == record["sha256"], "input unchanged")


def record_cost():
    usage = resource.getrusage(resource.RUSAGE_SELF)
    return {"wall_seconds": time.monotonic()-START, "user_cpu_seconds": usage.ru_utime,
            "system_cpu_seconds": usage.ru_stime, "cpu_seconds": usage.ru_utime+usage.ru_stime,
            "reported_process_peak_rss_bytes": usage.ru_maxrss*1024,
            "rss_scope": "Linux process ru_maxrss, not exclusive model working bytes"}


def read_continuation_file(path, wanted, cap):
    need(type(path) is str and 0 < len(path) <= 1024, "bounded continuation path")
    p = Path(path)
    need(p.is_absolute() and p.resolve() == p, "canonical continuation original")
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and 0 <= before.st_size <= cap,
             "bounded regular continuation original")
        raw = stream.read(cap+1)
        after = os.fstat(stream.fileno())
    stamp = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
    need(stamp(before) == stamp(after) == stamp(os.lstat(p)) and after.st_nlink == 1
         and len(raw) == before.st_size <= cap
         and type(wanted) is dict and set(wanted) == {"bytes", "sha256"}
         and type(wanted["bytes"]) is int and wanted == {"bytes": len(raw), "sha256": sha(raw)},
         "complete stable externally pinned continuation original")
    return raw


def continuation_inputs(args, base):
    plan_raw = read_relative(base.parent, "RUN_BOUND.json", 131072)
    need(sha(plan_raw) == args.plan_sha256, "same exact frozen parent plan")
    spec = parse(plan_raw)["memory_continuation"]
    need(sha(canonical(spec)) == CONTINUATION_SHA
         and spec["schema"] == "encoder-memory-q1-originals.v1",
         "fixed complete continuation table")
    originals, raw, total = spec["originals"], {}, len(plan_raw)
    need(len(originals) == 51 and len({r["path"] for r in originals.values()}) == 51,
         "51 distinct fixed originals including normal Q1 terminal")
    for role, record in originals.items():
        need(set(record) == {"name", "path", "identity"}
             and not Path(record["path"]).is_relative_to(base.parent), "external original roles")
        raw[role] = read_continuation_file(record["path"], record["identity"], record["identity"]["bytes"])
        total += len(raw[role])
        need(total <= 16 << 20, "complete Q1 continuation plus exact plan cap")
    outer, child, parent, verification, decision, proposal = [
        parse(raw[k]) for k in ("outer_manifest", "child_manifest", "parent_receipt",
                               "verification", "decision", "proposal")]
    need(outer["schema"] == "hepta.neural-media.policy-fixed-generator.parent-artifacts.v1"
         and outer["manifest_excludes_itself"] is True and len(outer["files"]) == 119
         and child["schema"] == "neural-media-artifact-manifest-policy-fixed-generator-v1"
         and len(child["files"]) == 114, "actual completed Q1 manifests")
    child_files = {r["name"]: r for r in child["files"]}
    need(len(child_files) == 114, "no duplicate child names")
    for role, record in originals.items():
        if role in ("outer_manifest", "q1_run", "q1_source_manifest", "q1_terminal"):
            continue
        need(outer["files"][record["name"]] == record["identity"], "original outer mapping")
        if record["name"].startswith("calculation/") and role != "child_manifest":
            name = record["name"][12:]
            need(child_files[name] == {"name": name, **record["identity"]}, "original child mapping")
    terminal = parse(raw["q1_terminal"])
    need(terminal["job_id"] == "1a28eea998a-774e-8f7b" and terminal["state"] == "succeeded"
         and terminal["exit_code"] == 0 and terminal["timed_out"] is False
         and terminal["cancelled"] is False and terminal["automatic_retry"] is False
         and all(terminal[k] is True for k in ("output_complete", "output_durable",
                                               "terminal_publication_confirmed")),
         "pinned Q1 normal terminal; external authentication remains ROOT's role")
    need(parent["passed"] is True and parent["child_started"] is True and parent["group_absent"] is True
         and parent["all_admitted_originals_after_verified"] is True
         and verification["completed"] is True and verification["input_and_source_postcheck_passed"] is True
         and verification["rounds"] == [decision] and decision["committed"] is False
         and decision["old_checkpoint_sha256"] == ACCEPTED_SHA
         and decision["retained_checkpoint_sha256"] == ACCEPTED_SHA
         and decision["proposed_checkpoint_sha256"] == SEED_SHA
         and proposal["candidate_checkpoint_sha256"] == SEED_SHA, "accepted versus rejected seed roles")
    need(sha(raw["accepted_checkpoint"]) == ACCEPTED_SHA and sha(raw["seed_checkpoint"]) == SEED_SHA
         and raw["accepted_checkpoint"][57088:57548] == raw["seed_checkpoint"][57088:57548]
         and sha(raw["seed_checkpoint"][57088:57548]) == POLICY_SHA, "full checkpoint and fixed policy")
    old_run, old_source = parse(raw["q1_run"]), parse(raw["q1_source_manifest"])
    need(parent["plan_identity"] == originals["q1_run"]["identity"]
         and verification["source_manifest_sha256"] == sha(raw["q1_source_manifest"])
         and old_run["schema"] == "hepta.neural-media.policy-fixed-generator.training-plan.v1"
         and old_run["bank_manifest"]["sha256"] == args.bank_manifest_sha256
         and verification["input_bank"]["manifest_sha256"] == args.bank_manifest_sha256
         and verification["source_sha256"] == {n: p["sha256"] for n, p in old_source["files"].items()},
         "old exact source, runtime and bank provenance")
    return raw, originals, {"schema": "q3-encoder-memory-original-admission.v1", "originals": originals,
        "complete_input_bytes_including_plan": total, "accepted_checkpoint_sha256": ACCEPTED_SHA,
        "seed_checkpoint_sha256": SEED_SHA, "seed_was_accepted": False,
        "normal_terminal_raw_sha256": sha(raw["q1_terminal"]),
        "baseline_reexecuted": False, "new_policy_search": False, "backprop_called": False,
        "source_job_authenticated_here": False, "all_Q1_120_originals_revalidated_here": False}


def cached_tree(record, packet, codec, api, bundle=None):
    need(record["schema"] == "neural-media-complete-tree-payload-v1"
         and record["source_record_schema"] == "neural-media-actual-tree-completion-v1"
         and record["video_id"] == packet["video_id"] and record["targets_sha256"] == packet["target_sha256"]
         and record["requested_modalities"] == [True]*4 and record["payloads_fully_saved"] is True
         and len(record["policy_nodes"]) == 9 and len(record["payloads"]) == 76
         and len(record["leaves"]) == 73 and len(record["first_branches"]) == 8,
         "fixed actual cached tree and cohort")
    payloads, leaves, cursor = [], [], 0
    storage = record["payload_storage"]
    need(storage["count"] == 76 and len(storage["offsets"]) == 76
         and storage["deduplicated"] is False, "complete original payload mapping")
    for index, p in enumerate(record["payloads"]):
        mode, quality = codec.MODES.index(p["mode"]), F(*map(int, p["quality"]))
        need(F(0) <= quality <= 1 and storage["offsets"][index] == cursor
             and type(p["bytes"]) is int and 0 <= p["bytes"] <= 32768, "cached payload domain")
        if bundle is not None:
            body = bundle[cursor:cursor+p["bytes"]]
            need(len(body) == p["bytes"] and sha(body) == p["sha256"], "all seed bundle original slices")
        payloads.append({"mode": mode, "quality": quality})
        cursor += p["bytes"]
    if bundle is not None:
        need(cursor == len(bundle) and storage["bundle"]["sha256"] == sha(bundle)
             and storage["bundle"]["bytes"] == len(bundle), "complete seed bundle without trailing bytes")
    k = record["policy_nodes"][0]["integer_counts"]
    template = [([0, 1, 2, 3], ["STOP"], 0, 64*k[4])]
    for branch in range(8):
        action, sigma, first = branch//2, (-1, 1)[branch%2], 4+9*branch
        ell = record["policy_nodes"][branch+1]["integer_counts"]
        current = [0, 1, 2, 3]; current[action] = first
        template.append((current, [action, sigma, "STOP"], 1, 2*k[action]*ell[4]))
        for b in range(4):
            for j, t in enumerate((-1, 1)):
                terminal = list(current); terminal[b] = first+1+2*b+j
                template.append((terminal, [action, sigma, b, t], 2, k[action]*ell[b]))
    for leaf, (ids, path, depth, count) in zip(record["leaves"], template):
        need(leaf["payload_ids"] == ids and leaf["path"] == path
             and leaf["depth"] == depth and leaf["count"] == count, "all canonical counts and paths")
        quality = codec.joint_quality([payloads[i]["quality"] for i in ids])
        complete = all(record["payloads"][i]["structural_complete"] for i in ids)
        reward = quality-codec.fee(depth) if complete else F(-1)
        need(leaf["quality"] == api.pair(quality) and leaf["fee"] == api.pair(codec.fee(depth))
             and leaf["reward"] == api.pair(reward) and leaf["reward_q32_raw"] == codec.q32(reward)
             and leaf["structural_complete"] is complete, "cached exact score/fee/Q32 fields")
        leaves.append(dict(leaf))
    need(sum(l["count"] for l in leaves) == 1024, "all cached positive and zero masses retained")
    return {"requested_modalities": (True,)*4, "payloads": payloads, "leaves": leaves}


def cached_batch(incoming, label, cohort, codec, api, out, bundles=None):
    records, trees = [], []
    for index, packet in enumerate(cohort):
        body = incoming[f"{label}_tree_{index}"]
        record = parse(body)
        trees.append(cached_tree(record, packet, codec, api, None if bundles is None else bundles[index]))
        records.append(record)
        out.write(f"reference/{label}/tree_{index:02d}.json", body, 131072)
    atoms = [{"count": l["count"], "reward_q32_raw": l["reward_q32_raw"],
              "continuation_f64_bits": api.ZERO_BITS}
             for t in trees for l in t["leaves"] if l["count"] > 0]
    raw_input = json.dumps({"eta_f64_bits": api.ONE_BITS, "atoms": atoms},
                           sort_keys=True, separators=(",", ":")).encode("ascii")
    need(raw_input == incoming[label+"_interval_input"]
         and sum(a["count"] for a in atoms) == 8192, "cached original complete law")
    enclosed = parse(incoming[label+"_interval"])
    need(enclosed["input_sha256"] == sha(raw_input) and enclosed["total_count"] == 8192
         and enclosed["atom_count"] == len(atoms), "cached exact original interval binding")
    content = api.content_summary(trees)
    content["context_ids"] = [p["video_id"] for p in cohort]
    out.write(f"reference/{label}/interval_input.json", raw_input, 196608)
    out.write(f"reference/{label}/interval.json", incoming[label+"_interval"], 65536)
    out.json(f"reference/{label}/content.json", content, 4096)
    return records, enclosed, content


def fresh_batch(model, cohort, name, out, tree_api, core, codec, *, text_memory=False):
    trees, records, public = [], [], {}
    for index, packet in enumerate(cohort):
        out.check()
        builder = tree_api.build_tree_text_memory if text_memory else tree_api.build_tree
        recorder = tree_api.text_memory_tree_record if text_memory else tree_api.tree_record
        tree = builder(model, packet["embedding"], packet["mask"], public)
        tree_api.evaluate_tree(tree, packet["targets"])
        record = recorder(tree)
        record["video_id"] = packet["video_id"]
        record["targets_sha256"] = packet["target_sha256"]
        offsets, bodies, cursor = [], [], 0
        for payload in tree["payloads"]:
            raw = payload["raw"]
            need(type(raw) is bytes and len(raw) <= codec.PAYLOAD_CAP
                 and sha(raw) == payload["sha256"], "actual canonical codec payload")
            offsets.append(cursor)
            bodies.append(raw)
            cursor += len(raw)
        need(len(bodies) == 76 and cursor <= 76*codec.PAYLOAD_CAP, "bounded complete tree bytes")
        bundle_name = f"{name}/tree_{index:02d}.payloads.bin"
        bundled = b"".join(bodies)
        bundle = out.write(bundle_name, bundled, 76*codec.PAYLOAD_CAP)
        need(read_relative(out.root, bundle_name, 76*codec.PAYLOAD_CAP) == bundled,
             "full canonical payload bundle byte readback")
        record["source_record_schema"] = record["schema"]
        record["schema"] = "neural-media-complete-tree-payload-v1"
        record["payloads_fully_saved"] = True
        record["payload_storage"] = {"schema": "concatenated-codec-bytes.v1",
                                     "bundle": bundle, "offsets": offsets,
                                     "count": 76, "deduplicated": False}
        out.json(f"{name}/tree_{index:02d}.json", record, 196608)
        records.append(record)
        REPORT["canonical_tree_payload_bytes"] += cursor
        REPORT["canonical_tree_payloads_saved"] += len(bodies)
        REPORT["canonical_tree_payload_bundle_files"] += 1
        trees.append(tree)
        REPORT["actual_tree_count"] += 1
    interval_input, enclosed = tree_api.strict_batch(core, trees)
    out.write(name+"/interval_input.json", interval_input, 192*1024)
    out.json(name+"/interval.json", enclosed, 65536)
    REPORT["strict_batch_count"] += 1
    REPORT["strict_positive_atoms"] += enclosed["atom_count"]
    content = tree_api.content_summary(trees)
    content["context_ids"] = [packet["video_id"] for packet in cohort]
    REPORT["content_summary_count"] += 1
    out.check()
    out.json(name+"/content.json", content, 4096)
    return trees, records, enclosed, content

def seed_invariants(seed_records, bundles, candidate_trees, candidate_records, training):
    rows, passed = [], True
    roots_for_text = {0: 0, 4: 4, 13: 13}
    for branch in range(8):
        for j, root in enumerate((4, 13)):
            roots_for_text[5+9*branch+j] = root
    for index, (old, bundle, new, record, packet) in enumerate(
            zip(seed_records, bundles, candidate_trees, candidate_records, training)):
        memory = record["encoder_memory"]
        c_words = bytes.fromhex(memory["f32_hex"])
        memory_same = (len(c_words) == 64 and sha(c_words) == memory["sha256"]
                       and memory["f32_hex"] == old["policy_nodes"][0]["state_f32_hex"]
                       and memory["policy_reads_memory_as_extra_feature"] is False)
        node_flags = []
        for before, after in zip(old["policy_nodes"], record["policy_nodes"]):
            node_flags.append(set(after) == set(before) | {"encoder_memory_f32_sha256"}
                              and all(after[k] == v for k, v in before.items())
                              and after["encoder_memory_f32_sha256"] == sha(c_words))
        node_same = len(node_flags) == 9 and all(node_flags)
        nontext, roots, routed, targets, arguments = [], [], [], [], []
        target = bytes(packet["targets"][0][1])
        for payload_id, payload in enumerate(old["payloads"]):
            start = old["payload_storage"]["offsets"][payload_id]
            raw = bundle[start:start+payload["bytes"]]
            actual, saved = new["payloads"][payload_id], record["payloads"][payload_id]
            is_text = payload["mode"] == "text"
            node_index = 0 if payload_id < 4 or (payload_id-4) % 9 == 0 else (payload_id-4)//9+1
            public_hex = record["policy_nodes"][node_index]["state_f32_hex"]
            arguments.append(saved["emission_public_state_f32_hex"] == public_hex
                             and saved["model_head_argument_state_f32_hex"]
                                 == (memory["f32_hex"] if is_text else public_hex)
                             and saved["text_uses_encoder_memory"] is is_text)
            if not is_text:
                nontext.append(raw == actual["raw"])
            if payload_id in (0, 4, 13):
                roots.append(raw == actual["raw"])
            if is_text:
                root = roots_for_text[payload_id]
                old_root = old["payloads"][root]
                root_start = old["payload_storage"]["offsets"][root]
                root_raw = bundle[root_start:root_start+old_root["bytes"]]
                routed.append(actual["raw"] == root_raw
                              and saved["head_f32_sha256"] == old_root["head_f32_sha256"])
                targets.append(actual["raw"] == target)
        counts = [x["count"] for x in old["leaves"]] == [x["count"] for x in new["leaves"]]
        sizes = (len(nontext), len(roots), len(routed), len(targets), len(arguments))
        need(sizes == (57, 3, 19, 19, 76), "complete memory-route witness coverage")
        ok = memory_same and node_same and counts and all(nontext+roots+routed+targets+arguments)
        passed = passed and ok
        rows.append({"packet_index": index, "video_id": packet["video_id"],
                     "memory_equals_seed_h0": memory_same, "all_nine_original_node_fields_equal": node_same,
                     "node_original_fields_equal": node_flags, "all_leaf_counts_equal": counts,
                     "nontext_original_bytes_equal": nontext, "three_root_original_bytes_equal": roots,
                     "text_heads_and_bytes_equal_original_root_sigma": routed,
                     "all_text_payloads_equal_train_target": targets,
                     "recorded_public_and_routed_arguments_correct": arguments})
    return {"schema": "encoder-memory-fresh-tree-invariants.v1", "contexts": rows,
            "nodes_compared": 72, "nontext_payloads_compared": 456,
            "root_text_payloads_compared": 24, "text_heads_and_payloads_compared": 152,
            "head_arguments_checked": 608, "all_passed": passed,
            "hash_only_nontext_comparison": False, "targets_only_used_after_tree": True}


def checkpoint_distance(a, b, model_api, out):
    need(len(a) == len(b) == 3308492, "full distance checkpoint words")
    total, changed = 0, 0
    for index, ((x,), (y,)) in enumerate(zip(struct.iter_unpack("<I", a), struct.iter_unpack("<I", b))):
        if index % 8192 == 0:
            out.check()
        if x != y:
            changed += 1
            total += (model_api.f32_units(y)-model_api.f32_units(x))**2
    return {"words_compared": 827123, "changed_words": changed,
            "squared_integer_units_2pow_minus298": str(total)}


def run(args, out):
    base, bank_root = Path(__file__).resolve().parent, Path(args.bank_root)
    need(bank_root.is_absolute() and bank_root.resolve() == bank_root, "canonical bank root")
    need(sys.platform == "linux" and len(os.sched_getaffinity(0)) == 1, "single Linux CPU")
    loaded, source_bytes, source_manifest_sha = load_sources(base, args.source_manifest_sha256)
    codec, model_api, tree_api = [loaded[name] for name in MODULES]
    core, torch = loaded["empirical_entropic_interval"], model_api.torch
    need(model_api.PARAMETERS == 827123 and torch.__version__ == "2.14.1+cpu", "fixed CPU model/runtime")
    need(sha(source_bytes["neural_media_model.py"]) == MODEL_SHA
         and sha(source_bytes["neural_media_tree.py"][:OLD_TREE_BYTES]) == OLD_TREE_SHA,
         "unchanged Q1 model and exact complete original current-h tree prefix")
    torch.set_num_threads(1); torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    need(torch.get_default_dtype() == torch.float32, "default F32")
    packets, input_identities, bank_info = load_bank(bank_root, args.bank_manifest_sha256, codec, torch)
    training, evaluation = [p for p in packets if p["split"] == "train"], [p for p in packets if p["split"] == "eval"]
    incoming, originals, initialization = continuation_inputs(args, base)
    rng_before = bytes(torch.get_rng_state().tolist())
    accepted = model_api.from_checkpoint(incoming["accepted_checkpoint"], parse(incoming["accepted_layout"]))
    seed = model_api.from_checkpoint(incoming["seed_checkpoint"], parse(incoming["seed_layout"]))
    for model in (accepted, seed):
        for value in model.parameters():
            value.requires_grad_(False)
    need(bytes(torch.get_rng_state().tolist()) == rng_before, "loader leaves post-import RNG unchanged")
    def functional(checkpoint_sha, memory):
        value = {"schema": "neural-media-functional-model.v1", "checkpoint_sha256": checkpoint_sha,
                 "model_source_sha256": MODEL_SHA,
                 "codec_source_sha256": sha(source_bytes["neural_media_codecs.py"]),
                 "tree_route_source_sha256": sha(source_bytes["neural_media_tree.py"]) if memory else OLD_TREE_SHA,
                 "tree_entrypoint": "build_tree_text_memory" if memory else "build_tree",
                 "route": "text-initial-memory-v1" if memory else "current-h-v1"}
        return {**value, "identity_sha256": sha(canonical(value))}
    identities = {"accepted": functional(ACCEPTED_SHA, False), "historical_seed": functional(SEED_SHA, False),
                  "candidate": functional(SEED_SHA, True)}
    initialization["functional_models"] = identities
    initialization["old_route_execution_mapping"] = {
        "definition_source_sha256": OLD_TREE_SHA, "exact_prefix_bytes": OLD_TREE_BYTES,
        "actual_module_sha256": sha(source_bytes["neural_media_tree.py"]),
        "original_build_tree_definition_unchanged": True}
    REPORT.update(source_manifest_sha256=source_manifest_sha,
        source_sha256={n: sha(b) for n, b in source_bytes.items()}, input_bank=bank_info,
        input_identities=input_identities, model_parameters=827123, frozen_policy_parameters=115,
        frozen_policy_sha256=POLICY_SHA, torch_version=torch.__version__, torch_threads=1,
        initial_fusion=model_api.FUSION, continuation=initialization,
        canonical_tree_payload_bytes=0, canonical_tree_payloads_saved=0,
        canonical_tree_payload_bundle_files=0, actual_tree_count=0, strict_batch_count=0,
        strict_positive_atoms=0, content_summary_count=0, proposal_count_completed=0,
        new_policy_search_calls=0, backprop_calls=0, optimizer_calls=0,
        large_encoder_new_forward_calls_in_worker=0, head_parameter_words_edited=0)
    out.json("initialization.json", initialization, 65536)
    out.json("input_originals.json", {"originals": originals, "all_revalidated": True,
             "original_count": 51, "cached_baseline_not_new_execution": True}, 65536)
    for role, model in (("accepted", accepted), ("seed", seed)):
        raw, layout = model.checkpoint()
        need(raw == incoming[role+"_checkpoint"] and layout == parse(incoming[role+"_layout"]),
             "exact loaded original checkpoint and layout")
        out.write(f"checkpoints/{role}.f32le", raw, 3308492)
        out.write(f"checkpoints/{role}.layout.json", incoming[role+"_layout"], 16384)
    bundles = [incoming[f"seed_bundle_{i}"] for i in range(8)]
    baseline_records, baseline_interval, baseline_content = cached_batch(
        incoming, "baseline_train", training, codec, tree_api, out)
    seed_records, seed_interval, seed_content = cached_batch(
        incoming, "seed_train", training, codec, tree_api, out, bundles)
    old_decision = parse(incoming["decision"])
    need(tree_api.improvement(baseline_interval, seed_interval) == old_decision["gate"]
         and tree_api.content_improvement(baseline_content, seed_content) == old_decision["content_gate"],
         "cached original CE/B against accepted state, no baseline scientific replay")
    trial = seed
    proposed, layout = trial.checkpoint()
    need(proposed == incoming["seed_checkpoint"] and layout == parse(incoming["seed_layout"])
         and model_api.policy_words(trial) == incoming["seed_checkpoint"][57088:57548],
         "all seed parameter and policy words unchanged; new route is a separate functional model")
    out.write("checkpoints/proposed.f32le", proposed, 3308492)
    out.json("checkpoints/proposed.layout.json", layout, 16384)
    proposal = {"schema": "q3-encoder-memory-route-proposal.v1", "candidate_exists": True,
        "complete_checkpoint_saved": True, "source_method": "text uses persistent c=h0; other heads and actor use current h",
        "candidate_functional_identity": identities["candidate"], "seed_functional_identity": identities["historical_seed"],
        "parameter_words_edited": 0, "policy_words_edited": 0, "new_BP": 0, "new_policy_search": 0,
        "new_optimizer_or_margin_solver": 0, "cached_payload_used_as_emission": False,
        "targets_or_packet_ids_enter_candidate_builder": False, "acceptance_not_decided_at_proposal_publication": True}
    out.json("proposal.json", proposal, 262144)
    distances = {"schema": "q3-full-checkpoint-distances.v1",
        "seed_to_candidate": {"words_compared": 827123, "changed_words": 0,
                              "squared_integer_units_2pow_minus298": "0"},
        "accepted_to_candidate": checkpoint_distance(incoming["accepted_checkpoint"], proposed, model_api, out),
        "new_parameter_edit_applied": False, "accepted_total_radius_claimed": False,
        "functional_model_changed_despite_identical_seed_weights": True,
        "seed_sha256": SEED_SHA, "accepted_sha256": ACCEPTED_SHA, "candidate_sha256": sha(proposed)}
    out.json("distances.json", distances, 16384)
    trees, candidate_records, candidate_interval, candidate_content = fresh_batch(
        trial, training, "candidate_train", out, tree_api, core, codec, text_memory=True)
    invariants = seed_invariants(seed_records, bundles, trees, candidate_records, training)
    out.json("seed_invariance.json", invariants, 131072)
    gate = tree_api.improvement(baseline_interval, candidate_interval)
    content_gate = tree_api.content_improvement(baseline_content, candidate_content)
    both = gate["strictly_accepted"] and content_gate["content_gate_passed"]
    commit = bool(both and invariants["all_passed"])
    retained_identity = identities["candidate"] if commit else identities["accepted"]
    decision = {"schema": "encoder-memory-q3-decision.v1", "gate": gate,
        "content_gate": content_gate, "ndu_and_content_passed": both,
        "candidate_certificate_passed": invariants["all_passed"],
        "seed_invariants_passed": invariants["all_passed"], "committed": commit,
        "old_checkpoint_sha256": ACCEPTED_SHA, "seed_checkpoint_sha256": SEED_SHA,
        "proposed_checkpoint_sha256": sha(proposed),
        "retained_checkpoint_sha256": sha(proposed) if commit else ACCEPTED_SHA,
        "old_functional_model": identities["accepted"], "proposed_functional_model": identities["candidate"],
        "retained_functional_model": retained_identity, "retained_text_memory_route": commit,
        "frozen_policy_sha256": POLICY_SHA, "selection_used_evaluation_targets": False,
        "baseline_reexecuted": False, "historical_seed_route_was_accepted": False}
    out.json("decision.json", decision, 16384)
    out.json("functional_models.json", {**identities, "retained": retained_identity,
             "old_route_execution_mapping": initialization["old_route_execution_mapping"]}, 32768)
    REPORT.update(decision=decision, proposal_count_completed=1, routing_proposal=proposal,
                  seed_invariants=invariants, distances=distances, functional_models=identities)
    del trees
    retained = trial if commit else accepted
    cached_eval, old_eval, old_eval_content = cached_batch(
        incoming, "baseline_eval", evaluation, codec, tree_api, out)
    prior = parse(incoming["verification"])["comparisons"][0]
    need(old_eval_content == prior["evaluation_content_before"]
         and prior["same_checkpoint_initial"] == ACCEPTED_SHA, "cached exact accepted evaluation")
    final_trees, final_records, final_eval, final_content = fresh_batch(
        retained, evaluation, "retained_eval", out, tree_api, core, codec, text_memory=commit)
    if not commit:
        for original, fresh in zip(cached_eval, final_records):
            need(all(original[k] == fresh[k] for k in
                     ("policy_nodes", "payloads", "leaves", "first_branches", "initial_public_sha256",
                      "video_id", "targets_sha256", "source_record_schema")),
                 "HOLD executes unchanged original route and checkpoint; cached eval metadata exactly replayed")
    representatives, extensions = [], (".txt", ".png", ".wav", ".avi")
    for index, tree in enumerate(final_trees):
        leaf_index = min(range(73), key=lambda j: (-tree["leaves"][j]["count"], j))
        leaf, files = tree["leaves"][leaf_index], []
        for mode, payload_id in enumerate(leaf["payload_ids"]):
            payload = tree["payloads"][payload_id]
            name = f"representatives/packet_{index:02d}/"+codec.MODES[mode]+extensions[mode]
            files.append(out.write(name, payload["raw"], codec.PAYLOAD_CAP))
        representatives.append({"packet_index": index, "leaf_index": leaf_index,
                                "count": leaf["count"], "selection_uses_target": False, "files": files})
    out.json("representatives.json", representatives, 65536)
    REPORT.update(evaluation={"finite_pairwise": tree_api.improvement(old_eval, final_eval),
        "content_before": old_eval_content, "content_after": final_content,
        "used_for_selection": False, "baseline_reexecuted": False,
        "retained_functional_model": retained_identity,
        "held_out_participants": [p["video_id"] for p in evaluation],
        "training_acceptance_does_not_guarantee_eval_improvement": True},
        full_checkpoint_count=3, full_checkpoint_bytes=9925476, representative_payloads_saved=32,
        final_checkpoint={"name": "checkpoints/proposed.f32le" if commit else "checkpoints/accepted.f32le",
                          "bytes": 3308492, "sha256": decision["retained_checkpoint_sha256"]},
        canonical_tree_head_emissions=1216, canonical_tree_byte_decodes=1216,
        diagnostic_head_emissions=0, diagnostic_byte_decodes=0,
        actual_policy_calls=144, actual_advance_calls=128, actual_initial_calls=16,
        exact_leaf_scores=1168, cached_tree_records_reused=24,
        cached_interval_reports_reused=3, cached_interval_enclose_calls=0,
        fixed_mu_contexts=8, fixed_mu_paths_per_context=73, failure_net_reward=["-1", "1"],
        strict_per_modality_content_gain_required=True, all_new_canonical_payloads_saved=True,
        all_input_validation_decodes_excluded_from_output_count=True,
        input_validation_byte_decodes=128, observed_extra_candidate_attempts=0,
        policy_parameters_unchanged=True, all_seed_parameter_words_unchanged=True,
        all_Q1_Q2_scientific_files_left_unchanged=True)
    need(REPORT["actual_tree_count"] == 16 and REPORT["strict_batch_count"] == 2
         and REPORT["canonical_tree_payload_bundle_files"] == 16
         and REPORT["canonical_tree_payloads_saved"] == 1216,
         "complete two fresh cohorts without extra candidate or solver calls")
    need(bytes(torch.get_rng_state().tolist()) == rng_before
         and accepted.checkpoint()[0] == incoming["accepted_checkpoint"]
         and seed.checkpoint()[0] == incoming["seed_checkpoint"]
         and all(model_api.policy_words(m) == incoming["seed_checkpoint"][57088:57548]
                 for m in (accepted, seed)), "unchanged RNG, full parameter words and frozen policy")
    REPORT["torch_cpu_rng_state_unchanged"] = True
    for role, item in originals.items():
        need(read_continuation_file(item["path"], item["identity"], len(incoming[role])) == incoming[role],
             "full original postcheck")
    unchanged(bank_root, input_identities)
    need(sha(read_relative(bank_root, "BANK_MANIFEST.json", 262144)) == args.bank_manifest_sha256,
         "bank manifest unchanged")
    for name, body in source_bytes.items():
        need(read_relative(base, name, 65536) == body, "source bytes unchanged")
    need(sha(read_relative(base, "SOURCE_MANIFEST.json", 65536)) == source_manifest_sha
         and sha(read_relative(base.parent, "RUN_BOUND.json", 131072)) == args.plan_sha256,
         "both complete source and input manifests unchanged")
    REPORT["input_and_source_postcheck_passed"] = True
    REPORT["completed"] = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bank-root", required=True)
    parser.add_argument("--bank-manifest-sha256", required=True)
    parser.add_argument("--source-manifest-sha256", required=True)
    parser.add_argument("--plan-sha256", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--remaining-seconds", required=True, type=float)
    args = parser.parse_args()
    out = None
    failed = None
    try:
        for pin in (args.bank_manifest_sha256, args.source_manifest_sha256, args.plan_sha256):
            need(len(pin) == 64 and all(c in "0123456789abcdef" for c in pin), "external SHA256")
        output = Path(args.output)
        need(output.is_absolute() and output.parent.resolve() == output.parent,
             "canonical fresh output parent")
        out = Output(output, args.remaining_seconds)
        run(args, out)
    except BaseException as error:
        failed = error
        REPORT["completed"] = False
        REPORT["failure"] = {"type": type(error).__name__, "message": str(error)[:2048],
                             "traceback": traceback.format_exc()[-16384:]}
    finally:
        REPORT["actual_cost"] = record_cost()
        REPORT["outer_hard_resource_receipt_required"] = True
        REPORT["provenance_authority_created_here"] = False
        if out is not None:
            REPORT["artifact_prefix"] = list(out.files)
            REPORT["artifact_bytes_before_final"] = out.bytes
            try:
                result = out.json("verification.json", REPORT, 262144, final=True)
                out.json("ARTIFACT_MANIFEST.json",
                         {"schema": "neural-media-artifact-manifest-encoder-memory-q3-v1",
                          "files": list(out.files), "verification_sha256": result["sha256"],
                          "total_before_manifest": out.bytes, "output_cap": LIMIT},
                         262144, final=True)
            except BaseException as publication_error:
                if failed is None:
                    failed = publication_error
                print(json.dumps({"publication_failed": type(publication_error).__name__,
                                  "completed": False}), file=sys.stderr)
        else:
            print(json.dumps({"completed": False, "failure": REPORT.get("failure")}), file=sys.stderr)
    if failed is not None:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

