"""Ten generations with binary Qt feedback, a fresh HCSN carrier and a Rust projection per generation."""
from pathlib import Path
from collections import Counter
from hashlib import sha256
import argparse, os, json, subprocess, sys, tempfile
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import av_rust as native
import local_chain as environment
from local_opt import Transfer

world=native.world
a=world.a
p=world.p
b=world.b
check=b.require
SEED=178647231


def read_weights(e,w):
    mapping=tuple(b.projection(e,w,i)-1 for i in range(7))
    check(sorted(mapping)==list(range(7)),"native learned keys")
    return mapping


def episode(e,bank,active,child,flip,g,n,conn,gen,log):
    learner=Transfer(read_weights(e,active))
    panel=a.Panel(n%2,197,conn)
    while (q:=learner.next_query()) is not None:
        k,j=q
        check(learner.hia_rows()==active,"weights must remain frozen during proposals")
        pulse=world.av.audio(gen,[k])
        signal=b.tones.analyze(pulse,bank,e)
        check(signal['accepted'] and signal['events'][0][0]==k,"probing pitch")
        panel.arrange(a.layout(g,panel.theme))
        panel.select(g.randint(1,7),"cue")
        _,xy=a.model.scan(e,panel.image(),True)
        t=-100*(n+1)-learner.calls
        actual=world.av.execute(panel,(j+1,xy[j+1],None),t,'test_binding')
        check(actual==j+1,"trial dispatch")
        answer=(child[k]==actual-1)
        learner.observe(answer^(learner.calls+1==flip))
        if learner.calls==4:
            learner=Transfer.restore(json.loads(json.dumps(learner.snapshot())))
            log["learner_resumes"]+=1
    panel.close()
    check(learner.candidate_count()==1,"unresolved")
    log["feedback"]+=learner.calls
    log["fallbacks"]+=int(learner.fallback_at is not None)
    return learner.hia_rows(),learner.history


def render(e,bank,candidate,n,conn,g,gen):
    frames=[]
    scenes=[]
    for k in range(7):
        theme=(k+n)%2
        hue=g.randrange(360)
        panel=a.Panel(theme,hue,conn)
        box=a.layout(g,theme)
        panel.arrange(box)
        panel.select(1,"cue")
        phrase=world.av.audio(gen,[k,(k+3)%7,(k+1)%7])
        # Previously unseen test data. The cue fixes the first two positions in program 0.
        frame=p.encode(e,bank,candidate,n,k+1,phrase,panel.image(),world.LANG[0][(n+k)%2])
        panel.close()
        frames.append(frame)
        scenes.append((theme,hue,box))
    return frames,scenes


def pass_generation(e,frames,kit,binary,n,scenes,conn,truth,log):
    through=world.process(kit,frames)
    check(through['out']==frames,"numeric transport")
    log["symbols"]+=through["report"]["symbols"]
    log["restored_frames"]+=through["report"]["resumed"]
    rows=[native.make_row(frame) for frame in through["out"]]
    result=json.loads(subprocess.run([str(binary)],input=json.dumps(rows).encode(),
                     stdout=subprocess.PIPE,check=True,timeout=90).stdout)
    decoded=None
    for k,(row,scene) in enumerate(zip(rows,scenes,strict=True)):
        current=b.compile_rows(dict(enumerate(row["permutation"])))
        if decoded is None:
            decoded=current
        check(current==decoded,"mixed children")
        exact=None
        for mask,ref in enumerate(native.reference(row)):
            z=result["rows"][7*k+mask]
            check(z==ref,"Rust identity")
            if mask:
                check(native.read(z) is None,"must defer")
                log["deferred"]+=1
            else:
                exact=native.read(z)
        check(exact==p.read(e,through["out"][k],n,k+1),"actuation parity")
        panel=a.Panel(*scene[:2],conn)
        panel.arrange(scene[2])
        panel.select(1,'cue')
        y=p.dispatch(panel,exact,100*n+k+1)
        panel.close()
        check(y==[truth[k]+1,truth[(k+3)%7]+1],"wrong callback")
        log["correct_tasks"]+=1
        log["callbacks"]+=len(y)
    return decoded


def run(e,bank,kit,binary,noise):
    log=Counter()
    conn=a.sqlite3.connect(":memory:")
    a.configure_db(conn)
    g=world.Random(SEED)
    gen=world.av.np.random.default_rng(SEED)
    truth=environment.e.PARENT
    origin=environment.e.v1.rows_for(truth)
    active=origin
    evidence=[]
    for n,cycle in enumerate(environment.CYCLES):
        truth=environment.updated(truth,cycle)
        flip=1+((n*3+2)%7) if noise else 0
        prev=b.pin(active)
        candidate,observations=episode(e,bank,active,truth,flip,g,n,conn,gen,log)
        changed=[j for j in range(7) if active[j]!=candidate[j]]
        log["written_rows"]+=len(changed)
        log["untouched_rows"]+=7-len(changed)
        frames,scenes=render(e,bank,candidate,n,conn,g,gen)
        # Downstream has no direct weight object. Every generation starts a fresh numerical process.
        decoded=pass_generation(e,frames,kit,binary,n,scenes,conn,truth,log)
        check(decoded==candidate and b.pin(active)==prev,"isolation")
        evidence.append(dict(generation=n,old=prev,new=b.pin(decoded),changes=changed,
                             answers=observations,flip=flip))
        active=decoded
    check(active==origin,"closed environment cycle")
    conn.close()
    return dict(summary=log,steps=evidence)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("kit",type=Path)
    cli.add_argument("binary",type=Path)
    args=cli.parse_args()
    with tempfile.TemporaryDirectory() as home:
        os.environ['XDG_RUNTIME_DIR']=home
        app=a.QApplication(["offline"])
        check(app.platformName()=="offscreen","local")
        e=a.h.CarryNative()
        bank=b.tones.Weights()
        outcomes={k:run(e,bank,args.kit,args.binary.resolve(),i) for i,k in
                enumerate(("honest","one_flip_per_generation"))}
        frozen=json.loads((ROOT/"local_chain.json").read_bytes())
        for k,val in outcomes.items():
            for j,event in enumerate(val["steps"]):
                check(json.loads(json.dumps(event['answers']))==frozen[k]["path"][j]["answers"],"simulated vs application")
        print(json.dumps(dict(outcomes=outcomes,calls=e.calls,seed=SEED,external_actions=0,
                             body=sha256(Path(__file__).read_bytes()).hexdigest()),sort_keys=True,indent=1))
