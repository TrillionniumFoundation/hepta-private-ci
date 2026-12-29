"""Run the real HTE5 owner in two processes. Recheck the deterministic typed snapshots offline."""
from fractions import Fraction
from pathlib import Path
import hashlib,json,runpy,struct,sys
P=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def require(ok,msg):
    if not ok:raise ValueError(msg)
def json_out(x):return json.dumps(x,sort_keys=True,indent=2)
MS=["relaxation","temporal_trace_anchored","rate_reader","vectors396","cold_owner"]
EXTRA=["owner396.hrq","owner396.pin","vectors396.bin"]
SNAP=6973
WIDTH=256
U=1<<48
S=1<<102
Q=1<<24
TIMES=(10,20,39,65)
PLAN="3b2c0481a6011653920a600b688e0a63b454da9edcd612b7626acc31881364ba"
KEY="cold_owner::process_handoff"
def projected(files):
    module={k+".rs":files[k+".rs"] for k in MS}
    require(sha(module["relaxation.rs"])=="689e9392f7453bda51fa0a21ae8c5fd8fcb4f1e16cf37a6c5752fef471696dbd","source number kernel")
    module["relaxation.rs"]=module["relaxation.rs"].partition(b"fn main() {")[0]
    module["vectors396.bin"]=files["vectors396.bin"]
    return module
def append(lib):
    return lib+b"".join(("\n"+("#[cfg(test)]\n" if k in MS[-2:] else "pub ")+"mod "+k+";\n").encode() for k in MS)
def get_rates(files):
    wire,pin=files["owner396.hrq"],files["owner396.pin"]
    require(len(wire)==896 and sha(wire)=="a79d765d46891fc19343e32dac066b0bd7c93021f1d016635174d827deaefb34","P394 file")
    require(pin.hex()=="362abf574fac1dec50fc4ccc69f90de01658b2051dcc88cc43135065d6215c73" and wire[110:142]==pin,"P394 independent identity")
    tape=files["vectors396.bin"]
    require(sha(tape)=="07d3a75a9aafcefbdfb5ebdb35c27a10d181ac668e38b834f5fe777384145f71","P396 vectors")
    matches=[]
    counts=[0]*6
    total=0
    while tape:
        length,n,key=struct.unpack_from(">HH32s",tape)
        data=tape[36:36+length]
        raw=tape[36+length:36+length+16*n]
        require(len(raw)==16*n and n==1+data[5] and data[110:142]==key,"wire")
        identity=b"hepta.cell.anchored-trace.hte5.q102.q102.q48.config.v1"+data[6:110]+n.to_bytes(8,"big")+raw
        require(sha(identity)==key.hex(),"expanded configuration")
        if data==wire:matches.append(raw)
        counts[data[4]]+=1
        total+=n
        tape=tape[36+length+16*n:]
    require(total==15838 and counts==[25,3,25,25,25,25] and len(matches)==1,"exact vector coverage")
    raw=matches[0]
    require(sha(raw)=="a468ce5cc26e46946b5e2b0d6b128280ae53c1a35112f781b0db8f275ee4001c","expanded 256")
    return [int.from_bytes(raw[k:k+16],"big") for k in range(0,len(raw),16)]
def advance(anchor,drive,rate,dt):
    prod=rate*dt
    if prod>64*S:return drive*U
    shift=next(k for k in range(9) if 4*prod <= S<<k)
    x=round(Fraction(prod,1<<shift))
    c=S
    for j in range(20,0,-1):c=S-round(Fraction(c*x,j*S))
    for _ in range(shift):c=round(Fraction(c*c,S))
    return drive*U+round(Fraction((anchor-drive*U)*c,S))
def ticks(files):
    rates=get_rates(files)
    start=[0]*WIDTH
    active=[0]*WIDTH
    since=[TIMES[0]]*WIDTH
    state=[0]*WIDTH
    result=[]
    for i,now in enumerate(TIMES):
        drives=[Q if j<28 else 0 for j in range(WIDTH)]
        drives[1]=Q//2
        drives[4]=0
        if i:
            for j in range(40,155):drives[j]=(-1 if (j%2+(i==3 and j%5==0))%2 else 1)*Q
        rows=bytearray()
        for j,val in enumerate(drives):
            if i==0:start[j]=val*U
            elif active[j]!=val:
                start[j]=state[j]
                since[j]=TIMES[i-1]
            active[j]=val
            state[j]=advance(start[j],val,rates[j],now-since[j])
            rows+=start[j].to_bytes(10,"big",signed=True)+struct.pack(">Qii",since[j],val,val)
        display=[round(Fraction(v,U)) for v in state]
        buried=sum(1 for x,y in zip(state,display) if x and not y)
        if i:require(buried>0 and max(display[40:151])>0 and not any(state[151:]),"covered transitions")
        trace=b"".join(v.to_bytes(16,"big",signed=True) for v in state)
        signal=struct.pack(">256q",*display)
        result.append(dict(sequence=i+1,micros=now,rows=sha(rows),hidden=sha(trace),visible=sha(signal),
                           hidden_only=buried,visible_nonzero=sum(v!=0 for v in display)))
    return result
