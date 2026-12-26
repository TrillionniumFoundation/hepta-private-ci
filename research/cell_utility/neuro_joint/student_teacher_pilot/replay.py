"""Read only older, exposed simulator data. Commit each run of actions from prior panels."""
import json
from pathlib import Path
import sys

from . import solve as s
from ..student_teacher_decide import evaluate as prev

t,x,p,np,e,g,m,Q,b,check,HERE=prev.t,prev.x,prev.p,prev.np,prev.e,prev.g,prev.m,s.Q,s.b,s.check,s.HERE
FILES=("PLAN.md","selection.json","solve.py","tree.py","replay.py","test_replay.py",
       "../student_teacher_decide/selection.json","../student_teacher_decide/evaluate.py",
       "../student_teacher_decide/results.json","../student_teacher_alphabet/selection.json",
       "../student_teacher_alphabet/transport.json","../student_teacher_alphabet/transport_runtime.json",
       "../student_teacher_alphabet/results.json","../student_teacher_confirm/results.json")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def masks(policy,flags):
    # State is shared across panel positions only with synchronized, complete, reliable reports.
    check(flags.ndim==1 and flags.size%b.EPOCH==0 and flags.dtype==np.bool_)
    use=np.zeros_like(flags)
    probe=np.zeros_like(flags)
    for offset in range(0,flags.size,b.EPOCH):
        k=0
        for tr,row in enumerate(policy):
            j=offset+tr
            act=row[k]
            if act==b.DEPLOY:
                use[j:offset+b.EPOCH]=True
                break
            if act==b.LOCAL:
                break
            check(act==b.TEST and tr<b.LAST)
            probe[j]=True
            k+=int(flags[j])
        else:
            raise ValueError("undecided")
    check(not np.any(use&probe))
    return use,probe


def analyze(choices,gains,flags,rule,base,limit,wire):
    use,probe=masks(rule,flags) if rule is not None else (flags,~flags)
    dormant=~(use|probe)
    result=prev.group(gains,choices,use,base,limit)
    batches=use.reshape(-1,b.EPOCH)
    trials=probe.reshape(-1,b.EPOCH)
    any_active=batches.any(axis=1)
    events=use|probe
    starts=np.where(use[:,None],choices[:,:,2,0],choices[:,:,3,0])
    errors=(gains<=0)&(starts>0)
    selected,summary=e.evaluate(gains,starts)
    check(summary==result["descriptive"])
    delta=selected-base[1][0]
    epochs=delta.reshape(-1,b.EPOCH*m.P).sum(axis=1)
    sent=int(events.sum())
    result.update(active_panels=int(use.sum()),monitor_only=int(probe.sum()),
                  skipped=int(dormant.sum()),wire=wire*sent,transmitted=sent,epochs=len(batches),
                  epochs_with_activity=int(any_active.sum()),epochs_with_errors=int(
                      errors.reshape(-1,b.EPOCH*m.P).any(axis=1).sum()),
                  epochs_improved=int((epochs>0).sum()),epochs_declined=int((epochs<0).sum()),
                  active_schedule=x.digest(use.astype(np.uint8).tobytes()),
                  probe_schedule=x.digest(probe.astype(np.uint8).tobytes()))
    if rule is not None:
        check((batches.sum(axis=1)==(b.EPOCH-trials.sum(axis=1))*any_active).all())
    return result


def flags(raw):
    selected=json.loads((prev.HERE/"selection.json").read_bytes())
    prior=json.loads((prev.HERE/"results.json").read_bytes())
    check(selected["files"]==t.identity() and prior["files"]==prev.identity())
    peers,tags,seed,_=prev.visible(raw)
    packet=bytes.fromhex(selected["levels"]["5"]["tables"]["hidden"]["bits"])
    with prev.d.compiled() as (kernel,version):
        check(version==prior["compiler"])
        ids,decisions=prev.d.apply(kernel,peers,tags,packet)
        check((decisions[:,0:1]==decisions).all() and (ids[:,0:1]==ids).all())
        bits=np.ascontiguousarray(decisions[:,0])
        check(prior["decisions"]["5_hidden"]==x.digest(bits.tobytes()))
    return bits.astype(bool),seed,prior


def group(category,left,right,offset,bits,decoded,seed,previous,config,values,limit,unit):
    size=right-left
    people=np.stack([g.profiles(seed,category,j) for j in range(left,right)])
    margins=values[people]
    records=decoded[offset:offset+size]
    signal=bits[offset:offset+size]
    base=[]
    for which,tag in ((2,"always"),(3,"local")):
        starts=records[:,:,which,0]
        result,stats=e.evaluate(margins,starts)
        check(stats==previous[tag])
        base.append((result,starts,records[:,:,which,1]))
    entries={}
    for tag,rule in config.items():
        out=analyze(records,margins,signal,rule,base,limit,unit)
        entries[tag]=out
    same=previous["trials"]["5_hidden"]
    check(all(entries["instant"][name]==data for name,data in same.items()))
    check(entries["always"]["versus_local"]["delta"]==previous["delta"])
    check(entries["never"]["versus_local"]["delta"]=="0")
    return dict(panels=size,devices=size*m.P,epochs=size//b.EPOCH,methods=entries)


def run(ranks,body):
    files=identity()
    selected=json.loads((HERE/"selection.json").read_bytes())
    check(selected["files"]==s.identity() and selected["signal"]==s.rates()[1])
    config=dict(adaptive=selected["adaptive"]["selected"]["policy"],fixed=selected["fixed"]["best"]["policy"],
                always=b.fixed(0,0),never=b.fixed(0,1),instant=None)
    network=json.loads((prev.wire.HERE/"transport.json").read_bytes())
    measured=network["measured"]["4"]["batches"]["1"]
    check(measured==prev.wire.tree.ledger(sum(g.PANEL.values()),4,1) and measured["sends"]==145)
    old=json.loads((prev.wire.HERE/"selection.json").read_bytes())
    check(old["files"]==prev.old.f.identity() and x.digest(body)==old["choices"])
    decoded=np.frombuffer(body,dtype="<u2").reshape(-1,m.P,4,2).astype(np.int64)
    bits,seed,earlier=flags(ranks)
    values=e.gain_table()
    limit=e.REMAINING*int(np.abs(values).max())
    outcomes={}
    for name,category,left,right,offset in prev.wire.slices():
        if name=="train":
            continue
        check((right-left)%b.EPOCH==0 and name==category)
        outcomes[name]=group(category,left,right,offset,bits,decoded,seed,earlier["categories"][name],
                             config,values,limit,measured["sends"])
    check(files==identity())
    return dict(files=files,unit=measured["sends"],batch=1,classes=outcomes)


if __name__=="__main__":
    start=x.source.timestamp()
    result=run(Path(sys.argv[2]).read_bytes(),Path(sys.argv[3]).read_bytes())
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(p.interval(start),indent=2,sort_keys=True),file=out)
    print(json.dumps(result,sort_keys=True,indent=2))
