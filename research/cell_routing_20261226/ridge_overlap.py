"""Local cross-kernel entries for selected positions only. No target or test feedback."""
from base64 import b64encode
from pathlib import Path
import sys

from native_life import need
from ridge_gram import canonical,digest
from ridge_peer import read,check
from ridge_solve import labels


def validate(rows):
    need(type(rows) is list and len(rows)<=2638,"request size")
    last = -1
    for i,flags in rows:
        need(type(i) is int and last<i<2638 and type(flags) is int and 1<=flags<16,"position")
        last = i


def respond(p,earlier,fresh,message,result,req):
    modes,panels = check(p,message,earlier,fresh)
    j = p["view"]
    need(set(req)=={"profile","source","records","requests"} and req["profile"]=="near-ridge-v1" and
         req["source"]==result["request"]==digest(message) and
         len(req["records"])==4 and req["records"][j]==digest(result) and
         result["view"]==j and result["training"]==digest(p) and result["queries"]==digest(panels) and
         set(req["requests"])==set(modes),"round binding")
    y = [x for panel in panels for x in panel]
    answer = {}
    for mode in modes:
        rows = req["requests"][mode]
        validate(rows)
        x = [p["words"][i] for i,c in labels(p["train"],mode)]
        z = bytes(((y[k]&v)>>1).bit_count() for k,flags in rows for v in x)
        answer[mode] = b64encode(z).decode()
    return dict(view=j,request=digest(req),answer=answer)


if __name__=="__main__":
    data = [read(Path(s)) for s in sys.argv[1:]]
    print(canonical(respond(*data)).decode())
