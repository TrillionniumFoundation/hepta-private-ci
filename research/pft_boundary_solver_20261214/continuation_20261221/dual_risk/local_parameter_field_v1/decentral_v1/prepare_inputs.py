"""Extract only q, s and alpha from frozen local-field artifacts; no solve."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
FIELD_SHA="14938318a30aa5a770c27f25858fd2d60b8bb93ebe419d67b4603750185f516c"
FIT_SHA="dd658e7898789dbd41f9520c68f911b0485ebe6a642b16a10bf782dc0ed2f256"
def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--candidate-dir",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    if a.output.exists(): raise FileExistsError("input extraction already exists")
    field,fit=a.candidate_dir/"FIELD.npz",a.candidate_dir/"RESULTS.json"
    if digest(field)!=FIELD_SHA or digest(fit)!=FIT_SHA:
        raise ValueError("frozen field or fit identity differs")
    with np.load(field,allow_pickle=False) as data:
        q,s=data["norms2"].copy(),data["margins"].copy()
    if (q.shape!=(33,) or s.shape!=(33,) or q.dtype!=np.float64 or s.dtype!=np.float64
            or not np.isfinite(q).all() or not np.isfinite(s).all() or not np.all(q>0)):
        raise ValueError("q/s contract differs")
    alpha=json.loads(fit.read_text())["alpha"]
    if type(alpha) is not float or not 0<alpha<1: raise ValueError("alpha contract differs")
    result={"schema":"pft.local-field.decentral-inputs.v1",
        "source_sha256":{"FIELD.npz":FIELD_SHA,"RESULTS.json":FIT_SHA},
        "read_npz_members":["norms2","margins"],"read_result_members":["alpha"],
        "alpha_hex":alpha.hex(),
        "cells":[{"id":i,"q_hex":float(q[i]).hex(),"s_hex":float(s[i]).hex()} for i in range(33)],
        "partition":"owner 0 = even IDs; owner 1 = odd IDs",
        "diagnostic_only":True,"actual_candidate_replaced":False,
        "model_calls":0,"third_panel_reads":0}
    if digest(field)!=FIELD_SHA or digest(fit)!=FIT_SHA:
        raise ValueError("source changed during extraction")
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open("x") as stream:
        json.dump(result,stream,indent=2,allow_nan=False);stream.write("\n")
    print(json.dumps({"completed":True,"output_sha256":digest(a.output),"cells":33,
                      "model_calls":0,"third_panel_reads":0}))
if __name__=="__main__":
    sys.dont_write_bytecode=True
    main()
