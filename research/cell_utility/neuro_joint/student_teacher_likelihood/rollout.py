"""Run the likelihood adapter at each device before generating any current suffix."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import device as dev
from ..student_teacher_alphabet import train as old

t,d,np,check,HERE=dev.t,dev.d,dev.np,dev.check,dev.HERE
wire,g,b,f=old.t,old.g,old.b,old.f
N=t.g.N
FILES=("selection.json","audit.json","rollout.py","test_rollout.py","device.py","device.cc","test_device.py",
       "../student_teacher_alphabet/selection.json","../student_teacher_alphabet/transport.json",
       "../student_teacher_alphabet/train.py","../student_teacher_alphabet/fit.py")


def identity():
    return {name:sha256((HERE/name).read_bytes()).hexdigest() for name in FILES}


def reset(nodes,epoch):
    for node in nodes:
        node.reset(epoch)


def request(nodes,epoch,step):
    orders=[node.request(epoch,step) for node in nodes]
    check(len(set(orders))==1 and orders[0] in (d.USE,d.ASK,d.LOCAL))
    return orders[0]


def route(nodes,epoch,step,mode,plan,model,ranks,tags,complete=True):
    # Both student variants see the same local prefix. Only USE can see the peers in arm selection.
    if mode==d.LOCAL:
        outcomes=[node.receive(epoch,step) for node in nodes]
    else:
        outcomes=[node.receive(epoch,step,int(j),int(k),complete)
                  for node,j,k in zip(nodes,ranks,tags,strict=True)]
    used=mode==d.USE and complete
    check(outcomes==[d.USE if used else d.LOCAL]*len(nodes))
    return f.select(plan,model[ranks] if used else None)


def replay(draw,law,seed,table,model,adapter,ranks,cuts):
    nodes=[dev.Node(adapter) for _ in range(48)]
    online=[]
    requests=[]
    taglog=[]
    clocks={}
    epochs=0
    for name,key,left,right,offset in wire.slices():
        if name=="train":
            continue
        check(left%N==right%N==0 and offset%N==0)
        totals=Counter()
        f.u.relative.cache_clear()
        start=t.start()
        for index in range(left,right):
            step=index%N
            if not step:
                epochs+=1
                reset(nodes,epochs)
            # No current observation is drawn before the decision to pay.
            mode=request(nodes,epochs,step)
            requests.append(mode)
            mark=t.start()
            people=g.profiles(seed,key,index)
            actor=g.initial(seed,key,index)
            prefix,current=g.draw(draw,law,seed,key,index,people,actor,g.PREFIX)
            counts,plan,prices=f.features(prefix,table)
            tags=f.letters(counts,cuts)
            taglog.append(tags)
            totals["prefix_features"]+=t.elapsed(mark)["cpu"]
            mark=t.start()
            peers=ranks[offset+index-left] if mode!=d.LOCAL else None
            arms=route(nodes,epochs,step,mode,plan,model,peers,tags)
            totals[str(mode)]+=t.elapsed(mark)["cpu"]
            # No target suffix, future teacher code or utility is passed into route.
            mark=t.start()
            suffix,_=g.draw(draw,law,seed,key,index,people,current,g.CONTINUE)
            possible,_=b.decide(table.policy,prices,suffix[:,:-1])
            online.append(f.records(possible,arms))
            totals["suffix"]+=t.elapsed(mark)["cpu"]
        clocks[name]=dict(total=t.elapsed(start),phases=totals)
        print(name,len(online),clocks[name]["total"]["wall"],file=sys.stderr,flush=True)
    return np.stack(online),np.array(requests,dtype=np.uint8),np.stack(taglog),clocks,epochs


def run(raw,packet,body):
    files=identity()
    times={}
    full=t.start()
    chosen,fit,_,_,seed=wire.sources()
    observed,network=old.consume(raw,chosen)
    check(chosen[-1]==(1,2,6))
    peers=np.ascontiguousarray(observed[:,:,2])
    check(network["measured"]["4"]["batches"]["1"]["batch"]==1)
    projection,response,(earlier,_,_)=f.r.sources()
    law=g.tables(projection)
    marked=t.start()
    with dev.compiled() as (dll,meta),g.library() as (draw,cc),g.a.library() as (fn,response_cc),\
            b.c.library() as (safety,risk_cc),old.l.compiled() as (compute,cxx):
        check(cc==projection["compiler"] and response_cc==response["compiler"] and risk_cc==earlier["compiler"])
        check(cxx==fit["compiler"])
        times["build"]=t.elapsed(marked)
        marked=t.start()
        adapter=dev.Adapter(dll,packet)
        times["adapter"]=t.elapsed(marked)
        forecasts,times["reconstruct"]=old.models(compute,chosen,fit)
        table,metadata,times["student"]=b.prepare(safety,fn,earlier)
        check(metadata==response["profiles"])
        actual,modes,tags,times["online"],epochs=replay(draw,law,seed,table,forecasts[2],adapter,peers,chosen[2])
    # The historic dual outputs are decoded only after the full causal rollout.
    old_record=json.loads((wire.HERE/"selection.json").read_bytes())
    check(old_record["files"]==old.identity() and sha256(body).hexdigest()==old_record["choices"])
    past=np.frombuffer(body,dtype="<u2").reshape(-1,48,4,2)[wire.a.TRAIN:]
    check(np.array_equal(peers[wire.a.TRAIN:],old.l.indices(tags,4)))
    expected=np.where((modes==d.USE)[:,None,None],past[:,:,2],past[:,:,3])
    check(np.array_equal(actual,expected) and epochs*N==len(actual))
    times["full"]=t.elapsed(full)
    check(files==identity())
    return dict(files=files,epochs=epochs,panels=len(actual),decisions=int(actual.size//2),compiler=meta,
                counts=dict(local=int((modes==d.LOCAL).sum()),probe=int((modes==d.ASK).sum()),
                            use=int((modes==d.USE).sum())),tags=sha256(tags.tobytes()).hexdigest(),
                demand=sha256(modes.tobytes()).hexdigest(),outputs=sha256(actual.tobytes()).hexdigest(),
                matched=True),times


if __name__=="__main__":
    result,clock=run(*(Path(i).read_bytes() for i in sys.argv[2:5]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,sort_keys=True,indent=2),file=out)
    print(json.dumps(result,sort_keys=True,indent=2))
