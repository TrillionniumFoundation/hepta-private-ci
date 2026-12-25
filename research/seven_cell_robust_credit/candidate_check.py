"""Exercise every entry in the same process, then repeat in a fresh worker."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys

from candidate_image import Candidate,Streams
from event_fusion import verify
from fused_step import boundaries
from register_profile import frames
from replay import HERE,read,digest,same
from schedule_set import family_set,mixed_set,reproduction

PIN="57c57185b3f57bd2cdd6ce5edbd71772c4aa33eaf0257f052b721b729131823e"


def check_previous(api,folder,replay,root,trial):
    old=read("schedule_result.json")["per_worker"]
    result=family_set.exercise(folder,replay,root,api,read("schedule_lock.json"))
    for k,v in mixed_set.run_mixture(api,root/"fpp2").items():
        result["calls"][k]=result["calls"].get(k,0)+v
    actual=reproduction(api,trial)
    result["order_predictions"]=actual["episodes"]
    result["calls"]=dict(Counter(result["calls"])+Counter(actual["calls"]))
    result=json.loads(json.dumps(result))
    same(result.pop("sealed"),21,"all images already held")
    same(result.pop("lock"),PIN,"candidate identity")
    for attr in ("sealed","lock"):
        old.pop(attr)
    same(result,old,"earlier eighteen modules")
    return result["calls"]


def check_events(api,root):
    native=Streams(api)
    counts=Counter()
    def count(name,fn):
        def call(*args):
            counts[name]+=1
            return fn(*args)
        return call
    for key,symbol in (("register","f0"),("gate","event_write"),("temporal","temporal_q24"),("joint","event_step")):
        setattr(native,key,count(symbol,getattr(native,key)))
    extremes=frames(native)
    checks=list(boundaries(native))
    stats,_=verify(native,root)
    ref=read("event_fused_result.json")
    for key,value in dict(**stats,cases=checks).items():
        same(value,ref[key],key)
    return dict(**stats,cases=checks,frames=extremes,calls=dict(counts))


def probe(folder,replay,root,trial,extra):
    same(digest(folder/"manifest.json"),PIN,"candidate")
    api=Candidate(folder)
    previous=check_previous(api,folder,replay,root,trial)
    events=check_events(api,extra)
    same(len(set(previous)|set(events["calls"])),25,"exercised exports")
    return dict(**api.info,previous=previous,events=events)


def qualify(*paths):
    def once(_):
        env=dict(os.environ,OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",OMP_NUM_THREADS="1")
        return json.loads(subprocess.check_output([sys.executable,"-B",__file__,"probe",*paths],env=env))
    with ThreadPoolExecutor(max_workers=2) as pool:
        first,second=pool.map(once,range(2))
    same(first,second,"clean workers")
    return dict(workers=2,per_worker=first,
                scripts={k:digest(HERE/k) for k in ("candidate_image.py","candidate_check.py")},
                ordinary_agent=False,production=False)


if __name__=="__main__":
    task={"probe":probe,"qualify":qualify}[sys.argv[1]]
    print(json.dumps(task(*(Path(p).resolve() for p in sys.argv[2:])),sort_keys=True,indent=2))
