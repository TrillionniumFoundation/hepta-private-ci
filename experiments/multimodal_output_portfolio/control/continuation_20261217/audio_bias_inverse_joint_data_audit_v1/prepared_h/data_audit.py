#!/usr/bin/env python3
"""Independent saved-data audit of failed59 and recovery44; no scientific module import."""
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

CONFIG_SHA = "414ccf3ca33d4bd66d65765494965659e19dd792901bb4a753bfb19622f1c41b"
OUTPUT = "/home/qian-qi/HeptaRuntimeTasks/ndu-inverse59-recovery44-data-audit-20261218-v1/output_01"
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

def load_archive(spec, count, complete):
    terminal_raw = spec["normal_terminal_original_utf8"].encode()
    check("normal terminal raw identity", ident(terminal_raw)
          == {k:spec["normal_terminal_identity"][k] for k in ("bytes","sha256")})
    terminal = parse(terminal_raw)
    check("bound actual terminal state", terminal["job_id"] == (
          "1a29038a7a0-774e-9d1a" if complete else "1a290260670-774e-9c4d")
          and terminal["state"] == ("succeeded" if complete else "failed")
          and terminal["exit_code"] == (0 if complete else 1)
          and terminal["timed_out"] is False and terminal["automatic_retry"] is False
          and terminal["output_complete"] is True and terminal["output_durable"] is True
          and terminal["cancelled"] is False and terminal["terminal_publication_confirmed"] is True)
    pin = spec["xz"]
    compressed = read_local(pin["path"],pin["bytes"],pin["version"])
    check("complete pinned XZ", ident(compressed) == {k:pin[k] for k in ("bytes","sha256")})
    decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ,memlimit=64<<20)
    archive = decoder.decompress(compressed,max_length=spec["zip"]["bytes"]+1)
    check("bounded single CRC64 stream", decoder.eof and not decoder.unused_data
          and decoder.check == lzma.CHECK_CRC64 and ident(archive) == spec["zip"])
    del decoder,compressed
    expected = {x["name"]:{k:x[k] for k in ("bytes","sha256")} for x in spec["originals"]}
    check("fixed original namespace count", len(expected) == len(spec["originals"]) == count
          and sum(x["bytes"] for x in expected.values()) == spec["raw_bytes"])
    files = {}
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        entries,cursor,central = z.infolist(),0,0
        check("exact ZIP namespace", len(entries) == len({x.filename for x in entries}) == count
              and {x.filename for x in entries} == set(expected) and not z.comment)
        for item in entries:
            name = item.filename
            check("ordinary bounded ZIP entry", name and not name.startswith("/") and "\\" not in name
                  and all(p not in ("",".","..") for p in name.split("/")) and not item.is_dir()
                  and item.compress_type == zipfile.ZIP_STORED and not item.flag_bits & 9
                  and not item.extra and not item.comment and 0 <= item.file_size <= 4<<20
                  and item.compress_size == item.file_size and item.header_offset == cursor
                  and stat.S_IFMT(item.external_attr >> 16) in (0,stat.S_IFREG))
            raw = z.read(item)
            check("complete CRC and per-original SHA", ident(raw) == expected[name])
            files[name] = raw
            cursor += 30+len(name.encode())+len(raw)
            central += 46+len(name.encode())
        check("no ZIP prefix or tail", z.start_dir == cursor and cursor+central+22 == len(archive)
              and sum(map(len,files.values())) == spec["raw_bytes"])
    check("exact original manifest bytes", files["ARTIFACT_MANIFEST.json"] == spec["manifest_original_utf8"].encode())
    manifest = parse(files["ARTIFACT_MANIFEST.json"])
    declared = {x["name"]:x for x in manifest["files"]}
    actual = {n:{"name":n,**ident(v)} for n,v in files.items() if n != "ARTIFACT_MANIFEST.json"}
    check("full manifest namespace and hashes", len(manifest["files"]) == len(declared) == count-1
          and declared == actual and manifest["manifest_excludes_itself"] is True
          and manifest["complete"] is complete and manifest["total_before_manifest"] == sum(x["bytes"] for x in actual.values()))
    receipt = parse(files[spec["receipt_name"]])
    prefix = {n:x for n,x in actual.items() if n != spec["receipt_name"]}
    check("complete receipt prefix", len(receipt["completed_before_receipt"]) == len(prefix)
          and {x["name"]:x for x in receipt["completed_before_receipt"]} == prefix
          and receipt["bytes_before_receipt"] == sum(x["bytes"] for x in prefix.values())
          and receipt["complete"] is complete and receipt["program_exit_code"] == terminal["exit_code"])
    for name,pin in spec["small"].items():
        check("prior normal small original equals archive", ident(files[name]) == pin)
    return files,manifest,receipt,terminal

