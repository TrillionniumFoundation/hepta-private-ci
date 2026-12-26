from hashlib import sha256
import json
from pathlib import Path
import sys

from prefix import DOMAINS,root
from stream_owner import require
from ..direct_cut.run import HERE as BASE,GAIN,TEACHERS,cohort,delta,lock as prior,tick
from .assess import panel
from .train import train_all


HERE = Path(__file__).resolve().parent
FILES = ("PLAN.md","PROOF.md","train.py","assess.py","run.py","test_transfer.py","../direct_cut/source.json",
         "../direct_cut/results.json","../direct_gain/results.json")


def read(path):
    return json.loads(path.read_bytes())


def lock():
    require(prior()==read(BASE/"source.json"),"prior lock")
    return {f:sha256((HERE/f).read_bytes()).hexdigest() for f in FILES}


def train(archive):
    source = lock()
    require(source==read(HERE/"source.json"),"code")
    data,tables,times = train_all(archive)
    return dict(data,source=source),tables,times


def evaluate(archive,clock):
    start = tick()
    frozen,tables,timing = train(archive)
    require(frozen==read(HERE/"training.json"),"rebuild")
    old,previous,cut = read(GAIN/"training.json"),read(GAIN/"results.json"),read(BASE/"results.json")
    require(root(old)==previous["training"] and cut["source"]==prior(),"controls")
    ready = tick()
    records,info = cohort(archive,False)
    for domain,registry in info.items():
        prior_info = frozen["roster"][domain]
        require((registry["training"],registry["held"])==(prior_info["first16"],prior_info["held"]),"split")
    loaded = tick()
    output = {}
    for d in DOMAINS:
        for j,t in enumerate(TEACHERS):
            u = TEACHERS[(j+1)%3]
            name = d+"_"+t
            output[name] = panel(archive,d,t,u,records[d][t],records[d][u],tables,old["models"][name]["models"],
                                 cut["panels"][name],previous["panels"][name]["outcomes"]["10"]["same"])
    end = tick()
    clocks = dict(total=delta(start,end),fit=timing,projection=delta(ready,loaded),evaluation=delta(loaded,end))
    Path(clock).write_text(json.dumps(clocks,sort_keys=True,separators=(",",":")))
    return dict(panels=output,training=root(frozen),
                success=all(v["matched"]["4"]["passed"] for v in output.values()))


if __name__=="__main__":
    if len(sys.argv)==1:
        result = lock()
    elif len(sys.argv)==2:
        result = train(sys.argv[1])[0]
    else:
        result = evaluate(*sys.argv[1:])
    print(json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False))
