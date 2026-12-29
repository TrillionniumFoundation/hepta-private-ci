"""P399: one external positive integration target over the unchanged P392 rlib."""
from pathlib import Path
import hashlib
import json
import re
import runpy
import subprocess
import sys
import time

P=Path(__file__).resolve().parent
SOURCE="981010125207a69ab2d57c716d283ab3facf93de00a69d536fa588cf20bd9766"
SUPPORT="990e3e6777e480b7dd065a912da58ef1a843767844fbb0ca427a913148b7f034"
MASKS={"uninterrupted":(0,8,8),"prefix":(0,3,3),"resume":(3,8,6),"read_only":(8,8,1)}
NAME="pen_owner399"
FIXTURES={
    "hcsn-pen-phase-v1.bin":(10664,"2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"),
    "hcsn-pen-phase-v1-rows.bin":(500,"284a5cc89d5de03322252d533c2d444b7a44ebc210d200e7afe23561a3507e10")
}


def sha(raw):return hashlib.sha256(raw).hexdigest()


def need(ok,label):
    if not ok:raise ValueError(label)


def run_one(record,image,root,name):
    cmd=[str(image),"--exact","--test-threads=1","--format","pretty","--show-output",name]
    start=time.monotonic_ns()
    proc=subprocess.run(cmd,cwd=root,capture_output=True,timeout=30)
    output=proc.stdout.decode(errors="replace")
    record.update(rc=proc.returncode,elapsed_ns=time.monotonic_ns()-start,stdout_bytes=len(proc.stdout),
                  stderr_bytes=len(proc.stderr),stdout_sha=sha(proc.stdout),stderr_sha=sha(proc.stderr))
    if proc.returncode:
        record["at"]=re.findall(r"pen_owner399[.]rs:(\d+:\d+)",output)
        record["markers"]=re.findall(r"\b(?:Invalid[A-Za-z]*|[A-Za-z]*Mismatch|[A-Za-z]*Exceeded|Rejected|OperationConflict|IncompatibleBundle|positive development fixture|assertion)\b",output)
        raise ValueError("incomplete phase "+name)
    record["stdout"]=output


def inner(state,params):
    ws,deps=u["setup"](state,params)
    root=ws/B
    state.update(compiled_source=state["upstream_source"],lib_blob=state["upstream_lib"],client=SOURCE)
    r["prepare"](state,Path("/orig")/B,root)
    state[B]={}
    lib=e["build"](state[B],ws,"codex_hepta_neuron",{k:v for k,v in deps.items()if k!="pretty_assertions"},True)
    need(state[B]["build"]["inputs"]==54,"production inputs")
    for filename,(size,digest) in FIXTURES.items():
        raw=(root/"fixtures"/filename).read_bytes()
        need(len(raw)==size and sha(raw)==digest,"fixture identity")
    destination=root/"tests"/(NAME+".rs")
    with destination.open("xb") as f:f.write((P/(NAME+".rs")).read_bytes())
    need(sha(destination.read_bytes())==SOURCE,"test client identity")
    target=state["external"]={}
    image=e["build"](target,ws,NAME,dict(deps,codex_hepta_neuron=lib))
    need(target["build"]["inputs"]==3,"only the integration test and two Pen artifacts")
    names=d["run"](target,"listing",[str(image),"--list","--format","terse"],10,root)
    need(names=="".join(k+": test\n"for k in sorted(MASKS)).encode(),"named modes")
    phases=target["phases"]={}
    for name in MASKS:
        phase=phases[name]={}
        run_one(phase,image,root,name)
    for file in ["journal","witness"]+["request-"+str(i)for i in range(8)]:
        a=(root/"pen399-full"/file).read_bytes()
        b=(root/"pen399-split"/file).read_bytes()
        need(a==b and len(a)>0,"equal uninterrupted and resumed store")
    target["equal_files"]=10
    need(sha(lib.read_bytes())==state[B]["build"]["image"][1],"library unchanged")
    need(sha(image.read_bytes())==target["build"]["image"][1],"client unchanged")
    need(d["tree"](root/"src")==state["compiled_source"],"production tree unchanged")
    state["complete"]=True


def trunc(n,d):
    return n//d if n>=0 else -((-n)//d)


def phase(name,record):
    start,stop,queries=MASKS[name]
    raw=record["stdout"].encode()
    need(record["rc"]==0 and record["elapsed_ns"]>0 and len(raw)==record["stdout_bytes"] and
         sha(raw)==record["stdout_sha"],"raw output")
    need(d["passed"](raw,[name],3)==[name],"single test outcome")
    lines=record["stdout"].splitlines()
    steps=[l for l in lines if l.startswith("STEP ")]
    end=[l for l in lines if l.startswith("END ")]
    need(len(steps)==stop-start and len(end)==1, "step count")
    _,begin,finish,calls,scans,journal,witness,p1,p2,tail=end[0].split()
    need((int(begin),int(finish),int(calls),int(scans))==(start,stop,stop-start,queries),"phase scope")
    need(int(journal)>0 and int(witness)>0,"journal sizes")
    return steps,dict(journal_B=int(journal),witness_B=int(witness),journal_pin=p1,witness_pin=p2,tail=tail)


