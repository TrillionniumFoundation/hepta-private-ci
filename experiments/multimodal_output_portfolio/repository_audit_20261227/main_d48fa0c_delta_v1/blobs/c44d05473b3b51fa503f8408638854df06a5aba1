"""Freeze a real six-tensor Laya F32 preimage and explicit diagnostic target.

The target restores only four recorded scorer factors to their real parent
values. The two current ACT factors remain byte-identical. It is not a complete
historical parent, a deployable candidate manifest, or a quality improvement.
No Torch, model base, GPU, training, or production artifact write is used.
"""
from __future__ import annotations
import argparse, hashlib, json, math, os, stat, struct, sys, time
from fractions import Fraction as F
from pathlib import Path

PINS = {
    "candidate": "94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0",
    "parent": "52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73",
}
SHAPES = {
    "model.act_head.2.A": [1, 64], "model.act_head.2.B": [2, 1],
    "model.scorer.1.A": [2, 768], "model.scorer.1.B": [4, 2],
    "model.scorer.3.A": [1, 768], "model.scorer.3.B": [1, 1],
}

def need(ok, why):
    if not ok: raise RuntimeError(why)

def wire(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode()+b"\n"

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def read(path, role):
    path = Path(path)
    fd = os.open(path, os.O_RDONLY|os.O_NOFOLLOW)
    try:
        s = os.fstat(fd)
        need(stat.S_ISREG(s.st_mode) and s.st_size < 65536, "SMALL_REGULAR_ADAPTER")
        with os.fdopen(os.dup(fd), "rb") as stream: raw = stream.read()
        z = os.fstat(fd)
        need((s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns) ==
             (z.st_ino, z.st_size, z.st_mtime_ns, z.st_ctime_ns), "INPUT_CHANGED")
    finally: os.close(fd)
    need(pin(raw)["sha256"] == PINS[role], "REAL_ADAPTER_PIN")
    return raw

def parse(raw, role):
    length = struct.unpack("<Q", raw[:8])[0]
    need(0 < length < 65536 and length+8 <= len(raw), "SAFE_HEADER_LENGTH")
    header = json.loads(raw[8:8+length]); offset = 8+length
    expected = SHAPES if role == "candidate" else {k:v for k,v in SHAPES.items() if ".scorer." in k}
    need(set(header) == set(expected), "EXACT_OBSERVED_TENSOR_SET")
    records = []
    for name, item in header.items():
        need(item["dtype"] == "F32" and item["shape"] == expected[name], "F32_ORIGINAL_SHAPE")
        a,b = item["data_offsets"]; count = math.prod(item["shape"])
        need(type(a) is int and type(b) is int and a >= 0 and b-a == 4*count and
             b+offset <= len(raw), "EXACT_TENSOR_BYTES")
        words = [raw[offset+i:offset+i+4] for i in range(a,b,4)]
        need(all(((int.from_bytes(w,"little")>>23)&255) != 255 for w in words), "FINITE_F32_WORDS")
        records.append({"name": name, "shape": item["shape"], "dtype": "F32", "data_offsets": [a,b],
            "file_offsets": [offset+a, offset+b], "words": count,
            "raw": raw[offset+a:offset+b], "word_bytes": words})
    records.sort(key=lambda x:x["data_offsets"][0])
    need(records[0]["data_offsets"][0] == 0 and records[-1]["data_offsets"][1] == len(raw)-offset and
         all(x["data_offsets"][1] == y["data_offsets"][0] for x,y in zip(records,records[1:])),
         "COMPLETE_NONOVERLAPPING_CONTIGUOUS_PAYLOAD")
    return offset, records

def exact_matrix(record):
    values = [F.from_float(struct.unpack("<f", w)[0]) for w in record["word_bytes"]]
    n,m = record["shape"]
    return [values[i*m:(i+1)*m] for i in range(n)]

def matmul(b,a):
    return [[sum((b[i][k]*a[k][j] for k in range(len(a))), F())
             for j in range(len(a[0]))] for i in range(len(b))]

def rank_with_pivots(matrix):
    rows = [list(row) for row in matrix]; n,m = len(rows),len(rows[0]); rank=0; pivots=[]
    for column in range(m):
        pivot = next((i for i in range(rank,n) if rows[i][column]), None)
        if pivot is None: continue
        rows[rank],rows[pivot] = rows[pivot],rows[rank]
        d = rows[rank][column]
        rows[rank] = [x/d for x in rows[rank]]
        for i in range(rank+1,n):
            d = rows[i][column]
            if d: rows[i] = [x-d*y for x,y in zip(rows[i], rows[rank])]
        rank += 1; pivots.append(column)
        if rank == n: break
    need(all(all(x == 0 for x in row) for row in rows[rank:]), "EXACT_ELIMINATION_RESIDUAL")
    return {"rank":rank, "pivot_columns":pivots,
            "reduced_nonzero_rows_sha256":pin(wire([[str(x) for x in row] for row in rows[:rank]]))["sha256"]}

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--candidate",required=True)
    ap.add_argument("--parent",required=True);ap.add_argument("--output",required=True)
    args=ap.parse_args();start_cpu,start_wall=time.process_time(),time.monotonic();os.umask(0o077)
    candidate=read(args.candidate,"candidate");parent=read(args.parent,"parent")
    off,candidate_records=parse(candidate,"candidate");poff,parent_records=parse(parent,"parent")
    cb={r["name"]:r for r in candidate_records};pb={r["name"]:r for r in parent_records}
    need(sum(r["words"] for r in candidate_records)==2379 and sum(r["words"] for r in parent_records)==2313,
         "2379_CURRENT_AND_2313_RECORDED_PARENT_WORDS")
    target=bytearray(candidate)
    for name,record in pb.items():
        begin,end=cb[name]["file_offsets"]
        need(record["shape"]==cb[name]["shape"],"SAME_SCORER_SHAPE")
        target[begin:end]=record["raw"]
    target=bytes(target)
    need(target[:off]==candidate[:off],"CURRENT_HEADER_PRESERVED")
    _,target_records=parse(target,"candidate");tb={r["name"]:r for r in target_records}
    for name,r in cb.items():
        need(tb[name]["raw"]==(pb[name]["raw"] if name in pb else r["raw"]),"ONLY_DECLARED_FACTOR_REPLACEMENT")
    words=[];tensor_layout=[]
    for record in candidate_records:
        name=record["name"];before=record["word_bytes"];after=tb[name]["word_bytes"]
        local_changed=0
        for i,(a,b) in enumerate(zip(before,after)):
            flat=record["data_offsets"][0]//4+i;local_changed+=a!=b
            words.append({"flat_index":flat,"tensor":name,"tensor_flat_index":i,
                "tensor_coordinate":[i//record["shape"][1],i%record["shape"][1]],
                "file_byte_offset":off+4*flat,"current_f32le_hex":a.hex(),"diagnostic_f32le_hex":b.hex(),
                "changed":a!=b,"replacement_origin":"RECORDED_PARENT_SCORER" if name in pb else "CURRENT_CANDIDATE_ACT_PRESERVED"})
        tensor_layout.append({k:record[k] for k in ("name","shape","dtype","data_offsets","file_offsets","words")}
                             |{"changed_words":local_changed,"target_origin":"RECORDED_PARENT_SCORER" if name in pb else "CURRENT_CANDIDATE_ACT_PRESERVED"})
    need([w["flat_index"] for w in words]==list(range(2379)),"TOTAL_FILE_TENSOR_WORD_BIJECTION")
    rank_records={}
    for layer in ("scorer.1","scorer.3","act_head.2"):
        a=exact_matrix(cb["model."+layer+".A"]);b=exact_matrix(cb["model."+layer+".B"])
        cm=matmul(b,a)
        if layer.startswith("scorer"):
            pm=matmul(exact_matrix(pb["model."+layer+".B"]),exact_matrix(pb["model."+layer+".A"]))
            parent_basis="ACTUAL_RECORDED_PARENT_FACTORS"
        else:
            pm=[[F() for _ in row] for row in cm]
            parent_basis="NO_PARENT_ACT_ADAPTER; EFFECTIVE_DELTA_ZERO; NO_PARENT_A_RECONSTRUCTED"
        delta=[[x-y for x,y in zip(cr,pr)] for cr,pr in zip(cm,pm)]
        rank_records[layer]={"shape":[len(cm),len(cm[0])],"parent_effective_basis":parent_basis,
            "parent_ideal_BA":rank_with_pivots(pm),"candidate_ideal_BA":rank_with_pivots(cm),
            "actual_job_ideal_BA_difference":rank_with_pivots(delta),
            "not_a_bitwise_GPU_two_linear_equivalence_claim":True}
    output=Path(args.output);output.mkdir(mode=0o700,parents=True,exist_ok=False)
    def put(name,data):
        with (output/name).open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
        (output/name).chmod(0o400);return pin(data)
    current_pin=put("CURRENT_CANDIDATE.safetensors",candidate)
    parent_pin=put("RECORDED_PARENT_FOUR_SCORER.safetensors",parent)
    target_pin=put("SCORER_PARENT_ACT_CURRENT.diagnostic.safetensors",target)
    manifest={"schema":"hepta.wsp.real-laya-f32-2379-word-inventory.v1","current":current_pin,
        "recorded_parent":parent_pin,"diagnostic_target":target_pin,"payload_offset":off,
        "payload_bytes":len(candidate)-off,"tensor_layout":tensor_layout,"words":words,
        "target_is_complete_historical_parent":False,"ability_or_quality_improvement_claim":False,
        "parent_ACT_A_observed_or_reconstructed":False}
    manifest_pin=put("F32_WORDS.private.json",wire(manifest))
    changed=[w["flat_index"] for w in words if w["changed"]]
    mask_pin=put("CHANGED_MASK.private.json",wire({"changed_indices":changed,"eligible_indices":list(range(2379)),
        "scorer_replacement_support_words":2313,"ACT_exact_preserved_words":66}))
    rank_pin=put("EXACT_FACTOR_RANKS.public.json",wire({"schema":"hepta.wsp.laya-ideal-factor-rank-audit.v1",
        "arithmetic":"Exact rational values of observed F32 factors; ideal real BA algebra only.",
        "layers":rank_records,"model_forward_calls":0,"quality_claim":False}))
    result={"schema":"hepta.wsp.laya-f32-transaction-input-freeze.v1","current":current_pin,
        "recorded_parent_four_scorer":parent_pin,"diagnostic_target":target_pin,"inventory":manifest_pin,
        "difference_mask":mask_pin,"exact_factor_ranks":rank_pin,"current_file_bytes":len(candidate),
        "payload_offset":off,"payload_bytes":len(candidate)-off,"current_tensor_count":6,
        "current_F32_words":2379,"parent_tensor_count":4,"parent_F32_words":2313,
        "header_bytes_preserved":off,"changed_words":len(changed),
        "changed_bytes":sum(x!=y for x,y in zip(candidate,target)),"ACT_words_preserved":66,
        "tensor_layout":tensor_layout,"complete_historical_parent_restored":False,
        "target_validated_by_Actor":False,"target_frozen_before_native_execution":True,
        "native_execution_performed":False,"model_forward_calls":0,"GPU_initialized":False,
        "torch_imported":"torch" in sys.modules,"base_model_payload_read":False,
        "production_files_written":0,"CPU_seconds":time.process_time()-start_cpu,
        "wall_seconds":time.monotonic()-start_wall,"source":pin(Path(__file__).read_bytes())}
    need(not result["torch_imported"],"NO_TORCH")
    put("FROZEN.public.json",wire(result));print(json.dumps(result,sort_keys=True))

if __name__=="__main__": main()
