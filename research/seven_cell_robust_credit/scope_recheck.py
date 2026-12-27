"""Verify cloud receipt bindings and independently rescore the retained data."""
import base64
import json
from pathlib import Path

import numpy as np

from scope_panel import SCALES,check,panel,sha,summary

ROOT = Path(__file__).resolve().parent


def read(name):
    return (ROOT/name).read_bytes()


def rescore():
    pins = json.loads(read("scope_lock.json"))
    device = json.loads(read("scope_device.json"))
    cpu = json.loads(read("scope_cpu_receipts.json"))
    receipt = json.loads(read("scope_cloud_receipt.json"))
    for n,k in [("panel.py","panel"),("forward.py","worker"),("rows.json","rows"),("cpu.py","cpu")]:
        check(sha(read("scope_"+n))==pins[k+"_sha256"])
    check(panel()==pins["panel"]==device["inputs"])
    check(receipt["submissions"]==1 and receipt["source"]==receipt["run_source"])
    check(receipt["outcome"]["compute_succeeded"] and receipt["stopped"])
    check(not receipt["missing"] and receipt["release"]=="released")
    check(receipt["request"]=="T4" and "T4" in device["gpu"] and not device["tf32"])
    results = {}
    chunks = []
    for i,k in enumerate(SCALES):
        entry = pins["models"][k]
        d = device["models"][k]
        check(d["device"].startswith("cuda") and d["peak_bytes"]>0)
        check(d["input_shape"]==[577,6,32] and d["hidden_shape"]==[577,6,entry["width"]])
        check(d["parameters"]==entry["scalars"] and d["tensor_count"]==entry["count"])
        check(cpu[i]["scale"]==k and d["same_as_retained"])
        check(d["payloads"]==entry["payloads"]==cpu[i]["payloads"])
        check(len(d["output_hashes"])==8 and set(d["output_hashes"])==set(cpu[i]["output_hashes"]))
        records = []
        for machine,ref in [("cpu",cpu[i]),("gpu",d)]:
            raw = base64.b64decode(read(f"scope_{machine}_{i}.b64").strip(),validate=True)
            check(sha(raw)==ref["rows_sha256"] and abs(ref["reference_edit"]-1/32)<2e-4)
            records.append(np.frombuffer(raw,dtype="<f8").reshape(576,8))
        x,y = records
        chunks.append(y.tobytes())
        diff = abs(x-y)
        check(np.all(diff<=.0002))
        a,b = map(summary,records)
        cases = {}
        for key in ("event","episode"):
            left = a["by_scope"][key]
            right = b["by_scope"][key]
            def table(v):
                return {arm:[z["missed"],z["wrong"],z["gray_wrong"],z["failures_by_group"]]
                        for arm,z in v["arms"].items()}
            check(table(left)==table(right))
            cases[key] = dict(positives=left["positives"],protected=left["protected"],
                              gray=left["gray"],counts=table(left),
                              gpu_max_positive=right["largest_positive_distance"],
                              gpu_min_protected=right["closest_negative_distance"])
        results[k]=dict(max_cpu_gpu=float(diff.max()),column_max=diff.max(0).tolist(),
                        max_distance_errors=[v["max_distance_error"] for v in (a,b)],
                        cases=cases)
    combined=b"".join(chunks)
    check(sha(combined)==device["sha256"] and len(combined)==device["bytes"])
    files={"scope_witness.bin":combined,"scope_device.json":read("scope_device.json")}
    check(len(receipt["artifacts"])==2)
    for entry in receipt["artifacts"]:
        raw = files.pop(entry["name"])
        check(sha(raw)==entry["sha256"] and len(raw)==entry["bytes"])
    check(not files)
    return results


if __name__=="__main__":
    print(json.dumps(rescore(),sort_keys=True,allow_nan=False,separators=(",",":")))
