"""Pure JSON/text/byte identity audit. Never imports or executes candidate sources."""
import collections
import hashlib
import json
import math
from pathlib import Path
import struct

BASE = Path("/tmp/hepta_ndu_722d298732ac/full_modality_source_audit_v1")
checks = []
def require(ok, label, observed=None):
    checks.append({"label": label, "ok": bool(ok), "observed": observed})
    if not ok:
        raise ValueError(label)
def no_duplicates(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate JSON key")
        obj[key] = value
    return obj
def parse(raw):
    return json.loads(raw, object_pairs_hook=no_duplicates,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))
def digest(raw):
    return hashlib.sha256(raw).hexdigest()
def identity(item):
    raw = item["raw"].encode("utf-8")
    git = hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    require(git == item["git_blob"], "Git bytes: "+item["role"])
    return {"role": item["role"], "git_blob": git, "bytes": len(raw),
            "sha256": digest(raw), "lines": len(item["raw"].splitlines()),
            "repository": item.get("repository", "TrillionniumFoundation/hepta-private-ci")}
def file_pin(raw, record, label):
    require(len(raw) == record["bytes"], label+" bytes")
    require(digest(raw) == record["sha256"], label+" SHA256")
source = parse((BASE/"audit_input.json").read_bytes())
identities = [identity(x) for group in ("sources", "data", "forwards") for x in source[group]]
docs = {x["role"]: parse(x["raw"]) for x in source["data"]}
pins = {x["role"]: x for x in identities}
E, B, P, M, C, R, API = [docs[k] for k in
    ("E_RESULT", "BANK_MANIFEST", "P_RESULT", "MEDIA_MANIFEST", "CANDIDATES", "ROOT_RECEPTION", "MODEL_API")]
require(E["complete"] and E["exit_code"] == 0, "actual E success")
require(P["complete"] and P["exit_code"] == 0, "actual P success")
require(E["forward_attempts"] == E["completed_forwards"] == B["actual_forward_count"] == 64, "64 attempts/completions")
require(E["completed_packets"] == P["decoded_contexts"] == len(B["packets"]) == len(M["packets"]) == len(C["selected"]) == 16, "16 contexts")
require(P["encoder_forwards"] == 0 and B["first12_synthetic_rows_used"] == 0, "P zero forwards and no synthetic first12 rows")
require(E["model_revision"] == B["model_revision"] == API["sha"] == "f9972ac22e696a105c482202646979e33e4b5a1e", "fixed actual model revision")
require(API["id"] == "google/embeddinggemma-2" and API["config"]["architectures"] == ["EmbeddingGemma2Model"], "actual model identity")
require(E["parameters"] == 744371488, "actual parameter observation")
require(E["assets_before"] == E["assets_after"] and len(E["assets_before"]) == 15, "15 model assets equal before/after")
require(E["assets_before"]["model.safetensors"]["sha256"] == next(x for x in API["siblings"] if x["rfilename"] == "model.safetensors")["lfs"]["sha256"], "model whole LFS identity")
require(E["loading_info"] == {"error_msgs": [], "mismatched_keys": [], "missing_keys": [], "unexpected_keys": []}, "model loading keys")
require(E["inputs_unchanged"] and E["source_unchanged"] and not E["model_parameters_changed"] and not E["training_executed"], "encoder inference scope")
require(not E["accepted"] and not E["natural_semantic_quality_established"] and not E["portfolio_improvement_established"], "no semantic/portfolio acceptance inferred")
require(E["bank_manifest"]["sha256"] == pins["BANK_MANIFEST"]["sha256"] and E["bank_manifest"]["bytes"] == pins["BANK_MANIFEST"]["bytes"], "E to actual bank raw")
require(E["media_manifest_sha256"] == B["media_manifest_sha256"] == pins["MEDIA_MANIFEST"]["sha256"], "E/B to actual media raw")
require(E["media_result_sha256"] == pins["P_RESULT"]["sha256"], "E to actual P result")
require(P["candidate_manifest_sha256"] == M["candidate_manifest_sha256"] == pins["CANDIDATES"]["sha256"], "candidate original raw")
require(E["source_manifest_sha256"] == P["source_manifest_sha256"] == B["source_manifest_sha256"] == M["preparation_source_manifest_sha256"], "one v11 producer closure")
require(E["runtime_lock_sha256"] == P["runtime_lock_sha256"] == B["runtime_lock_sha256"] == M["runtime_lock_sha256"], "one runtime lock")
for role, path in (("official_processor", "models/embedding_gemma2/processing_embedding_gemma2.py"),
                   ("official_model", "models/embedding_gemma2/modeling_embedding_gemma2.py"),
                   ("official_video", "models/embedding_gemma2/video_processing_embedding_gemma2.py"),
                   ("official_audio", "models/gemma4/feature_extraction_gemma4.py")):
    require(E["transformer_sources"][path] == {"bytes": pins[role]["bytes"], "git": pins[role]["git_blob"], "sha256": pins[role]["sha256"]}, "observed installed official source "+role)
