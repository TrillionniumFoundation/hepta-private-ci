"""Paired switches for the level-only versus imputed level intervention."""
from collections import Counter
import json
from pathlib import Path
import sys

from share_core import W,HERE,digest,require,encode


def compare(stage,folder):
    ledger=json.loads((HERE/f"receipt_runs_{stage}.json").read_bytes())["arms"]
    def rows(arm):
        f=folder/(arm+".jsonl")
        require(digest(f)==ledger[arm]["file"],"trace")
        return map(json.loads,f.read_bytes().splitlines())
    changes=Counter()
    for actual,imputed,latest in zip(rows("level"),rows("coarse"),rows("latest"),strict=True):
        require(actual[:3]==imputed[:3]==latest[:3],"pair")
        require((imputed[5]>=W//2)==(latest[5]>=W//2) and imputed[6]==latest[6],"coarse baseline")
        changes["questions"]+=1
        if (actual[5]>=W//2)!=(latest[5]>=W//2):
            a,b=map(len,(actual[6],latest[6]))
            changes["good" if a<b else "bad" if a>b else "pending"]+=1
        else:
            require(actual[6]==latest[6],"unchanged")
    require(changes["bad"]-changes["good"]==ledger["level"]["paid"]-ledger["coarse"]["paid"],"fees")
    return {k:changes[k] for k in ("questions","good","bad","pending")}


if __name__=="__main__":
    sys.stdout.buffer.write(encode(dict(B=compare("b",Path(sys.argv[1])),C=compare("c",Path(sys.argv[2])))))
