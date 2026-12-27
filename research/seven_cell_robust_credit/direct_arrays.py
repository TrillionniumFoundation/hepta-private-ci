"""Audit frozen direct event outputs without trusting the top-level status."""
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

PINS = {"0.1B":"94d6d68cd99c0771c5a4331fe83f5121836ab48d66a22607aa6fb74c7b3fdf25","0.5B":"983fc857beaff835d132537b5198b211cc659785192e23ac5a968bbb6b6aeb07","1B":"173f5360b86f730ec419962b41ab9dff53810199d8945a10716506f0544adc24"}
FAMILIES = "PERC MEM PRED CTRL VERIFY ACT LEARN".split()
OUTPUTS = ["hidden","state"] + ["head."+n for n in FAMILIES]


def check(valid):
    if not valid:
        raise ValueError("direct evidence mismatch")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def inspect(path, name, archive):
    data = (path/(name+"_cuda.json")).read_bytes()
    check(sha(data)==PINS[name])
    r = json.loads(data)
    checks = r["checks"]
    check(r["preset"]==name and len(checks)==18 and all(v["passed"] for v in checks.values()))
    inv = checks["actual_parameter_inventory"]
    tensors = inv["records"]
    check(len(tensors)==inv["parameter_tensors"]==len({v["name"] for v in tensors}))
    check(all(math.prod(v["shape"])==v["numel"] and v["dtype"]=="torch.float32" for v in tensors))
    count = sum(v["numel"] for v in tensors)
    check(count==inv["actual_scalars"]==inv["independent_formula_scalars"]==inv["expected_scalars"])
    check(4*count==inv["f32_payload_bytes"])
    check(archive.stat().st_size==r["raw_outputs"]["bytes"])
    raw = sha(archive.read_bytes())
    check(raw==r["raw_outputs"]["sha256"])
    with np.load(archive,allow_pickle=False) as npz:
        a = {k:npz[k] for k in npz.files}
    check(len(a)==84 and all(v.dtype==np.float32 and np.isfinite(v).all() for v in a.values()))
    x = a["inputs"]
    check(x.shape==(4,6,32) and sha(x.astype("<f4").tobytes())==r["input_sha256"])
    altered = x.copy()
    altered[:,3:] *= -1
    check(np.array_equal(a["future.inputs"],altered))
    check(np.array_equal(a["history.inputs"][:,:3],x[[0,3],:3]))
    check(not np.any(a["history.inputs"][:,3:]))
    maxima = {}
    for cond,ref in [
            ("cpu",r["cpu_vs_requested_device"]),
            ("parallel",checks["parallel_vs_sequential"]),
            ("streamed",checks["streamed_vs_sequential"]),
            ("cold",checks["cold_reload_exact_same_profile"]),
            ("rollback",checks["rollback_exact"]),
            ("future",checks["future_cannot_change_prefix"])]:
        keys = [k for k in OUTPUTS if cond!="future" or k!="state"]
        check(set(keys)==set(ref["outputs"]))
        largest = 0.
        for k in keys:
            left = a[cond+"."+k]
            right = a["sequential."+k]
            if cond=="future":
                left,right = left[:,:3],right[:,:3]
            if cond=="cpu":
                left,right = right,left
            check(left.shape==right.shape)
            error = abs(left.astype(float)-right.astype(float))
            bound = (2e-4+2e-5*abs(right.astype(float))) if cond in ("cpu","streamed","parallel") else 0.
            check(np.all(error<=bound))
            delta = float(error.max())
            check(delta==ref["outputs"][k]["maximum_absolute_difference"])
            largest = max(largest,delta)
        maxima[cond] = largest
    for k in OUTPUTS:
        src, dst = a["sequential."+k], a["edited."+k]
        if k=="head.ACT":
            check(np.array_equal(src[...,1:],dst[...,1:]))
        else:
            check(np.array_equal(src,dst))
    movement = a["edited.head.ACT"][...,0]-a["sequential.head.ACT"][...,0]
    change = checks["edited_full_consumer"]
    shift = float(movement[3,5])
    check(abs(shift-.03125)<=.0002 and shift==change["new_key_shift"])
    anchor = max(abs(float(movement[0,0])),abs(float(movement[1,2])))
    check(anchor < 2e-5 and anchor==change["anchor_max_difference"])
    others = np.ones((4,6),dtype=bool)
    others[[0,1,3],[0,2,5]]=False
    spill = abs(movement[others])
    probes,history = {},{}
    for i,n in enumerate(FAMILIES):
        raw_input = x[...,4*i:4*i+4]
        expected = np.stack([.75*raw_input[...,0]+.25*x[...,28],
                             .5*raw_input[...,1]-.5*raw_input[...,2],
                             .5*raw_input[...,2]+.25*x[...,29]+.25*x[...,30],
                             .5*raw_input[...,3]+.5*x[...,31]],axis=2)
        y = a["sequential.head."+n]
        probes[n] = float(abs(y-expected).max())
        z = a["history.head."+n][:,3:]
        history[n] = float(abs(z[0]-z[1]).max())
    check(probes==checks["declared_numeric_probe_meaning"]["max_absolute_errors"])
    z = a["history.hidden"][:,3:]
    hidden = float(abs(z[0]-z[1]).max())
    z = a["history.state"]
    state = float(abs(z[:,:,0]-z[:,:,1]).max())
    check(hidden==checks["causal_history_reaches_hidden"]["hidden_max_difference"])
    check(state==checks["causal_history_reaches_hidden"]["state_max_difference"])
    return dict(raw=raw,arrays=len(a),count=count,tensors=len(tensors),identity=r["input_sha256"],
                max_errors=maxima,probes=probes,history_hidden=hidden,history_state=state,
                head_history=history,shift=shift,anchor=anchor,others=int(len(spill)),
                others_max=float(spill.max()),others_median=float(np.median(spill)),
                beyond_anchor_tolerance=int((spill>2e-5).sum()),
                other_larger_than_target=int((spill>abs(shift)).sum()),all_shifts=movement.tolist())


if __name__=="__main__":
    _,folder,*files=sys.argv
    check(len(files)==3)
    results={name:inspect(Path(folder),name,Path(src)) for name,src in zip(PINS,files,strict=True)}
    print(json.dumps(results,sort_keys=True,separators=(",",":"),allow_nan=False))