efile = {x["name"]: x for x in E["completed_files"]}
pfile = {x["name"]: x for x in P["completed_files"]}
rfile = {x["name"]: x for x in R["files"]}
require(len(efile) == len(E["completed_files"]) == 294, "E exact listed names")
require(len(pfile) == len(P["completed_files"]) == 151, "P exact listed names")
require(len(rfile) == len(R["files"]) == 295, "ROOT 295 reported raw files")
require(sum(x["bytes"] for x in E["completed_files"]) + pins["E_RESULT"]["bytes"] == 2767770, "E total 295 recorded bytes")
require(sum(x["bytes"] for x in P["completed_files"]) + pins["P_RESULT"]["bytes"] == 2117385, "P total 152 recorded bytes")
modes = ("text", "image", "audio", "video")
branches = {"text": {"input_ids", "attention_mask"},
            "image": {"input_ids", "attention_mask", "pixel_values", "image_position_ids"},
            "audio": {"input_ids", "attention_mask", "input_features", "input_features_mask"},
            "video": {"input_ids", "attention_mask", "pixel_values_videos", "video_position_ids", "num_frames_per_video"}}
shapes = {"image": {"pixel_values": [1,630,768], "image_position_ids": [1,630,2]},
          "audio": {"input_features": [1,99,128], "input_features_mask": [1,99]},
          "video": {"pixel_values_videos": [4,630,768], "video_position_ids": [4,630,2], "num_frames_per_video": [1]}}
