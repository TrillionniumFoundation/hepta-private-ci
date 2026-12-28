"""Schedule a real second connection after one or all six private results, before release."""
from dataclasses import replace
from pathlib import Path
import sys
from lineage_source import check,wire
from reg104_core import EventStore,ArtifactOwner,publish,StaleSource
from reg104_run import create_sources,request,paths,OPERATIONS,expected
from reg102_read import load
from reg105_read import load_block
from reg106_run import ARMS,make


def require_rejection(actor,work,pin):
    output=[]
    try:
        output.extend(actor.read_batch(work,pin))
    except StaleSource as exc:
        reason=str(exc)
    else:
        raise AssertionError("released a stale batch")
    check(not output and actor._binding is None and not actor.source.db.in_transaction)
    check(not actor.loaded)
    return reason


def one(root,name,action,after,fn,block):
    db,folder=paths(root)
    truth=create_sources(db,seed=20533,domain="engineering",count=24)
    scope=truth["scope"]
    pin=publish(db,folder,scope,20533,0,fn)
    actor=make(name,root,fn,block)
    writer=EventStore(db)
    owner=ArtifactOwner(folder)
    key,other=sorted(truth["entities"])[:2]
    rec=truth["entities"][key]
    req=request(rec)
    work=[(req,op) for op in OPERATIONS]
    check(len(work)==6)
    try:
        manifest,_=owner.manifest(pin)
        tail=[(replace(req,max_cells=1),"apply")]
        require_rejection(actor,work[:5]+tail,pin)
        require_rejection(actor,work[:5]+[(replace(req,scope="wrong"),"apply")],pin)
        require_rejection(actor,work,"0"*64)
        check(len(actor.read_batch(work,pin))==6)
        counter=0
        observed=[]
        normal=actor.read

        def concurrent(q,op,**kwargs):
            nonlocal counter
            out=normal(q,op,**kwargs)
            counter+=1
            if counter==after:
                check(actor.source.db.in_transaction)
                if action=="revoke":
                    observed.append(writer.revoke(rec["sources"]["semantic"],"withdraw"))
                elif action=="correct":
                    sid=writer.append(scope=scope,entity=key,kind="semantic",effective_at=20240101,
                                      value={"factor":121,"label":"revision"},origin_id="correction",
                                      predecessor=rec["sources"]["semantic"])
                    observed.append(sid)
                else:
                    check(action=="publish")
                    observed.append(owner.publish(manifest,expected_generation=1))
                check(actor.source.cut==120)
            return out

        actor.read=concurrent
        reason=require_rejection(actor,work,pin)
        del actor.read
        check(len(observed)==1 and counter>=after and counter<=6)
        if action!="publish":
            check(writer.cut==121 and actor.source.cut==121 and counter==6)
            require_rejection(actor,work,pin)
            new=publish(db,folder,scope,20533,1,fn)
        else:
            new=observed[0]
            check(actor.source.cut==120)
        check(new!=pin and owner.active()==(2,new))
        require_rejection(actor,work,pin)
        if action=="revoke":
            require_rejection(actor,work,new)
            check(observed==[121])
        elif action=="correct":
            rec["semantic"]=dict(factor=121,label="revision")
            rec["sources"]["semantic"]=observed[0]
        target=truth["entities"][other] if action=="revoke" else rec
        recovered=actor.read_batch([(request(target),op) for op in OPERATIONS],new)
        for op,data in zip(OPERATIONS,recovered,strict=True):
            answer,sources=expected(target,op)
            check(data["value"]==answer and list(data["source_ids"])==sources)
            check(data["generation"]==2 and data["snapshot_digest"]==new)
        return [name,action,after,counter,reason,pin,new,len(recovered)]
    finally:
        actor.close()
        writer.close()
        owner.close()


def run(small,large):
    handles=[]
    fn=load(small,handles)
    block=load_block(large,handles)
    return [one(Path(f"{name}-{action}-{after}"),name,action,after,fn,block)
            for name in ARMS for action in ("correct","revoke","publish") for after in (1,6)]


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
