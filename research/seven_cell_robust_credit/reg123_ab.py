"""Build one calibration set using only the old A and B positions, with no suffix labels."""
from pathlib import Path
from hashlib import sha256
import json,sys
from lineage_source import check,digest,wire
from reg121_freeze import DOMAINS,FROZEN,read,sets


def main():
    old=read("frozen")
    ans=read("labels")
    check(digest(ans)=="5f4cf556deaf53a4344c9bdd016bee8134111787d7683c2fb582ae0489892471")
    check(digest(old)==FROZEN and ans["frame"]==old["frame"] and ans["orders"]==old["orders"])
    g=sets(old["results"])
    slots=[i for d in DOMAINS for r in g[d]["slots"] for i in r["a"]+r["b"]]
    excluded={i for d in DOMAINS for r in g[d]["slots"] for i in r["extended"]+[r["c"]]}
    check(len(slots)==len(set(slots))==192 and not excluded.intersection(slots))
    check(len(excluded)==269)
    return dict(positions=slots,labels="".join(ans["labels"][i] for i in slots),ab=digest(slots))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(main()))
