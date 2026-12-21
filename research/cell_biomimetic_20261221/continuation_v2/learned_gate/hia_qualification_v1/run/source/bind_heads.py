"""Bind already-saved eight heads; no fit, RNG, score evaluation or native call."""
import argparse, hashlib, io, json, struct
from pathlib import Path
import numpy as np

STUDY_FREEZE="3ac75e5a5e873aa8111add481b5109f971f120fdaf1a88d20b48e4e4c66b7c5e"
EVIDENCE_MANIFEST="472b4f4bf3ef9919918840d3d5ea703144eca15e5940a62f46b96f5f939ef414"
VERIFICATION="f8550492382901a0ece229ea05be967e2d9772b573874b92f9c85f6370e4e014"
Q=1<<24
LIMIT=8*Q

def require(ok,message):
    if not ok: raise ValueError(message)

def read_pinned(path,digest,size=None):
    require(path.is_file() and not path.is_symlink(),"regular pinned input required")
    raw=path.read_bytes()
    require(size is None or len(raw)==size,"input size mismatch")
    require(hashlib.sha256(raw).hexdigest()==digest,"input SHA256 mismatch")
    return raw

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run",required=True,type=Path)
    ap.add_argument("--out",required=True,type=Path)
    args=ap.parse_args()
    require(not args.out.exists(),"create-only binding output")
    run=args.run
    read_pinned(run/"source/FROZEN_SOURCE.json",STUDY_FREEZE)
    verification=json.loads(read_pinned(run/"verification_v1/VERIFICATION.json",VERIFICATION))
    require(verification["status"]=="PASS_SAVED_DATA_VERIFICATION" and
            verification["source_freeze_sha256"]==STUDY_FREEZE and
            verification["evidence_manifest_sha256"]==EVIDENCE_MANIFEST,"upstream saved verification binding")
    manifest=json.loads(read_pinned(run/"evidence_v1/MANIFEST.json",EVIDENCE_MANIFEST))
    pins={}
    for row in manifest["files"]:
        name=row["path"]
        require(type(name) is str and Path(name).name==name and name not in pins,"flat unique scientific manifest")
        pins[name]=row
    require(len(pins)==416,"original complete scientific pins")
    heads=[]
    for i in range(8):
        name=f"train_s{i}.npz"; pin=pins[name]
        raw=read_pinned(run/"evidence_v1"/name,pin["sha256"],pin["bytes"])
        with np.load(io.BytesIO(raw),allow_pickle=False) as z:
            w=z["weight_q24"];b=z["bias_q24"]
            wf=z["weight"];bf=z["bias"]
            require(w.dtype==np.dtype("int64") and w.shape==(3,4) and
                    b.dtype==np.dtype("int64") and b.shape==(3,),"original Q24 head arrays")
            require(wf.dtype==np.dtype("float64") and wf.shape==(3,4) and
                    bf.dtype==np.dtype("float64") and bf.shape==(3,) and
                    np.isfinite(wf).all() and np.isfinite(bf).all(),"original float head arrays")
            require(np.array_equal(w,np.rint(wf*Q).astype(np.int64)) and
                    np.array_equal(b,np.rint(bf*Q).astype(np.int64)),"saved nearest-even relation")
            weights=[int(x) for x in w.ravel()];bias=[int(x) for x in b]
            require(all(-LIMIT<=x<=LIMIT for x in weights+bias),"no clipping: original head outside ABI")
            full_weights=weights+[0]*8;full_bias=bias+[0,0]
            source=struct.pack("<25i",*(full_weights+full_bias))
            heads.append({"seed_index":i,"training_seed":2026122151+i,
                "confirmation_seed":2026122171+i,"original_npz":pin,
                "weight_q24":w.tolist(),"bias_q24":bias,
                "float_weight_hex":[[float(x).hex() for x in row] for row in wf],
                "float_bias_hex":[float(x).hex() for x in bf],
                "native_source_hex":source.hex(),
                "native_source_sha256":hashlib.sha256(source).hexdigest(),
                "native_source_bytes":len(source),
                "weight_abs_q24_max":max(map(abs,weights)),
                "bias_abs_q24_max":max(map(abs,bias)),
                "two_zero_auxiliary_rows":True})
    result={"schema":"hepta.learned-gate.bound-original-heads.v1",
        "study_freeze_sha256":STUDY_FREEZE,"evidence_manifest_sha256":EVIDENCE_MANIFEST,
        "verification_sha256":VERIFICATION,"original_run_directory":str(run),
        "binding_script_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "heads":heads,"head_count":8,"input_width":4,"action_width":3,"full_rows":5,
        "rounding":"saved nearest-even coefficients; later scores once toward-zero after full sum",
        "parameter_changes":"only two explicitly zero auxiliary rows appended",
        "fits_new":0,"rng_draws":0,"score_evaluations":0,"native_calls":0,
        "scope":"mechanical saved-parameter and byte-layout binding, not native qualification"}
    args.out.mkdir(parents=True)
    path=args.out/"BOUND_HEADS.json"
    path.write_text(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    raw=path.read_bytes();require(len(raw)<480000,"blob cap")
    print(json.dumps({"status":"BOUND_EIGHT_ORIGINAL_HEADS_ONLY","path":str(path),
        "bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
        "head_source_bytes":100,"fits_new":0,"native_calls":0,"score_evaluations":0},sort_keys=True))

if __name__=="__main__": main()
