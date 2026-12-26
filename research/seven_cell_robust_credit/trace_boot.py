"""Build a small aggregation-only device job, and verify the original dialogue denominators."""
import json
from pathlib import Path
import sys
from trace_source import HERE,check,digest,put,pin
from trace_sampling import cpu


def run(data,task):
    rank=HERE/"trace_rank.json"
    ref=json.loads(rank.read_bytes())
    raw=data.read_bytes()
    check(ref["histogram"]==pin(raw),"histograms")
    c=HERE/"trace_c.json"
    check(ref["C"]["reference"][0]==digest(c),"prior C result")
    result=cpu(raw)
    q=json.loads(c.read_bytes())
    check(q["subjects"]==result["count"],"denominator")
    check(all(q["pairs"][k]["net"]==v["observed"] for k,v in result["report"].items()),"per-dialogue differences")
    kernel=HERE/"trace_sampling.py"
    put(task,b"DATA="+repr(raw).encode()+b"\n"+kernel.read_bytes())
    return dict(kernel=digest(kernel),rank=digest(rank),task=digest(task),result=result,source=digest(Path(__file__)))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
