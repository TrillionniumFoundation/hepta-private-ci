"""One immutable field Core, count-only proposals, logical edits and four-language parity."""
from hashlib import sha256
import json
from pathlib import Path
from time import monotonic_ns
import sys
import numpy as np
if __package__:
    from . import hia_field as f, hia_readout_eval as ancestor
else:
    import hia_field as f, hia_readout_eval as ancestor

b=ancestor.b
need=f.need
fp=ancestor.fp
HERE=Path(__file__).resolve().parent


def hash_json(obj):
    return sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def count_pair(log):
    return [[[row[i] for i in (1,2,3)] for row in log[phase]] for phase in ("proposal","audit")]


def verify_decision(answer,panels):
    # Independent comparison only after execution. The previously stored utility is never an input.
    evidence=[]
    for counts in panels:
        values=[good-6*wrong for wrong,unknown,good in counts]
        mask=[int(utility>values[0] and row[0]<=counts[0][0] and row[1]<=counts[0][1])
              for utility,row in zip(values,counts,strict=True)]
        evidence.append((values,mask))
    need(answer["utility"]==[v[0] for v in evidence]
         and answer["masks"]==[v[1] for v in evidence],"option gates")
    candidates=[i for i,enabled in enumerate(evidence[0][1]) if enabled]
    index=min(candidates,key=lambda i:(-evidence[0][0][i],panels[0][i][0],i)) if candidates else 0
    expected=index if evidence[1][1][index] else 0
    need((answer["suggest"],answer["use"])==(index,expected),"gated choice")


def decisions(core,plan):
    configs={}
    totals=[]
    for name,setting in plan["settings"].items():
        if "log" not in setting:
            need(name in ("parent","hand","strong"),"missing counts")
            configs[name]=setting["alpha"]
            continue
        state=[0]*3
        accepted=[]
        for op,archive in enumerate(setting["log"]):
            counts=count_pair(archive)
            answer=f.edit(core,state,op,*counts)
            verify_decision(answer,counts)
            use=answer["suggest"] if name=="loose" else answer["use"]
            need(answer["suggest"]==archive["suggest"] and use==archive["use"]
                 and answer["utility"]==[[row[0] for row in archive[k]] for k in ("proposal","audit")],
                 "archive")
            need(answer["state"]==state[:op]+[answer["use"]]+state[op+1:],"state isolation")
            state=answer["state"]
            accepted.append(use)
            totals.append(dict(name=name,op=op,count_sha=hash_json(counts),**answer))
        configs[name]=accepted
    main=configs["main"]
    for j in range(3):
        configs["step"+str(j)]=main[:j+1]+[0]*(2-j)
        configs["op"+str(j)]=[x if k==j else 0 for k,x in enumerate(main)]
    need(configs==b.configs(plan),"version map")
    return configs,totals


def run_packet(core,alpha,items):
    need(len(items)>0,"packet")
    calls=0
    ticks=0
    answers=[]
    peak=0
    start=monotonic_ns()
    for i in range(0,len(items),f.BATCH):
        values,steps=f.read(core,alpha,items[i:i+f.BATCH])
        need(0<steps<=307741,"instruction ceiling")
        answers.append(values)
        calls+=1
        ticks+=steps
        peak=max(peak,steps)
        if calls%40==0:
            print("read",len(items),calls,file=sys.stderr,flush=True)
    out=np.vstack(answers)
    return out,dict(rows=len(items),calls=calls,ticks=ticks,peak=peak,padding=calls*f.BATCH-len(items),
                    elapsed_ns=monotonic_ns()-start)


def sweep(core,alpha):
    out,usage=run_packet(core,alpha,[(k,) for k in range(982)])
    return out[:,:60],usage


def field_key(core,alpha):
    return hash_json(["hepta.field.alpha.v1",f.identity(core),alpha])


def transact(core,prior,old_key,op,counts):
    need(old_key==field_key(core,prior),"stale field")
    decision=f.edit(core,prior,op,*counts)
    new=decision["state"]
    return new,field_key(core,new),decision