def numerical(lines):
    # Independent direct numerator and truncation toward zero on signed integers.
    q=1<<24
    f=1<<37
    old=[0]*11
    previous="0"*64
    classes=[]
    lr=[]
    marks=[set() for _ in range(7)]
    for j,line in enumerate(lines):
        fields=line.split(" ",13)
        i,c,spikes=map(int,fields[1:4])
        pins=fields[4:11]
        confidence,ood=map(int,fields[11:13])
        prior,drive,hidden=json.loads("["+fields[13].replace("] [","], [")+"]")
        need(i==j and 0<=c<10 and 0<=spikes<=192 and
             all(re.fullmatch("[0-9a-f]{64}",p) for p in pins),"observed event")
        need(pins[-2]==previous and pins[-1]!="0"*64,"checkpoint chain")
        previous=pins[-1]
        for a,p in zip(marks,pins):a.add(p)
        projected=[trunc(x,f) for x in old]
        signed=[q//2 if k==c else -(q//2)for k in range(10)]
        expected=[x+trunc(z,4)for x,z in zip(signed,projected)]+[q//8]
        need(prior==projected and drive==expected,"actual feedback and Q24 drive")
        need((drive[:10]!=signed)==bool(j),"feedback changes the drive")
        next_x=[d0*f for d0 in expected] if not j else [
            trunc(37*x+1000*d0*f,1037)for x,d0 in zip(old,expected)]
        need(hidden==next_x,"independent Q61 transition")
        shown=[trunc(x,f)for x in hidden]
        error=sum(abs(x-y)for x,y in zip(shown,prior))//11
        need(confidence==1000000-error*1000000//(16*q) and
             ood==error*1000000//(8*q),"calibration calculation")
        need(shown.index(max(shown))==c and sum(x>0 for x in shown)==2,"advisory class")
        classes.append(c)
        lr.append(sum(x%f!=0 for x in hidden))
        old=next_x
    need(all(len(mark)==8 for mark in marks[2:]),"distinct per-operation digests")
    return dict(frames=len(lines),output_classes=classes,distinct_observation_pins=len(marks[0]),
        distinct_logit_pins=len(marks[1]),distinct_operations=len(marks[3]),
        changed_by_feedback=len(lines)-1,low_bit_coordinates=lr,checked_coordinates=11*len(lines),
        event_stream_sha256=sha(("".join(l+"\n"for l in lines)).encode()))


def verify(path):
    origin=(P/"native392.json").read_bytes()
    need(sha(origin)=="cc25d8307fd13f93211a1a220550794186489a5565b5eec860cd6795d9a45b21","P392 receipt")
    previous=json.loads(origin)
    state=json.loads(path.read_bytes())
    need(state["complete"] and state["client"]==SOURCE and state["sandbox"]["rc"]==0 and
         state["launcher"]==sha((P/(NAME+"b.py")).read_bytes()),"actual launcher and completion")
    for key in ("preflight","driver","pre","plan","version","after","upstream","upstream_source","upstream_files",
                "upstream_lib","upstream_plan","compiled_source","lib_blob","extra","sparse","lock_after",
                "original_tests","current_tests","frozen_tree","manifest_sha","prepared"):
        need(previous[key]==state[key],"original context "+key)
    need(not state["extra"] and state["jobs"]==1 and state["nice"]>=15,"bounded, no extensions")
    for x,y in [(previous[A],state[A]),(previous[B]["build"],state[B]["build"])]:
        need(y["rc"]==0 and all(x[k]==y[k] for k in ("inputs","inputs_sha","argv_sha","image")),
             "unchanged original binary")
    obs=state["external"]
    need(obs["build"]["rc"]==obs["listing"]["rc"]==0 and obs["equal_files"]==10,"external client")
    need(obs["listing"]["stdout_sha"]==sha("".join(k+": test\n"for k in sorted(MASKS)).encode()),"modes")
    src={"tests/"+NAME+".rs":SOURCE}
    src.update({"fixtures/"+key:digest for key,(_,digest)in FIXTURES.items()})
    inputs=sha("".join(B+"/"+k+"\0"+src[k]+"\n" for k in sorted(src)).encode())
    need(obs["build"]["inputs"]==3 and obs["build"]["inputs_sha"]==inputs,"three test inputs")
    need(set(obs["phases"])==set(MASKS),"all phases")
    results={name:phase(name,obs["phases"][name])for name in MASKS}
    full,pre,res,cold=(results[k]for k in MASKS)
    need(full[0]==pre[0]+res[0] and full[1]==res[1]==cold[1],"matched paths")
    need(pre[1]["tail"]==pre[0][-1].split()[10]==res[0][0].split()[9] and
         full[1]["tail"]==full[0][-1].split()[10],"resumed predecessor")
    need(pre[1]["journal_B"]<full[1]["journal_B"],"append")
    return dict(original_commit=state["upstream"],projected_src=state["compiled_source"],
          native_rlib=state[B]["build"]["image"],client_source=SOURCE,receipt_sha256=sha(path.read_bytes()),
          oracle=numerical(full[0]),prefix=pre[1],final=full[1],standalone_processes=4,
          calls=[8,3,5,0],historical_queries=[8,3,6,1],equal_files=10,independent_uses=0,
          authority="DENY_ALL",default_dispatch=False,calibration_and_resource_fields="synthetic")


need(sha((P/"replay392.py").read_bytes())==SUPPORT,"P392 driver")
need(sha((P/(NAME+".rs")).read_bytes())==SOURCE,"frozen integration target")
r=runpy.run_path(str(P/"replay392.py"))
u,d,e,A,B=(r[k]for k in ["u","d","e","A","B"])
if __name__=="__main__":
    if sys.argv[1:2]==["--verify"]:
        print(json.dumps(verify(Path(sys.argv[2])),indent=2,sort_keys=True))
    else:
        extras=u["SUPPORT"]+["replay392.py","fixture_ids.json","resupply.py","hcsn_pen_phase.rs","supplement",
                            NAME+"b.py",NAME+".rs"]
        e["main"](inner,NAME+"b.py",extras)
