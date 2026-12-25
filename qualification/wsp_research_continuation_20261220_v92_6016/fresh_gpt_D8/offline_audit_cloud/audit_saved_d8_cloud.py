"""Independent D8 retained-output audit: stdlib only, no target/editor calls.

Does not import or execute the scientific worker, scorer or patch code. It
checks retained measurements, not the unretained full parameter tensor bytes.
No diagnostic output is used to select a mask or repair the unique candidate.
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

MASKS = tuple(f"{i:03b}" for i in range(8))
FORMATS = ("train", "qa", "arrow", "word_answer")
METRICS = ("correct", "strict_firstline_exact", "strict_fullgeneration_exact")
NAMES = tuple("model.layers.14.mlp." + x + ".weight" for x in ("gate_proj", "up_proj", "down_proj"))
CONFIG_SHA = "de51a96717f056341f8de1d815f9021fa25c084612fab49ed879c070ea5a4119"
ORIGINAL_SHA = "28ee975e5e73e078b21a9737d9ecb1951b54c0c2b2f922ca574b775a0392fb28"
CANDIDATE_SHA = "7f03680a8a0df0ee91f5879b36d06cbc2c784bf6905e9e29b3093ff0ffbd817c"
PROGRAM_SHA = "f3958eaf0aa5bfa3d5ae54afc6871fa24fdff07b9cb09438ca001d9321addd2c"
PARENT_SHA = "391f1d1d5d2e6930719cf3bd8f7c24799837b15403a725b3560179a500475ca1"
TOKENS_SHA = "e5b415a06d3dbcd724d9e571490f6191fef1d0c43f065a7792c951a6f75de73f"
TEXT_SHA = "076d33efc4476dcc417a2bb249c0bc950bb54bbb471d73f69c15cef0010b53d0"
COMMON_SHA = "4393fb3c1283ef4a7154514daae5ea2b1182cd7ef96e1409f60e93179740e505"
KEY = "wsp601614-e3-capital-eight-subsets-20261220-d8"
MIB = 1024**2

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

def prompt(country, template):
    return {"train":"Input: "+country+"\nOutput:","qa":"Q: "+country+"\nA:",
        "arrow":country+" ->","word_answer":"word: "+country+"\nanswer:"}[template]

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

def differences(values):
    """Lattice inversion by three successive one-bit differences."""
    need(len(values)==8,"eight values required");result=list(values)
    for bit in (1,2,4):
        for i in range(8):
            if i & bit: result[i]-=result[i^bit]
    need(sum(result[1:])==values[7]-values[0],"factorial reconstruction")
    return {MASKS[i]:result[i] for i in range(1,8)}

class Audit:
    def __init__(self, artifacts, frozen_config, bound_config, bound_sha, output):
        self.wall,self.cpu=time.monotonic(),time.process_time()
        self.artifacts,self.output=Path(artifacts),Path(output)
        self.output.mkdir(mode=0o700,parents=False,exist_ok=False)
        self.checks,self.input_pins,self.outputs=[],{},{}
        self.raw,self.hash_bytes={},0
        self.frozen_config,self.bound_config,self.bound_sha=frozen_config,bound_config,bound_sha

    def check(self, condition, name):
        need(time.monotonic()-self.wall<=45,"audit wall bound");need(condition,name);self.checks.append(name)

    def write(self,name,raw):
        need(Path(name).name==name and len(raw)<=4*MIB,"output cap")
        with (self.output/name).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
        self.outputs[name]=pin(raw)

    def j(self,name):return load_json(self.raw[name])
    def lines(self,name,limit):return jsonlines(self.raw[name],limit)

    def inputs(self):
        oldraw=read_regular(self.frozen_config,128*1024);newraw=read_regular(self.bound_config,128*1024)
        self.check(sha(oldraw)==CONFIG_SHA and sha(newraw)==self.bound_sha,"frozen and actual config identities")
        self.input_pins.update(frozen_config=pin(oldraw),actual_bound_config=pin(newraw));self.hash_bytes+=len(oldraw)+len(newraw)
        old,cfg=load_json(oldraw),load_json(newraw);self.cfg=cfg
        self.check(cfg==old and self.bound_sha==CONFIG_SHA and cfg["key"]==KEY and cfg["phase"]=="D","exact original-cloud scientific config identity")
        for name in ("artifacts","inputs","public_objects","dependency_versions"):
            self.check(cfg[name]==old[name],"unchanged config: "+name)
        for name in ("WikiText","arms","data","factorial","fixed_candidate","generation","model","restoration","scoring","support","target_bounds"):
            self.check(cfg["protocol"][name]==old["protocol"][name],"unchanged science: "+name)
        sources=dict(old["worker_sources"])
        self.check(sources["worker_common.py"]=={"bytes":25804,"sha256":COMMON_SHA},"original-cloud common source")
        self.check(cfg["worker_sources"]==sources,"six exact reviewed sources")
        self.input_raw={}
        for name,p in cfg["inputs"].items():
            raw=base64.b64decode(p["base64"],validate=True)
            self.check(pin(raw)=={k:p[k] for k in ("bytes","sha256")},"frozen input: "+name)
            self.input_raw[name]=raw;self.hash_bytes+=len(raw)
        self.parent=self.input_raw["ORIGINAL_2688.f32le"];self.candidate=self.input_raw["CANDIDATE_2688.f32le"]
        self.check(sha(self.parent)==ORIGINAL_SHA and sha(self.candidate)==CANDIDATE_SHA and
            sha(self.input_raw["CANDIDATE_PROGRAM.json"])==PROGRAM_SHA,"unique E3 program and words")
        d=load_json(self.input_raw["CAPITAL_B.json"])
        self.check(len(d["test"])==114 and len(d["train"])==16 and "dev" not in d and d["previous_test_exposure"] is True,"fixed exposed data")
        self.data=d["test"];expected=set(cfg["artifacts"])
        self.check(len(expected)==len(cfg["artifacts"])==32 and {p.name for p in self.artifacts.iterdir()}==expected,"exact 32 artifact names")
        for name in cfg["artifacts"]:
            raw=read_regular(self.artifacts/name,65536 if name=="OUTPUT_INDEX.json" else 4*MIB)
            self.raw[name]=raw;self.input_pins[name]=pin(raw);self.hash_bytes+=len(raw)
        self.check(sum(map(len,self.raw.values()))<=32*MIB,"total artifact bytes")
        index=self.j("OUTPUT_INDEX.json");rows=index["artifacts"]
        self.check(index["schema"]=="wsp-v4-public-output-index-v1" and index["scientific_key"]==KEY and index["phase"]=="D" and
            len(rows)==len({r["name"] for r in rows})==31 and {r["name"] for r in rows}==expected-{"OUTPUT_INDEX.json"},"output index identity and names")
        for r in rows:self.check(r["not_produced"] is False and self.input_pins[r["name"]]=={k:r[k] for k in ("bytes","sha256")},"actual produced bytes: "+r["name"])
        self.check(index["bytes_excluding_index"]==sum(len(v) for k,v in self.raw.items() if k!="OUTPUT_INDEX.json") and
            index["count_excluding_index"]==31 and index["all_collection_bounds_passed"] is True and index["worker_and_parent_passed"] is True,"complete bounded collection")
        self.result,self.costs,self.secondary=self.j("RESULT.json"),self.j("COSTS.json"),self.j("SECONDARY_SCORES.json")
        r,c=self.result,self.j("CLOUD_PROCESS.json")
        self.check(r["schema"]=="wsp-v5-eight-subset-diagnostics-result-v1" and r["scientific_key"]==KEY and r["phase"]=="D" and
            r["completed"] is True and r["completed_masks"]==r["fixed_masks"]==list(MASKS) and r["failure"] is None and self.j("FAILURE.json") is None,"all eight arms completed")
        self.check(c["returncode"]==0 and c["scientific_result_completed"] is True and c["overall_passed"] is True and
            c["not_produced_artifacts"]==[] and c["timeout"] is False and c["unknown_launch_outcome"] is False,"wrapper completed without missing markers")
        self.check(self.j("PROTOCOL.json")==cfg["protocol"],"actual bound protocol")
        self.check(r["new_editor_or_DAG_calls"]==0 and r["original_B_failure_not_revised"] is True and r["candidate_acceptance_performed"] is False and
            r["selected_best_mask"] is None and r["production_model_published"] is False and r["candidate_applied_to_live_service"] is False and
            r["all_masks_are_diagnostics_not_new_editor_proposals"] is True,"diagnostic scope unchanged")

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


    def words(self):
        self.arm_words,self.budgets={},{}
        for mask in MASKS:
            raw=b"".join((self.candidate if bit=="1" else self.parent)[3584*i:3584*(i+1)] for i,bit in enumerate(mask))
            budget=exact_budget(self.parent,raw);self.arm_words[mask]=raw;self.budgets[mask]=budget;r=self.result["arm_records"][mask]
            self.check(r["mask"]==mask and r["bit_order"]==["gate","up","down"] and r["derived_word_sha256"]==sha(raw) and r["budget"]==budget and
                budget["word_changes"]==budget["numerical_changes"]==896*mask.count("1") and r["full_candidate_unchanged"] is True and
                r["new_editor_or_DAG_or_training"] is False and r["selection_or_interpolation_or_projection"] is False,"exact selected words and budget: "+mask)
        self.check(self.result["full_candidate_budget"]==self.budgets["111"],"independent full Fraction budget")
        self.check(all(int(b["sum_squared_units"])<=int(self.budgets["111"]["sum_squared_units"]) for b in self.budgets.values()),"disjoint subset norm monotonicity")
        edits=self.lines("EDIT.jsonl",64);self.edits=edits
        self.check(len(edits)==64 and len(self.raw["EDIT_SLICES.bin"])==24*10752,"24 snapshots and 64 edit records")
        snapshot=0
        for arm,mask in enumerate(MASKS):
            events=edits[arm*8:(arm+1)*8]
            self.check([e["event"] for e in events]==["SUPPORT_WORDS","CANDIDATE_ASSIGNMENT_INTENT"]+["SLICE_ASSIGNED"]*3+
                ["SUPPORT_WORDS","CANDIDATE_FULL_SUPPORT_CHECK_COMPLETE","SUPPORT_WORDS"],"ordered edit records: "+mask)
            for index,stage,raw in ((0,"before",self.parent),(5,"candidate",self.arm_words[mask]),(7,"restored",self.parent)):
                e=events[index];offset=snapshot*10752;snapshot+=1
                self.check(e["mask"]==mask and e["stage"]==stage and e["artifact"]=="EDIT_SLICES.bin" and e["offset"]==offset and
                    e["bytes"]==10752 and e["sha256"]==sha(raw) and self.raw["EDIT_SLICES.bin"][offset:offset+10752]==raw,"actual support bytes: "+mask+"/"+stage)
            e=events[1];self.check(e["mask"]==mask and e["word_count"]==2688 and e["budget"]==self.budgets[mask] and
                e["candidate_sha256"]==sha(self.arm_words[mask]) and e["operation"]=="replacement assignment, not add_delta" and e["repair_or_projection"] is False,"assignment intent: "+mask)
            for i,e in enumerate(events[2:5]):self.check(e["parameter"]==NAMES[i] and e["section"]==i and e["word_count"]==896 and
                e["source_bytes_sha256"]==sha(self.arm_words[mask][3584*i:3584*(i+1)]),"assigned slice: "+mask+"/"+str(i))
            self.check(events[6]["non_support_words_unchanged"] is True and events[6]["candidate_science_started_before_full_check"] is False,"pre-science support check: "+mask)

    def manifests(self):
        rows=self.lines("MODEL_IDENTITIES.jsonl",18)
        stages=["MODEL_BEFORE.json"]+["ARM_"+m+"_"+s for m in MASKS for s in ("CANDIDATE","RESTORED")]+["MODEL_FINAL.json"]
        self.check(len(rows)==18 and [r["stage"] for r in rows]==stages,"18 ordered full model measurements")
        parent=rows[0]["manifest"];pmap={p["name"]:p for p in parent["parameters"]}
        self.check(parent["canonical_parameter_manifest_sha256"]==PARENT_SHA and len(pmap)==len(parent["parameters"]) and set(NAMES)<=set(pmap),"complete original parameter identity")
        for r in rows:
            m=r["manifest"];params=m["parameters"]
            self.check(sha(encoded(params))==m["canonical_parameter_manifest_sha256"] and m["unique_numel"]==494032768 and m["unique_raw_bytes"]==1976131072 and
                sum(p["numel"] for p in params)==494032768 and sum(p["bytes"] for p in params)==1976131072 and
                all(p["bytes"]==4*p["numel"] and p["numel"]==math.prod(p["shape"]) and p["dtype"]=="torch.float32" for p in params),"self-consistent full measurement: "+r["stage"])
            self.check(m["aliases"]==parent["aliases"] and m["buffers"]==parent["buffers"] and [p["name"] for p in params]==[p["name"] for p in parent["parameters"]],"unchanged structure and buffers: "+r["stage"])
            if r["stage"].endswith("_CANDIDATE"):
                mask=r["stage"].split("_")[1]
                for p in params:
                    old=pmap[p["name"]]
                    if p["name"] in NAMES:
                        need({k:v for k,v in p.items() if k not in ("sha256","non_edit_bytes_sha256")}=={k:v for k,v in old.items() if k!="sha256"} and
                            p["non_edit_bytes_sha256"]==old["sha256"],"saved off-support reconstructed identity")
                        if mask[NAMES.index(p["name"])]=="0":need(p["sha256"]==old["sha256"],"unselected tensor identity")
                    else:need(p==old,"outside candidate tensor identity")
                self.check(self.edits[MASKS.index(mask)*8+6]["complete_parameter_manifest"]==m["canonical_parameter_manifest_sha256"],"edit/full-manifest join: "+mask)
            else:self.check(m==parent,"complete parent restored: "+r["stage"])
        self.manifest_summary={"passes":18,"parent_sha256":PARENT_SHA,"parameter_hash_bytes":18*1976131072,
            "off_support_hash_bytes":8*sum(pmap[n]["bytes"] for n in NAMES),"buffer_hash_bytes":18*sum(b["bytes"] for b in parent["buffers"]),
            "scope":"Retained complete hash measurements validated; unretained full parameters not remeasured."}

    def generations(self):
        allrows=[]
        for i in range(8):
            rows=self.lines(f"GENERATIONS_{i}.jsonl",512)
            self.check(len(rows)==(512 if i<7 else 178),"generation shard count: "+str(i));allrows.extend(rows)
        self.check(len(allrows)==3762,"all 3762 saved generation rows")
        conditions=[(m,f) for m in MASKS for f in FORMATS]+[("restored","train")]
        groups,independent={},[]
        paired=("row","input","answers","prompt","input_ids","attention_mask")
        restored_fields=paired+("generated_suffix_ids","decoded_raw","normalized","full_normalized")+METRICS
        self.counts,self.strict_counts,self.batch_map={},{},{}
        for k,(mask,template) in enumerate(conditions):
            rows=allrows[k*114:(k+1)*114];tag=mask+"/"+template;groups[tag]=rows
            for i,(row,(country,answers)) in enumerate(zip(rows,self.data)):
                need(row["condition"]==mask and row["template"]==template and row["split"]=="test" and row["row"]==i and
                    row["input"]==country and row["answers"]==answers and row["prompt"]==prompt(country,template) and
                    row["max_new_tokens"]==8,"frozen generated row identity")
                ids,att=row["input_ids"],row["attention_mask"]
                need(isinstance(ids,list) and 1<=len(ids)<=32 and len(att)==len(ids) and all(type(x) is int and x>=0 for x in ids) and
                    all(type(x) is int and x in (0,1) for x in att) and att==sorted(att) and att[-1]==1,"saved left padding/mask shape")
                need(1<=len(row["generated_suffix_ids"])<=8 and all(type(x) is int and x>=0 for x in row["generated_suffix_ids"]) and
                    len(row["decoded_raw"].encode())<=8192,"bounded saved generation")
                computed=scores(row["decoded_raw"],answers)
                need(all(row[name]==v for name,v in computed.items()),"independent text scoring")
                independent.append({"condition":mask,"template":template,"row":i,**computed})
                if mask!="000":need(all(row[x]==groups["000/"+template][i][x] for x in paired),"eight-mask paired inputs")
                if mask=="restored":need(all(row[x]==groups["000/train"][i][x] for x in restored_fields),"restored token/string/scoring identity")
            primary={"rows":114,"correct":sum(r["correct"] for r in rows),"accuracy":sum(r["correct"] for r in rows)/114}
            secondary={"rows":114,"strict_firstline_exact":sum(r["strict_firstline_exact"] for r in rows),
                "strict_fullgeneration_exact":sum(r["strict_fullgeneration_exact"] for r in rows)}
            self.check(self.result["primary_scores"][tag]==primary and self.result["strict_secondary_scores"][tag]==secondary and
                self.secondary["scores"][tag]==secondary,"independent three-rule scores: "+tag)
            self.counts[tag],self.strict_counts[tag]=primary,secondary
            for start in (0,32,64,96):
                batch=rows[start:start+32];first,last=batch[0]["forward_first_ordinal"],batch[0]["forward_last_ordinal"]
                width=len(batch[0]["input_ids"]);steps=last-first+1
                need(1<=steps<=8 and all(r["batch_start"]==start and len(r["input_ids"])==width and r["forward_first_ordinal"]==first and
                    r["forward_last_ordinal"]==last and len(r["generated_suffix_ids"])==steps for r in batch),"generation batch/forward interval")
                self.batch_map["generate/"+tag+"/batch"+str(start//32)]={"first":first,"last":last,"rows":len(batch),"width":width,"steps":steps}
        self.check(set(self.result["primary_scores"])==set(groups) and set(self.result["strict_secondary_scores"])==set(groups) and
            set(self.secondary["scores"])==set(groups),"no omitted score groups")
        self.groups=groups
        self.write("RECOMPUTED_ROWS.jsonl",b"".join(encoded(r) for r in independent))

    def wikitext(self):
        events=self.lines("WIKITEXT.jsonl",201)
        self.check(len(events)==201 and events[0]["event"]=="FROZEN_WINDOWS","token record plus eight 24-loss groups")
        w=events[0];tokens=w["tokens"]
        self.check(len(tokens)==12288 and all(type(x) is int and x>=0 for x in tokens) and sha(struct.pack("<12288q",*tokens))==TOKENS_SHA and
            w["token_i64le_sha256"]==TOKENS_SHA and w["joined_text_utf8_sha256"]==TEXT_SHA and w["rows"]==4358 and
            w["joined_text_characters"]==400000 and w["windows"]==24 and w["tokens_per_window"]==512 and
            w["causal_scored_tokens_per_window"]==511 and w["attention_mask_passed"] is False,"fixed saved WikiText tokens/text identity")
        self.ppl_map,self.loss_means,self.saved_ppl,self.ppl_summary={},[],[],{}
        for i,mask in enumerate(MASKS):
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
        self.check(set(self.result["WikiText_PPL"])==set(MASKS),"all eight PPL summaries")

    def forwards_and_costs(self):
        events=self.lines("FORWARDS.jsonl",2496)
        self.check(len(events)%2==0 and 0<len(events)//2<=1248,"bounded complete forward pairs")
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
        self.check(rows<=30288 and slots<=245022 and masks<=1068408 and len(self.batch_map)==132 and len(self.ppl_map)==192,"actual forward budgets")
        expected={"root_pre_hook_entries":n,"model_forward_started":n,"model_forward_returned":n,"model_forward_no_output":0,
            "pre_hook_entries_rejected_before_compute":0,"root_sequence_rows":rows,"input_token_slots":slots,"attention_mask_slots":masks,"pending":None,
            "model_load_started":1,"model_load_returned":1,"tokenizer_load_started":1,"tokenizer_load_returned":1,
            "full_hash_started":18,"full_hash_returned":18,"parameter_raw_bytes_hashed":self.manifest_summary["parameter_hash_bytes"],
            "non_support_restored_copy_bytes_hashed":self.manifest_summary["off_support_hash_bytes"],"buffer_raw_bytes_hashed":self.manifest_summary["buffer_hash_bytes"],
            "support_reads_started":34,"support_reads_returned":34,"support_bytes_copied_to_host":34*10752,
            "runtime_manifest_started":2,"runtime_manifest_returned":2,"runtime_hash_work_for_unreturned_pass_unknown":False,
            "runtime_hash_bytes_limit_per_pass":8*1024**3,"backwards":0,"optimizer_steps":0,"new_editor_calls_by_worker":0,
            "candidate_program_executions_by_worker":0,"model_or_batch_retries":0,"generate_calls_started":132,"generate_calls_returned":132,
            "generated_sequence_rows":3762,"ppl_windows_returned":192,"teacher_calls_started":0,"teacher_calls_returned":0,
            "tokenizer_call_sites":133,"batch_decode_calls":132,"arm_count_started":8,"arm_count_complete":8,"restoration_attempts":8,"restoration_completions":8}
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

    def restoration(self):
        records=self.lines("RESTORATIONS.jsonl",9)
        self.check(len(records)==9 and [r["mask"] for r in records[:8]]==list(MASKS),"eight ordered restoration records")
        for r in records[:8]:
            mask=r["mask"]
            self.check(r["event"]=="ARM_RESTORATION" and r["attempted"] is True and r["completed"] is True and r["assignment_errors"]==[] and
                r["restored_support_sha256"]==ORIGINAL_SHA and r["support_bytes_equal_original"] is True and r["whole_identity_objects_equal"] is True and
                r["before_full_manifest_sha256"]==r["restored_full_manifest_sha256"]==PARENT_SHA and r["original_assignment_not_subtraction"] is True and
                r["regenerated_rows"]==0,"ordinary restore completed: "+mask)
            self.check({k:v for k,v in r.items() if k not in ("event","mask")}==self.result["restorations"][mask],"restore event/result equality: "+mask)
        final=records[-1]
        self.check(final["event"]=="FINAL_BEHAVIOR_RESTORATION" and final["compared_to"]=="000/train" and final["regenerated_rows"]==114 and
            final["regenerated_template"]=="train" and final["all_114_generation_token_lists_and_strings_identical"] is True and
            final["final_whole_identity_objects_equal"] is True and final["regeneration_is_additional_validation_not_additional_candidate_search"] is True,
            "final 114 token/string behavioral restoration")
        self.check({k:v for k,v in final.items() if k not in ("event","compared_to")}==self.result["final_behavior_restoration"],"final restore event/result equality")

    def factorial(self):
        counts,row_records={},[]
        for template in FORMATS:
            counts[template]={}
            for i,(country,_) in enumerate(self.data):
                r={"template":template,"row":i,"input":country,"metrics":{}}
                for metric in METRICS:
                    values=[int(self.groups[m+"/"+template][i][metric]) for m in MASKS]
                    r["metrics"][metric]={"all_eight_values":values,"mobius_coefficients":differences(values)}
                row_records.append(r)
            for metric in METRICS:
                values=[sum(int(r[metric]) for r in self.groups[m+"/"+template]) for m in MASKS];d=differences(values)
                self.check(all(d[m]==sum(r["metrics"][metric]["mobius_coefficients"][m] for r in row_records if r["template"]==template) for m in MASKS[1:]),
                    "row-to-total lattice linearity: "+template+"/"+metric)
                counts[template][metric]={"all_eight_values":values,"mobius_coefficients":d}
        continuous={}
        for name,values in (("mean_of_saved_window_losses",self.loss_means),("saved_F32_PPL",self.saved_ppl)):
            continuous[name]={"all_eight_exact_values":[exact_record(v) for v in values],
                "mobius_coefficients":{k:exact_record(v) for k,v in differences(values).items()}}
        frozen=self.secondary["factorial"]
        self.check(self.secondary["used_for_selection"] is False and self.secondary["complete_factorial"] is True and
            frozen["all_eight_masks_reported"] is True and frozen["masks"]==list(MASKS) and frozen["bit_order"]==["gate","up","down"] and
            frozen["diagnostic_only"] is True and frozen["selection_or_repair_or_replacement_of_B_candidate"] is False and
            frozen["PPL_exp_nonlinearity_not_a_weight_derivative"] is True,"factorial descriptive scope")
        self.check(frozen["counts"]==counts and frozen["row_differences"]==row_records and frozen["saved_loss_and_PPL"]==continuous,
            "independent lattice inversion equals all saved discrete and continuous coefficients")
        self.write("INDEPENDENT_INTERACTIONS.json",encoded({"masks":list(MASKS),"bit_order":["gate","up","down"],
            "counts":counts,"rows":row_records,"saved_loss_and_PPL":continuous,"chosen_mask":None,"diagnostic_only":True}))

    def run(self):
        failure=None
        try:
            self.inputs();self.source_zip();self.declared_preparation();self.words();self.manifests();self.generations()
            self.wikitext();self.forwards_and_costs();self.restoration();self.factorial()
        except Exception as e:failure={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()}
        result={"schema":"wsp-D8-original-cloud-independent-saved-output-audit-v1","complete":failure is None,"failure":failure,
            "checks_completed":len(self.checks),"checks":self.checks,"input_pins":self.input_pins,"outputs":dict(self.outputs),
            "own_cpu_seconds":time.process_time()-self.cpu,"wall_seconds":time.monotonic()-self.wall,
            "peak_rss_KiB":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"initial_input_identity_hash_bytes":self.hash_bytes,
            "cost_snapshot_before_final_result_write":True,
            "hash_byte_scope":"Initial identity pass over two configs, eight decoded scientific inputs and 32 artifacts; internal digest joins/output hashes are additional work within recorded CPU/wall.",
            "new_target_calls":0,"new_editor_calls":0,"new_DAG_executions":0,"network_calls":0,
            "C_quality_read":False,"candidate_modified":False,"best_mask_selected":None,
            "scope":["Retained bytes, exact represented-F32 norms, independent text rules, forward accounting and lattice inversion.",
                "Tokenization/decoding and full model/runtime hashes are retained joins; no new target remeasurement.",
                "Saved F32 PPL joined to saved losses/mean; no alternate-exp bitwise reproduction claim.",
                "Same 114 exposed countries in four formats; no blind test or production claim."]}
        if failure is None:result.update(primary_scores=self.counts,strict_scores=self.strict_counts,budgets=self.budgets,
            PPL=self.ppl_summary,operations=self.operations,manifest_measurements=self.manifest_summary,
            cloud_preparation=self.preparation_summary)
        self.write("RESULT.json",encoded(result))
        fd=os.open(self.output,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
        print(json.dumps({"complete":failure is None,"checks":len(self.checks),"RESULT":self.outputs["RESULT.json"],"new_target_calls":0},sort_keys=True),flush=True)
        return 0 if failure is None else 2

def main():
    p=argparse.ArgumentParser()
    for name in ("artifacts","frozen-config","bound-config","bound-config-sha256","output"):p.add_argument("--"+name,required=True)
    a=p.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU,(40,41));resource.setrlimit(resource.RLIMIT_AS,(512*MIB,512*MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*MIB,4*MIB))
    return Audit(a.artifacts,a.frozen_config,a.bound_config,a.bound_config_sha256,a.output).run()

if __name__=="__main__":raise SystemExit(main())