def load():
    raw=(P/"cold_plan.json").read_bytes()
    require(sha(raw)==PLAN,"P398 registration")
    conf=json.loads(raw)
    files={k:(P/k).read_bytes() for k in [m+".rs" for m in MS]+EXTRA}
    require({k:sha(v) for k,v in files.items()}==conf["files"],"all input pins")
    module=projected(files)
    require({k:sha(v) for k,v in module.items()}==conf["installed"],"numerical prefix and source bytes")
    require(ticks(files)==conf["ticks"],"independent reference")
    require(sha((P/"upstream389.py").read_bytes())=="676c31b3894fe6cb96aa8ca05f8958a01a216149a96f48a68918bfd81570be42","native launcher")
    u=runpy.run_path(str(P/"upstream389.py"))
    require(conf["base"]==u["plan"]["compiled_source"],"P389 projection")
    return conf,files,module,u
def stamp(data):
    return dict(bytes=len(data),sha256=sha(data))
def files_at(root):
    return {p.relative_to(root).as_posix():p.read_bytes() for p in root.rglob("*") if p.is_file()}
def frames(data,prefix,conf,pin,n):
    result=[]
    prev=bytes(32)
    for i,ref in enumerate(conf["ticks"][:n]):
        raw=data[prefix+"-"+str(i)]
        snap=raw[:SNAP]
        hidden=raw[SNAP:SNAP+4096]
        signal=raw[SNAP+4096:]
        require(len(signal)==2048 and snap[:5]==b"HTE5\x01" and snap[5:37]==pin and snap[69:101]==prev,"cold checkpoint")
        require(struct.unpack(">QQQ",snap[261:285])==(i+1,TIMES[i],WIDTH),"schedule")
        require(sha(snap[:-32])==snap[-32:].hex(),"checkpoint identity")
        prev=snap[-32:]
        detail=dict(rows=sha(snap[285:-32]),hidden=sha(hidden),visible=sha(signal))
        require(all(ref[k]==v for k,v in detail.items()),"anchored exact numerical reference")
        result.append(dict(sequence=i+1,micros=TIMES[i],checkpoint=sha(snap),
                           checkpoint_id=prev.hex(),**detail))
    return result
def held(files):
    return {k:stamp(v) for k,v in files.items()}
def stage(data,dirs):
    require(set(data)==set(dirs),"temporary file inventory")
def handoff(state,image,root,conf,files,u):
    import re,subprocess,time
    d=u["d"]
    temp=Path("/tmp/owner398")
    temp.mkdir()
    pair={k:files[k] for k in EXTRA[:2]}
    for k,v in pair.items():(temp/k).write_bytes(v)
    def run(label):
        t=time.monotonic_ns()
        r=subprocess.run([str(image),"--exact","--test-threads=1","--format","pretty",KEY],
                         cwd=root,capture_output=True,timeout=30)
        row=state[label]=dict(rc=r.returncode,elapsed_ns=time.monotonic_ns()-t,stdout_sha=sha(r.stdout),
                              stdout_bytes=len(r.stdout),stderr_sha=sha(r.stderr),stderr_bytes=len(r.stderr))
        if r.returncode:
            row["sites"]=re.findall(r"(?:^|/)([a-z0-9_]+\.rs:[0-9]+:[0-9]+)",r.stdout.decode(errors="replace"))
            raise ValueError("cold owner "+label)
        row["passed"]=d["passed"](r.stdout,[KEY],conf["registered"]-1)
        row["stdout"]=r.stdout.decode()
        require(sha(image.read_bytes())==state[u["B"]]["image"][1],"same binary")
        require({k:(temp/k).read_bytes() for k in pair}==pair,"independent frozen inputs")
    run("writer")
    pin=pair["owner396.pin"]
    journal={"journal","witness"}
    lookup={"query-0","query-1"}
    baseline=files_at(temp/"control")
    partial=files_at(temp/"stopped")
    stage(baseline,journal|{"state-"+str(i) for i in range(4)})
    stage(partial,journal|lookup)
    require(all(len(partial[k])==72 for k in lookup),"two history keys")
    state["prefix"]=held(partial)
    state["control_files"]=held({k:baseline[k] for k in journal})
    state["control"]=frames(baseline,"state",conf,pin,4)
    for name in baseline:(temp/"control"/name).unlink()
    (temp/"control").rmdir()
    require(set(p.name for p in temp.iterdir())=={"stopped",*pair},"control absent at handoff")
    require(files_at(temp/"stopped")==partial,"unchanged prefix")
    run("reader")
    final=files_at(temp/"stopped")
    stage(final,journal|lookup|{"cold-0","cold-1"}|{"after-"+str(i) for i in range(4)})
    state["resumed_files"]=held({k:final[k] for k in journal})
    state["cold"]=frames(final,"cold",conf,pin,2)
    state["resumed"]=frames(final,"after",conf,pin,4)
    require(all(final[k]==partial[k] for k in lookup),"same history queries")
    require(all(final[k]==baseline[k] for k in journal),"control journal and witness")
    for i in range(4):
        expected=baseline["state-"+str(i)]
        require(final["after-"+str(i)]==expected,"post-append trace")
        if i<2:require(final["cold-"+str(i)]==expected,"pre-append trace")
