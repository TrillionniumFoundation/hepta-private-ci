"""Reduce prior exposed BFCL runs to a scalar report from the actual proposal for each task."""
from pathlib import Path
import json
import sys

from set_value_surface import load_rows
from set_value_fit import inputs
from set_value_predict import METHODS,read
from sense_prepare import HERE,check,digest,dump,pin,put
from sharp import score


def collect(folder,prior,out):
    out.mkdir(mode=0o700)
    notes = {}
    for p in "BCS":
        forecast = folder/(p+".out")
        check(digest(forecast)==read("set_value_forecast_"+p+".json")["output"],"execution")
        visible = json.loads(forecast.read_bytes())
        packet,_ = inputs(folder/p,p)
        rows = []
        for row,data,source in zip(visible,packet["inputs"],load_rows(prior,p),strict=True):
            w,y,_,original = source
            n = sum(v>=0 for v in data[1])
            acts = [row["choices"][key] for key in METHODS]
            check(all(0<=m<1<<n for m in acts),"visibility")
            check(p=="B" or row["used"]==acts[0],"used")
            check([score(m,y) for m in acts]==original,"reference")
            # The closed-directory sensitivity assumes the target is in this set.
            check(y<1<<n,"closed sensitivity only")
            rows.append([w,n,acts,original[0]])
        put(out/p,dump(rows))
        notes[p] = dict(rows=len(rows),packet=pin(dump(rows)),actions=digest(forecast),
                        prefix=digest(HERE/f"set_value_input_{p}.json"))
    return dict(phases=notes,arms=METHODS,source=digest(Path(__file__)),
                outcomes=digest(HERE/"set_value_path.json"))


if __name__=="__main__":
    print(json.dumps(collect(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
