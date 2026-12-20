#!/usr/bin/env python3
"""Saved bytes / exact integer algebra only. No model, codec, solver, exp/log or dev input."""
import hashlib
import json
import os
from pathlib import Path
import stat
import struct
from fractions import Fraction as F

BASE = Path("/workspace/scratch/722d298732ac/.audit_tmp")
ACT = BASE / "shared_audio_exact_f32_desktop_v1/actual_reception"
OLD = ACT / "reuse_sources/failed59"
SHARED = BASE / "shared_audio_50551487672_independent/pass_03/verified_originals"
OUT = BASE / "fixed55_saved_preflight_v1"
CHECKPOINT = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
FLOOR_CP = "95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2"
K = 16000 * 65535**2
checks = 0
inputs = []

def need(ok, tag):
    global checks
    if not ok:
        raise ValueError(tag)
    checks += 1

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def read(path, expected=None):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_size <= 4*1024*1024, "regular bounded input")
        blocks = []
        while True:
            part = os.read(fd, 1024*1024)
            if not part:
                break
            blocks.append(part)
        after = os.fstat(fd)
        sig = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_mode, s.st_nlink)
        need(sig(before) == sig(after), "input changed during read")
    finally:
        os.close(fd)
    raw = b"".join(blocks)
    ident = {"bytes": len(raw), "sha256": sha(raw)}
    if expected:
        need(ident == {k: expected[k] for k in ident}, "fixed input identity " + str(path))
    inputs.append({"path": str(path), **ident, "stat_after": [str(v) for v in sig(after)]})
    return raw

def pairs_unique(rows):
    out = {}
    for k,v in rows:
        need(k not in out, "duplicate JSON key")
        out[k] = v
    return out

def data(path, expected=None):
    return json.loads(read(path, expected), object_pairs_hook=pairs_unique)

def frac(pair):
    need(type(pair) is list and len(pair) == 2 and int(pair[1]) > 0, "rational shape")
    return F(int(pair[0]), int(pair[1]))

def pair(x):
    return [str(x.numerator), str(x.denominator)]

def wav(raw):
    need(len(raw) == 32044 and raw[:4] == b"RIFF" and raw[8:16] == b"WAVEfmt ", "exact WAV shape")
    need(struct.unpack("<I",raw[4:8])[0] == 32036, "RIFF length")
    need(raw[16:36] == struct.pack("<IHHIIHH",16,1,1,16000,32000,2,16), "PCM format")
    need(raw[36:44] == b"data"+struct.pack("<I",32000), "PCM body")
    return struct.unpack("<16000h", raw[44:])

def f32(raw):
    need(len(raw) == 4, "F32 word")
    w = int.from_bytes(raw, "little")
    e, m = (w >> 23) & 255, w & ((1 << 23)-1)
    need(e != 255, "finite F32 word")
    n = m if e == 0 else (1 << 23) + m
    power = -149 if e == 0 else e - 150
    value = F(n * (1 << max(power,0)), 1 << max(-power,0))
    return -value if w >> 31 else value

def output(name, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2)+"\n").encode()
    with (OUT/name).open("xb") as f:
        f.write(raw)
    return {"name": name, "bytes":len(raw),"sha256":sha(raw)}

