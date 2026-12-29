"""Recreate the frozen editor and its real training-time positions independently of retention data."""
import json
import sys
import numpy as np
from collect import HERE,STEM,require

EDIT = HERE.parent/"causal_merge_edit_20261229"
sys.path.insert(0,str(EDIT))
import features as f
import assembly as a
from features import VERIFY,Stem,Native,TAGS
from program import episodes


def upstream(tag,folder,api):
    _,_,ids,group,_,target = f.examples()
    mask = group<4
    with np.load(folder/(tag+".npz"),allow_pickle=False) as data:
        source = json.loads(str(data["source"]))
        h = data["h"]
        calibration = data["cal"]
    prior = next(r for r in json.loads((EDIT/"EVIDENCE.json").read_bytes())["sizes"] if r["tag"]==tag)
    require(source==prior["source"],"upstream HIA trace")
    k,z,p,_,_ = f.subspace(calibration)
    m = Stem.load(STEM/"results"/tag/"weights.npz")
    base = m.head.copy()
    w = base.astype("d")
    w0 = w[VERIFY]
    teacher = w0+a.center(((.5*w[4:8]-.125*w[:4])@z).T).T@z.T
    args = (api,source,k,z,w0,h[mask].astype("d"),target[mask],ids[mask],group[mask])
    bounded,meta = a.bounded(*args,teacher,radius=.05)
    relaxed,ls = a.write(*args,"history_ls")
    require(meta==prior["bounded"] and ls==prior["merges"]["history_ls"],"same old solve")
    return m,base,k,p,h,mask,target,bounded,relaxed


def materialize(tag,op):
    dataset = json.loads((HERE/"EVENTS.json").read_bytes())
    rows = dataset["rows"]
    lens = np.array([len(x["events"]) for x in rows])
    x = np.zeros((len(rows),int(lens.max()),32),"f")
    for i,entry in enumerate(rows):
        x[i,:lens[i],:4] = entry["events"]
    x[:,:,4:8] = x[:,:,:4]>0
    model = Stem.load(STEM/"results"/tag/"weights.npz")
    full,state = model.run(x,native=op)
    meta = dict(inputs=f.digest(x),keys=f.digest(full),state=f.digest(state),
                events=f.sha((HERE/"EVENTS.json").read_bytes()))
    del state
    y = episodes(420541,64,8)
    synthetic,state = model.run(y,native=op)
    meta.update(control=f.digest(y),control_keys=f.digest(synthetic),control_state=f.digest(state))
    return full,synthetic,meta
