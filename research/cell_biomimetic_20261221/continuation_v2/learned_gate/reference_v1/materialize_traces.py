"""Losslessly materialize encoded value/valid traces; never generate data or fit."""
import argparse,hashlib,json
from pathlib import Path
import numpy as np
def digest(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--evidence",required=True,type=Path)
    ap.add_argument("--out",required=True,type=Path)
    args=ap.parse_args()
    if args.out.exists(): raise FileExistsError("independent new output required")
    manifest=json.loads((args.evidence/"MANIFEST.json").read_text())
    pins={x["path"]:x for x in manifest["files"]}
    ip=args.evidence/"RAW_INDEX.json"
    if not ip.is_file() or ip.is_symlink() or "RAW_INDEX.json" not in pins:
        raise ValueError("regular manifested raw index required")
    index_bytes=ip.read_bytes(); index_pin=pins["RAW_INDEX.json"]
    if len(index_bytes)!=index_pin["bytes"] or hashlib.sha256(index_bytes).hexdigest()!=index_pin["sha256"]:
        raise ValueError("raw index byte/hash provenance")
    index=json.loads(index_bytes)
    paths=[x["path"] for x in index["shards"]]
    if len(paths)!=384 or len(set(paths))!=384: raise ValueError("unique complete raw index")
    args.out.mkdir(parents=True)
    results=[]
    for entry in index["shards"]:
        name=entry["path"]; p=args.evidence/name
        if Path(name).name!=name or name not in pins: raise ValueError("unsafe raw path")
        if not p.is_file() or p.is_symlink() or p.stat().st_size!=pins[name]["bytes"] or pins[name]["bytes"]!=entry["bytes"]:
            raise ValueError("regular raw file/size provenance")
        if digest(p)!=pins[name]["sha256"] or pins[name]["sha256"]!=entry["sha256"]:
            raise ValueError("raw provenance hash")
        with np.load(p,allow_pickle=False) as z: data={k:z[k] for k in z.files}
        ids=data["pred_provenance"].astype(np.int64)
        if ids.shape!=(8,512,7,2) or np.any(ids < -1) or np.any(ids>=512):
            raise ValueError("encoded trace dimensions/domain")
        valid=ids>=0; ep=np.arange(8)[:,None,None,None]
        values=np.where(valid,data["payload_code"][ep,np.maximum(ids,0)],0).astype(np.int16)
        vh=hashlib.sha256(np.asarray(values,dtype="<i2").tobytes()).hexdigest()
        ph=hashlib.sha256(valid.astype(np.uint8).tobytes()).hexdigest()
        if vh!=entry["pred_value_canonical_i16_sha256"] or ph!=entry["pred_valid_canonical_u8_sha256"]:
            raise ValueError("original output-byte reconstruction")
        data.update(pred_value=values,pred_valid=valid)
        out=args.out/name; np.savez_compressed(out,**data)
        if out.stat().st_size>=480000: raise ValueError("materialized scientific block size")
        results.append({"path":name,"bytes":out.stat().st_size,"sha256":digest(out)})
    result={"status":"LOSSLESS_TRACES_MATERIALIZED","fits":0,"random_data_generated":False,
            "source_manifest_sha256":digest(args.evidence/"MANIFEST.json"),"files":results}
    (args.out/"MATERIALIZED_MANIFEST.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"status":result["status"],"blocks":len(results),"fits":0}))
if __name__=="__main__": main()