def execute():
    conf,files,module,u=load()
    d,e,B=u["d"],u["e"],u["B"]
    def inner(state,params):
        ws,deps=u["setup"](state,params)
        root=ws/B
        src=root/"src"
        lib=src/"lib.rs"
        for k,b in module.items():
            path=src/k
            require(not path.exists(),"new source")
            path.write_bytes(b)
        lib.write_bytes(append(lib.read_bytes()))
        state.update(compiled_source=d["tree"](src),lib_blob=d["gitid"]("blob",lib.read_bytes()),cold_plan=PLAN,
                     installed={k:sha((src/k).read_bytes()) for k in module})
        require(state["compiled_source"]==conf["tree"] and state["lib_blob"]==conf["lib"],"extended projection")
        image=d["build"](state,ws,B,deps)
        require(state[B]["inputs"]==120,"114 upstream + 5 modules + 1 vector tape")
        raw=d["run"](state,"listing",[str(image),"--list","--format","terse"],12,root)
        keys=u["labels"](raw)
        state["listing"]["count"]=len(keys)
        require(sha(raw)==conf["registration"] and len(keys)==352,"full libtest list")
        u["check_names"](keys-set(sum(conf["inserted"].values(),[])),u["plan"]["labels"]["current"])
        ignored=d["run"](state,"ignored",[str(image),"--list","--ignored","--format","terse"],12,root)
        require(not ignored,"no ignored tests")
        state["groups"]={}
        for label in ["rate_reader","vectors396"]:
            u["single"](state,root,image,label,conf["inserted"][label],len(keys))
        require(all(x["complete"] for x in state["groups"].values()),"reader regressions")
        handoff(state,image,root,conf,files,u)
        state["complete"]=True
    e["main"](inner,"cold398.py",u["SUPPORT"]+["cold398.py","cold_plan.json"]+list(files))
def verify(path):
    conf,files,module,u=load()
    s=u["audit"](path,"cold398.py")
    d,B=u["d"],u["B"]
    require(s["cold_plan"]==PLAN and s["installed"]==conf["installed"],"materialized code")
    require(s["compiled_source"]==conf["tree"] and s["lib_blob"]==conf["lib"],"experiment version")
    require(s[B]["inputs"]==120,"compiled files")
    l=s["listing"]
    require(l["count"]==352 and l["stdout_sha"]==conf["registration"] and l["stdout_bytes"]==conf["listing_bytes"],"keys")
    hits=u["recount"](s,{k:conf["inserted"][k] for k in ("rate_reader","vectors396")},352)
    for role in ["writer","reader"]:
        row=s[role]
        raw=row["stdout"].encode()
        require(row["rc"]==0 and row["elapsed_ns"]>0 and len(raw)==row["stdout_bytes"] and sha(raw)==row["stdout_sha"],"phase")
        require(row["passed"]==d["passed"](raw,[KEY],351),"one handoff")
    require(s["control"]==s["resumed"] and s["cold"]==s["control"][:2] and len(s["control"])==4,"state continuity")
    require(s["control_files"]==s["resumed_files"] and set(s["control_files"])=={"journal","witness"},"storage identity")
    require(set(s["prefix"])=={"query-0","query-1","journal","witness"},"only prefix and queries")
    for k in ["query-0","query-1"]:require(s["prefix"][k]["bytes"]==72,"lookup data")
    require(0<s["prefix"]["journal"]["bytes"]<s["resumed_files"]["journal"]["bytes"],"appended records")
    for frame,ref in zip(s["control"],conf["ticks"]):
        require(all(frame[k]==ref[k] for k in ["sequence","micros","rows","hidden","visible"]),"256 coordinates")
    require(len({frame["checkpoint_id"] for frame in s["control"]})==4,"four distinct states")
    return dict(commit=s["upstream"],upstream_tree=conf["base"],compiled_tree=s["compiled_source"],
                registered=l["count"],passed={**hits,"cold_owner":1},distinct_passes=sum(hits.values())+1,
                handoff_processes=2,remaining_unselected=348,image=s[B]["image"],inputs=[s[d["A"]]["inputs"],s[B]["inputs"]],
                vectors=128,vector_coordinates=15838,owner_width=WIDTH,hrq_bytes=896,pin_bytes=32,lookup_bytes=144,
                checkpoint_bytes=SNAP,observation_bytes=WIDTH*24,checkpoint_hrq_pin=SNAP+896+32,
                prefix=s["prefix"],identical_control_and_resumed=s["control_files"],
                checkpoint_identities=[r["checkpoint_id"] for r in s["control"]],
                hidden_only=[x["hidden_only"] for x in conf["ticks"]],
                visible_nonzero=[x["visible_nonzero"] for x in conf["ticks"]],
                frames_before_append=2,frames_after_append=4,distinct_frames=4,receipt=sha(path.read_bytes()),plan=PLAN)
if __name__=="__main__":
    if sys.argv[1:2]==["--verify"]:print(json_out(verify(Path(sys.argv[2]))))
    else:execute()
