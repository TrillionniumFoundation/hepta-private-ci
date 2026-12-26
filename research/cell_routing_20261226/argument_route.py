"""Generate the frozen routing decision before scoring any request content."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from action_edge_eval import frozen
from argument_stage import reconstruct,save,LOCK
from choice_compare import test_tape
from edge_credit_eval import settings
from fusion import simulate,schedule,N
from fusion_stage import load as scores
from lexical_fit import clock
from method_data import sha,NONE
from method_stage import sources
from prefix import HERE,require

FILES = (*LOCK,"argument_route.py","fusion_results.json","fusion.py","fusion_stage.py",
         "edge_credit_fit.json","action_edge_eval.py","choice_compare.py")
PIN = "932520a2f7c40144fc8c4b2c06389d1c23169283f2302e8d3dd12cc37dc387bb"


def route(root,tape,folder):
    raw = (HERE/"fusion_results.json").read_bytes()
    require(sha256(raw).hexdigest()==PIN,"frozen route")
    record = json.loads(raw)
    base,gate = test_tape(root,tape)
    views = [scores(folder,gate,i) for i in range(N)]
    c = schedule(base.group,base.depth,base.catalog,gate)
    w = settings()["results"]["bp"]["selected"]
    out,used,net = simulate(views,c,frozen()["threshold"],w,True)
    ids = out["limited"]
    require(sha(ids.astype("<i4"))==record["selected"]["63/limited"] and net==record["wire"],"decisions")
    pred = np.full(len(gate),NONE,np.int32)
    pred[gate] = ids
    return base,pred


def stage(root,tape,folder,out):
    out.mkdir(exist_ok=False)
    t = clock()
    ref,pred = route(root,tape,folder)
    t1 = clock()
    d,binding = reconstruct(root,"test",pred)
    t2 = clock()
    require(np.array_equal(d.group,ref.group) and np.array_equal(d.truth,ref.label),"row alignment")
    for a in (d.truth,pred):
        require(np.array_equal(d.call[d.chosen==a[d.call]],np.flatnonzero(a!=NONE)),"request coverage")
    save(d,out,"test")
    np.save(out/"route",pred,allow_pickle=False)
    record = dict(code=sources(FILES),identity=d.identity(),binding=binding,route=sha(pred),
                  ns=dict(selection=(t1-t).tolist(),prepare=(t2-t1).tolist(),write=(clock()-t2).tolist()))
    (out/"test.json").write_text(json.dumps(record,sort_keys=True,indent=2)+"\n")


if __name__=="__main__":
    stage(*(Path(v) for v in sys.argv[1:]))
