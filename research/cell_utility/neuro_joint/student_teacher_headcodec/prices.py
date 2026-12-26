"""The decoded actions are unchanged. Substitute the observed byte count without rescoring."""
import json
from pathlib import Path

from . import run as t
from ..student_teacher_headfusion import cost as p


def prices():
    score=json.loads((p.BASE/"score.json").read_bytes())
    actual=json.loads((Path(__file__).parent/"run.json").read_bytes())
    summaries={}
    for mode in t.codec.MODES:
        bills={k:{name:v[mode] for name,v in record.items()} for k,record in actual["cohorts"].items()}
        summary=p.compute(score,dict(cohorts=bills,archive=actual["archive"]))
        if mode=="base":
            t.check(json.loads(json.dumps(summary))==json.loads((p.BASE/"cost.json").read_bytes()))
        summaries[mode]=summary
    return summaries


if __name__=="__main__":
    print(json.dumps(prices(),sort_keys=True,separators=(",",":")))
