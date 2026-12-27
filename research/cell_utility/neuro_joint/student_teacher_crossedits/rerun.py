"""Run the original full test in three fresh processes. Preserve the first report."""
import json
from pathlib import Path
import sys

from . import audit
from . import bench


def main(path):
    old = json.loads((bench.HERE/"results.json").read_bytes())
    baseline = json.loads((bench.HERE/"audit.json").read_bytes())
    signatures = {(mode,n):value for mode,n,value in baseline["traces"]}
    audit.validate(old,signatures)
    trials = []
    clocks = []
    for j in range(3):
        report,runtime = bench.measure(path)
        audit.validate(json.loads(json.dumps(report)),signatures)
        for field in ("source","flags","compiler","executable","build"):
            bench.require(report[field]==old[field])
        for key,value in old["native"].items():
            if key not in ("runs","read","test"):
                bench.require(report["native"][key]==value)
        trials.append(report)
        clocks.append(runtime)
    columns = {}
    flags = {}
    for q in bench.VOLUMES:
        first = old["stable"][str(q)]["best"]
        repeated = [row["stable"][q]["best"] for row in trials]
        flags[q] = dict(original=first,rechecks=repeated,all_three=all(repeated))
        columns[q] = {k:[[[sorted(t["medians"][mode][q][k][index][time]
                               for t in trials)[1] for time in (0,1)] for index in (0,1)]
                         for mode in (0,1)] for k in bench.METHODS}
    files = {k:bench.digest(bench.HERE/k) for k in ("audit.json","results.json","REPEAT.md","repeat.py","CORRECTION.md","rerun.py")}
    return dict(files=files,attempts=trials,flags=flags,median=columns),clocks


if __name__=="__main__":
    bench.require(len(sys.argv)==3)
    data,time = main(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(time,sort_keys=True,indent=2),file=f)
    print(json.dumps(data,sort_keys=True,separators=(",",":")))
