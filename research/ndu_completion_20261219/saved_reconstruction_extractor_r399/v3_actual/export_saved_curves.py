"""Copy exact saved split fields after the independent saved-result join."""
import hashlib
import json
import os
from pathlib import Path

ROOT=Path("/home/agent/ndu-r399-recovery/proof/saved_reconstruction_extractor_v3")
def pin(b): return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def save(name,raw):
    p=ROOT/name
    p.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        off=0
        while off<len(raw):
            n=os.write(fd,raw[off:])
            if n<=0: raise OSError("zero write")
            off+=n
        os.fsync(fd)
    finally:os.close(fd)
    d=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(d)
    finally:os.close(d)
    return pin(raw)
raw=(ROOT/"actual/RESULT.original.json").read_bytes()
assert pin(raw)=={"bytes":1773050,"sha256":"4cc9aaba4723a7437323309581db235b88f8d498c36a9ccc50b71d3db964675e"}
join_raw=(ROOT/"SAVED_RESULT_JOIN.json").read_bytes()
assert pin(join_raw)=={"bytes":269391,"sha256":"6c0496a5a0d87f96e944c397fd791593df088407e42d4aa92bf1fa70320be334"}
join=json.loads(join_raw)
assert join["status"]=="PASS_SAVED_BYTES_AND_EXACT_ARITHMETIC" and join["checks_passed"]==join["checks_total"]==4150
result=json.loads(raw)
manifest=json.loads((ROOT/"prepare_actual/SAVED_OUTPUT_INPUT.json").read_bytes())
exported={}
for split in ("validation","test"):
    saved=result["work"]["splits"][split]["result"]
    out={"schema":"hepta.saved-output.curves.v1","split":split,
         "original_training_job":manifest["producer_identity"],
         "extraction_result":pin(raw),
         "producer_run_identity":result["run_identity"],
         "beta_hex":result["work"]["prepared_result"]["beta"],
         "vectors":{k:saved[k] for k in ("old_real","new_real","diversity")},
         "residual_bounds":{k:saved[k] for k in ("old_terminal_residual_bound","new_terminal_residual_bound")}}
    assert all(len(x)==128 for x in out["vectors"].values())
    body=(json.dumps(out,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)+"\n").encode()
    exported[split]=save("curves/"+split+".exact.json",body)
selection_outer=json.loads((ROOT/"actual/SELECTION_READ.original.json").read_bytes())["response"]
selection=json.loads(next(x["text"] for x in selection_outer["content"] if x["type"]=="text"))["files"][0]
selection_body=selection["text"].encode()
assert pin(selection_body)==result["work"]["selection_pin"]
save("actual/SELECTED_WEIGHT.original.json",selection_body)
record={"schema":"hepta.saved-output.curve-export.receipt.v1","status":"COMPLETE",
        "method":"Exact field projection from saved RESULT, preserving exact rational objects",
        "result":pin(raw),"saved_join":pin(join_raw),"curves":exported,
        "new_arithmetic_evaluations":0,"new_tensor_reads":0,"new_optimization":0,
        "layout":"64 image rows then 64 speech rows, equal weights 1/128; separate per-task input sets",
        "beta_hex":result["work"]["prepared_result"]["beta"],
        "delta_hex":result["work"]["prepared_result"]["delta"]}
save("curves/EXPORT_RECEIPT.json",(json.dumps(record,sort_keys=True,separators=(",",":"))+"\n").encode())
print(json.dumps(record,sort_keys=True))

