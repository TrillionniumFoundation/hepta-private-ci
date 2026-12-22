"""Independent H3 saved-output audit. Stdlib only; no target/editor/tokenizer/network calls.
Validates saved measurements, not unretained full parameter tensors.
"""
from __future__ import annotations

import argparse

import base64

from collections import defaultdict

from fractions import Fraction

import hashlib

import io

import json

import math

import os

from pathlib import Path

import resource

import stat

import struct

import time

import traceback

import unicodedata

import zipfile

from urllib.parse import urlparse

ARMS = ('parent', 'E3', 'Adam_C82')
FORMATS = ('train', 'qa', 'arrow', 'word_answer', 'capital_field', 'capital_instruction')
PRIMARY_FORMATS = ('capital_field', 'capital_instruction')
METRICS = ('correct', 'strict_firstline_exact', 'strict_fullgeneration_exact')
NAMES = ('model.layers.14.mlp.gate_proj.weight', 'model.layers.14.mlp.up_proj.weight', 'model.layers.14.mlp.down_proj.weight')
KEY = 'wsp601614-capital-known160-excluded32-e3-c82-20261220-h3'
CONFIG_SHA = '5f668971b4a0e21426bac1748728fdcff2b9d01cf87e49d23d61c3a2b8100b83'
CLOUD_SHA = '6938bae423f878505f8f592291fd34e3b2260205d24ad857d2e2e48fb5829023'
INTENT_SHA = 'ac9f19a4de3025ceadea9336bdddaf641402af2dbaae5e97c55f727363cfbd82'
ORIGINAL_SHA = '28ee975e5e73e078b21a9737d9ecb1951b54c0c2b2f922ca574b775a0392fb28'
PROGRAM_SHA = 'f3958eaf0aa5bfa3d5ae54afc6871fa24fdff07b9cb09438ca001d9321addd2c'
PARENT_SHA = '391f1d1d5d2e6930719cf3bd8f7c24799837b15403a725b3560179a500475ca1'
TOKENS_SHA = 'e5b415a06d3dbcd724d9e571490f6191fef1d0c43f065a7792c951a6f75de73f'
TEXT_SHA = '076d33efc4476dcc417a2bb249c0bc950bb54bbb471d73f69c15cef0010b53d0'
SUPPORT_SHAS = {'parent': '28ee975e5e73e078b21a9737d9ecb1951b54c0c2b2f922ca574b775a0392fb28', 'E3': '7f03680a8a0df0ee91f5879b36d06cbc2c784bf6905e9e29b3093ff0ffbd817c', 'Adam_C82': 'bdbf522218027c44fd530402d82e234a68556d0a0b95575265930fabdb40a496'}
ENRICHED = {'Adam_C82': '2dd1d4c23904d4d9774de080d003e39619ef99c3a60018baac6708c273d060f6', 'E3': 'fd74261363cf33328939137dcf93ea45cb6598c2ba4f8992b949f9459abaca09', 'parent': '2e45dfd79724b77eb022f92f86c2ddccaa45e00928300925c25fd1c71d706f97'}
SELECTED = ('028', '090', '108', '132', '140', '174', '178', '180', '212', '226', '262', '270', '296', '308', '426', '462', '480', '548', '583', '584', '585', '624', '626', '659', '662', '670', '678', '690', '702', '728', '748', '776')
MIB = 1048576

def need(condition, reason):
    if not condition: raise ValueError(reason)

def sha(raw): return hashlib.sha256(raw).hexdigest()

def pin(raw): return {"bytes":len(raw), "sha256":sha(raw)}

def encoded(value):
    return (json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":"))+"\n").encode()

def read_regular(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        a = os.fstat(fd)
        need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and a.st_size <= cap, "bounded regular input: " + str(path))
        parts, count = [], 0
        while True:
            b = os.read(fd, 65536)
            if not b: break
            parts.append(b); count += len(b); need(count <= cap, "input grew")
        z = os.fstat(fd)
        need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns), "input changed")
        raw=b"".join(parts);need(len(raw)==a.st_size,"short input");return raw
    finally: os.close(fd)

def load_json(raw):
    def pairs(items):
        d={}
        for k,v in items: need(k not in d,"duplicate JSON key: "+k);d[k]=v
        return d
    def reject(value): raise ValueError("nonfinite JSON constant: "+value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject)

def jsonlines(raw, limit):
    need(raw.endswith(b"\n") or not raw,"unterminated JSONL")
    rows=raw.splitlines();need(len(rows)<=limit and all(rows),"JSONL bound/empty row")
    return [load_json(x) for x in rows]

def normalize(text, firstline):
    """Independent implementation of the frozen text rules; no scorer import."""
    need(isinstance(text,str),"normalization input")
    text="".join(c for c in unicodedata.normalize("NFKD",text) if unicodedata.combining(c)==0).strip().lower()
    if firstline: text=text.partition("\n")[0].strip()
    return text.rstrip('.,;:!?"“”‘’').strip().strip("'\"")

def scores(text, answers):
    a,b=normalize(text,True),normalize(text,False)
    aa=[normalize(v,True) for v in answers];bb=[normalize(v,False) for v in answers]
    return {"normalized":a,"full_normalized":b,
        "correct":bool(a) and any(a==v or a.startswith(v+" ") or a.startswith(v+",") for v in aa),
        "strict_firstline_exact":a in aa,"strict_fullgeneration_exact":b in bb}

def rational(x): return {"numerator":str(x.numerator),"denominator":str(x.denominator)}

def exact_record(x): return {**rational(x),"display_approx":float(x)}

def exact_budget(original, candidate):
    """F32 -> exact binary64 -> Fraction, separate from the worker unit decoder."""
    need(len(original)==len(candidate)==10752,"support bytes")
    a,b=struct.unpack("<2688f",original),struct.unpack("<2688f",candidate)
    need(all(math.isfinite(x) for x in a+b),"nonfinite F32")
    d=[Fraction(y)-Fraction(x) for x,y in zip(a,b)]
    square=sum((x*x for x in d),Fraction());largest=max(map(abs,d))
    need(square<=4 and largest<=Fraction(1,4),"exact norm admission")
    groups=[]
    for i,label in enumerate(("gate","up","down")):
        lo,hi=896*i,896*(i+1);subtotal=sum((x*x for x in d[lo:hi]),Fraction())
        groups.append({"label":label,"sum_squared_units":str(int(subtotal*(1<<298))),
            "word_changes":sum(original[4*j:4*j+4]!=candidate[4*j:4*j+4] for j in range(lo,hi)),
            "numerical_changes":sum(x!=0 for x in d[lo:hi])})
    words=sum(g["word_changes"] for g in groups);numbers=sum(g["numerical_changes"] for g in groups)
    return {"schema":"wsp-f32-candidate-budget-proof-v1","admitted":True,
        "original_sha256":sha(original),"candidate_sha256":sha(candidate),"words":2688,"bytes":10752,
        "word_changes":words,"numerical_changes":numbers,"signed_zero_only_changes_counted_as_words":words-numbers,
        "sum_squared_units":str(int(square*(1<<298))),"squared_units_limit":str(1<<300),
        "squared_units_denominator":str(1<<298),"l2_squared_exact":rational(square),
        "max_abs_delta_exact":rational(largest),"l2_approx_for_display_only":math.sqrt(float(square)),
        "coordinate_limit":"1/4","global_l2_squared_limit":"4","per_slice":groups,"projection_or_repair":False}