def history(core,plan,parent):
    state=[0]*3
    key=field_key(core,state)
    old,initial=sweep(core,state)
    need(fp(old)==plan["writes"]["parent_table"],"expanded parent")
    rows=[]
    for op,entry in enumerate(plan["settings"]["main"]["log"]):
        counts=count_pair(entry)
        proposal,child_key,answer=transact(core,state,key,op,counts)
        observed,cost=sweep(core,proposal)
        # Roll back by resupplying the previous three scalars, then replay the full VM edit.
        restored,undo=sweep(core,state)
        repeated,key2,again=transact(core,state,key,op,counts)
        replayed,rep=sweep(core,repeated)
        ref=plan["writes"]["steps"][op]
        changed=int(np.count_nonzero(old!=observed))
        expected=b.b.tensor(parent,proposal)
        need(np.array_equal(old,restored) and np.array_equal(observed,replayed)
             and np.array_equal(observed,expected) and proposal==repeated and
             answer==again and child_key==key2 and (child_key!=key)==(changed!=0)
             and fp(observed)==ref["logical"] and changed==ref["changed"]
             and proposal==ref["prefix"],"edit recovery")
        edits=np.flatnonzero(np.any(old!=observed,axis=1))
        need(all(k>=946 and (k-946)%3==op for k in edits),"unrelated row")
        rows.append(dict(op=op,before=key,state_before=state,counts=hash_json(counts),after=child_key,
                         state=proposal,replay=key2,undo=field_key(core,state),decision=answer,
                         changed=changed,changed_rows=int(len(edits)),before_table=fp(old),
                         after_table=fp(observed),back_table=fp(restored),again_table=fp(replayed),
                         original_physical=ref["after"],calls=[cost,undo,rep]))
        state,key,old=proposal,child_key,observed
    zero,end=sweep(core,[0,0,0])
    need(fp(zero)==rows[0]["before_table"],"reset")
    return dict(initial=initial,steps=rows,reset=fp(zero),reset_cost=end)


def variants(core,stream,settings,ref,parent,labels):
    # Every real main row is executed. Related arms only reuse rows with equal effective inputs.
    main=settings["main"]
    main_outputs,cost=run_packet(core,main,stream)
    seen={}
    arms={}
    results={}
    for name,alpha in sorted(settings.items(),key=lambda kv:(kv[0]!="main",kv[0])):
        key=tuple(alpha)
        if key in seen:
            arms[name]=dict(alias=seen[key])
            results[name]=results[seen[key]]
            continue
        seen[key]=name
        if name=="main":
            out=main_outputs
            usage=cost
            changed=len(stream)
        else:
            out=main_outputs.copy()
            locations={}
            changed=0
            for i,ids in enumerate(stream):
                fields=[(k-946)%3 for k in ids if k>=946]
                need(len(fields)<=1,"scope")
                if fields and alpha[fields[0]]!=main[fields[0]]:
                    locations.setdefault(ids,[]).append(i)
                    changed+=1
            replacement,usage=run_packet(core,alpha,list(locations))
            for addresses,output in zip(locations,replacement,strict=True):
                out[locations[addresses]]=output
        results[name]=out
        arms[name]=dict(alpha=alpha,effective_rows=changed,unique_reuse=changed-usage["rows"],
                        unchanged_reuse=len(stream)-changed,usage=usage,all_outputs=fp(out))
    # Host utility, score arithmetic and stable ordering run only after all predictions.
    audits={}
    y=b.p.gold(labels)
    for name,alpha in settings.items():
        out=results[name]
        score=b.r.outcome(out[:,63],y)
        need(all(ref["all"]["scores"][name][k]==score[k] for k in score),"four-language score")
        if name in seen.values():
            table=b.b.tensor(parent,alpha)
            seal,_=ancestor.check_outputs(table,stream,out,alpha,ref,name)
        else:
            seal=dict(alpha=alpha,table=fp(b.b.tensor(parent,alpha)),positions=len(stream)*60,
                      scores=fp(out[:,:60]),decisions=fp(out[:,63]))
            need(seal==ref["seals"][name],"alias")
        audits[name]=dict(seal=seal,tally=score["total"],joint=score["joint"])
    return dict(arms=arms,audits=audits)


def run(vm,folder,held):
    source,plan,ref=ancestor.pins(vm)
    parent=b.e.physical(folder)
    programs=f.graph(parent)
    t=monotonic_ns()
    core=f.v.verify_program(programs)
    core_sha=f.identity(core)
    start=monotonic_ns()
    configs,votes=decisions(core,plan)
    chain=history(core,plan,parent)
    print("edit and sweep checks passed",file=sys.stderr,flush=True)
    stream,labels,digests,groups=ancestor.events(held,ref)
    evidence=variants(core,stream,configs,ref,parent,labels)
    need(f.identity(core)==core_sha and ancestor.pins(vm)[0]==source,"input changes")
    about=dict(sha256=core_sha,size=len(core.canonical_bytes),parent=fp(parent),initial_verify_ns=start-t,
               functions={fn["name"]:dict(blocks=len(fn["blocks"]),parameters=len(fn["params"]),
                  returns=len(fn["returns"]),ops=sum(len(block["ops"]) for block in fn["blocks"]))
                  for fn in programs["functions"]})
    return dict(schema="hepta.hia.parameter.field.v1",code={k:ancestor.digest(HERE/k)
                for k in ("hia_field.py","hia_field_eval.py")},origin=source,
                core=about,versions=configs,selectors=votes,transactions=chain,inputs=digests,groups=groups,
                replay=evidence,production=False,device_actions=0,physical_trunk_rerun=False)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
