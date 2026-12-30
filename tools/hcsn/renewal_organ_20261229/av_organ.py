"""Private Qt exercise. Each child gets a fresh mapping, at most one incorrect bit, then no feedback."""
from pathlib import Path
from collections import Counter
from hashlib import sha256
from random import Random
import subprocess,sys,json,os,tempfile
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import pixel_cycle_app as a
import av_probe as av
import av_packet as p
from bijection import Learner

b=av.b
check=b.require
SEED=947206901
LANG=(
 ('if_selected(play,seq(play,pause),reverse(seq(stop,play)))',
  '若选中（播放，依次（播放，暂停），逆序（依次（停止，播放）））'),
 ('seq(repeat(2,stop),if_selected(pause,play,pause))',
  '依次（重复（二，停止），若选中（暂停，播放，暂停））'),
 ('reverse(seq(if_selected(stop,play,stop),repeat(2,pause)))',
  '逆序（依次（若选中（停止，播放，停止），重复（二，暂停）））'))


def reference(j,cue):
    # Independent, zero-based index oracle. Only for evaluation after planning.
    if j==0:
        return [0,1] if cue==1 else [0,2]
    if j==1:
        return [2,2,0 if cue==2 else 1]
    return [1,1,0 if cue==3 else 2]


def acquire(child,e,bank,panel,truth,flip,g,noise,results):
    learner=Learner(lies=1)
    trial=0
    while (q:=learner.next_query()) is not None:
        key,icon=q
        trial+=1
        # Probe the physical meaning through an isolated local click.
        audio=av.audio(noise,[key])
        sensed=b.tones.analyze(audio,bank,e)
        check(sensed["accepted"] and sensed["events"][0][0]==key,"probe audio")
        panel.trial=-100*(child+1)-trial
        panel.arrange(a.layout(g,panel.theme))
        panel.select(g.randint(1,7),"cue")
        cue,board=a.model.scan(e,panel.image(),True)
        check(cue>0 and len(board)==7,"probe vision")
        actual=av.execute(panel,(icon+1,board[icon+1],None),panel.trial,"feedback")
        check(actual==icon+1,"untrusted feedback control")
        success=(truth[key]==actual)
        if trial==flip:
            success=not success
            results["injected_flips"]+=1
        learner.observe(success)
        if trial==6:
            cold=Learner.restore(json.loads(json.dumps(learner.snapshot())))
            check(cold.hia_rows()==learner.hia_rows() and cold.next_query()==learner.next_query(),"cold")
            learner=cold
            results["resumes"]+=1
    results["feedback_bits"]+=trial
    results["max_feedback_bits"]=max(results["max_feedback_bits"],trial)
    check(trial<=28 and len(learner.edits)==7 and learner.candidate_count()==1,"edit")
    w=learner.hia_rows()
    check(all(b.projection(e,w,u)==truth[u] for u in range(7)),"native learned mapping")
    results["certified_assignments"]+=7
    return w,trial


def process(kit,frames):
    text=json.dumps(frames,separators=(',',':'))
    completed=subprocess.run([sys.executable,"-I","-B",str(ROOT/'av_relay.py'),str(kit.resolve())],
                             input=text,text=True,capture_output=True,timeout=600)
    if completed.returncode:
        raise RuntimeError(completed.stderr[-550:])
    return json.loads(completed.stdout)