forwards = {x["role"]: x for x in source["forwards"]}
tower_sums = collections.Counter()
forward_summary = []
cohort = []
for i, (packet, media, candidate) in enumerate(zip(B["packets"], M["packets"], C["selected"])):
    split = "eval" if i < 8 else "train"
    require(packet["video_id"] == media["video_id"] == candidate["id"], "video identity "+str(i))
    require(packet["participant_id"] == media["participant_id"] == candidate["participant_id"] == packet["video_id"].split("_")[0], "participant identity "+str(i))
    require(packet["split"] == media["split"] == candidate["experimental_split"] == split, "fixed split "+str(i))
    require(candidate["split"] == ("validation" if i < 8 else "train"), "annotation split "+str(i))
    require(packet["mask"] == media["mask"] == [1,1,1,1], "all present mask "+str(i))
    for field in ("inputs", "targets", "original", "provenance"):
        require(packet[field] == media[field], "P/E same "+field+" "+str(i))
    require(packet["original"]["md5"] == candidate["publisher"]["md5"], "publisher MD5 identity "+str(i))
    text = candidate["annotation"]["narration"]
    clean = text.encode("utf-8")
    damaged = "".join(c if c.isspace() or j % 2 == 0 else "_" for j,c in enumerate(text)).encode("utf-8")
    file_pin(clean, packet["targets"][0], "declared narration "+str(i))
    file_pin(damaged, packet["inputs"][0], "declared text corruption "+str(i))
    require(clean.hex() == candidate["target_utf8_hex"] and len(clean) == candidate["target_utf8_bytes"], "unchanged annotation UTF8 "+str(i))
    require(1 <= len(clean) <= 63 and clean != damaged, "bounded damaged text "+str(i))
    require(packet["embedding"]["bytes"] == 12288 and packet["embedding"]["name"] == f"packets/{i:02d}/unit4x768.f32le", "bank layout "+str(i))
    require(efile[packet["embedding"]["name"]] == packet["embedding"], "embedding declared E artifact "+str(i))
    for j, mode in enumerate(modes):
        row = packet["encoder_rows"][j]
        entry = forwards[f"{i:02d}_{mode}"]
        raw = entry["raw"].encode("utf-8")
        f = parse(raw)
        record = row["forward_record"]
        file_pin(raw, record, "actual record "+entry["role"])
        require(row["forward_record_sha256"] == record["sha256"] and efile[record["name"]] == record, "full record identity chain "+entry["role"])
        require({k:rfile[record["name"]][k] for k in ("name","bytes","sha256")} == record, "ROOT record reception chain "+entry["role"])
        require(f["index"] == 4*i+j and f["packet_index"] == i and f["modality"] == row["modality"] == mode, "exact 64 index "+entry["role"])
        require(f["input"] == packet["inputs"][j] and f["input_sha256"] == row["input_sha256"] == packet["inputs"][j]["sha256"], "damaged input only identity "+entry["role"])
        require(f["input"]["sha256"] != packet["targets"][j]["sha256"], "not clean target SHA "+entry["role"])
        require(f["model_revision"] == E["model_revision"] and f["runtime_lock_sha256"] == E["runtime_lock_sha256"], "actual model/runtime linkage "+entry["role"])
        require(f["vectors"] == row["raw_and_unit_vectors"] == efile[f["vectors"]["name"]] and f["vectors"]["bytes"] == 6144, "raw/unit vector linkage "+entry["role"])
        require(f["unit_f32_sha256"] == row["unit_f32_sha256"], "unit half identity "+entry["role"])
        require(f["hidden_and_processor_tensor_words_saved"] is False, "hidden-word nonretention explicitly observed "+entry["role"])
        require(set(f["processor_tensors"]) == branches[mode], "native processor branch "+entry["role"])
        tokens = f["input_ids"][0]
        attention = f["attention_mask"][0]
        require(len(f["input_ids"]) == len(f["attention_mask"]) == 1 and all(type(t) is int for t in tokens), "one actual batch "+entry["role"])
        require(attention == [1]*len(tokens) and f["hidden_shape"] == [1,len(tokens),768], "hidden/attention shape "+entry["role"])
        for name, words in (("input_ids", tokens), ("attention_mask", attention)):
            tensor = f["processor_tensors"][name]
            require(tensor["dtype"] == "torch.int64" and tensor["shape"] == [1,len(tokens)], "tensor integer shape "+entry["role"]+" "+name)
            require(digest(struct.pack("<"+"q"*len(words), *words)) == tensor["sha256"], "saved integer tensor words SHA "+entry["role"]+" "+name)
        for name, shape in shapes.get(mode, {}).items():
            require(f["processor_tensors"][name]["shape"] == shape, "actual feature shape "+entry["role"]+" "+name)
        expected = {"audio": int(mode == "audio"), "language": 1, "vision": int(mode in ("image","video"))}
        require(f["tower_calls"] == expected, "actual native hooks "+entry["role"])
        tower_sums.update(f["tower_calls"])
        require(f["video_metadata_returned"] == (mode == "video"), "video metadata role "+entry["role"])
        placeholder_counts = {m: tokens.count(E["modality_token_ids"][m]) for m in ("image","audio","video")}
        require(placeholder_counts == {"image":64 if mode=="image" else 0, "audio":25 if mode=="audio" else 0, "video":256 if mode=="video" else 0}, "native placeholder count "+entry["role"])
        require(math.isfinite(f["unit_norm_f64_point"]) and math.isfinite(f["elapsed_seconds"]), "finite reported scalar "+entry["role"])
        forward_summary.append({"packet_index":i,"video_id":packet["video_id"],"split":split,"modality":mode,
                                "record_git_blob":entry["git_blob"],"record_bytes":len(raw),"record_sha256":digest(raw),
                                "input_sha256":f["input_sha256"],"input_bytes":f["input"]["bytes"],"sequence_length":len(tokens),
                                "processor_tensors":f["processor_tensors"],"tower_calls":f["tower_calls"],
                                "placeholder_counts":placeholder_counts,"elapsed_seconds":f["elapsed_seconds"],
                                "hidden_tensor_words_available":False})
    cohort.append({"index":i,"id":packet["video_id"],"participant_id":packet["participant_id"],"split":split,
                   "source_annotation_split":candidate["split"],"caption":text,"damaged_text":damaged.decode(),
                   "original_bytes":packet["original"]["bytes"],"original_sha256":packet["original"]["sha256"],
                   "inputs_sha256":[x["sha256"] for x in packet["inputs"]],
                   "targets_sha256":[x["sha256"] for x in packet["targets"]],
                   "unit_half_sha256":[x["unit_f32_sha256"] for x in packet["encoder_rows"]]})
