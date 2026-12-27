"""Pair every reported improvement with the same allocation and verify the T4 artifact."""
import json

from deferred_check import HERE
from fremont_reference import recorded
from scale_audit import check
from settle_split_check import digest


def main():
    cpu = recorded("hour_grid_cpu.json")
    gpu = recorded("hour_grid.json")
    raw = (HERE/"hour_grid.json").read_bytes()
    receipt = recorded("hour_grid_receipt.json")
    pack = recorded("hour_pack.json")
    check(receipt["source"]==pack["job"] and receipt["release"]=="released" and
          receipt["request"]=="T4" and receipt["stopped"] and not receipt["missing"])
    check(receipt["outcome"]["compute_succeeded"] and receipt["outcome"]["provider_terminal_state"]=="succeeded")
    check(receipt["artifact"]==dict(sha256=digest(raw),size=len(raw)))
    check(gpu["device"]=="Tesla T4" and gpu["tensor"]=="cuda:0" and gpu["compute_ns"]>0)
    check(all(gpu[key]==value for key,value in cpu["common"].items()))
    check(pack["input_sha256"]==gpu["input"])
    baselines = recorded("hour_develop.json")["periods"]
    uniform = recorded("hour_pace.json")["blocks"]
    out = {}
    for lane,k in (("constant",None),("original","same"),("quarter","quarter")):
        book = cpu["metrics"][lane]
        paired = {}
        for when in ("early","late"):
            ref = uniform[when]["constant"]["A16"] if not k else baselines[when][k]["A16"]
            first = book["winners"]["early"][when]
            check(book["fixed"][when]==ref and first[2]==ref[2])
            paired[when] = dict(fixed=ref,choice=first,hits=first[0]-ref[0],
                                saved=ref[1]-first[1],strict=first[1]<ref[1] and first[0]>=ref[0])
        paired["passes_both"] = all(paired[phase]["strict"] for phase in ("early","late"))
        out[lane] = paired
    return out


if __name__=="__main__":
    print(json.dumps(main(),sort_keys=True,indent=2))