def run(kit):
    app=a.QApplication(["offline"])
    check(app.platformName()=="offscreen","application")
    e=a.h.CarryNative()
    bank=b.tones.Weights()
    conn=a.sqlite3.connect(":memory:")
    a.configure_db(conn)
    results=Counter()
    noise=av.np.random.default_rng(SEED)
    records=[]
    frames=[]
    logs=[]
    # The reverse permutation is a predeclared worst-case witness.
    for child in range(18):
        g=Random(SEED+child)
        truth=list(range(7,0,-1)) if child<3 else g.sample(range(1,8),7)
        flip=(0,7,27)[child] if child<3 else (0,1,6)[child%3]
        panel=a.Panel(child%2,212,conn)
        w,trial=acquire(child,e,bank,panel,truth,flip,g,noise,results)
        panel.close()
        logs.append(dict(child=child,feedback=trial,flip=flip,pin=b.pin(w)))
        q=a.Panel(1-child%2,(33,103,269)[child%3],conn)
        for start in range(7):
            keys=(start,(start+2)%7,(start+5)%7)
            sound=av.audio(noise,keys)
            for lang in (0,1):
                box=a.layout(g,q.theme)
                cue=1+(start+child)%3
                q.arrange(box)
                q.select(cue,"cue")
                program=(2*child+start)%3
                image=q.image()
                words=LANG[program][lang]
                idx=len(frames)+1
                frame=p.encode(e,bank,w,child,idx,sound,image,words)
                frames.append(frame)
                want=[truth[keys[j]] for j in reference(program,cue)]
                records.append((child,q.theme,(33,103,269)[child%3],box,cue,want,lang))
        q.close()
    passed=process(kit,frames)
    check(passed["out"]==frames,"relay")
    trace=sha256()
    for i,(row,info) in enumerate(zip(passed["out"],records,strict=True),1):
        child,style,hue,box,cue,want,lang=info
        plan=p.read(e,row,child,i)
        check(plan==p.read(e,frames[i-1],child,i),"bypass")
        board=a.Panel(style,hue,conn)
        board.arrange(box)
        board.select(cue,"cue")
        observed=p.dispatch(board,plan,i)
        results["tasks"]+=1
        results["actual_clicks"]+=len(observed)
        results["exact"]+=int(want==observed)
        results[("en","zh")[lang]]+=int(want==observed)
        trace.update(bytes(observed)+b'\0')
        if i%7==1:
            # Preserve appearance, rotate callback identities. Reject before the first click.
            old=board.image()
            for j,geom in box.items():
                other=j%7+1
                board.keys[other].setGeometry(*geom)
                board.keys[other].face=j
                board.keys[other].update()
            board.select(cue%7+1,'cue')
            check(av.np.array_equal(old,board.image()),"same pixels")
            check(p.dispatch(board,plan,10000+i)==[],"binding change")
            results["binding_rejections"]+=1
        board.close()
        damaged=list(row)
        damaged[i%56]^=1<<(i%5)
        for t,c,s in ((damaged,child,i),(row,child+1,i),(row,child,i+1)):
            try:
                p.read(e,t,c,s)
            except ValueError:
                results["rejected_variants"]+=1
            else:
                raise AssertionError("accepted mutation")
        # An in-domain alternate assignment has a fresh checksum and is not an error-detection case.
        v=p.unframe(row)
        v[2:9]=[1+j%7 for j in v[2:9]]
        alt=p.read(e,p.frame(v),child,i)
        if all(u[0]!=v[0] for u,v in zip(plan,alt,strict=True)):
            results["alternate_map_changed_every_position"]+=1
    check(results["tasks"]==252 and results["binding_rejections"]==36 and
          results["rejected_variants"]==756,"counts")
    conn.close()
    return dict(seed=SEED,feedback_model="at most one incorrect local bit per child",
            metrics=results,carrier=passed["report"],trajectory=trace.hexdigest(),episodes=logs,
            backend=e.backend,local_calls=e.calls,external_service_calls=0,gpu_training=False,
            source={f:sha256((ROOT/f).read_bytes()).hexdigest() for f in
             ('av_organ.py','av_packet.py','av_relay.py','av_probe.py','av_bind.py',
              'icon_program.py','icon_program_exact.py','bijection.py','role_dot.c','role_fast.py')})


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d:
        os.environ["XDG_RUNTIME_DIR"]=d
        print(json.dumps(run(Path(sys.argv[1])),indent=2,sort_keys=True))
