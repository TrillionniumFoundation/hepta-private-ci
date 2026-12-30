"""Replay an entire sealed 7-way prediction stream through the 0.1B event stem.

Optional Qt side is an isolated private review queue only. It receives no text.
"""
from pathlib import Path
from hashlib import sha256
import json
import argparse

import numpy as np
import cell_workbench as cell
import feedback_cells as fc
import intent_patch as patch
from transfer_seal import source, SNIPS
from qt_intent import run_batch

R=Path(__file__).resolve().parent
check=cell.tc.check


def events_for(raw):
    events=np.ones((len(raw),4,32),dtype="<f4")
    events[:,:,:14]=raw
    events[:,:,29:]=-1
    for i in range(3):
        events[:,i,29+i]=0
    return events


def coefficients(states,p):
    norm=states/np.sqrt((states*states).mean(axis=2,keepdims=True)+1e-6)
    matrix=np.zeros((1024,1024),dtype="<f4")
    matrix[:24]=p["time_rows"]
    t=norm@matrix.T
    times=(t[:,:,:21]+t[:,:,p["add_row"]]).astype(float)
    co=np.rint(cell.S*cell.tc.coef(np.full_like(times,-64.),times)).astype("<i8")
    fix=cell.S-co[3]-co[4]
    check(np.abs(fix).max()<=1 and not co[1].any(),"ready term")
    co[4]+=fix
    return co


def stem(text,root,p,engine):
    features,priority=cell.tc.features(text,root)
    raw=features[:,:,:14].reshape(-1,4,14)
    events=events_for(raw)
    keys,indices=np.unique(events.reshape(-1,32),axis=0,return_inverse=True)
    indices=indices.reshape(-1,4)
    # Each of these 23 layers starts at the same state for each event.
    # Only these independent activations can be cached. The four subsequent
    # clock steps use the full original order, with independent carries per pair.
    padded=np.pad(keys,((0,(-len(keys))%4),(0,0)),mode="edge")
    table=[]
    for start in range(0,len(padded),1024):
        table.append(cell.body(padded[start:start+1024].reshape(-1,4,32),root).reshape(-1,1024))
    table=np.vstack(table)[:len(keys)]
    errors,ys,pred=0,sha256(),[]
    for start in range(0,len(raw),256):
        state=table[indices[start:start+256]]
        co=coefficients(state,p)
        y=cell.execute(engine,co,state[:,-1].astype(float),p)
        decoded=cell.decode(y,p)
        changed=int((decoded!=np.rint(raw[start:start+256]*32)).sum())
        check(not changed,"terminal symbols")
        errors+=changed
        ys.update(y.tobytes())
        pred.extend(cell.route(engine,decoded,priority,root).reshape(-1).tolist())
    # An uncached reference on the exact first 128 pairs sent to the desk.
    ref=cell.h.CarryNative()
    co,last,order,src=cell.encode(text[:256],root,p)
    yy=cell.execute(ref,co,last,p)
    words=cell.decode(yy,p)
    exact=cell.route(ref,words,order,root).reshape(-1).tolist()
    check(exact==pred[:256] and np.array_equal(words,np.rint(src*32)),"uncached sample")
    return pred,dict(unique=len(keys),event_rows=events.size//32,padded=len(padded),
                     symbols=raw.size,errors=errors,stem_calls=engine.calls,terminal=ys.hexdigest(),
                     uncached_calls=ref.calls,uncached_rows=len(exact))


def main(workbench,folder):
    ref_path=R/"results/seal_snips.json"
    check(fc.sha(ref_path)=="91f7b4581aef198b585ad5459f2f10fbf4f69b0846c0d613175476feeb5b8227","seal")
    ref=json.loads(ref_path.read_text())
    controls=cell.load(workbench)
    lines=source(folder/"seq.in",SNIPS[0]).splitlines()
    check(len(lines)%2==0 and len(lines)>=256,"pairs")
    engine=cell.h.CarryNative()
    with patch.candidate(workbench) as (path,compiled):
        base,stats=stem(lines,path,controls,engine)
    check(base==ref["heads"]["v2"],"V2 vs seal")
    field=json.loads((R/"weights/feedback_cells.json").read_text())["fields"]["7"]
    ids,measures=fc.predict(lines,base,field,7,engine)
    check(ids==ref["heads"]["v3"],"new vs seal")
    pairs=list(zip(ids[:256:2],ids[1:256:2]))
    audit={}
    for layout in ("desktop","narrow"):
        receipts=run_batch(pairs,layout)
        check(len(receipts)==128 and all(
            v["verified"] and tuple(v["observed"])==pair and v["layout"]==layout and
            v["status"]=="staged" and not v["external_effect"]
            for pair,v in zip(pairs,receipts,strict=True)),"draft")
        audit[layout]=dict(staged=len(receipts),rechecked=len(receipts),clicks=4*len(receipts)-1,
                           receipts=sha256(json.dumps(receipts,sort_keys=True).encode()).hexdigest())
    # All labels are kept out of the stage and interface.
    gold=[cell.tc.NAMES.index(v) for v in source(folder/"label",SNIPS[1]).splitlines()]
    correct=np.equal(gold,ids).reshape(-1,2)
    checks={name:fc.sha(R/name) for name in ("paired_desktop.py","qt_intent.py",
              "qt_intent_worker.py","cell_workbench.py","feedback_cells.py","weights/feedback_cells.json")}
    return dict(source=checks,seal=fc.sha(ref_path),weights=compiled,fields=measures,stem=stats,
        all_correct=int(correct.sum()),both_correct=int(correct.all(1).sum()),n=len(lines),
        desk=audit,desk_pairs=len(pairs),desk_both=int(correct[:128].all(1).sum()),
        desk_single=int(correct[:128].sum()),calls=engine.calls,physical_device=False,
        service_calls=0,production_admission=False)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("workbench",type=Path)
    p.add_argument("corpus",type=Path)
    args=p.parse_args()
    print(json.dumps(main(args.workbench,args.corpus),indent=2,sort_keys=True))
