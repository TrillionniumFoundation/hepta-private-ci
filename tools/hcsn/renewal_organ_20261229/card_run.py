"""Run only offline draft fixtures. Never contact the represented services."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import os
import tempfile
import warnings
import numpy as np
import edge_demo as demo
import edge_precision as ep
import edge_sql as sql
import edge_integer as integer
import card_field as f
import card_store

ROOT=Path(__file__).resolve().parent
check=f.check


def propagate(p,engine,rows,execute):
    raw=np.asarray(rows,dtype=np.int64).reshape(-1,4,14)
    events=np.ones((len(raw),4,32),dtype=np.float32)
    events[:,:,:14]=raw/32.
    events[:,:,29:]=-1
    for i in range(3):
        events[:,i,29+i]=0
    y=ep.body(events,ROOT)
    u=ep.project(ep.norm(y.reshape(-1,1024)),p["time_rows"]).reshape(-1,4,24)
    times=ep.grid(u[:,:,:21]+u[:,:,p["add_row"]],26)
    co=ep.quantize(ep.tc.coef(np.full_like(times,-64.),times),38)
    diff=f.S-co[3]-co[4]
    check(np.abs(diff).max()<=1 and not co[1].any(),"uncoupled")
    co[4]+=diff
    reference=demo.process(engine,co)
    numeric=np.array(execute(sql.recurrence(co)),dtype="<i8")
    ordering=np.array([(i,t+1,j) for i in range(len(raw)) for t in range(4) for j in range(21)])
    check(np.array_equal(numeric[:,:3],ordering),"order")
    states=numeric[:,3:].reshape(reference.shape)
    check(np.array_equal(states,reference),"state")
    # Resume with b and its remainder only. The next two steps have g=0.
    final=[]
    for i in range(len(states)):
        buffer=integer.b_store(states[i,1].tolist())
        lanes=integer.b_restore(buffer)
        start=tuple((tuple([u[0] for u in lane]+[0]*7),tuple([u[2] for u in lane]+[0]*13))
                    for lane in (lanes[0:7],lanes[7:14],lanes[14:21]))
        for t in [2,3]:
            start=demo.cell.advance(engine,co[:,i,t],start)
        final.append([v for state,_ in start for v in state[:7]])
    check(np.array_equal(final,states[:,-1,:,0]),"resume")
    latent=ep.latent(y[:,-1],np.array(final,dtype=float)/f.Q,p)
    recovered=demo.cell.decode(latent,p).reshape(-1,28)
    check(np.array_equal(recovered,rows),"latent symbol mismatch")
    return recovered.tolist(),dict(trajectory=demo.digest(states),latent_symbols=demo.digest(recovered),
                      comparisons=int(reference.size),symbols=int(recovered.size),restart_bytes=len(buffer),
                      resumed=len(final))


def desk(received):
    script=ROOT/"card_desk.py"
    with tempfile.TemporaryDirectory(prefix="local_drafts_") as folder:
        payload=json.dumps([[a,b,c.hex()] for a,b,c in received],separators=(',',':'))
        env=dict(os.environ,QT_QPA_PLATFORM="offscreen",XDG_RUNTIME_DIR=folder,HOME=folder)
        proc=subprocess.run(["/usr/bin/python3","-I","-B",str(script)],env=env,cwd=folder,input=payload,
                            text=True,capture_output=True,timeout=140)
        check(proc.returncode==0 and json.loads(proc.stdout)==json.loads(payload),"desk conflict")
        return len(received)


def deliver(engine,field,lines,backend,gui):
    entries=[f.parse(engine,field,s) for s in lines]
    check(len(entries)%2==0 and 2<=len(entries)<=256,"draft batch")
    source=[f.frame(i%2,v) for i,v in enumerate(entries)]
    execute=sql.android_process() if backend=="android" else sql.run_local
    with np.load(ROOT/'stable_clock.npz',allow_pickle=False) as z:
        params={k:z[k] for k in z.files}
    recovered,report=propagate(params,engine,source,execute)
    # Rebuild all fields solely from the terminal symbols before any draft insertion.
    final=[f.unframe(i%2,row) for i,row in enumerate(recovered)]
    check(final==entries,"final manifest")
    receipt=card_store.validate(execute(card_store.packet(recovered)),recovered)
    check(receipt==final,"SQL changed text")
    report.update(sql_reopened=len(receipt),qt_reopened=desk(receipt) if gui else 0,
                  staged=len(receipt),rollback_rows=0,repeated_rows=len(receipt),conflict_rejected=1)
    return receipt,report


def lab(engine):
    old=f.parent()
    labels=(7,4,5,1,3,6,2,3,5,6,1,7,4,2)
    # Manually authored simulated demonstration records. No natural user feedback.
    r=[(key,i,op) for i,(key,op) in enumerate(zip(f.EXTRA,labels))]
    check(f.propose(engine,old,r+r)==old,"duplicate")
    wrong=[(key,i+100,1+op%7) for key,i,op in r]
    check(f.propose(engine,old,r+wrong)==old,"disagreement")
    child=f.propose(engine,old,r+[(k,i+100,v) for k,i,v in r])
    check(f.propose(engine,child,r+wrong)==child,"immutable parent rule")
    check(child!=old and f.parent()==old,"isolation")
    check(all(f.classify(engine,old,key)==0 and f.classify(engine,child,key)==v
              for key,_,v in r),"new coordinates")
    diffs=sum(x!=y for a,b in zip(old,child) for u,v in zip(a,b) for x,y in zip(u,v))
    check(diffs==len(r),"coordinate count")
    return old,child,dict(parent=f.digest(old),candidate=f.digest(child),edits=diffs,
        original_preserved=14,new_aliases=14,artificial_labeled_feedback=28,
        duplicate_no_change=True,disagreement_no_change=True,rollback_verified=f.digest(old)==f.digest(f.parent()))


def fixture(backend,gui):
    engine=f.h.CarryAssembly()
    old,child,report=lab(engine)
    # These targets are held out from the route writer. The prefixes use the known vocabulary.
    items=(("Blue","月光"),("Bistro","青禾"),("Tokyo","杭州"),("Cello","茉莉花"),
           ("Dune 4","沙丘 4"),("Iris","星空"),("Dune","沙丘"))
    extra_cn=(3,6,4,1,2,5,0)
    extra_en=(10,13,7,12,8,9,11)
    commands=[]
    gold=[]
    for i,(verben,verbcn) in enumerate(items):
        for j in range(4):
            verb=[f.INITIAL[i][1],f.INITIAL[i][0],f.EXTRA[extra_en[i]],f.EXTRA[extra_cn[i]]][j]
            for k in range(2):
                lang=j%2
                payload=(verbcn if k else verben)+str(j)
                command=verb+"「"+payload+"」" if lang else verb+' "'+payload+'"'
                commands.append(command)
                gold.append((i+1,lang,payload.encode()))
    order=[(23*i+5)%len(commands) for i in range(len(commands))]
    lines=[commands[i] for i in order]
    expected=[gold[i] for i in order]
    prior=[]
    for line in lines:
        try:
            prior.append(f.parse(engine,old,line))
        except ValueError:
            prior.append(None)
    before=sum(x==y for x,y in zip(prior,expected))
    check(before==28 and prior.count(None)==28,"parent coverage")
    result,run=deliver(engine,child,lines,backend,gui)
    check(result==expected,"payload or meaning")
    bad=['book restaurant ""','play music "012345678912345"','播放音乐「五个中文字」',
         'play music "Jazz" or stop','播放音乐「月光」取消','取消播放「月光」',
         '播放音乐「月光」「小星」','get weather "One" get weather "Two"',
         'get weather "Tokyo"\n','rate book " 4"','add song "A\\"B"']
    for line in bad:
        try:
            f.parse(engine,child,line)
        except ValueError:
            continue
        raise AssertionError('unexpected acceptance')
    check(f.parse(engine,child,'play music "01234567890123"')[2]==b'01234567890123',"14 bytes")
    frame=f.frame(1,expected[1])
    for bit in range(140):
        padded=frame[:]
        padded[bit//5]^=1<<(bit%5)
        try:
            f.unframe(1,padded)
        except ValueError:
            continue
        raise AssertionError('bit flip')
    report.update(run,prior_exact=before,child_exact=len(result),invalid_rejected=len(bad),
                  single_bit_rejections=140,orders=len(result)//2,h_calls=engine.calls,backend=backend,
                  simulated_inputs=True,service_calls=0,production_admission=False)
    return report


if __name__=="__main__":
    warnings.simplefilter("error",RuntimeWarning)
    demo.verify()
    a=argparse.ArgumentParser()
    a.add_argument("--backend",choices=("local","android"),default="local")
    a.add_argument("--desk",action="store_true")
    a.add_argument("--pair",nargs=2)
    cfg=a.parse_args()
    if cfg.pair:
        check(cfg.backend=="local" and not cfg.desk,"custom inputs stay local")
        e=f.h.CarryAssembly()
        result,info=deliver(e,f.parent(),cfg.pair,"local",False)
        info.update(drafts=[[i,"zh" if lang else "en",body.decode()] for i,lang,body in result],
                    service_calls=0,production_admission=False)
    else:
        info=fixture(cfg.backend,cfg.desk)
    print(json.dumps(info,sort_keys=True,ensure_ascii=True))