def checkpoint_checks(failed, recovery):
    cp = {"incumbent":failed["checkpoints/incumbent.f32le"],
          "proposed":failed["checkpoints/proposed.f32le"],
          "retained":recovery["checkpoints/retained.f32le"]}
    layouts = {role:parse((failed if role != "retained" else recovery)["checkpoints/"+role+".layout.json"])
               for role in cp}
    for role,raw in cp.items():
        layout = layouts[role]
        check("complete finite boxed F32 checkpoint", len(raw) == 3308492
              and layout["parameters"] == 827123 and layout["sha256"] == sha(raw)
              and layout["static_output_feedback"] is False
              and all(math.isfinite(x) and abs(x) <= 4 for x, in struct.iter_unpack("<f",raw)))
        cursor = 0
        for block in layout["layout"]:
            check("contiguous parameter block", block["offset"] == cursor
                  and block["bytes"] > 0 and block["bytes"] == 4*math.prod(block["shape"]))
            cursor += block["bytes"]
        check("complete layout coverage", cursor == len(raw) and layout["layout"] == layouts["incumbent"]["layout"])
    old,new = cp["incumbent"],cp["proposed"]
    check("fixed incumbent and candidate weights", sha(old) == "95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2"
          and sha(new) == "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8")
    check("only head2 bias block differs", old[:2408908] == new[:2408908] and old[2472908:] == new[2472908:]
          and [x for x in layouts["incumbent"]["layout"] if x["name"] == "head2_b"]
          == [{"name":"head2_b","shape":[16000],"offset":2408908,"bytes":64000}])
    check("115 policy words unchanged", old[57088:57548] == new[57088:57548] == cp["retained"][57088:57548]
          and sha(new[57088:57548]) == "dc100bc72193e2615e83e28b01e9ea1767b5ca745df17eab45087453cc52965d")
    inverse = parse(failed["inverse_queries.json"])
    found,z = inverse["found_pairs"],inverse["residual_pcm"]
    check("saved complete inverse return", inverse["actual_head_calls"] == 5472
          and len(found) == len(inverse["attempts"]) == 64 and len(z) == 16000
          and all(type(x) is int and abs(x) <= 1024 for x in z))
    menu = parse(failed["input_admission.json"])["selected_menu"]
    check("complete selected64 menu", len(menu) == 64)
    bins = [(16000*k//15,16000*(k+1)//15) for k in range(15)]
    expected,used = [0]*16000,set()
    for p,original in zip(found,menu):
        i,j,sign,d = [p[k] for k in ("i","j","sign","d")]
        check("complete actual64 original pairs", all(type(x) is int for x in (i,j,sign,d))
              and any(a <= i < j < b for a,b in bins) and i not in used and j not in used
              and sign in (-1,1) and 1 <= d <= 1024 and p["level"] == 0
              and all(p[k] == original[k] for k in ("i","j","sign","d")))
        used.update((i,j));expected[i],expected[j] = sign*d,-sign*d
    check("zero-bin common residual", z == expected and all(sum(z[a:b]) == 0 for a,b in bins))
    def units(word):
        sign,e,m = word >> 31,(word >> 23)&255,word&8388607
        check("finite exact F32 word", e != 255)
        v = m if e == 0 else (8388608+m) << (e-1)
        return -v if sign else v
    rows,squared = [],0
    for i in range(16000):
        offset = 2408908+4*i
        a,b = old[offset:offset+4],new[offset:offset+4]
        if a == b:
            continue
        check("changed bias coordinate was realized", i in used)
        delta = units(struct.unpack("<I",b)[0])-units(struct.unpack("<I",a)[0])
        squared += delta*delta
        rows.append({"coordinate":i,"byte_offset":offset,"old_f32_hex":a.hex(),"new_f32_hex":b.hex()})
    changes = {"schema":"audio-bias-full-checkpoint-diff.v1","old_sha256":sha(old),
        "candidate_sha256":sha(new),"all_other_parameter_bytes_unchanged":True,
        "frozen_policy_sha256":sha(new[57088:57548]),"changed_F32_words":len(rows),"rows":rows,
        "squared_norm_integer":str(squared),"squared_norm_scale_exponent":-298,"parameter_box":[-4,4],
        "R8_enforced":False,"PCM_residual_norm_is_not_a_parameter_norm":True}
    check("saved exact complete checkpoint diff", len(rows) == 128 and changes == parse(failed["head2_bias_changes.json"]))
    return cp,layouts,inverse,changes

def content_comparison(old, new):
    before, after = old["quality_means"], new["quality_means"]
    gains = [fraction(b)-fraction(a) for a,b in zip(before,after)]
    check("same full uniform canonical domain", old["canonical_paths_sha256"] == new["canonical_paths_sha256"]
          and old["context_ids"] == new["context_ids"] and old["denominator"] == new["denominator"] == 584
          and len(before) == len(after) == 4)
    strict = all(x > 0 for x in gains)
    return {"schema":"actual-completion-and-content-gate-v1","quality_before":before,
        "quality_after":after,"quality_gain":[pair(x) for x in gains],
        "all_modalities_strictly_improved":strict,"all_candidate_paths_complete":new["incomplete_path_count"] == 0,
        "candidate_incomplete_path_count":new["incomplete_path_count"],
        "content_gate_passed":strict and new["incomplete_path_count"] == 0,
        "mu_denominator":584,"canonical_paths_sha256":old["canonical_paths_sha256"],
        "context_ids":old["context_ids"],"strict_per_modality_threshold":["0","1"],
        "selection_uses_evaluation_targets":False,"incomplete_path_locations_preserved_in_actual_trees":True}

def functional(checkpoint):
    value = {"schema":"neural-media-functional-model.v1","checkpoint_sha256":sha(checkpoint),
        "model_source_sha256":"4a171e8563d4b87ebf1557560a1a6c6b737e8ee1908a8d7685bb9f99c63d61f8",
        "codec_source_sha256":"628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36",
        "tree_route_source_sha256":"d16dfa15cbf24f548c3d83e1c9339c80585230cd53c4a472a749c68138e5f97d",
        "tree_entrypoint":"build_tree_text_memory","route":"text-initial-memory-v1"}
    return {**value,"identity_sha256":sha(encoded(value,True))}

def saved_train_invariants(files, old, new, residual):
    counts, audio = 0, 0
    header = (b"RIFF"+struct.pack("<I",32036)+b"WAVEfmt "
              +struct.pack("<IHHIIHH",16,1,1,16000,32000,2,16)+b"data"+struct.pack("<I",32000))
    for i,(a,b) in enumerate(zip(old,new)):
        check("saved unchanged encoder memory", a["encoder_memory"] == b["encoder_memory"])
        check("saved unchanged policy state and counts",
              [{k:v for k,v in n.items() if k != "public_history_sha256"} for n in a["policy_nodes"]]
              == [{k:v for k,v in n.items() if k != "public_history_sha256"} for n in b["policy_nodes"]])
        check("saved unchanged branch law",
              [{k:v for k,v in n.items() if k != "public_key"} for n in a["first_branches"]]
              == [{k:v for k,v in n.items() if k != "public_key"} for n in b["first_branches"]])
        for x,y in zip(a["leaves"],b["leaves"]):
            check("saved same canonical leaf count law", all(x[k] == y[k] for k in ("path","payload_ids","depth","count")))
        ab = files["train_baseline/tree_%02d.payloads.bin" % i]
        bb = files["train_candidate/tree_%02d.payloads.bin" % i]
        for j,(x,y) in enumerate(zip(a["payloads"],b["payloads"])):
            ao,bo = a["payload_storage"]["offsets"][j],b["payload_storage"]["offsets"][j]
            av,bv = ab[ao:ao+x["bytes"]],bb[bo:bo+y["bytes"]]
            check("same modality and quality domain", x["mode"] == y["mode"])
            if x["mode"] != "audio":
                check("all nonaudio media unchanged", av == bv and x["quality"] == y["quality"])
                counts += 1
                continue
            check("fixed saved PCM wrapper", len(av) == len(bv) == 32044 and av[:44] == bv[:44] == header)
            before,after = struct.unpack("<16000h",av[44:]),struct.unpack("<16000h",bv[44:])
            check("every saved PCM residual word", all(v-u == z for u,v,z in zip(before,after,residual)))
            check("all15 exact saved feedback sums", all(sum(before[16000*k//15:16000*(k+1)//15])
                  == sum(after[16000*k//15:16000*(k+1)//15]) for k in range(15)))
            audio += 1
    check("full observed payload invariant coverage", counts == 456 and audio == 152)
    return {"same_saved_policy_states_and_counts":True,"unchanged_nonaudio_payloads":counts,
            "audio_payloads":audio,"PCM_words_compared":audio*16000,
            "exact15_bin_sums_unchanged":True,"target_SSE_or_codec_score_recomputed":False}

def audit(config):
    check("fixed combined input schema", config["schema"] == "hepta.inverse59-recovery44.independent-saved-data-input.v1"
          and [x["tag"] for x in config["groups"]] == ["failed59","recovery44"]
          and config["scientific_modules_imported"] is False and config["actual_target_scores_recomputed"] is False)
    bank_raw, run_raw = config["bank_original_utf8"].encode(), config["fixed_run_original_utf8"].encode()
    check("original bank full bytes", ident(bank_raw) == {k:config["bank_identity"][k] for k in ("bytes","sha256")})
    check("predeclared floor RUN full bytes", ident(run_raw) == {k:config["fixed_run_identity"][k] for k in ("bytes","sha256")})
    bank, run = parse(bank_raw),parse(run_raw)
    packets = {s:[p for p in bank["packets"] if p["split"] == s] for s in ("train","eval")}
    check("fixed distinct training and development contexts", len(packets["train"]) == len(packets["eval"]) == 8
          and len({p["video_id"] for p in bank["packets"]}) == 16)
    failed,fm,fr,ft = load_archive(config["groups"][0],59,False)
    recovery,rm,rr,rt = load_archive(config["groups"][1],44,True)
    fv,rv = parse(failed["verification.json"]),parse(recovery["verification.json"])
    original_spec = parse(failed["input.original.json"])
    recovery_spec = parse(recovery["input.original.json"])
    check("recovery names original failed inputs", recovery_spec["schema"] == "hepta.audio-bias-inverse-recovery.v1"
          and recovery_spec["failed_job_id"] == ft["job_id"]
          and recovery_spec["expected_prefix_files"] == 59 and recovery_spec["expected_prefix_bytes"] == 23352245
          and recovery_spec["failed_manifest"]["sha256"] == sha(failed["ARTIFACT_MANIFEST.json"])
          and recovery_spec["expected_original_worker"]["sha256"] == sha(failed["source.original.py"])
          and recovery_spec["expected_original_input"]["sha256"] == sha(failed["input.original.json"]))
    check("original failed source and input SHA", sha(failed["source.original.py"]) == fv["source_sha256"]
          and sha(failed["input.original.json"]) == fv["input_sha256"])
    check("recovery source and input SHA", sha(recovery["source.original.py"]) == rv["source_sha256"]
          and sha(recovery["input.original.json"]) == rv["input_sha256"])
    for new,old in (("failed_manifest.original.json","ARTIFACT_MANIFEST.json"),
                    ("failed_verification.original.json","verification.json"),
                    ("failed_receipt.original.json","process_receipt.json"),
                    ("source_originals/failed_worker.py","source.original.py")):
        check("complete failure original preserved", recovery[new] == failed[old])
    check("external failed terminal copied separately", recovery["failed_terminal.original.json"]
          == config["groups"][0]["normal_terminal_original_utf8"].encode())
    for name in ("codec","legacy_model","tree","interval","worker_helpers"):
        path = "source_originals/"+name+".py"
        check("original inference sources unchanged as data", failed[path] == recovery[path])
    check("actual failure retained", fv["complete"] is False and fv["committed"] is False
          and fv["program_exit_code"] == 1 and fv["exception_type"] == "ValueError"
          and fv["exception"] == "invalid literal for int() with base 10: 'numerator'"
          and not any(n in failed for n in ("decision.json","method_invariants.json","quality_measures.json",
                                           "functional_models.json","checkpoints/retained.f32le"))
          and not any(n.startswith("retained_dev/") for n in failed))
    check("actual original work prefix", fv["inverse_calls"] == 1 and fv["inverse_returned"] is True
          and fv["inverse_head_entries"] == fv["inverse_head_returns"] == 5472
          and fv["fresh_head_entries"] == fv["fresh_head_returns"] == 1216
          and fv["fresh_initial_returns"] == 16 and fv["fresh_policy_returns"] == 144
          and fv["fresh_advance_returns"] == 128 and fv["scientific_retry_count"] == 0
          and fv["BP_or_autograd_calls"] == fv["encoder_calls"] == fv["initializer_calls"] == 0)
    check("complete recovery without rewriting original", rv["original_failure"] == fv
          and rv["original_failure_preserved"] is True and rv["old_failure_not_rewritten"] is True
          and rv["original_job_succeeded"] is False and rr["original_job_succeeded"] is False
          and rv["original_prefix_files"] == 59 and rv["original_prefix_bytes"] == 23352245
          and rv["complete"] is True and rv["program_exit_code"] == 0)
    check("observed work kept across separate jobs", rv["original_inverse_returns"] == 5472
          and rv["original_training_trees"] == 16 and rv["original_training_payloads"] == 1216
          and rv["inverse_calls_this_job"] == rv["training_forward_calls_this_job"] == 0
          and rv["training_interval_engine_calls_this_job"] == rv["autograd_calls"] == rv["encoder_calls"] == 0
          and rv["new_initial_calls"] == 8 and rv["new_head_calls"] == 608
          and rv["new_policy_calls"] == 72 and rv["new_advance_calls"] == 64
          and rv["new_bank_codec_decodes"] == 64 and rv["new_tree_codec_decodes"] == 608
          and rv["new_interval_engine_calls"] == 1
          and rv["prior_job_cpu_seconds"] == fv["cpu_seconds"] and rv["prior_job_wall_seconds"] == fv["wall_seconds"])
    admission = parse(failed["input_admission.json"])
    roles = original_spec["roles"]
    check("original role and source admission intact", admission["originals"] == roles
          and admission["source_originals"] == original_spec["sources"]
          and len(roles) == admission["original_role_count"] == 52
          and sum(x["bytes"] for x in roles.values()) == admission["original_role_bytes"] == 12817650)
    for key,raw in (("bank_manifest",bank_raw),("run_bound",run_raw)):
        check("fixed original input role", ident(raw) == {k:roles[key][k] for k in ("bytes","sha256")})
    check("same original bank root and identity", run["bank_root"] == original_spec["bank_root"]
          and run["bank_manifest"]["sha256"] == sha(bank_raw))
    for name,pin in original_spec["sources"].items():
        check("complete scientific source identity only", ident(failed["source_originals/"+name+".py"])
              == {k:pin[k] for k in ("bytes","sha256")})
    cp,layouts,inverse,changes = checkpoint_checks(failed,recovery)
    for key,raw in (("incumbent_checkpoint",cp["incumbent"]),
                    ("incumbent_layout",failed["checkpoints/incumbent.layout.json"])):
        check("checkpoint bound to original role", ident(raw) == {k:roles[key][k] for k in ("bytes","sha256")})
    baseline = inspect_records(failed,"train_baseline",packets["train"],True)
    candidate = inspect_records(failed,"train_candidate",packets["train"],True)
    development = inspect_records(recovery,"retained_dev",packets["eval"],True)
    invariants = saved_train_invariants(failed,baseline["trees"],candidate["trees"],inverse["residual_pcm"])

    for suffix,role in (("interval_input.json","baseline_interval_input"),
                        ("interval.json","baseline_interval"),("content.json","baseline_content")):
        check("fresh baseline original strict records", ident(failed["train_baseline/"+suffix])
              == {k:roles[role][k] for k in ("bytes","sha256")})
    fixed = run["generator_continuation"]["quality_floors"]
    quality = parse(recovery["quality_measures.json"])
    check("predeclared32 floor and computed cohort metrics", quality["fixed_floors"] == fixed
          and quality["baseline"] == baseline["metrics"] and quality["candidate"] == candidate["metrics"]
          and quality["same_candidate_law_used_for_CE_and_floor"] is True
          and quality["training_media_and_intervals_inherited_not_reexecuted"] is True)
    old_failures = check_floors(baseline["metrics"],fixed,quality["baseline32_exact_equality"])
    new_failures = check_floors(candidate["metrics"],fixed,quality["candidate32_actual_law_floor"])
    check("accepted baseline32 exact equality", not old_failures and all(
          r["difference"] == ["0","1"] for r in quality["baseline32_exact_equality"]["rows"]))
    old_B = content_comparison(baseline["content"],candidate["content"])
    check("historical strict-B remains false", quality["historical_uniform_strict_B"] == old_B
          and old_B["content_gate_passed"] is False and old_B["quality_before"][0] == old_B["quality_after"][0] == ["1","1"])
    ce = lower_difference(baseline["interval"],candidate["interval"])
    method = parse(recovery["method_invariants.json"])
    old_width = endpoint(baseline["interval"]["ce_interval"]["upper"])-endpoint(baseline["interval"]["ce_interval"]["lower"])
    new_width = endpoint(candidate["interval"]["ce_interval"]["upper"])-endpoint(candidate["interval"]["ce_interval"]["lower"])
    sufficient = bool(method["passed"] and fraction(method["conditional_unquantized_CE_gain_lower"])
                      > Q(1,1<<31)+old_width+new_width)
    check("saved endpoint dict parser and method width arithmetic", method["actual_old_interval_width"] == pair(old_width)
          and method["actual_new_interval_width"] == pair(new_width)
          and method["actual_width_adjusted_sufficient_preflight"] is sufficient)
    decision = parse(recovery["decision.json"])
    committed = bool(method["passed"] and ce["strictly_accepted"] and not new_failures
                     and inverse["found_pairs"] and changes["changed_F32_words"] > 0)
    check("recovery conjunction from saved complete evidence", committed is True
          and decision["committed"] is committed and decision["decision"] == "COMMIT"
          and decision["strict_CE"] == ce and decision["conditional32_floor"] == quality["candidate32_actual_law_floor"]
          and decision["method_invariants_passed"] is method["passed"]
          and decision["historical_strict_B"] == old_B and decision["actual_nonempty_weight_edit"] is True)
    expected_models = {"incumbent":functional(cp["incumbent"]),"candidate":functional(cp["proposed"]),
                       "retained":functional(cp["retained"])}
    check("complete retained checkpoint selected from recovery", cp["retained"] == cp["proposed"]
          and layouts["retained"] == layouts["proposed"] and all(decision[k] == v for k,v in expected_models.items())
          and admission["accepted_functional_model"] == expected_models["incumbent"]
          and fixed["accepted_functional_identity"] == expected_models["incumbent"]["identity_sha256"]
          and fixed["checkpoint_sha256"] == sha(cp["incumbent"]))
    models = parse(recovery["functional_models.json"])
    check("model source route identities preserved", models == {
          **expected_models,"same_original_model_and_memory_route":True,"numeric_runtime_and_layout_bound_separately":True})
    check("no deployment or rewritten failure assertion", decision["source_failed_job_remains_failed"] is True
          and decision["source_failure_was_before_decision"] is True
          and decision["source_failed_job"] == ft["job_id"]
          and decision["inverse_or_training_science_replayed"] is False
          and decision["independent_final_test_claimed"] is False
          and decision["parameter_R8_enforced"] is False and decision["deployment_accepted"] is False
          and decision["valid_only_with_complete_recovery_and_normal_exit_zero"] is True)
    check("verification and receipt same recovery decision", rv["actual_training_decision"] == decision
          and rv["committed"] is committed and rr["committed"] is committed and rv["decision"] == "COMMIT"
          and rv["retained_functional_model"] == expected_models["retained"]
          and rv["floor32_passed"] is (not new_failures) and rv["strict_CE_passed"] is ce["strictly_accepted"]
          and rv["method_passed"] is method["passed"]
          and rv["deployment_accepted"] is rr["deployment_accepted"] is False)
    dev = parse(recovery["development_observation.json"])
    check("new complete postdecision development records", dev["retained"] == development["metrics"]
          and dev["retained_interval"] == development["interval"]
          and dev["retained_functional_model"] == expected_models["retained"]
          and dev["selection_complete_before_named_dev_reads"] is True
          and dev["negative_development_results_preserved"] is True
          and dev["not_an_independent_final_test"] is True and dev["no_training_or_inverse_reexecution"] is True)
    prior_dev = dev["original_interval"]
    check("embedded original development interval pin", ident(encoded(prior_dev,True))
          == {k:roles["dev_interval"][k] for k in ("bytes","sha256")})
    low = endpoint(development["interval"]["ce_interval"]["lower"])-endpoint(prior_dev["ce_interval"]["upper"])
    high = endpoint(development["interval"]["ce_interval"]["upper"])-endpoint(prior_dev["ce_interval"]["lower"])
    check("saved four development interval differences", dev["difference"] == {
          "quantized_lower":pair(low),"quantized_upper":pair(high),
          "unquantized_lower":pair(low-Q(1,1<<32)),"unquantized_upper":pair(high+Q(1,1<<32))})
    check("declared new development counts", rv["new_development_work"] == {
          "actual_tree_count":8,"canonical_tree_payload_bundle_files":8,
          "canonical_tree_payload_bytes":development["fresh_payload_bytes"],
          "canonical_tree_payloads_saved":608,"content_summary_count":1,
          "strict_batch_count":1,"strict_positive_atoms":development["positive_atoms"]})

    check("exact combined retained namespace", len(failed)+len(recovery) == 103
          and sum(map(len,failed.values()))+sum(map(len,recovery.values())) == 35347143
          and sum(x["fresh_payload_bytes"] for x in (baseline,candidate,development)) == 21818270)
    for spec in config["groups"]:
        pin = spec["xz"]
        check("complete source archive postread", ident(read_local(pin["path"],pin["bytes"],pin["version"]))
              == {k:pin[k] for k in ("bytes","sha256")})
    return {"passed":True,"namespace_files":{"failed59":len(failed),"recovery44":len(recovery),"total":103},
        "original_bytes":35347143,"source_xz":[{"tag":s["tag"],**s["xz"]} for s in config["groups"]],
        "original_failed_job":{"job_id":ft["job_id"],"state":ft["state"],"exit_code":ft["exit_code"],
            "complete_science":False,"exception":fv["exception"],"originals_preserved":True},
        "recovery_job":{"job_id":rt["job_id"],"state":rt["state"],"exit_code":rt["exit_code"],
            "decision":decision["decision"],"committed":committed},
        "checkpoint_identities":{k:ident(v) for k,v in cp.items()},
        "complete_parameter_diff":changes,"functional_models":expected_models,
        "saved_train_invariants":invariants,
        "cohorts":{k:{"metrics":v["metrics"],"interval_input_sha256":v["interval"]["input_sha256"],
            "saved_ce_interval":v["interval"]["ce_interval"],"content":v["content"],
            "bundle_bytes":v["fresh_payload_bytes"],"trees":8,"payloads":608}
            for k,v in (("train_baseline",baseline),("train_candidate",candidate),("retained_dev",development))},
        "baseline32_exact_equality":quality["baseline32_exact_equality"],
        "candidate32_actual_law_floor":quality["candidate32_actual_law_floor"],
        "strict_CE_saved_endpoint_difference":ce,"historical_strict_B":old_B,
        "development_difference":dev["difference"],
        "complete_bundle_count":24,"complete_payload_segments":1824,"complete_payload_bytes":21818270,
        "prior_work_counters":{"inverse_heads":5472,"training_heads":1216,"training_trees":16},
        "recovery_work_counters":{"new_inverse":0,"new_training":0,"development_heads":608,"development_trees":8},
        "scope":{"source_and_input_bytes_verified":True,"F32_words_decoded_not_model_evaluated":True,
            "saved_policy_integer_counts_reconstructed":True,"saved_complete_leaf_laws_reconstructed":True,
            "saved_rational_quality_aggregates_recomputed":True,"saved_CE_endpoints_only_subtracted":True,
            "method_target_SSE_or_quality_score_recomputed":False,
            "method_pass_field_is_recorded_evidence_not_independent_target_score":True,
            "original_dev_tree_bodies_are_external_not_reconstructed":True,
            "postdecision_order_supported_by_frozen_source_and_saved_flags_not_new_clock_observation":True,
            "scientific_modules_imported":False,"model_or_optimizer_called":False,"exp_or_log_recomputed":False,
            "remote_job_provenance_independently_authenticated":False,"deployment_authority_granted":False}}

def main():
    global DEADLINE
    start,cpu = time.monotonic(),time.process_time()
    resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
    resource.setrlimit(resource.RLIMIT_CPU,(100,101))
    resource.setrlimit(resource.RLIMIT_FSIZE,(1<<20,1<<20))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    def alarm(_signum,_frame):
        raise TimeoutError("independent data audit alarm")
    signal.signal(signal.SIGALRM,alarm)
    signal.alarm(110)
    DEADLINE = start+100
    out = Path(OUTPUT)
    out.mkdir(mode=0o700)
    report = {"schema":"hepta.inverse59-recovery44.independent-saved-data-audit.v1","passed":False,
              "scientific_modules_imported":False,"scientific_execution":False}
    try:
        source = read_local(__file__,65536)
        check("audit source exact argument", len(sys.argv) == 2 and sha(source) == sys.argv[1])
        raw = sys.stdin.buffer.read(262145)
        check("bounded exact frozen input", len(raw) <= 262144 and sha(raw) == CONFIG_SHA)
        report.update(audit(parse(raw)))
    except Exception as exc:
        report.update(error={"type":type(exc).__name__,"message":str(exc)},passed=False)
    report.update(checks=sum(COUNTS.values()),checks_by_tag=dict(COUNTS),
        wall_seconds_before_publication=time.monotonic()-start,
        cpu_seconds_before_publication=time.process_time()-cpu,
        peak_rss_bytes_before_publication=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
        input_sha256=CONFIG_SHA,output_root=OUTPUT)
    original = encoded(report,True)
    if len(original) > 1<<20:
        raise ValueError("audit report cap")
    with (out/"REPORT.json").open("xb") as stream:
        stream.write(original);stream.flush();os.fsync(stream.fileno())
    final = encoded({"schema":"hepta.inverse59-recovery44.independent-saved-data-final.v1",
        "passed":report["passed"],"checks":report["checks"],"REPORT.json":ident(original),
        "scientific_execution":False,"failed_original_reclassified_success":False},True)
    if len(final) > 65536:
        raise ValueError("audit final cap")
    with (out/"FINAL.json").open("xb") as stream:
        stream.write(final);stream.flush();os.fsync(stream.fileno())
    sys.stdout.buffer.write(final);sys.stdout.buffer.flush()
    return 0 if report["passed"] else 2

if __name__ == "__main__":
    raise SystemExit(main())