inp = data(ACT/"run_01/input.original.json", {"bytes":52059,"sha256":"5cd482c2114131e523929780a6688a704bd3b5ff771cb9af507b5654875937b1"})
manifest = data(ACT/"run_01/ARTIFACT_MANIFEST.json", {"bytes":11566,"sha256":"2cad961cc619b95942fe88018dc7d1c1849b36fd08f5d54d4030a8bdfc5f4937"})
entry_list = manifest["files"]
entries = {x["path"] if "path" in x else x["name"]:x for x in entry_list} if type(entry_list) is list else entry_list
need(len(entries) == 86, "original exact64 manifest86+self")
query = data(ACT/"run_01/inverse_queries.json", {"bytes":99980,"sha256":"a51793378ac32710a74fb6e123488339b9345d600c018f4789fe63484262c3e3"})
quality = data(ACT/"run_01/quality_measures.json", entries["quality_measures.json"])
binding = data(ACT/"run_01/occurrence_binding.json", entries["occurrence_binding.json"])
problem = data(SHARED/"PROBLEM.json", {"bytes":379856,"sha256":"8cabe2f838b95b32aa8e48ed18691167908cdcafbeb5ca472ab897d1bc08bc02"})
coef = data(SHARED/"COEFFICIENTS.json", inp["roles"]["shared_coefficients"])
run = data(BASE/"audio_exact_realization_preparation_v1/evidence/run_bound.original.json", inp["roles"]["run_bound"])
need(problem["baseline_checkpoint"] == inp["accepted_checkpoint_sha256"] == CHECKPOINT, "current center677d")
need(problem["original_floor_checkpoint"] == quality["fixed_floors"]["checkpoint_sha256"] == FLOOR_CP, "original95899 kappa")
need(run["generator_continuation"]["quality_floors"] == quality["fixed_floors"], "fixed original32 floor body")
need(query["status"] == "UNKNOWN_EXACT_MENU_NOT_REALIZED" and not query["applied"] and query["adoption"] is False, "preserve old UNKNOWN")
need(query["requested_pairs"] == coef["normalized_pairs"] and len(query["pair_checks"]) == 64, "frozen64 pairs")
need(len(problem["observations"]) == len(binding["rows"]) == 152 and len(problem["leaves"]) == 584, "complete fixed training domain")
good, bad, words, residual = [], [], [], [0]*16000
used = set()
layout = data(OLD/"checkpoints/proposed.layout.json", inp["roles"]["incumbent_layout"])
oldcp = read(OLD/"checkpoints/proposed.f32le", inp["roles"]["incumbent_checkpoint"])
need(layout["sha256"] == sha(oldcp) == CHECKPOINT and layout["parameters"] == 827123, "complete current layout")
head = next(r for r in layout["layout"] if r["name"] == "head2_b")
need(head == {"bytes":64000,"name":"head2_b","offset":2408908,"shape":[16000]}, "exact head2_b layout")
newcp = bytearray(oldcp)
bin_id = {i:k for k in range(15) for i in range(16000*k//15,16000*(k+1)//15)}
d55 = []
for j,(p,r,d) in enumerate(zip(coef["normalized_pairs"],query["pair_checks"],coef["d"])):
    need(type(d) is int and p["sign"]*p["d"] == d, "signed coefficient")
    need(r["pair_index"] == j and all(r[k] == p[k] for k in ("i","j","sign","d")), "pair trace identity")
    need(0 <= p["i"] < 16000 and 0 <= p["j"] < 16000 and p["i"] != p["j"], "coordinate bounds")
    need(p["i"] not in used and p["j"] not in used, "disjoint coordinate support")
    used.update((p["i"],p["j"]))
    need(bin_id[p["i"]] == bin_id[p["j"]], "same feedback bin")
    found = r["complete_pair_found"]
    need(type(found) is bool and found == all(r["all152_exact_coordinate_matches"]), "saved exact flags")
    (good if found else bad).append(j)
    d55.append(d if found else 0)
    if not found:
        continue
    residual[p["i"]], residual[p["j"]] = d, -d
    for side,idx in enumerate((p["i"],p["j"])):
        new = bytes.fromhex(r["bias_f32_le_hex"][side])
        w = int.from_bytes(new,"little")
        ordered = (~w & 0xffffffff) if w >> 31 else (w ^ 0x80000000)
        need(ordered == r["coordinate_keys"][side] and abs(f32(new)) <= 4, "saved key/finite box")
        off = head["offset"] + 4*idx
        old = oldcp[off:off+4]
        need(new != old, "nonzero requested change has changed saved bias")
        newcp[off:off+4] = new
        words.append({"pair_index":j,"coordinate":idx,"checkpoint_byte_offset":off,
                      "old_f32_le_hex":old.hex(),"candidate_f32_le_hex":new.hex(),
                      "residual_pcm":residual[idx],"saved_all152_matches":True})
need(len(good) == 55 and bad == [1,2,16,20,25,34,36,50,52] and len(words) == 110, "fixed subset membership")
need(all(sum(residual[16000*k//15:16000*(k+1)//15]) == 0 for k in range(15)), "15 exact zero sums")
need(sum(x*x for x in residual) == 2*sum(x*x for x in d55) == 4137146, "residual norm")
changed = {x["coordinate"] for x in words}
need(all(oldcp[head["offset"]+4*i:head["offset"]+4*i+4] == newcp[head["offset"]+4*i:head["offset"]+4*i+4] for i in range(16000) if i not in changed), "all other bias words retained")
need(oldcp[:head["offset"]] == newcp[:head["offset"]] and oldcp[head["offset"]+64000:] == newcp[head["offset"]+64000:], "only head2_b support changed")
need(oldcp[57088:57548] == newcp[57088:57548], "115 policy words unchanged")
displacement = sum((f32(bytes.fromhex(w["candidate_f32_le_hex"]))-f32(bytes.fromhex(w["old_f32_le_hex"])))**2 for w in words)
rows, contexts, projected_quality, payloads_verified = [], [], {}, 0
for ci, ctx in enumerate(problem["contexts"]):
    tree = data(OLD/f"train_candidate/tree_{ci:02}.json", inp["roles"][f"tree_{ci:02}"])
    bundle = read(OLD/f"train_candidate/tree_{ci:02}.payloads.bin", inp["roles"][f"bundle_{ci:02}"])
    targetraw = read(BASE/f"shared_audio_raw_audit_inputs/target_{ci:02}.wav", {"bytes":32044,"sha256":tree["targets_sha256"][2]})
    target = wav(targetraw)
    need(tree["video_id"] == ctx["video_id"] and len(tree["payloads"]) == 76 and len(tree["leaves"]) == 73, "saved complete tree")
    need(len(tree["policy_nodes"]) == 9 and len(tree["first_branches"]) == 8 and tree["integer_total"] == 1024, "saved tree dimensions")
    need(sum(x["count"] for x in tree["leaves"]) == 1024 and all(x["structural_complete"] for x in tree["leaves"]), "all lawful leaves")
    need(ctx["thresholds"] == quality["fixed_floors"]["rows"][ci]["policy_law_quality_floor"], "all four original thresholds")
    offsets = tree["payload_storage"]["offsets"]
    need(len(offsets) == 76 and offsets[0] == 0, "bundle offset shape")
    audio_ids = []
    for pi,p in enumerate(tree["payloads"]):
        end = offsets[pi]+p["bytes"]
        need(end == (offsets[pi+1] if pi+1<76 else len(bundle)), "contiguous complete bundle")
        raw = bundle[offsets[pi]:end]
        need(sha(raw) == p["sha256"], "saved raw payload SHA")
        payloads_verified += 1
        if p["mode"] != "audio":
            continue
        audio_ids.append(pi)
        oi = ci*19 + len(audio_ids)-1
        o,br = problem["observations"][oi], binding["rows"][oi]
        need(o["context"] == ci and o["payload_id"] == pi and br["occurrence"] == oi and br["payload_index"] == pi, "canonical observation map")
        need(o["wav_sha256"] == p["sha256"] == br["old_wav_sha256"] and o["target_sha256"] == sha(targetraw) == br["target_wav_sha256"], "observation raw identity")
        pcm = wav(raw)
        hypothetical = tuple(a+z for a,z in zip(pcm,residual))
        need(all(-32767 <= v <= 32767 for v in hypothetical), "hypothetical PCM no saturation")
        sse0 = sum((a-b)**2 for a,b in zip(pcm,target))
        sse1 = sum((a-b)**2 for a,b in zip(hypothetical,target))
        G = [(target[pair0["i"]]-pcm[pair0["i"]])-(target[pair0["j"]]-pcm[pair0["j"]]) for pair0 in coef["normalized_pairs"]]
        need(G == o["G"] and sse0 == o["SSE0"] == br["old_sse"], "raw G and SSE0")
        need(sse1 == sse0 - 2*sum(g*d for g,d in zip(G,d55)) + sum(z*z for z in residual), "raw/formula SSE55")
        sums0 = [sum(pcm[16000*k//15:16000*(k+1)//15]) for k in range(15)]
        sums1 = [sum(hypothetical[16000*k//15:16000*(k+1)//15]) for k in range(15)]
        need(sums0 == sums1 == br["old_bin_sums"], "raw zero-bin preservation")
        need(o["feedback_f64_hex"] == p["feedback_f64_hex"] == br["feedback_f64_hex"], "saved feedback association")
        need(F(1)-F(sse0,K) == frac(o["quality0"]) == frac(p["quality"]), "original exact audio quality")
        q1 = F(1)-F(sse1,K)
        need(0 <= q1 <= 1, "hypothetical bounded quality")
        leaf_indices = [li for li,l in enumerate(tree["leaves"]) if l["payload_ids"][2] == pi]
        count = sum(tree["leaves"][li]["count"] for li in leaf_indices)
        need([73*ci+li for li in leaf_indices] == o["leaf_indices"] and count == o["count"], "global leaf indices and full law multiplicity")
        projected_quality[(ci,pi)] = q1
        rows.append({"context":ci,"video_id":ctx["video_id"],"occurrence":oi,"payload_id":pi,"count":count,
                     "SSE0":sse0,"hypothetical_SSE55":sse1,"SSE_gain":sse0-sse1,
                     "old_quality":pair(F(1)-F(sse0,K)),"hypothetical_quality":pair(q1),
                     "hypothetical_PCM_i16le_sha256":sha(struct.pack("<16000h",*hypothetical)),
                     "all15_integer_bin_sums_preserved":True,"model_realized":False})
    need(len(audio_ids) == 19, "19 audio occurrences")
    local = rows[ci*19:(ci+1)*19]
    need(sum(x["count"] for x in local) == 1024, "audio multiplicity denominator")
    weighted0 = sum(x["count"]*x["SSE0"] for x in local)
    weighted1 = sum(x["count"]*x["hypothetical_SSE55"] for x in local)
    need(weighted0 == ctx["weighted_SSE0"], "context raw current SSE")
    need(weighted1 == weighted0-2*sum(g*d for g,d in zip(ctx["Gbar_integer"],d55))+1024*sum(z*z for z in residual), "independent context Gbar formula")
    means = []
    for m in range(4):
        oldmean = sum(F(l["count"],1024)*frac(tree["payloads"][l["payload_ids"][m]]["quality"]) for l in tree["leaves"])
        newmean = sum(F(l["count"],1024)*(projected_quality[(ci,l["payload_ids"][m])] if m==2 else frac(tree["payloads"][l["payload_ids"][m]]["quality"])) for l in tree["leaves"])
        floor = frac(ctx["thresholds"][m])
        need(oldmean == frac(ctx["means"][m]) == frac(quality["baseline"]["contexts"][ci]["policy_weighted_quality"][m]), "old exact own-law mean")
        need(newmean >= floor, "original32 floor")
        if m != 2:
            need(newmean == oldmean == floor, "other24 recorded quality ties")
        means.append({"modality":m,"current677d":pair(oldmean),"hypothetical55":pair(newmean),"original95899_floor":pair(floor),
                      "floor_margin":pair(newmean-floor),"delta_vs_current":pair(newmean-oldmean),"passes":True})
    need(F(1)-F(weighted1,1024*K) == frac(means[2]["hypothetical55"]), "leaf/occurrence audio mean")
    budget = (F(1)-frac(ctx["thresholds"][2]))*(1024*K)
    need(budget.denominator == 1 and budget.numerator == ctx["SSE_budget"], "original exact SSE floor budget")
    contexts.append({"context":ci,"video_id":ctx["video_id"],"current_weighted_SSE":weighted0,"hypothetical_weighted_SSE":weighted1,
                     "original_floor_SSE_budget":budget.numerator,"exact_SSE_budget_slack":budget.numerator-weighted1,"four_means":means})
need(payloads_verified == 608 and len(rows) == 152 and len(contexts) == 8, "full fixed domain read")
worddoc = {"schema":"hepta.audio-bias.fixed55-words-preparation.v1","baseline_checkpoint_sha256":CHECKPOINT,
           "original_query_sha256":sha((ACT/"run_01/inverse_queries.json").read_bytes()),
           "candidate_checkpoint_sha256_from_byte_patch_only":sha(newcp),"checkpoint_bytes":len(newcp),
           "candidate_model_not_executed":True,"changed_words":words,"retained_failed_pair_indices":bad,
           "failed_pairs_restore_original_bias_not_literal_zero":True,"policy_sha256":sha(oldcp[57088:57548]),
           "parameter_R8_enforced":False,"exact_parameter_displacement_squared":pair(displacement)}
report = {"schema":"hepta.fixed55.saved-raw-data-preflight.v1","scope":"Saved raw WAV and exact integer/Fraction substitution; no model realization, exp/log, DP/LP or development input.",
          "checks":checks,"current_checkpoint_sha256":CHECKPOINT,"original_floor_checkpoint_sha256":FLOOR_CP,
          "old_exact64_status_preserved":query["status"],"old_exact64_applied":False,"selected_pair_indices":good,"zeroed_residual_pair_indices":bad,
          "signed_coefficients55":d55,"PCM_residual_norm_squared":sum(x*x for x in residual),"coordinate_support":len(words),
          "payload_SHA_count":payloads_verified,"audio_occurrences":len(rows),"raw_PCM_words_per_side":152*16000,
          "all8_audio_floors_pass_for_hypothetical_residual":True,"all32_floors_pass_under_saved_unchanged_law":True,
          "negative_occurrence_SSE_gains":sum(r["SSE_gain"]<0 for r in rows),"minimum_occurrence_SSE_gain":min(r["SSE_gain"] for r in rows),
          "strict_CE_computed":False,"actual_full_PCM_realization_verified":False,"new_scientific_acceptance":None,
          "other24_modality_quality_role":"saved exact scores and original bytes; no non-audio rescoring",
          "contexts":contexts,"occurrences":rows,"input_read_ledger":inputs}
OUT.mkdir(exist_ok=True)
wordid = output("FIXED55_BIAS_WORDS.json",worddoc)
report["prepared_words"] = wordid
reportid = output("FIXED55_RAW_SAVED_DATA_REPORT.json",report)
print(json.dumps({"checks":checks,"report":reportid,"words":wordid,"all8_audio_floors":True,
                  "negative_occurrences":report["negative_occurrence_SSE_gains"],
                  "candidate_checkpoint_bytepatch_sha256":worddoc["candidate_checkpoint_sha256_from_byte_patch_only"]}))

