"""Prepare numeric aggregates only. Do not include examples, IDs, prompts, tools or source paths."""
import json
from pathlib import Path
import sys

from gepa_cube import baseline
from gepa_judge import book,read,summary,trace
from sense_prepare import HERE,check,pin


def payload(folder):
    b,_ = book("B",folder/"B.json")
    c,_ = book("C",folder/"C.json")
    ref = read("gepa_boxes.json")["groups"]
    result = []
    for key in sorted(b):
        rows = b[key]+c[key]
        h = ref[key]
        result.append(dict(width=h["width"],nb=len(b[key]),floor=h["b_floor"],target=h["c_floor"],
            required=summary(trace(b[key],"initial"))["sum"]+100*len(b[key]),bench=baseline(key,c[key]),
            cases=[[votes,truth.bit_count(),truth%(1<<h["width"])] for votes,truth,_ in rows]))
    return result


if __name__=="__main__":
    base = (HERE/"cube_tensor.py").read_bytes()
    check(base.count(b"DATA = None")==1,"template")
    items = json.dumps(payload(Path(sys.argv[1])),separators=(",",":")).encode("ascii")
    src = base.replace(b"DATA = None",b"DATA = "+items)
    with Path(sys.argv[2]).open("xb") as dest:
        dest.write(src)
    print(pin(src),len(src))
