"""Replay the first three seen panels. No data from the separate evaluation."""
import sys
from pathlib import Path
from massive_panel import LANG,body,require
from utf8_guard import Head,score
from utf8_guard_trial import aggregate
from utf8_shift import archive,heads


def audit(paths):
    prior,data,panels=archive(paths)
    out={}
    for n,t in zip(("22","178"),heads(data["train"],prior),strict=True):
        result={}
        head=Head(t)
        for key,rows in panels.items():
            r=[score(head,w[-1]) for w in rows]
            vals={lang:aggregate(r[i::10]) for i,lang in enumerate(LANG)}
            for lang,stats in vals.items():
                ref=prior["sizes"][n]["panels"][key]["languages"][lang]["content"]
                for k in ("local","native","global"):
                    require(abs(stats["models"][k]["rate"]-ref[k]["bits_per_event"])<1.e-12,
                            "same conditional probabilities")
            result[key]=vals
        out[n]=result
    return out


if __name__=="__main__":
    sys.stdout.buffer.write(body(audit(list(map(Path,sys.argv[1:]))))+b"\n")