require(len({x["participant_id"] for x in cohort}) == 16, "16 distinct participants")
require(dict(tower_sums) == E["actual_tower_calls"] == {"audio":16,"language":64,"vision":32}, "aggregate actual native hook counts")
require(sum(x["original_bytes"] for x in cohort) == 1956384776, "original MP4 total")
overlap = []
for a in cohort[:8]:
    for b in cohort[8:]:
        for field in ("inputs_sha256", "targets_sha256", "unit_half_sha256"):
            for j, mode in enumerate(modes):
                if a[field][j] == b[field][j]:
                    overlap.append({"eval":a["id"],"train":b["id"],"field":field,"modality":mode,"sha256":a[field][j],
                                    "text_if_applicable":a["caption"] if mode=="text" else None})
summary = {"schema":"full-modality-source-and-actual-forward-audit-v1","complete":True,
           "operation":"pure stdlib JSON/text/hash; no candidate import/compile/AST/model/H/ref",
           "checks":len(checks),"passed":sum(x["ok"] for x in checks),"failed":[],
           "source_full_read_count":14,"actual_forward_json_count":64,
           "original_source_identity_count":len(identities),"source_identities":identities,
           "actual_hooks":dict(tower_sums),"cohort":cohort,"forward_summary":forward_summary,
           "cross_split_exact_hash_overlap":overlap,
           "api_vs_runtime_parameter_counts":{"api_safetensors_total":API["safetensors"]["total"],
                                              "runtime_parameters":E["parameters"],
                                              "difference":API["safetensors"]["total"]-E["parameters"],
                                              "cause_independently_determined":False},
           "scope":{"payload_vectors_rehashed_here":False,"hidden_or_processor_float_words_available":False,
                    "new_encoder_forward":False,"new_scientific_result":False,"margin_result_received":False,
                    "upstream_model_pretraining_overlap_known":False},
           "input_sha256":digest((BASE/"audit_input.json").read_bytes())}
for filename, obj in (("AUDIT_CHECKS.json",checks),("AUDIT_RESULTS.json",summary)):
    (BASE/filename).write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False)+"\n", encoding="utf-8")
print(json.dumps({"checks":len(checks),"passed":len(checks),"sources":len(source["sources"]),"forwards":len(forwards),
                  "hooks":dict(tower_sums),"cross_split_hash_matches":overlap,
                  "lengths_by_modality":{m:sorted({x["sequence_length"] for x in forward_summary if x["modality"]==m}) for m in modes},
                  "API_runtime_parameter_delta":API["safetensors"]["total"]-E["parameters"]}, ensure_ascii=False))
