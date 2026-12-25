"""Before entropy: bind four existing F32 files and convert the raw BP endpoint once.

No candidate is chosen using new-world data or its expected comparative result.
The failed old design acceptance gate and its reference alias remain explicit.
"""
from pathlib import Path
import gzip
import hashlib
import json
import os
import sys
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[key]="1"
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"inputs/vendor"))
import numpy as np
from tensor_io import canonical,decode_f32,encode_f32,physical_template,TENSORS

EXISTING={
    "parent":("/tmp/hepta-fit53-f32-qualification-2a7-v1/artifacts/parent_f32.safetensors","f4ffb8bb33d261299accdef21610ab4b09f7e090848664e719a0dc91cad83bfa"),
    "reference_f32":("/tmp/hepta-fit53-f32-qualification-2a7-v1/artifacts/reference_f32.safetensors","efc21b8894755367d893449e132eb896b80e963ea0c37079cfdfc82ef657fcf2"),
    "v2_f32":("/tmp/hepta-fit53-f32-qualification-2a7-v1/artifacts/v2_f32.safetensors","33408beb3050899eda03d4cf531ce9d1c8b1ff71b4c08432463a0384b8ec24fe"),
    "robust_f32":("/tmp/hepta-fit53-f32-robust-repair-2a7-importfix-v1/output/CANDIDATE_FROZEN.safetensors","4fb6dc02dfd1ed5f6c7622efbe61d0d7650dd195fa3d0a356a12c482eb14e429"),
}
BP_PATH=Path("/tmp/hepta196-autograd-design33-2a7-v1/output/train/CANDIDATE_FROZEN_PRIVATE.json.gz")
BP_SHA="5a4cdf9a5117e12dc6699fdd59f4d6e609d3aab3be7abadf30aca49ec4d0da50"
BP_RESULT_PATH=Path("/tmp/hepta196-autograd-design33-2a7-v1/output/verification/RESULT.json")
BP_RESULT_SHA="78b9711828aae77d4a394abe0c7212a22cb96b3a72266f4fcf7a3e8bdbaf6a01"
PARENT_SHA="f08c9cf21a819ab3b666447533caa3cfbc022a3da2da4ea11df07d8268513edd"

def sha(raw):return hashlib.sha256(raw).hexdigest()
def read(path,pin):
    raw=Path(path).read_bytes()
    if sha(raw)!=pin:raise ValueError("source pin: "+str(path))
    return raw
def put(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as handle:
        handle.write(raw);handle.flush();os.fsync(handle.fileno())
    return {"path":str(path.relative_to(ROOT)),"bytes":len(raw),"sha256":sha(raw)}

def main():
    if any((ROOT/p).exists() for p in ("ARMS_PREPARED.json","run","LAUNCH_INTENT.private.json","SCIENTIFIC_RUN_CLAIM.private.json")):
        raise RuntimeError("create-only preparation before science")
    parent=json.loads(gzip.decompress(read(ROOT/"inputs/parent_template.private.json.gz",PARENT_SHA)))
    template=physical_template(parent)
    if canonical(template)!=canonical(json.loads((ROOT/"inputs/PHYSICAL_TEMPLATE.private.json").read_bytes())):
        raise ValueError("non-network template identity")
    records={}
    for arm,(path,pin) in EXISTING.items():
        raw=read(path,pin);network=decode_f32(raw)
        model={**template,"network":network}
        records[arm]={**put(ROOT/"inputs/models"/(arm+".safetensors"),raw),
            "canonical_sha256":sha(canonical(model)),"provenance":"existing complete F32 artifact; no recast",
            "source_path":path,"source_sha256":pin,"all_four_tensors_loaded":True,"network_words":4324}
    bp_raw=read(BP_PATH,BP_SHA)
    bp=json.loads(gzip.decompress(bp_raw))
    if canonical(physical_template(bp))!=canonical(template):raise ValueError("BP physical template changed")
    bp_result_raw=read(BP_RESULT_PATH,BP_RESULT_SHA);result=json.loads(bp_result_raw)
    if result["bp_gate_pass"] is not False or result["gate_target"]!="reference":raise ValueError("fixed observed old design gate")
    put(ROOT/"inputs/provenance/RAW_BP_F64.private.json.gz",bp_raw)
    put(ROOT/"inputs/provenance/BP_DESIGN_RESULT.private.json",bp_result_raw)
    raw,mapping=encode_f32(bp)  # Exactly one complete four-tensor conversion.
    network=decode_f32(raw);model={**template,"network":network}
    conversion=[]
    for key,shape in TENSORS:
        before=np.asarray(bp["network"][key],dtype=np.float64)
        after=np.asarray(network[key],dtype=np.float64)
        conversion.append({"tensor":"network."+key,"shape":list(shape),"words":int(before.size),
            "changed_values":int(np.count_nonzero(before!=after)),"maximum_absolute_error":float(np.max(np.abs(before-after)))})
    records["raw_autograd_f32"]={**put(ROOT/"inputs/models/raw_autograd_f32.safetensors",raw),
        "canonical_sha256":sha(canonical(model)),"provenance":"one complete F32 cast of immutable raw 2048-step endpoint",
        "source_path":str(BP_PATH),"source_sha256":BP_SHA,"all_four_tensors_loaded":True,"network_words":4324,
        "conversion":conversion,"tensor_mapping":mapping,"old_F64_design_gate_failed_but_raw_candidate_retained":True}
    record={"schema":"fit53-exploratory128-fixed-f32-arms-v1","arms":records,
        "physical_template_canonical_sha256":sha(canonical(template)),"original_parent_f64_sha256":PARENT_SHA,
        "execution":"All four network tensors decoded into the unchanged original FP64 Actor; F32 storage is not F32 arithmetic.",
        "bp_design_gate_alias":{"raw_candidate":"raw_autograd_f32","old_design_gate_pass":False,
            "old_gate_failure":"head norm exceeds reference; original actor safety/value/witness and region all passed",
            "gated_f32_alias":"reference_f32","alias_is_same_bytes_not_an_additional_forward":True,
            "gate_was_applied_to_original_F64_endpoint_not_its_new_F32_conversion":True,
            "source_result_sha256":BP_RESULT_SHA},
        "candidate_selection_or_new_actor_calls":False,"entropy_calls":0,"new_worlds":0}
    put(ROOT/"ARMS_PREPARED.json",canonical(record)+b"\n")
    print(json.dumps({"arms":{k:v["sha256"] for k,v in records.items()},"new_worlds":0,"entropy":0}))

if __name__=="__main__":main()
