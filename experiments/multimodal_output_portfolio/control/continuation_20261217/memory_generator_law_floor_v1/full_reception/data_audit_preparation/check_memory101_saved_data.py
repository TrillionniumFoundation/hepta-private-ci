#!/usr/bin/env python3
"""Independent saved-data audit. No scientific module import or model execution."""
import collections
import hashlib
import io
import json
import math
import lzma
import resource
import signal
import time
import os
from pathlib import Path
import stat
import struct
import sys
import zipfile
from fractions import Fraction as Q

CONFIG_SHA = "0f52356d6caef1bafe8563fc40a56ad14ca1a3fa97019d332075102e4ac6d456"
OUTPUT = "/home/qian-qi/HeptaRuntimeTasks/ndu-memory101-independent-data-audit-20261218-v1/output_01"
DEADLINE = None
COUNTS = collections.Counter()
def check(tag, ok):
    if DEADLINE is not None and time.monotonic() >= DEADLINE:
        raise TimeoutError("independent data deadline")
    COUNTS[tag] += 1
    if not ok:
        raise ValueError(tag)
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def ident(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}
def no_dupes(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result
def parse(raw):
    return json.loads(raw, object_pairs_hook=no_dupes,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
def encoded(value, lf=False):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii") + (b"\n" if lf else b"")
def fraction(value):
    check("rational pair", isinstance(value, list) and len(value) == 2
          and all(type(x) is str for x in value))
    n, d = map(int, value)
    check("rational domain", d > 0 and max(abs(n).bit_length(), d.bit_length()) <= 4096)
    return Q(n, d)
def pair(x):
    return [str(x.numerator), str(x.denominator)]
def endpoint(x):
    return fraction([x["numerator"], x["denominator"]])
def read_local(path, cap, version=None):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        check("regular local file", stat.S_ISREG(before.st_mode) and before.st_nlink == 1
              and 0 <= before.st_size <= cap)
        observed_version = ":".join(str(x) for x in (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns))
        check("pinned local version", version is None or observed_version == version)
        raw = bytearray()
        while len(raw) < before.st_size:
            part = os.read(fd, min(65536, before.st_size-len(raw)))
            check("local complete read", bool(part))
            raw.extend(part)
        after = os.fstat(fd)
        fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_mode", "st_nlink")
        check("local stable read", all(getattr(before,k) == getattr(after,k) for k in fields))
        return bytes(raw)
    finally:
        os.close(fd)
def equivalent_tree(a, b):
    def normalized(x):
        y = dict(x); y["payload_storage"] = dict(y["payload_storage"])
        y["payload_storage"]["bundle"] = {k:v for k,v in y["payload_storage"]["bundle"].items() if k != "name"}
        return y
    return normalized(a) == normalized(b)
def lower_difference(old, new):
    d = endpoint(new["ce_interval"]["lower"])-endpoint(old["ce_interval"]["upper"])
    return {"new_minus_old_quantized_ce_lower": pair(d),
            "required_unquantized_margin": pair(Q(1,1<<32)),
            "strictly_accepted": d > Q(1,1<<32),
            "unquantized_ce_gain_lower": pair(d-Q(1,1<<32))}

def inspect_records(files, prefix, packets, fresh):
    records, contexts, all_paths, atoms = [], [], [], []
    uniform, incomplete_paths, payload_bytes = [Q(0)]*4, 0, 0
    modes = ["text", "image", "audio", "video"]
    for i, packet in enumerate(packets):
        stem = prefix + "/tree_%02d" % i
        tree = parse(files[stem+".json"])
        check("tree data binding", tree["video_id"] == packet["video_id"]
              and tree["targets_sha256"] == [x["sha256"] for x in packet["targets"]]
              and tree["requested_modalities"] == [True]*4)
        nodes, media, leaves = tree["policy_nodes"], tree["payloads"], tree["leaves"]
        check("tree namespace", tree["schema"] == "neural-media-complete-tree-payload-v1"
              and tree["source_record_schema"] == "neural-media-actual-tree-text-initial-memory-v1"
              and len(nodes) == 9 and len(media) == 76 and len(leaves) == 73)
        c = bytes.fromhex(tree["encoder_memory"]["f32_hex"])
        check("memory F32 domain", len(c) == 64
              and all(math.isfinite(x) and abs(x) <= 1 for x, in struct.iter_unpack("<f",c)))
        check("memory binding", tree["encoder_memory"]["sha256"] == sha(c)
              and tree["encoder_memory"]["source"] == "same tree model.initial output before actions"
              and tree["encoder_memory"]["policy_reads_memory_as_extra_feature"] is False
              and nodes[0]["state_f32_hex"] == c.hex()
              and tree["decoder_route"] == "text-initial-memory-v1"
              and tree["memory_is_not_a_cached_head_or_payload"] is True
              and tree["head_argument_is_before_innovation"] is True)
        for node in nodes:
            h = bytes.fromhex(node["state_f32_hex"])
            check("public state F32", len(h) == 64 and all(math.isfinite(x) and abs(x) <= 1
                  for x, in struct.iter_unpack("<f",h)))
            check("fixed memory per node", node["encoder_memory_f32_sha256"] == sha(c))
            p = struct.unpack("<5f", bytes.fromhex(node["policy_f32_hex"]))
            legal = node["legal_actions"]
            check("policy domains", legal == sorted(set(legal)) and bool(legal)
                  and all(type(j) is int and 0 <= j < 5 for j in legal)
                  and all(math.isfinite(x) and x > 0 for x in p))
            p = list(map(Q.from_float,p)); denominator = sum(p[j] for j in legal)
            norm = [p[j]/denominator if j in legal else Q(0) for j in range(5)]
            quota = [(16-len(legal))*q for q in norm]
            counts = [q.numerator//q.denominator for q in quota]
            n = 16-len(legal)-sum(counts)
            rank = sorted(legal,key=lambda j:(-(quota[j]-counts[j]),j))
            for j in rank[:n]:
                counts[j] += 1
            counts = [counts[j]+int(j in legal) for j in range(5)]
            check("policy integerization from saved F32", node["integer_counts"] == counts
                  and node["normalized_represented_probabilities"] == [pair(q) for q in norm])
        storage = tree["payload_storage"]
        check("complete original payload index", tree["payloads_fully_saved"] is True
              and storage["count"] == 76 and storage["deduplicated"] is False
              and len(storage["offsets"]) == 76)
        body = files[stem+".payloads.bin"] if fresh else None
        qualities, cursor = [], 0
        for j, item in enumerate(media):
            check("bounded contiguous original", storage["offsets"][j] == cursor
                  and type(item["bytes"]) is int and 0 <= item["bytes"] <= 32768)
            quality = fraction(item["quality"]); check("quality range", 0 <= quality <= 1)
            qualities.append(quality)
            ni = 0 if j < 4 or (j-4)%9 == 0 else (j-4)//9+1
            h = nodes[ni]["state_f32_hex"]; text = item["mode"] == "text"
            check("actual memory route metadata", item["emission_public_state_f32_hex"] == h
                  and item["model_head_argument_state_f32_hex"] == (c.hex() if text else h)
                  and item["text_uses_encoder_memory"] is text)
            if fresh:
                check("whole original payload SHA", ident(body[cursor:cursor+item["bytes"]])
                      == {"bytes":item["bytes"],"sha256":item["sha256"]})
            cursor += item["bytes"]
        check("19 canonical payloads per modality", [sum(p["mode"] == m for p in media) for m in modes] == [19]*4)
        if fresh:
            check("whole raw bundle", cursor == len(body)
                  and storage["bundle"] == {"name":stem+".payloads.bin",**ident(body)})
            payload_bytes += cursor

        k = nodes[0]["integer_counts"]
        law = [([0,1,2,3],["STOP"],0,64*k[4])]
        for branch in range(8):
            a, si = divmod(branch,2); sigma = [-1,1][si]
            first = 4+9*branch; ell = nodes[branch+1]["integer_counts"]
            current = [0,1,2,3]; current[a] = first
            law.append((current,[a,sigma,"STOP"],1,2*k[a]*ell[4]))
            for b in range(4):
                for j, tau in enumerate([-1,1]):
                    ids = current[:]; ids[b] = first+1+2*b+j
                    law.append((ids,[a,sigma,b,tau],2,k[a]*ell[b]))
        mu, weighted, fee_sum, reward_sum = [Q(0)]*4, [Q(0)]*4, Q(0), Q(0)
        mass_by_depth, incomplete_mass = [0]*3, 0
        for leaf, (ids,path,depth,count) in zip(leaves,law):
            check("complete leaf IDs and exact count law", leaf["payload_ids"] == ids
                  and leaf["path"] == path and leaf["depth"] == depth and leaf["count"] == count
                  and [media[j]["mode"] for j in ids] == modes)
            q = sum(qualities[j] for j in ids)/8 + min(qualities[j] for j in ids)/2
            fee = Q(8+5*depth+1+int(depth < 2),64)
            complete = all(media[j]["structural_complete"] for j in ids)
            reward = q-fee if complete else Q(-1)
            check("rational payoff and RNE Q32", leaf["quality"] == pair(q) and leaf["fee"] == pair(fee)
                  and leaf["reward"] == pair(reward) and leaf["reward_q32_raw"] == round(reward*(1<<32))
                  and leaf["structural_complete"] is complete)
            for mode,j in enumerate(ids):
                mu[mode] += qualities[j]; weighted[mode] += count*qualities[j]
            mass_by_depth[depth] += count
            incomplete_mass += count*int(not complete); incomplete_paths += int(not complete)
            fee_sum += count*fee; reward_sum += count*reward
            if count:
                atoms.append({"count":count,"reward_q32_raw":round(reward*(1<<32)),
                              "continuation_f64_bits":"0000000000000000"})
        check("per-context total law mass", sum(mass_by_depth) == 1024)
        uniform = [a+b for a,b in zip(uniform,mu)]
        contexts.append({"video_id":tree["video_id"],"targets_sha256":tree["targets_sha256"],
            "fixed_mu_quality":[pair(q/73) for q in mu],
            "policy_weighted_quality":[pair(q/1024) for q in weighted],
            "expected_fee":pair(fee_sum/1024),"expected_reward":pair(reward_sum/1024),
            "depth_mass":mass_by_depth,"incomplete_mass":incomplete_mass,"law_denominator":1024,
            "root_counts":k,"all_node_counts":[n["integer_counts"] for n in nodes]})
        records.append(tree); all_paths.append([x["path"] for x in leaves])
    exact_input = encoded({"eta_f64_bits":"3ff0000000000000","atoms":atoms})
    check("complete saved interval input", files[prefix+"/interval_input.json"] == exact_input
          and sum(x["count"] for x in atoms) == 8192)
    interval = parse(files[prefix+"/interval.json"])
    check("saved interval identities and scope", interval["input_sha256"] == sha(exact_input)
          and interval["total_count"] == 8192 and interval["atom_count"] == len(atoms)
          and interval["schema"] == "empirical-count-entropic-exact-input-interval-v1"
          and interval["interval_for_declared_exact_inputs"] is True
          and interval["input_provenance_verified"] is False and interval["population_error_bound"] is None
          and interval["production_adopted"] is False and interval["candidate_accepted"] is False
          and endpoint(interval["ce_interval"]["lower"]) <= endpoint(interval["ce_interval"]["upper"]))
    content = {"schema":"fixed-uniform-canonical-path-content-v1","contexts":8,
        "paths_per_context":73,"denominator":584,"canonical_paths_sha256":sha(encoded(all_paths)),
        "quality_means":[pair(q/584) for q in uniform],"incomplete_path_count":incomplete_paths,
        "policy_counts_used_as_mu":False,"context_ids":[r["video_id"] for r in records]}
    check("fixed uniform means from all canonical paths", parse(files[prefix+"/content.json"]) == content)
    metrics = {"schema":"memory-generator-law-floor-cohort-metrics.v1","contexts":contexts,
        "fixed_mu_quality":[pair(sum(fraction(r["fixed_mu_quality"][j]) for r in contexts)/8) for j in range(4)],
        "policy_weighted_quality":[pair(sum(fraction(r["policy_weighted_quality"][j]) for r in contexts)/8) for j in range(4)],
        "expected_fee":pair(sum(fraction(r["expected_fee"]) for r in contexts)/8),
        "expected_reward":pair(sum(fraction(r["expected_reward"]) for r in contexts)/8),
        "incomplete_mass":sum(r["incomplete_mass"] for r in contexts),
        "law_denominator":8192,"fixed_mu_denominator":584,
        "qualities_recomputed_from_saved_rational_fields_only":True,"natural_population_guarantee":False}
    return {"trees":records,"interval":interval,"content":content,"metrics":metrics,
            "fresh_payload_bytes":payload_bytes,"positive_atoms":len(atoms)}

def check_floors(metrics, fixed, recorded):
    failures = []
    for i, context in enumerate(metrics["contexts"]):
        check("floor context identity", context["video_id"] == fixed["rows"][i]["video_id"])
        for mode in range(4):
            q = fraction(context["policy_weighted_quality"][mode])
            threshold = fixed["rows"][i]["policy_law_quality_floor"][mode]
            delta = q-fraction(threshold)
            row = {"video_id":context["video_id"],"modality":mode,
                "candidate":pair(q),"floor":threshold,"difference":pair(delta),"passed":delta >= 0}
            check("exact conditional floor row", row == recorded["rows"][4*i+mode])
            if delta < 0:
                failures.append(row)
    check("32 exact floor conjunction", len(recorded["rows"]) == 32
          and recorded["passed"] is (not failures) and recorded["tolerance"] == ["0","1"])
    return failures

def audit(config):
    check("explicit completed archive binding", config["schema"] == "hepta.memory101.independent-saved-data-input.v1")
    root = Path(OUTPUT)
    run_raw = config["fixed_run_original_utf8"].encode()
    bank_raw = config["fixed_bank_original_utf8"].encode()
    check("fixed RUN raw SHA", sha(run_raw) == "1de736ef6ed62ee9698109c0ee776c5415b4a456d13091b880b39bd315a90ef1")
    check("fixed BANK raw SHA", sha(bank_raw) == "909d479dfe4b72615bbafa36ea5973dda1266cf816abdca74e978b0226fa644c")
    run, bank = parse(run_raw), parse(bank_raw)
    check("continuation preserves no-LF framing", sha(encoded(run["generator_continuation"]))
          == "b63107bf45e468c16c6e585df72499e4a3375f484ae340feadc547284711d01e")
    pin = config["xz_pin"]
    compressed = read_local(pin["path"],pin["bytes"],pin["version"])
    check("whole pinned XZ", ident(compressed) == {"bytes":pin["bytes"],"sha256":pin["sha256"]})
    decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ,memlimit=64<<20)
    archive = decoder.decompress(compressed,max_length=config["raw_zip"]["bytes"]+1)
    check("bounded single CRC64 stream without trailing data", decoder.eof
          and not decoder.unused_data and decoder.check == lzma.CHECK_CRC64)
    check("complete raw ZIP identity", ident(archive) == config["raw_zip"])
    del decoder,compressed
    caps = config["child_caps"]
    expected = {"calculation/"+n for n in caps} | {
        "child.stderr","child.stdout","child_phase.json","parent_receipt.json","ARTIFACT_MANIFEST.json"}
    check("expected exact101 domain", len(caps) == 96 and len(expected) == 101)
    files = {}
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        entries = z.infolist()
        check("unique exact ZIP names", len(entries) == 101
              and {x.filename for x in entries} == expected and not z.comment)
        check("bounded expanded ZIP", sum(x.file_size for x in entries) == 36307634)
        for item in entries:
            check("plain bounded ZIP member", item.compress_type == zipfile.ZIP_STORED
                  and not item.flag_bits & 1 and not item.extra and not item.comment
                  and not item.is_dir() and 0 <= item.file_size <= 4<<20
                  and stat.S_IFMT(item.external_attr >> 16) in (0,stat.S_IFREG))
            files[item.filename] = z.read(item)
            check("complete CRC-checked member", len(files[item.filename]) == item.file_size)
    manifest = parse(files["ARTIFACT_MANIFEST.json"])
    check("outer original manifest fixed SHA", sha(files["ARTIFACT_MANIFEST.json"])
          == "98f18d69b693223edf81b0220c9f59f30709e8edbb87df8960b240f11b8dd671")
    check("outer namespace and hashes", manifest["files"] == {
        n:ident(raw) for n,raw in files.items() if n != "ARTIFACT_MANIFEST.json"})
    check("manifest reports self exclusion", manifest["manifest_excludes_itself"] is True)
    for n,pin in config["already_received_small_originals"].items():
        check("normal small original equals archive", ident(files[n]) == pin)
    child = {n[len("calculation/"):]:raw for n,raw in files.items() if n.startswith("calculation/")}
    for n,cap in caps.items():
        check("declared child per-file caps", len(child[n]) <= cap)
    check("same whole output limit", sum(map(len,files.values())) <= 96<<20)
    child_manifest = parse(child["ARTIFACT_MANIFEST.json"])
    expected_child = {n:{"name":n,**ident(raw)} for n,raw in child.items() if n != "ARTIFACT_MANIFEST.json"}
    check("95 child manifest rows", len(child_manifest["files"]) == 95
          and {x["name"]:x for x in child_manifest["files"]} == expected_child
          and child_manifest["verification_sha256"] == sha(child["verification.json"])
          and child_manifest["total_before_manifest"] == sum(x["bytes"] for x in expected_child.values()))
    verification = parse(child["verification.json"])
    expected_prefix = {n:x for n,x in expected_child.items() if n != "verification.json"}
    check("94 pre-final originals", len(verification["artifact_prefix"]) == 94
          and {x["name"]:x for x in verification["artifact_prefix"]} == expected_prefix
          and verification["artifact_bytes_before_final"] == sum(x["bytes"] for x in expected_prefix.values()))
    check("frozen science source closure", verification["source_manifest_sha256"]
          == "72da1022a200f85e714df44c85cb4e125d859945e444a8bb7943108e43b0c30c"
          and verification["source_sha256"] == config["scientific_source_shas"])
    check("complete finite scope", verification["completed"] is True
          and verification.get("failure") is None and verification["deployment_accepted"] is False
          and verification["natural_population_improvement_established"] is False
          and verification["full_neural_global_optimality_established"] is False)
    parent, phase = parse(files["parent_receipt.json"]), parse(files["child_phase.json"])
    check("actual completed original process", parent["passed"] is True and parent["group_absent"] is True
          and phase["complete"] is True and phase["exit_code"] == 0 and phase["timeout"] is False
          and phase["automatic_retries"] == 0 and phase["group_absent"] is True)
    for stream in ("stdout","stderr"):
        check("actual child logs", ident(files["child."+stream]) == phase["logs"][stream])
    check("parent verification raw binding", parent["child_result"]["verification"] == ident(child["verification.json"]))
    decision, functional = parse(child["decision.json"]), parse(child["functional_models.json"])
    cp = {role:child["checkpoints/"+role+".f32le"] for role in ("incumbent","proposed","retained")}
    layouts = {role:parse(child["checkpoints/"+role+".layout.json"]) for role in cp}
    for role, raw in cp.items():
        check("full checkpoint layout and policy", len(raw) == 3308492
              and sha(raw[57088:57548]) == "dc100bc72193e2615e83e28b01e9ea1767b5ca745df17eab45087453cc52965d"
              and raw[57088:57548] == cp["incumbent"][57088:57548]
              and layouts[role]["sha256"] == sha(raw) and layouts[role]["parameters"] == 827123
              and layouts[role]["static_output_feedback"] is False
              and layouts[role]["layout"] == layouts["incumbent"]["layout"])
        check("all complete checkpoint F32 finite and boxed",
              all(math.isfinite(x) and abs(x) <= 4 for x, in struct.iter_unpack("<f",raw)))
    check("retained full literal incumbent", not decision["committed"]
          and cp["retained"] == cp["incumbent"] and layouts["retained"] == layouts["incumbent"]
          and sha(cp["incumbent"]) == "95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2")
    for role, dkey in (("incumbent","old_functional_model"),("proposed","proposed_functional_model"),("retained","retained_functional_model")):
        model = dict(decision[dkey]); model_id = model.pop("identity_sha256")
        check("complete functional identity", sha(encoded(model,True)) == model_id
              and model["checkpoint_sha256"] == sha(cp[role])
              and model["model_source_sha256"] == (config["new_model_sha"] if role == "proposed" else config["old_model_sha"])
              and model["codec_source_sha256"] == config["scientific_source_shas"]["neural_media_codecs.py"]
              and model["tree_route_source_sha256"] == config["scientific_source_shas"]["neural_media_tree.py"]
              and model["tree_entrypoint"] == "build_tree_text_memory"
              and model["route"] == "text-initial-memory-v1")
    check("HOLD actual old class tuple", functional["incumbent"] == functional["retained"]
          == decision["old_functional_model"] == decision["retained_functional_model"]
          and functional["candidate"] == decision["proposed_functional_model"]
          and decision["retained_class_is_legacy_on_HOLD"] is True)
    check("source prefix mapping", parse(child["source_execution_mapping.json"]) == config["execution_source_mapping"]
          == functional["execution_sources"])
    packets = {split:[p for p in bank["packets"] if p["split"] == split] for split in ("train","eval")}
    check("fixed train and development", len(packets["train"]) == len(packets["eval"]) == 8
          and verification["training_contexts"] == [x["video_id"] for x in packets["train"]]
          and verification["development_contexts"] == [x["video_id"] for x in packets["eval"]])
    cohorts = {}
    for name,split,fresh in (("reference/memory_train","train",False),("train_baseline","train",True),
                            ("train_candidate","train",True),("reference/memory_dev","eval",False),
                            ("retained_dev","eval",True)):
        cohorts[name] = inspect_records(child,name,packets[split],fresh)

    for old,new in (("reference/memory_train","train_baseline"),("reference/memory_dev","retained_dev")):
        check("prior and fresh retained cohort same data", all(equivalent_tree(a,b) for a,b in zip(cohorts[old]["trees"],cohorts[new]["trees"]))
              and cohorts[old]["interval"] == cohorts[new]["interval"]
              and cohorts[old]["content"] == cohorts[new]["content"]
              and cohorts[old]["metrics"] == cohorts[new]["metrics"])
    quality = parse(child["train_quality.json"])
    baseline,candidate,olddev,retained = [cohorts[n] for n in ("train_baseline","train_candidate","reference/memory_dev","retained_dev")]
    check("full training summaries", quality["baseline"] == baseline["metrics"]
          and quality["candidate"] == candidate["metrics"]
          and quality["fixed_floors"] == run["generator_continuation"]["quality_floors"])
    f0 = check_floors(baseline["metrics"],quality["fixed_floors"],quality["fresh_baseline_floor_equality"])
    check("baseline32 equalities", not f0 and all(fraction(x["difference"]) == 0
          for x in quality["fresh_baseline_floor_equality"]["rows"]))
    failed_floors = check_floors(candidate["metrics"],quality["fixed_floors"],quality["candidate_actual_law_floor_gate"])
    check("same32 decision rows", decision["quality_floor_gate"] == quality["candidate_actual_law_floor_gate"]
          and quality["candidate_CE_and_floors_use_same_full_law"] is True)
    ce = lower_difference(baseline["interval"],candidate["interval"])
    check("strict CE lower subtraction", decision["finite_pairwise"] == ce)
    check("acceptance exactly CE and32 floors", decision["new_protocol_commit"] == decision["committed"]
          == (ce["strictly_accepted"] and not failed_floors)
          and decision["new_law_floor_pass"] == (not failed_floors)
          and decision["legacy_B_pass"] is False and decision["legacy_CE_and_B_pass"] is False
          and decision["old_strict_B_reclassified_as_pass"] is False)
    legacy = decision["historical_uniform_strict_B"]
    before,after = baseline["content"]["quality_means"],candidate["content"]["quality_means"]
    check("separate unchanged legacy B", legacy["quality_before"] == before and legacy["quality_after"] == after
          and legacy["quality_gain"] == [pair(fraction(b)-fraction(a)) for a,b in zip(before,after)]
          and before[0] == after[0] == ["1","1"] and legacy["content_gate_passed"] is False)
    dev = parse(child["development_observation.json"])
    check("full development summaries", dev["baseline"] == olddev["metrics"]
          and dev["retained"] == retained["metrics"] and dev["baseline"] == dev["retained"]
          and dev["finite_pairwise"] == lower_difference(olddev["interval"],retained["interval"])
          and dev["retained_functional_model"] == decision["retained_functional_model"])
    check("development not selection saved flags", verification["development_loaded_for_model_after_saved_decision"] is True
          and decision["selection_uses_development"] is False and dev["used_for_selection"] is False
          and dev["new_candidate_generated_from_development"] is False)
    check("full verification copies", verification["decision"] == decision
          and verification["quality_measures"] == quality and verification["development_observation"] == dev)
    proposal = parse(child["proposal.json"])
    for k,v in config["proposal_fixed_fields"].items():
        check("proposal "+k, proposal[k] == v)
    check("proposal actual checkpoint binding", proposal["old_checkpoint_sha256"] == sha(cp["incumbent"])
          and proposal["candidate_checkpoint_sha256"] == sha(cp["proposed"])
          and proposal["frozen_policy_sha256"] == sha(cp["proposed"][57088:57548]))
    prior,gradient_matches = config["prior_validation_gradient_map"],[]
    for actual,saved in zip(proposal["gradient_blocks"],prior["gradient_blocks"]):
        check("generator gradient block", actual["name"] == saved["name"]
              and actual["gradient_bytes"] == saved["bytes"] and len(actual["gradient_sha256"]) == 64)
        gradient_matches.append(actual["gradient_sha256"] == saved["sha256"])
    check("complete14 gradient blocks", len(proposal["gradient_blocks"]) == 14
          and sum(x["gradient_bytes"] for x in proposal["gradient_blocks"]) == 3308032)
    def f64(text):
        check("F64 encoding", type(text) is str and len(text) == 16)
        x = struct.unpack(">d",bytes.fromhex(text))[0]
        check("finite F64", math.isfinite(x))
        return x
    norm,scale = map(f64,(proposal["gradient_l2_f64_bits"],proposal["scale_f64_bits"]))
    check("reported norm scaling", norm >= 0 and scale == (1/8)/max(1,norm))
    repair = proposal["root_text_repair"]
    check("full saved repair", verification["proposal_work"] == repair
          and repair["schema"] == "post-soft-three-root-hildreth-slot-batch-v2"
          and repair["method"] == "persistent-nnqp2-slot-batch-v2" and repair["applied"] is True
          and repair["solver_stop"] == "completed_fixed_sweeps" and repair["sweeps_completed"] == 64
          and repair["solver_cpu_cap_seconds"] == 4 and repair["solver_wall_cap_seconds"] == 8)
    check("complete reported repair schedule", repair["slot_batch_calls"] == repair["slot_batches_scored"] == 1536
          and repair["root_head_calls"] == repair["root_byte_decodes"] == 48
          and repair["root_initial_calls"] == 16 and repair["private_feature_views_constructed"] == 24)
    check("reported soft-centered radius", repair["combined_edit_radius"] == "8"
          and int(repair["radius_squared_integer_bound"]) == 64*(1<<298)
          and 0 <= int(repair["edit_squared_integer_units_2pow_minus298"]) <= 64*(1<<298)
          and repair["soft_checkpoint_saved"] is False
          and repair["external_radius_replay_from_final_checkpoint_alone"] is False)
    check("24 before and after probes", len(repair["before"]) == len(repair["after"]) == 24)
    for stage in ("before","after"):
        for i,row in enumerate(repair[stage]):
            check("saved root probe target", row[0] == i and len(row) == 6 and row[5] is True
                  and sha(bytes.fromhex(row[2])) == row[3]
                  and row[3] == packets["train"][i//3]["targets"][0]["sha256"])
            check("reported legal margin", int(row[4]) >= (1<<141))

    def f32_units(word):
        exponent, mantissa = (word >> 23) & 255, word & 0x7fffff
        check("exact finite displacement operand", exponent != 255)
        magnitude = mantissa if exponent == 0 else (8388608 + mantissa) << (exponent - 1)
        return -magnitude if word >> 31 else magnitude
    changed, squared = 0, 0
    for (left,),(right,) in zip(struct.iter_unpack("<I",cp["incumbent"]),
                                struct.iter_unpack("<I",cp["proposed"])):
        changed += left != right
        squared += (f32_units(right)-f32_units(left))**2
    distance = parse(child["checkpoint_distances.json"])
    expected_distance = {"old_sha256":sha(cp["incumbent"]), "new_sha256":sha(cp["proposed"]),
        "changed_F32_words":changed, "squared_norm_integer":str(squared),
        "squared_norm_scale_exponent":-298, "is_a_new_total_radius_acceptance_gate":False,
        "repair_R8_center_is_post_soft_candidate_not_incumbent":True}
    check("complete exact F32 checkpoint displacement",
          distance["incumbent_to_candidate"] == expected_distance
          and distance["retained_checkpoint_sha256"] == sha(cp["retained"]))
    check("previous actual gradient block join", all(gradient_matches)
          and proposal["gradient_commitment_sha256"] == prior["reconstructed_commitment_sha256"])
    check("new run does not contain full gradients", proposal["full_gradient_arrays_saved"] is False)
    new_cohorts = [cohorts[n] for n in ("train_baseline","train_candidate","retained_dev")]
    check("complete fresh24 trees and1824 raw originals", sum(len(x["trees"]) for x in new_cohorts) == 24
          and sum(len(t["payloads"]) for x in new_cohorts for t in x["trees"]) == 1824)
    for key,value in {"actual_tree_count":24,"strict_batch_count":3,"proposal_calls":1,
        "canonical_tree_payloads_saved":1824,"canonical_tree_payload_bundle_files":24,
        "canonical_tree_head_emissions":1824,"canonical_tree_byte_decodes":1824,
        "full_checkpoint_count":3,"full_checkpoint_bytes":9925476,
        "actual_policy_calls":216,"actual_advance_calls":192,"actual_initial_calls":24,
        "exact_leaf_scores":1752,"surrogate_autograd_calls":1,
        "cached_tree_records_reused":16,"cached_interval_reports_reused":2,
        "cached_interval_enclose_calls":0,"observed_extra_candidate_attempts":0}.items():
        check("saved schedule "+key, verification[key] == value)
    check("actual strict atom total", verification["strict_positive_atoms"]
          == sum(x["positive_atoms"] for x in new_cohorts))
    check("actual raw payload byte total", verification["canonical_tree_payload_bytes"]
          == sum(x["fresh_payload_bytes"] for x in new_cohorts))
    changes = []
    for i,(before,after) in enumerate(zip(baseline["trees"],candidate["trees"])):
        for j,(a,b) in enumerate(zip(before["policy_nodes"],after["policy_nodes"])):
            if a["integer_counts"] != b["integer_counts"]:
                changes.append({"video_id":before["video_id"],"canonical_node_index":j,
                                "before":a["integer_counts"],"after":b["integer_counts"]})
    report = {
      "schema":"hepta.memory101.independent-saved-data-audit.v1",
      "passed":True,"execution_location":"remote-desktop-pure-data",
      "validator_source":ident(read_local(__file__,65536)),
      "fixed_input_sha256":CONFIG_SHA,
      "archive":{"raw_zip":ident(archive),"xz":config["xz_pin"],
                 "original_files":len(files),"original_bytes":sum(map(len,files.values())),
                 "outer_manifest":ident(files["ARTIFACT_MANIFEST.json"]),
                 "child_manifest":ident(child["ARTIFACT_MANIFEST.json"])},
      "originals":{n:ident(raw) for n,raw in files.items()},
      "checkpoint_identities":{role:ident(raw) for role,raw in cp.items()},
      "fixed_policy":ident(cp["incumbent"][57088:57548]),
      "functional_models":functional,
      "train":{"fresh_baseline_matches_prior_records":True,"baseline32_exact":True,
               "failed_floors":failed_floors,"strict_CE":ce,"new_protocol_commit":False,
               "legacy_B_pass":False,"legacy_CE_and_B_pass":False,
               "saved_rational_metrics":quality},
      "development":{"baseline_equals_retained":True,"saved_summary":dev,
                     "source_and_saved_flag_order_only_not_independent_clock_trace":True},
      "fresh_media":{"trees":24,"bundles":24,"segments":1824,
                     "bytes":sum(x["fresh_payload_bytes"] for x in new_cohorts),
                     "SHA_verified":True,"codec_or_quality_reexecution":False},
      "fresh_strict_input_bindings":{n:{"interval":ident(child[n+"/interval.json"]),
                       "input":ident(child[n+"/interval_input.json"]),
                       "positive_atoms":cohorts[n]["positive_atoms"]}
                 for n in ("train_baseline","train_candidate","retained_dev")},
      "policy_count_changes_same_canonical_position":{"changed_nodes":len(changes),"rows":changes,
                          "same_history_claimed":False},
      "exact_checkpoint_displacement":distance,
      "gradient_provenance":{"all14_saved_block_SHA_equal_prior_validation":all(gradient_matches),
          "prior_raw_gradient_original":{k:prior[k] for k in ("source_git","source_sha256","source_bytes")},
          "commitment":proposal["gradient_commitment_sha256"],
          "new101_full_gradient_arrays_saved":False,
          "new_soft_checkpoint_or_full_logits_reconstructed":False,
          "reported_gradient_norm_f64":norm,"reported_scale_f64":scale},
      "repair":{"reported_completed_sweeps":64,"reported_slot_batches":1536,
                "saved24_before_and_after_target_fields_checked":True,
                "private_features_logits_soft_checkpoint_absent":True,
                "independent_margin_or_soft_radius_replay":False},
      "reported_process_usage":parent["usage_before_publication"],
      "scope":{"CRC_and_all_original_SHA":True,"saved_F32_counts_exactly_reconstructed":True,
               "all_canonical_leaf_laws_fees_and_Q32_reconstructed":True,
               "saved_rational_quality_sums_reconstructed":True,
               "exp_or_log_or_interval_engine_executed":False,
               "model_encoder_actor_decoder_codec_or_optimizer_executed":False,
               "population_guarantee":False,"production_authority":False},
      "checks_before_report_cap":{"count":sum(COUNTS.values()),"categories":dict(COUNTS)}
    }
    data = encoded(report,True)
    check("bounded complete report", len(data) <= 1<<20)
    return root,report,data

def main():
    global DEADLINE
    started_wall, started_cpu = time.monotonic(), time.process_time()
    DEADLINE = started_wall + 100
    resource.setrlimit(resource.RLIMIT_CPU,(100,101))
    resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(2<<20,2<<20))
    signal.alarm(110)
    config_raw = sys.stdin.buffer.read((256<<10)+1)
    check("bounded configuration stdin", len(config_raw) <= 256<<10)
    config = parse(config_raw)
    check("configuration raw binding", sha(config_raw) == CONFIG_SHA)
    root = Path(OUTPUT)
    root.mkdir(parents=True,exist_ok=False)
    failure = None; report = None
    try:
        _,report,data = audit(config)
        with (root/"REPORT.json").open("xb") as f:
            f.write(data); f.flush(); os.fsync(f.fileno())
        final = {"schema":"hepta.memory101.independent-saved-data-final.v1",
            "passed":True,"report":ident(data),"checks":sum(COUNTS.values()),
            "wall_seconds_before_publication":time.monotonic()-started_wall,
            "cpu_seconds_before_publication":time.process_time()-started_cpu,
            "maxrss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
            "atomic_directory_snapshot_or_durability_claimed":False}
    except Exception as exc:
        failure = {"type":type(exc).__name__,"message":str(exc)[:2048]}
        final = {"schema":"hepta.memory101.independent-saved-data-final.v1",
            "passed":False,"failure":failure,"checks_before_failure":dict(COUNTS),
            "wall_seconds_before_publication":time.monotonic()-started_wall,
            "cpu_seconds_before_publication":time.process_time()-started_cpu}
    raw = encoded(final,True)
    if len(raw) > 1<<20:
        raise ValueError("bounded final record")
    with (root/"FINAL.json").open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()
    raise SystemExit(0 if failure is None else 2)

if __name__ == "__main__":
    main()