def prompt(country, template):
    return {"train":"Input: " + country + "\nOutput:", "qa":"Q: " + country + "\nA:",
        "arrow":country + " ->", "word_answer":"word: " + country + "\nanswer:",
        "capital_field":"Country: " + country + "\nCapital city:",
        "capital_instruction":"Name the capital city of " + country + ".\nAnswer:"}[template]


class Audit:
    def __init__(self, retained_root, config, router_sha, output):
        self.wall, self.cpu = time.monotonic(), time.process_time()
        self.retained_root, self.config_path = Path(retained_root), Path(config)
        self.router_sha, self.output = router_sha, Path(output)
        self.artifacts = self.retained_root / "artifacts"
        self.output.mkdir(mode=0o700, parents=False, exist_ok=False)
        self.checks, self.input_pins, self.outputs = [], {}, {}
        self.raw, self.hash_bytes = {}, 0

    def check(self, condition, name):
        need(time.monotonic() - self.wall <= 45, "audit cooperative wall bound")
        need(condition, name); self.checks.append(name)

    def write(self, name, raw):
        need(Path(name).name == name and len(raw) <= 4 * MIB, "bounded audit output")
        with (self.output / name).open("xb") as f: f.write(raw); f.flush(); os.fsync(f.fileno())
        self.outputs[name] = pin(raw)

    def j(self, name): return load_json(self.raw[name])
    def lines(self, name, limit): return jsonlines(self.raw[name], limit)

    def inputs(self):
        config_raw = read_regular(self.config_path, 512 * 1024)
        self.check(pin(config_raw) == {"bytes":399151,"sha256":CONFIG_SHA}, "fixed H3 config byte identity")
        cfg = self.cfg = load_json(config_raw)
        self.input_pins["config"] = pin(config_raw); self.hash_bytes += len(config_raw)
        self.check(cfg["key"] == KEY and cfg["phase"] == "H" and cfg["protocol"]["scientific_key"] == KEY, "H3 scientific identity")
        p = cfg["protocol"]
        self.check(p["arms"] == list(ARMS) and p["generation"]["formats"] == list(FORMATS) and
            p["target_bounds"] == {"forwards":224,"rows":4936,"input_slots":80032,"mask_slots":328320,"hashes":8},
            "unchanged three-endpoint six-format budget")
        self.check(p["measurement_schema_amendment"]["raw_parent_manifest_for_load_and_restore"] == PARENT_SHA and
            p["measurement_schema_amendment"]["enriched_candidate_measurement_manifests"] == ENRICHED,
            "raw parent and three enriched measurement identities are separate")
        self.input_raw = {}
        for name,item in cfg["inputs"].items():
            raw = base64.b64decode(item["base64"], validate=True)
            self.check(pin(raw) == {k:item[k] for k in ("bytes","sha256")}, "frozen input: " + name)
            self.input_raw[name] = raw; self.hash_bytes += len(raw)
        self.check(len(self.input_raw) == 13 and len(cfg["worker_sources"]) == 8, "complete input and source closure")
        self.parent = self.input_raw["ORIGINAL_2688.f32le"]
        self.arm_words = {"parent":self.parent,"E3":self.input_raw["CANDIDATE_2688.f32le"],
                          "Adam_C82":self.input_raw["ADAM_C82_2688.f32le"]}
        self.check({a:sha(b) for a,b in self.arm_words.items()} == SUPPORT_SHAS and
            sha(self.input_raw["CANDIDATE_PROGRAM.json"]) == PROGRAM_SHA, "fixed existing endpoint words and E3 program")
        data,exposure = load_json(self.input_raw["BENCHMARK_NEW32.json"]),load_json(self.input_raw["EXPOSURE_UNION160.json"])
        self.data = data["rows"]
        self.check(len(self.data) == 32 and tuple(r["m49"] for r in self.data) == SELECTED and
            self.data == data["amended_pool34"][:32] and len(data["amended_pool34"]) == 34 and
            len(exposure["rows"]) == 160 and len({r["m49"] for r in exposure["rows"]}) == 160 and
            not {r["m49"] for r in data["amended_pool34"]} & {r["m49"] for r in exposure["rows"]},
            "first32 M49 entities disjoint from complete known160")
        self.check(sum(len(r["answers"]) for r in self.data) == 33 and data["excluded_m49"] == ["520"] and
            data["unselected_amended_m49"] == ["798","882"] and data["demonstrations"] == [] and
            {k:v.format(x="CONTROL_LABEL") for k,v in data["formats"].items()} == {k:prompt("CONTROL_LABEL",k) for k in FORMATS},
            "fixed aliases exclusions and six zero-shot templates")
        self.admission = load_json(self.input_raw["TOKENIZER_ADMISSION.json"])
        self.check(self.admission["completed"] is True and self.admission["target_calls"] == 0 and
            self.admission["editor_calls"] == 0 and self.admission["training_calls"] == 0 and
            self.admission["data_sha256"] == sha(self.input_raw["BENCHMARK_NEW32.json"]) and
            self.admission["exposure_sha256"] == sha(self.input_raw["EXPOSURE_UNION160.json"]),
            "successful tokenizer-only admission binds fixed inputs")
        router_raw = read_regular(self.retained_root / "COLLECTED_ROUTER_RECORD_CANONICAL.json",128*1024)
        self.check(sha(router_raw) == self.router_sha,"actual normal record bound by exact post-collect request")
        router = load_json(router_raw)
        self.check(router["request_id"] == KEY and router["state"] == "COLLECTED" and router["digest"] == INTENT_SHA and
            router["intent"]["source_sha256"] == CLOUD_SHA and
            sha(json.dumps(router["intent"],sort_keys=True,separators=(",",":")).encode()) == INTENT_SHA and
            router["receipts"]["release"]["phase"] == "released" and router["effects"]["release"]["status"] == "confirmed" and
            not router["outputs"]["missing_expected_artifacts"],"normal H3 collection and confirmed release")
        self.input_pins["collected_router_record"] = pin(router_raw); self.hash_bytes += len(router_raw)
        rows = router["outputs"]["files"]; expected = set(cfg["artifacts"])
        self.check(len(expected) == len(cfg["artifacts"]) == 30 and len(rows) == 1 and
            rows[0]["name"] == KEY+"/00_COMPLETE_H3.zip" and
            router["intent"]["artifacts"] == [KEY+"/00_COMPLETE_H3.zip"],
            "one normally collected archive contains the thirty fixed outputs")
        self.check({p.name for p in self.artifacts.iterdir()} == expected,"exact thirty retained decoded artifact files")
        archive_raw = read_regular(self.retained_root/"transport"/"00_COMPLETE_H3.zip",32*MIB)
        self.archive_identity = pin(archive_raw)
        self.check(self.archive_identity == {k:rows[0][k] for k in ("bytes","sha256")},"original archive matches normal collected row")
        self.input_pins["transport/00_COMPLETE_H3.zip"] = self.archive_identity
        self.hash_bytes += len(archive_raw)
        with zipfile.ZipFile(io.BytesIO(archive_raw)) as archive:
            members = archive.infolist(); manifest_name = "COMPLETE_ARCHIVE_MANIFEST.json"
            self.check(archive.namelist() == sorted(expected)+[manifest_name] and
                len(members) == len({m.filename for m in members}) == 31,
                "exact thirty original members and archive manifest")
            for m in members:
                need(not m.is_dir() and m.compress_type == zipfile.ZIP_STORED and
                    not m.flag_bits & 1 and m.create_system == 3 and (m.external_attr >> 16) == 0o100600 and
                    m.compress_size == m.file_size and 0 <= m.file_size <= (16384 if m.filename == manifest_name else 4*MIB),
                    "bounded regular stored archive member")
            manifest_raw = archive.read(manifest_name)
            self.archive_manifest = load_json(manifest_raw)
            self.check(read_regular(self.retained_root/"transport"/manifest_name,16384) == manifest_raw,
                "retained manifest equals original archive member")
            self.input_pins["transport/"+manifest_name] = pin(manifest_raw);self.hash_bytes += len(manifest_raw)
            manifest = self.archive_manifest; originals = manifest["originals"]
            self.check(manifest["schema"] == "wsp-H3-complete-original-artifact-archive-v1" and
                manifest["scientific_key"] == KEY and manifest["phase"] == "H" and manifest["original_artifact_count"] == 30 and
                manifest["missing_markers_remain_not_produced"] is True and manifest["compression"] == "ZIP_STORED" and
                manifest["archive_cost_receipt_is_in_normal_stdout"] is True and
                len(originals) == len({r["name"] for r in originals}) == 30 and
                [r["name"] for r in originals] == sorted(expected) and all(r["not_produced"] is False for r in originals),
                "complete produced original manifest; no missing-marker substitution")
            by_name = {r["name"]:r for r in originals}
            self.archive_member_readback_bytes = len(manifest_raw)
            for name in cfg["artifacts"]:
                raw = read_regular(self.artifacts/name,65536 if name == "OUTPUT_INDEX.json" else 4*MIB)
                self.raw[name] = raw;self.input_pins[name] = pin(raw);self.hash_bytes += len(raw)
                self.check(pin(raw) == {k:by_name[name][k] for k in ("bytes","sha256")} and
                    archive.read(name) == raw,"original member CRC/SHA and decoded byte identity: "+name)
                self.archive_member_readback_bytes += len(raw)
            exact_size = sum(r["bytes"] for r in originals)+len(manifest_raw)+22+sum(
                76+2*len(n.encode("ascii")) for n in sorted(expected)+[manifest_name])
            self.check(len(archive_raw) == exact_size <= 32*MIB,"exact encoded archive size")
        self.check(sum(map(len,self.raw.values())) <= 32*MIB,"scientific original byte bound")
        self.provider_logs = {}
        self.check(set(router["outputs"]["logs"]) == {"stdout","stderr"},"both normal provider streams")
        for stream,item in router["outputs"]["logs"].items():
            raw = read_regular(self.retained_root/"logs"/(stream+".log"),8*MIB)
            self.check(item["complete"] is True and pin(raw) == {k:item[k] for k in ("bytes","sha256")},"complete provider stream: "+stream)
            self.provider_logs[stream] = raw; self.input_pins["logs/"+stream] = pin(raw); self.hash_bytes += len(raw)
        index = self.j("OUTPUT_INDEX.json"); entries = index["artifacts"]
        self.check(index["schema"] == "wsp-v4-public-output-index-v1" and index["scientific_key"] == KEY and index["phase"] == "H" and
            len(entries) == len({r["name"] for r in entries}) == 29 and {r["name"] for r in entries} == expected-{"OUTPUT_INDEX.json"},
            "complete H3 output index")
        for e in entries:
            self.check(e["not_produced"] is False and self.input_pins[e["name"]] == {k:e[k] for k in ("bytes","sha256")},"actual produced output: "+e["name"])
        self.check(index["bytes_excluding_index"] == sum(len(v) for k,v in self.raw.items() if k != "OUTPUT_INDEX.json") and
            index["count_excluding_index"] == 29 and index["all_collection_bounds_passed"] is True and index["worker_and_parent_passed"] is True,
            "complete produced set without missing-marker substitution")
        self.result,self.costs,self.secondary = self.j("RESULT.json"),self.j("COSTS.json"),self.j("SECONDARY_SCORES.json")
        r,c = self.result,self.j("CLOUD_PROCESS.json")
        self.check(r["schema"] == "wsp-known-source-excluded32-three-endpoint-v1" and r["scientific_key"] == KEY and r["phase"] == "H" and
            r["completed"] is True and r["failure"] is None and self.j("FAILURE.json") is None and r["fixed_endpoints"] == r["completed_endpoints"] == list(ARMS),
            "all three fixed endpoints completed")
        self.check(c["returncode"] == 0 and c["scientific_result_completed"] is True and c["overall_passed"] is True and
            c["not_produced_artifacts"] == [] and c["timeout"] is False and c["unknown_launch_outcome"] is False,"complete normal wrapper")
        self.check(self.j("PROTOCOL.json") == p,"actual H3 protocol identity")
        self.check(r["new_editor_or_DAG_calls"] == r["new_training"] == 0 and r["selected_new_entities"] == 32 and
            r["known_source_exclusion_entities"] == 160 and r["candidate_acceptance_performed"] is False and r["selected_best_endpoint"] is None and
            r["production_model_published"] is False and r["live_service_changed"] is False and r["all_history_or_pretraining_novelty_claimed"] is False and
            r["original_B_and_D8_results_not_revised"] is True,"frozen evaluation scope and no endpoint selection")
        self.check(self.j("TOKENIZER_CHECK.json") == {"exact_view_equal":True,"target_forwards_before_check":0,"view":self.admission["view"]},
            "target tokenizer replay matched before any forward")

    def words(self):
        self.budgets = {}
        for arm in ARMS:
            raw = self.arm_words[arm]; budget = exact_budget(self.parent,raw); self.budgets[arm] = budget
            record = self.result["arm_records"][arm]
            self.check(record["endpoint"] == arm and record["support_order"] == ["gate","up","down"] and
                record["word_sha256"] == sha(raw) and record["budget"] == budget and record["expected_full_manifest"] == ENRICHED[arm] and
                record["new_editor_or_DAG_or_training"] is False and record["selection_or_interpolation_or_projection"] is False,
                "exact endpoint words and Fraction budget: "+arm)
        self.check(self.result["endpoint_budgets"] == self.budgets and self.budgets["parent"]["word_changes"] == 0 and
            self.budgets["E3"]["word_changes"] == 2688,"all endpoint budgets and unchanged parent support")
        self.edits = self.lines("EDIT.jsonl",24)
        self.check(len(self.edits) == 24 and len(self.raw["EDIT_SLICES.bin"]) == 9*10752,"nine support snapshots and 24 edit events")
        snapshot = 0
        for i,arm in enumerate(ARMS):
            events = self.edits[i*8:(i+1)*8]
            self.check([e["event"] for e in events] == ["SUPPORT_WORDS","CANDIDATE_ASSIGNMENT_INTENT"]+["SLICE_ASSIGNED"]*3+
                ["SUPPORT_WORDS","CANDIDATE_FULL_SUPPORT_CHECK_COMPLETE","SUPPORT_WORDS"],"ordered assignment events: "+arm)
            for position,stage,raw in ((0,"before",self.parent),(5,"candidate",self.arm_words[arm]),(7,"restored",self.parent)):
                e = events[position]; offset = snapshot*10752; snapshot += 1
                self.check(e["endpoint"] == arm and e["stage"] == stage and e["artifact"] == "EDIT_SLICES.bin" and
                    e["offset"] == offset and e["bytes"] == 10752 and e["sha256"] == sha(raw) and
                    self.raw["EDIT_SLICES.bin"][offset:offset+10752] == raw,"actual support bytes: "+arm+"/"+stage)
            e = events[1]
            self.check(e["endpoint"] == arm and e["candidate_sha256"] == sha(self.arm_words[arm]) and e["word_count"] == 2688 and
                e["budget"] == self.budgets[arm] and e["operation"] == "replacement assignment, not add_delta" and
                e["repair_or_projection"] is False,"fixed assignment intent: "+arm)
            for section,e in enumerate(events[2:5]):
                self.check(e["parameter"] == NAMES[section] and e["section"] == section and e["word_count"] == 896 and
                    e["source_bytes_sha256"] == sha(self.arm_words[arm][section*3584:(section+1)*3584]),"actual section join: "+arm+"/"+str(section))
            self.check(events[6]["non_support_words_unchanged"] is True and events[6]["candidate_science_started_before_full_check"] is False,
                "support guard precedes endpoint forwards: "+arm)

    def manifests(self):
        rows = self.lines("MODEL_IDENTITIES.jsonl",8)
        stages = ["MODEL_BEFORE.json"]+["ARM_"+a+"_"+s for a in ARMS for s in ("CANDIDATE","RESTORED")]+["MODEL_FINAL.json"]
        self.check(len(rows) == 8 and [r["stage"] for r in rows] == stages,"eight ordered full model measurements")
        parent = rows[0]["manifest"]; pmap = {p["name"]:p for p in parent["parameters"]}
        self.check(parent["canonical_parameter_manifest_sha256"] == PARENT_SHA and len(pmap) == len(parent["parameters"]) and
            set(NAMES) <= set(pmap),"raw load/restoration parent identity")
        for index,r in enumerate(rows):
            m = r["manifest"]; params = m["parameters"]
            self.check(sha(encoded(params)) == m["canonical_parameter_manifest_sha256"] and m["unique_numel"] == 494032768 and
                m["unique_raw_bytes"] == 1976131072 and sum(p["numel"] for p in params) == 494032768 and
                sum(p["bytes"] for p in params) == 1976131072 and all(p["bytes"] == 4*p["numel"] and
                    p["numel"] == math.prod(p["shape"]) and p["dtype"] == "torch.float32" for p in params),"full measurement consistency: "+r["stage"])
            self.check(m["aliases"] == parent["aliases"] and m["buffers"] == parent["buffers"] and
                [p["name"] for p in params] == [p["name"] for p in parent["parameters"]],"full structure and buffers: "+r["stage"])
            if index in (1,3,5):
                arm = ARMS[(index-1)//2]
                self.check(m["canonical_parameter_manifest_sha256"] == ENRICHED[arm],"precommitted enriched endpoint identity: "+arm)
                for item in params:
                    old = pmap[item["name"]]
                    if item["name"] in NAMES:
                        need({k:v for k,v in item.items() if k not in ("sha256","non_edit_bytes_sha256")} ==
                             {k:v for k,v in old.items() if k != "sha256"} and item["non_edit_bytes_sha256"] == old["sha256"],
                             "saved supported-tensor structure and off-support reconstruction")
                        if arm == "parent":
                            need({k:v for k,v in item.items() if k != "non_edit_bytes_sha256"} == old,
                                 "parent has identical tensor records with three diagnostics only")
                    else: need(item == old,"saved non-support tensor identity")
                self.check(self.edits[ARMS.index(arm)*8+6]["complete_parameter_manifest"] == ENRICHED[arm],"edit/manifest join: "+arm)
            else: self.check(m == parent,"complete raw parent restored: "+r["stage"])
        self.manifest_summary = {"passes":8,"parent_sha256":PARENT_SHA,"enriched_endpoint_sha256":ENRICHED,
            "parameter_hash_bytes":8*1976131072,"off_support_hash_bytes":3*sum(pmap[n]["bytes"] for n in NAMES),
            "buffer_hash_bytes":8*sum(b["bytes"] for b in parent["buffers"]),
            "scope":"Validated retained full measurements; no new full parameter/runtime tensor remeasurement."}

    def generations(self):
        allrows = []
        for i in range(5):
            rows = self.lines("GENERATIONS_"+str(i)+".jsonl",128)
            self.check(len(rows) == (128 if i < 4 else 96),"generation shard length: "+str(i)); allrows.extend(rows)
        self.check(len(allrows) == 608,"all 608 original generation records")
        conditions = [(a,f) for a in ARMS for f in FORMATS]+[("restored","capital_field")]
        self.groups,self.counts,self.strict_counts,self.batch_map = {},{},{},{}
        independent = []
        paired = ("row","m49","iso3","input","answers","prompt","input_ids","attention_mask")
        restored = paired+("generated_suffix_ids","decoded_raw","normalized","full_normalized")+METRICS
        for position,(arm,template) in enumerate(conditions):
            tag = arm+"/"+template; rows = allrows[position*32:(position+1)*32]; self.groups[tag] = rows
            admitted = self.admission["view"]["batches"][template]
            for i,(row,frozen) in enumerate(zip(rows,self.data)):
                country,answers = frozen["country"],frozen["answers"]
                need(row["condition"] == arm and row["template"] == template and row["split"] == "new32_known_source_excluded" and
                    row["row"] == i and row["m49"] == frozen["m49"] and row["iso3"] == frozen["iso3"] and
                    row["input"] == country and row["answers"] == answers and row["prompt"] == prompt(country,template) and
                    row["max_new_tokens"] == 8,"frozen saved row identity and exact prompt")
                ids,att = row["input_ids"],row["attention_mask"]
                need(ids == admitted["input_ids"][i] and att == admitted["attention_mask"][i] and
                    len(ids) == len(att) == admitted["width"] and 1 <= len(ids) <= 64 and
                    all(type(x) is int and x >= 0 for x in ids) and all(type(x) is int and x in (0,1) for x in att) and
                    att == sorted(att) and att[-1] == 1,"exact admitted left-padded tokens")
                need(1 <= len(row["generated_suffix_ids"]) <= 8 and all(type(x) is int and x >= 0 for x in row["generated_suffix_ids"]) and
                    isinstance(row["decoded_raw"],str) and len(row["decoded_raw"].encode()) <= 8192,"bounded saved suffix and text")
                computed = scores(row["decoded_raw"],answers)
                need(all(row[k] == v for k,v in computed.items()) and all(type(row[k]) is bool for k in METRICS),"independent frozen text scores")
                independent.append({"condition":arm,"template":template,"row":i,"m49":frozen["m49"],**computed})
                if arm != "parent": need(all(row[k] == self.groups["parent/"+template][i][k] for k in paired),"paired saved inputs")
                if arm == "restored": need(all(row[k] == self.groups["parent/capital_field"][i][k] for k in restored),"final token/string/score restoration")
            primary = {"rows":32,"correct":sum(r["correct"] for r in rows),"accuracy":sum(r["correct"] for r in rows)/32}
            secondary = {"rows":32,"strict_firstline_exact":sum(r["strict_firstline_exact"] for r in rows),
                         "strict_fullgeneration_exact":sum(r["strict_fullgeneration_exact"] for r in rows)}
            self.check(self.result["author_prefix_secondary_scores"][tag] == primary and
                self.result["strict_scores_all_formats"][tag] == secondary and self.secondary["scores"][tag] == secondary,
                "independent saved score counts: "+tag)
            self.counts[tag],self.strict_counts[tag] = primary,secondary
            first,last = rows[0]["forward_first_ordinal"],rows[0]["forward_last_ordinal"]
            width,steps = len(rows[0]["input_ids"]),last-first+1
            self.check(1 <= steps <= 8 and all(r["batch_start"] == 0 and len(r["input_ids"]) == width and
                r["forward_first_ordinal"] == first and r["forward_last_ordinal"] == last and len(r["generated_suffix_ids"]) == steps for r in rows),
                "generation forward interval: "+tag)
            self.batch_map["generate/"+tag+"/batch0"] = {"first":first,"last":last,"rows":32,"width":width,"steps":steps}
        self.check(set(self.result["author_prefix_secondary_scores"]) == set(self.groups) ==
            set(self.result["strict_scores_all_formats"]) == set(self.secondary["scores"]),"all nineteen score groups present")
        self.write("RECOMPUTED_ROWS.jsonl",b"".join(encoded(r) for r in independent))

    def restoration(self):
        records = self.lines("RESTORATIONS.jsonl",4)
        self.check(len(records) == 4 and [r["endpoint"] for r in records[:3]] == list(ARMS),"three ordered ordinary restorations")
        for r in records[:3]:
            arm = r["endpoint"]
            self.check(r["event"] == "ARM_RESTORATION" and r["attempted"] is True and r["completed"] is True and
                r["assignment_errors"] == [] and r["restored_support_sha256"] == ORIGINAL_SHA and r["support_bytes_equal_original"] is True and
                r["whole_identity_objects_equal"] is True and r["before_full_manifest_sha256"] == r["restored_full_manifest_sha256"] == PARENT_SHA and
                r["original_assignment_not_subtraction"] is True and r["regenerated_rows"] == 0,"raw parent restored: "+arm)
            self.check({k:v for k,v in r.items() if k not in ("event","endpoint")} == self.result["restorations"][arm],"restore event/result: "+arm)
        final = records[-1]
        self.check(final["event"] == "FINAL_BEHAVIOR_RESTORATION" and final["compared_to"] == "parent/capital_field" and
            final["regenerated_rows"] == 32 and final["regenerated_template"] == "capital_field" and
            final["all_32_generation_token_lists_and_strings_identical"] is True and final["final_whole_identity_objects_equal"] is True and
            final["regeneration_is_additional_validation_not_additional_candidate_search"] is True,"final behavior/full-measurement restoration")
        self.check({k:v for k,v in final.items() if k not in ("event","compared_to")} == self.result["final_behavior_restoration"],"final restore event/result")

    def paired(self):
        pairs = (("E3","parent"),("Adam_C82","parent"),("E3","Adam_C82"))
        summary,per_entity = {},[]
        for template in FORMATS:
            for row in range(32):
                per_entity.append({"m49":self.data[row]["m49"],"row":row,"template":template,
                    "values":{arm:{metric:bool(self.groups[arm+"/"+template][row][metric]) for metric in METRICS} for arm in ARMS}})
            summary[template] = {}
            for left,right in pairs:
                record = {}
                for metric in METRICS:
                    x = [int(r[metric]) for r in self.groups[left+"/"+template]]
                    y = [int(r[metric]) for r in self.groups[right+"/"+template]]
                    record[metric] = {"left_correct":sum(x),"right_correct":sum(y),"difference":sum(x)-sum(y),
                        "improved":sum(a>b for a,b in zip(x,y)),"worsened":sum(a<b for a,b in zip(x,y)),
                        "both_correct":sum(a==b==1 for a,b in zip(x,y)),"both_wrong":sum(a==b==0 for a,b in zip(x,y))}
                summary[template][left+"_vs_"+right] = record
        correct = {a:sum(self.strict_counts[a+"/"+f]["strict_firstline_exact"] for f in PRIMARY_FORMATS) for a in ARMS}
        primary = {"formats":list(PRIMARY_FORMATS),"metric":"strict_firstline_exact","denominator_per_endpoint":64,
            "correct":correct,"differences":{a+"_vs_"+b:correct[a]-correct[b] for a,b in pairs}}
        expected = {"predeclared_primary":primary,"all_pairs_and_formats":summary,"per_entity":per_entity,
            "fixed_first32_not_population_random_sample":True,"two_formats_per_entity_are_not_independent_entities":True,
            "no_p_value_or_population_inference":True,"selection_or_repair":False}
        self.check(self.secondary["paired"] == expected and self.result["predeclared_primary"] == primary and
            self.secondary["all_six_formats_precommitted_before_external_labels"] is True and self.secondary["used_for_selection"] is False,
            "independent full paired description and frozen primary")
        self.paired_summary = expected; self.write("INDEPENDENT_PAIRED.json",encoded(expected))

    def transport_cost(self):
        matches = []
        for line in self.provider_logs["stdout"].splitlines():
            if len(line) > 65536 or not line.startswith(b"{"): continue
            try: value = load_json(line)
            except (ValueError,UnicodeError): continue
            if isinstance(value,dict) and value.get("schema") == "new32-H-frozen-config-data-transport-v2": matches.append(value)
        self.check(len(matches) == 1,"one retained CONFIG data transport cost record")
        cost = matches[0]
        self.check(cost["codec"] == "zlib-then-base85-data-only" and cost["encoded_bytes"] == 133580 and
            cost["compressed_bytes"] == 106864 and cost["decoded_bytes"] == 399151 and cost["config_sha256"] == CONFIG_SHA and
            cost["executable_sources_compressed"] is False and cost["target_calls"] == 0 and
            cost["own_cpu_seconds"] >= 0 and cost["wall_seconds"] >= 0,"actual bounded data decoder identity and cost")
        self.transport_summary = cost

    def archive_cost(self):
        matches = []
        for line in self.provider_logs["stdout"].splitlines():
            if len(line) > 65536 or not line.startswith(b"{"): continue
            try: value = load_json(line)
            except (ValueError,UnicodeError): continue
            if (isinstance(value,dict) and value.get("scientific_key") == KEY and
                value.get("phase") == "H" and "complete_archive" in value): matches.append(value)
        self.check(len(matches) == 1,"one actual H3 archive finalization receipt in normal stdout")
        record = matches[0];cost = record["complete_archive"]
        self.check(record["overall_passed"] is True and record["returncode"] == 0 and record["artifacts"] == 30 and
            record["collected_bytes"] == sum(map(len,self.raw.values())) and record["collection_bounds_passed"] is True and
            record["transport_artifacts"] == 1 and record["timeout"] is False and record["unknown"] is False,
            "wrapper original completion precedes single archive transport")
        self.check(cost["name"] == "00_COMPLETE_H3.zip" and
            {k:cost[k] for k in ("bytes","sha256")} == self.archive_identity and
            cost["members"] == 31 and cost["originals"] == 30 and
            cost["original_bytes_read_and_hashed"] == sum(map(len,self.raw.values())) and
            cost["archive_member_readback_bytes"] == self.archive_member_readback_bytes and
            cost["archive_sha256_read_bytes"] == self.archive_identity["bytes"],
            "actual archive byte work joins all thirty originals")
        self.check(all(isinstance(cost[k],(int,float)) and math.isfinite(cost[k]) and cost[k] >= 0
            for k in ("parent_cpu_seconds","wall_seconds_through_fsync","wrapper_elapsed_seconds_through_fsync")) and
            cost["wall_seconds_through_fsync"] <= cost["wrapper_elapsed_seconds_through_fsync"] < 599 and
            cost["deadline_seconds"] == 599 and
            cost["deadline_kind"] == "cooperative checks within unchanged provider 600s" and
            cost["archive_does_not_make_missing_markers_original_outputs"] is True,
            "archive finalization costs and original cooperative/provider time boundary")
        self.archive_summary = cost

    def source_zip(self):
        with zipfile.ZipFile(io.BytesIO(self.raw["SOURCE_EVIDENCE.zip"])) as z:
            info=z.infolist();self.check(len(info)<=32 and len({x.filename for x in info})==len(info) and
                sum(x.file_size for x in info)<=4*MIB and all(x.compress_type==zipfile.ZIP_STORED for x in info),"bounded unique stored ZIP")
            expected={"input/"+n for n in self.input_raw}|{"source/"+n for n in self.cfg["worker_sources"]}|{"PROTOCOL_FROZEN.json"}
            public={x["local"]:x for x in self.cfg["public_objects"] if x["local"].startswith("author/") or x["local"] in ("model/LICENSE","dataset/README.md")}
            self.check({x.filename for x in info}==expected|set(public),"source ZIP closure")
            for n,raw in self.input_raw.items():self.check(z.read("input/"+n)==raw,"archived input: "+n)
            for n,p in self.cfg["worker_sources"].items():self.check(pin(z.read("source/"+n))==p,"archived worker: "+n)
            self.check(z.read("PROTOCOL_FROZEN.json")==encoded(self.cfg["protocol"]),"archived protocol")
            for n,p in public.items():
                raw=z.read(n);self.check(len(raw)==p["bytes"],"public archived size: "+n)
                if "sha256" in p:self.check(sha(raw)==p["sha256"],"public archived SHA: "+n)
                if "git_blob" in p:self.check(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==p["git_blob"],"public archived Git identity: "+n)

    def declared_preparation(self):
        records=self.lines("DOWNLOADS.jsonl",20);objects=self.cfg["public_objects"]
        self.check(len(records)==20 and len(objects)==10,"ten complete original-cloud public GET pairs")
        for i,p in enumerate(objects):
            a,b=records[2*i:2*i+2]
            need(a["event"]=="BEGIN" and b["event"]=="RETURN" and
                a["ordinal"]==b["ordinal"]==i+1 and a["url"]==b["url"]==p["url"] and
                a["local"]==b["local"]==p["local"] and a["expected"]==b["expected"]==p and
                a["attempts"]==b["attempts"]==1 and a["automatic_retries"]==b["automatic_retries"]==0 and
                b["status"]==200 and b["bytes"]==p["bytes"] and b["wall_seconds"]>=0,
                "saved single-attempt public GET pair")
            for field in ("sha256","git_blob"):
                if field in p:need(b[field]==p[field],"saved public object identity")
        self.check(self.costs["downloads"]=={"attempts":10,"completed":10,"completed_bytes":1000340605},
            "ten complete original-cloud public objects")
        self.check("cached_input_verification" not in self.costs and "private_setup_reference" not in self.costs,
            "cloud accounting does not borrow desktop cached-preparation semantics")
        install=self.j("INSTALL.json");report=self.j("PIP_REPORT.json");packages=self.cfg["dependency_versions"]
        self.check(install["passed"] is True and install["returncode"]==0 and install["install_child_intent"]==1 and
            install["global_environment_modified"] is False and install["dependency_resolution"] is False and
            install["automatic_retries"]==0 and install["provider_torch_numpy_preserved"] is True and
            install["versions_from_report"]==packages,"one successful isolated five-package install")
        command=install["command"];target=install["target"]
        self.check(isinstance(command,list) and len(command)>22 and command[0]==self.j("RUNTIME.json")["executable"] and
            Path(target).name=="deps" and Path(target).is_absolute(),"retained interpreter and isolated dependency target")
        base=["-m","pip","--isolated","--disable-pip-version-check","install","--no-input","--no-deps",
            "--no-cache-dir","--only-binary=:all:","--progress-bar","off","--index-url","https://pypi.org/simple",
            "--retries","0","--timeout","30","--target",target,"--report"]
        need(command[1:1+len(base)]==base,"fixed isolated install flags")
        report_path=command[1+len(base)]
        need(Path(report_path).is_absolute() and Path(report_path).name=="PIP_REPORT.json","retained pip report destination")
        suffix=command[2+len(base):];resume_disabled=suffix[:2]==["--resume-retries","0"]
        if resume_disabled:suffix=suffix[2:]
        need(suffix==[name+"=="+value for name,value in sorted(packages.items())],"exact five declared package versions")
        installed=report["install"];observed={};wheels=[]
        self.check(isinstance(installed,list) and len(installed)==5,"exact five wheel report rows")
        for item in installed:
            name=item["metadata"]["name"].lower().replace("_","-");version=item["metadata"]["version"]
            need(name not in observed,"no duplicate wheel package")
            observed[name]=version;download=item["download_info"];url=download["url"];u=urlparse(url)
            digest=download["archive_info"]["hashes"]["sha256"]
            need(u.scheme=="https" and u.hostname=="files.pythonhosted.org" and url.endswith(".whl") and
                isinstance(digest,str) and len(digest)==64 and all(c in "0123456789abcdef" for c in digest),
                "official wheel source and full SHA256")
            wheels.append({"name":name,"version":version,"url":url,"sha256":digest})
        self.check(observed==packages,"independent exact five package report join")
        child=install["waited_child_rusage_delta"]
        self.check(install["wall_seconds"]>=0 and install["supervisor_cpu_seconds"]>=0 and
            child["user"]>=0 and child["system"]>=0,"saved install resource accounting")
        self.preparation_summary={"public_GET_attempts":10,"public_object_payload_bytes":1000340605,
            "public_GET_wall_seconds_sum":sum(records[2*i+1]["wall_seconds"] for i in range(10)),
            "pip_child_intents":1,"pip_wall_seconds":install["wall_seconds"],
            "pip_supervisor_CPU_within_worker_own_CPU":install["supervisor_cpu_seconds"],
            "pip_waited_child_CPU_excluded_from_worker_own_CPU":child,
            "pip_version":install["pip_version"],"pip_resume_retries_explicit_zero":resume_disabled,
            "pip_resume_branch_bound_by_archived_public_support_source":True,
            "pip_HTTP_redirect_wire_and_download_byte_counts_not_measured":True,
            "five_actual_wheels":wheels,"provider_Torch_NumPy_reinstalled":False,
            "desktop_failed_setup_costs_are_separate_historical_costs_not_zero":True}

    def wikitext(self):
        events=self.lines("WIKITEXT.jsonl",76)
        self.check(len(events)==76 and events[0]["event"]=="FROZEN_WINDOWS","token record plus three 24-loss groups")
        w=events[0];tokens=w["tokens"]
        self.check(len(tokens)==12288 and all(type(x) is int and x>=0 for x in tokens) and sha(struct.pack("<12288q",*tokens))==TOKENS_SHA and
            w["token_i64le_sha256"]==TOKENS_SHA and w["joined_text_utf8_sha256"]==TEXT_SHA and w["rows"]==4358 and
            w["joined_text_characters"]==400000 and w["windows"]==24 and w["tokens_per_window"]==512 and
            w["causal_scored_tokens_per_window"]==511 and w["attention_mask_passed"] is False,"fixed saved WikiText tokens/text identity")
        self.ppl_map,self.loss_means,self.saved_ppl,self.ppl_summary={},[],[],{}
        for i,mask in enumerate(ARMS):
            losses=events[1+i*25:25+i*25];p=events[25+i*25];values=[]
            for j,r in enumerate(losses):
                need(r["event"]=="LOSS" and r["condition"]==mask and r["window"]==j and r["tokens"]==512 and r["causal_scored_tokens"]==511 and
                    r["loss_original_dtype"]=="torch.float32","ordered saved F32 loss")
                value=r["loss"];raw=bytes.fromhex(r["loss_original_bytes_hex"])
                need(len(raw)==4 and math.isfinite(value) and value>=0 and struct.unpack("<f",raw)[0]==value and value.hex()==r["loss_float64_hex"],"loss exact word")
                values.append(value);self.ppl_map["ppl/"+mask+"/"+str(j)]=r["forward_ordinal"]
            total=sum(values);mean_hex=struct.pack("<f",total/24).hex()
            self.check(p["event"]=="PPL" and p["condition"]==mask and p["windows"]==24 and p["losses"]==values and
                p["sum_loss"]==total and p["mean_tensor_f32_hex"]==mean_hex and
                p["author_aggregation"]=="Python sum of float losses, torch.exp(torch.tensor(mean))","ordered loss sum/F32 mean: "+mask)
            pplbytes=bytes.fromhex(p["ppl_tensor_f32_hex"])
            self.check(len(pplbytes)==4 and struct.unpack("<f",pplbytes)[0]==p["perplexity"] and math.isfinite(p["perplexity"]) and
                p["perplexity"]>0,"saved PPL word consistency: "+mask)
            plain={k:v for k,v in p.items() if k not in ("event","condition")}
            self.check(self.result["WikiText_PPL"][mask]==plain,"PPL event/result equality: "+mask)
            mean=sum(map(Fraction,values),Fraction())/24
            self.ppl_summary[mask]={"mean_loss_exact":rational(mean),"mean_tensor_f32_hex":mean_hex,
                "ppl_tensor_f32_hex":pplbytes.hex(),"saved_perplexity":p["perplexity"]}
            self.loss_means.append(mean);self.saved_ppl.append(Fraction(p["perplexity"]))
        self.check(set(self.result["WikiText_PPL"])==set(ARMS),"all three PPL summaries")

    def forwards_and_costs(self):
        events=self.lines("FORWARDS.jsonl",448)
        self.check(len(events)%2==0 and 0<len(events)//2<=224,"bounded complete forward pairs")
        by_phase=defaultdict(list);rows=slots=masks=0
        for i in range(0,len(events),2):
            a,b=events[i:i+2];ordinal=i//2+1
            need(a["event"]=="BEGIN" and b["event"]=="RETURN" and a["ordinal"]==b["ordinal"]==ordinal and a["phase"]==b["phase"] and
                a["grad_enabled"] is False and b["gpu_synchronized_timing"] is False and b["host_wall_seconds"]>=0 and
                b["host_own_cpu_seconds"]>=0,"complete no-grad forward pair")
            r,width=a["input_shape"]
            need(type(r) is int and type(width) is int and r>0 and width>0 and a["input_token_slots"]==r*width,"forward token shape")
            rows+=r;slots+=r*width;masks+=a["attention_mask_slots"];by_phase[a["phase"]].append(a)
        self.check(set(by_phase)==set(self.batch_map)|set(self.ppl_map),"all forwards assigned to fixed batches/windows")
        for phase,batch in self.batch_map.items():
            entries=by_phase[phase]
            self.check(len(entries)==batch["steps"] and [e["ordinal"] for e in entries]==list(range(batch["first"],batch["last"]+1)),"row/forward join: "+phase)
            for step,e in enumerate(entries):need(e["input_shape"]==[batch["rows"],batch["width"] if step==0 else 1] and
                e["attention_mask_slots"]==batch["rows"]*(batch["width"]+step),"generation cache/mask shape")
        for phase,ordinal in self.ppl_map.items():
            entries=by_phase[phase]
            need(len(entries)==1 and entries[0]["ordinal"]==ordinal and entries[0]["input_shape"]==[1,512] and
                entries[0]["attention_mask_slots"]==0,"PPL forward join")
        n=len(events)//2
        self.check(rows<=4936 and slots<=80032 and masks<=328320 and len(self.batch_map)==19 and len(self.ppl_map)==72,"actual forward budgets")
        expected={"root_pre_hook_entries":n,"model_forward_started":n,"model_forward_returned":n,"model_forward_no_output":0,
            "pre_hook_entries_rejected_before_compute":0,"root_sequence_rows":rows,"input_token_slots":slots,"attention_mask_slots":masks,"pending":None,
            "model_load_started":1,"model_load_returned":1,"tokenizer_load_started":1,"tokenizer_load_returned":1,
            "full_hash_started":8,"full_hash_returned":8,"parameter_raw_bytes_hashed":self.manifest_summary["parameter_hash_bytes"],
            "non_support_restored_copy_bytes_hashed":self.manifest_summary["off_support_hash_bytes"],"buffer_raw_bytes_hashed":self.manifest_summary["buffer_hash_bytes"],
            "support_reads_started":14,"support_reads_returned":14,"support_bytes_copied_to_host":14*10752,
            "runtime_manifest_started":2,"runtime_manifest_returned":2,"runtime_hash_work_for_unreturned_pass_unknown":False,
            "runtime_hash_bytes_limit_per_pass":8*1024**3,"backwards":0,"optimizer_steps":0,"new_editor_calls_by_worker":0,
            "candidate_program_executions_by_worker":0,"model_or_batch_retries":0,"generate_calls_started":19,"generate_calls_returned":19,
            "generated_sequence_rows":608,"ppl_windows_returned":72,"teacher_calls_started":0,"teacher_calls_returned":0,
            "tokenizer_call_sites":482,"tokenizer_admission_calls_started":462,"tokenizer_admission_calls_returned":462,
            "tokenizer_scientific_input_call_sites":20,"batch_decode_calls":19,"arm_count_started":3,"arm_count_complete":3,"restoration_attempts":3,"restoration_completions":3}
        before,after=self.j("MODULES_BEFORE.json"),self.j("MODULES_AFTER.json")
        for m in (before,after):need(len(m["files"])<=8192 and len({f["path"] for f in m["files"]})==len(m["files"]) and
            m["hashed_bytes"]==sum(f["bytes"] for f in m["files"])<=8*1024**3,"runtime manifest counts")
        lookup={f["path"]:f for f in after["files"]}
        self.check(all(lookup.get(f["path"])==f for f in before["files"]),"loaded runtime byte measurements retained")
        expected["runtime_completed_manifest_hashed_bytes"]=before["hashed_bytes"]+after["hashed_bytes"]
        self.check(self.costs["operations"]==expected and self.result["operations"]==expected,"complete independent operation accounting")
        self.check(self.costs["worker_peak_rss_KiB"]*1024<=12*1024**3 and self.costs["gpu_peak_allocated_bytes"]<=10*1024**3 and
            self.costs["gpu_peak_reserved_bytes"]<=12*1024**3,"observed scientific memory bounds")
        runtime=self.j("RUNTIME.json")
        fixed={"torch":"2.14.1+cu130","cuda":"13.0","numpy":"2.4.6",
            "dtype":"float32","attention":"sdpa","tf32":False,"threads":1,"interop_threads":1,
            "deterministic_algorithms":True,"numeric_version_precheck_before_downloads":True}
        self.check(all(runtime[k]==v for k,v in fixed.items()) and "T4" in runtime["device_name"].upper() and
            runtime["device_total_memory"]>=10*1024**3,"original-cloud numeric runtime and T4 scope")
        self.operations=expected

    def run(self):
        failure = None
        try:
            self.inputs(); self.source_zip(); self.declared_preparation(); self.words(); self.manifests()
            self.generations(); self.wikitext(); self.forwards_and_costs(); self.restoration(); self.paired(); self.transport_cost(); self.archive_cost()
        except Exception as error:
            failure = {"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}
        result = {"schema":"H3-independent-retained-output-audit-v1","complete":failure is None,"failure":failure,
            "checks_completed":len(self.checks),"checks":self.checks,"input_pins":self.input_pins,"outputs":dict(self.outputs),
            "own_cpu_seconds":time.process_time()-self.cpu,"wall_seconds":time.monotonic()-self.wall,
            "peak_rss_KiB":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"initial_input_identity_hash_bytes":self.hash_bytes,
            "cost_snapshot_before_final_result_write":True,
            "hash_byte_scope":"Initial CONFIG, thirteen decoded inputs, canonical normal router record, original normal archive, inner manifest, thirty decoded originals and two provider logs. Archive member rereads, internal joins and output hashing are additional work within CPU/wall.",
            "new_target_calls":0,"new_editor_calls":0,"new_DAG_executions":0,"new_tokenizer_calls":0,"network_calls":0,
            "historical_C82_quality_read":False,"new_H3_quality_artifacts_read":"RESULT.json" in self.raw,
            "candidate_modified":False,"selected_endpoint":None,
            "scope":["Retained bytes, exact represented-F32 norms, frozen text rules, paired descriptive counts and forward accounting.",
                "Tokenization/decoding and full model/runtime hashes are retained joins; no new target or tokenizer remeasurement.",
                "Saved F32 PPL joins saved losses/F32 means; no alternate-exp bitwise reproduction claim.",
                "First32 excludes known160, without all-history/pretraining novelty or random-population claims.",
                "Prior setup, tokenizer fixture, discovery and scientific costs remain in the separate cumulative ledger; no equal-total-cost claim."]}
        if failure is None:
            result.update(author_prefix_scores=self.counts,strict_scores=self.strict_counts,budgets=self.budgets,
                PPL=self.ppl_summary,operations=self.operations,manifest_measurements=self.manifest_summary,
                cloud_preparation=self.preparation_summary,paired=self.paired_summary,data_transport=self.transport_summary,archive_finalization=self.archive_summary)
        self.write("RESULT.json",encoded(result))
        fd = os.open(self.output,os.O_RDONLY|os.O_DIRECTORY)
        try: os.fsync(fd)
        finally: os.close(fd)
        print(json.dumps({"complete":failure is None,"checks":len(self.checks),"RESULT":self.outputs["RESULT.json"],"new_target_calls":0},sort_keys=True),flush=True)
        return 0 if failure is None else 2


def main():
    parser = argparse.ArgumentParser()
    for name in ("retained-root","config","router-record-sha256","output"): parser.add_argument("--"+name,required=True)
    args = parser.parse_args()
    need(len(args.router_record_sha256) == 64 and all(c in "0123456789abcdef" for c in args.router_record_sha256),"actual collected record SHA")
    resource.setrlimit(resource.RLIMIT_CPU,(40,41))
    resource.setrlimit(resource.RLIMIT_AS,(512*MIB,512*MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*MIB,4*MIB))
    return Audit(args.retained_root,args.config,args.router_record_sha256,args.output).run()


if __name__ == "__main__": raise SystemExit(main())
