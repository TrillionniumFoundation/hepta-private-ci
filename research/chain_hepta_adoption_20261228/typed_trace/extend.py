"""Additional isolated integration targets on the original P366 projection, no edits to driver.py."""
from pathlib import Path
import json,os,re,runpy,shlex,shutil,subprocess,sys
P=Path(__file__).resolve().parent
d=runpy.run_path(str(P/"driver.py"))
require,sha,tree,inspect,paths,gitid,run,plan,A,B=(d[k] for k in ("require","sha","tree","inspect","paths","gitid","run","plan","A","B"))
require(sha((P/"driver.py").read_bytes())=="ec0d77c5186fe7a4e270f1a6c617a4af8d6fe142c1cbdb2151cc21977c3faa37","P366 driver")
REG={
"hcsn_pen_phase":("783fb4da180b4edf500898da86efbf7a3264af6d",4,"c0186f2b92ef0340f9abebde0ae42ac3f85be79bc6d630d80d766134c8fdc59f",
 ["constant_drive_matches_independent_analytic_hit_and_reset_solution","evaluates_real_raw_traces_against_frozen_scalar_outputs"]),
"hcsn_shadow_readout":("339a4a4c95e07a7a42c2645ed3ef00539ee94097",7,"712f28eb5a174c3eee7b5c1492d41b6ea6b66364575b5e278aeb2d0b200a327e",
 ["scores_48_real_frozen_rows_against_cold_pytorch"]),
"hcsn_qvi_golden":("0a1db69be51f356d6787aaeab3dadaf9056c3155",4,"4d3d9d2b8a3a9d106ba50f4befbf71591280b1578dac18c9b3cae812edce10cc",
 ["exact_full_law_golden_parity","reset_uses_new_frame_and_age_is_full_fifo"]),
"hcsn_qvi_trained_predictions":("1b8f871eac84a8ade1ae92b2dd031d3599d22671",1,"687cb55442e1058e063fda224963857ccafd44058bfec82c5ca6381771f87821",
 ["frozen_actual_training_predictions_are_measured_after_native_export"])}
OLD_TESTS="330e5be14af30c5fd1e219c3077f6e90a24f9685"
FIXTURES="c2914a3859910feb326e32cee476d83b993daab7"
def setup(state,params):
    cpus=os.sched_getaffinity(0)
    avail=next(int(l.split()[1]) for l in Path("/proc/meminfo").read_text().splitlines() if l.startswith("MemAvailable:"))
    load=os.getloadavg()[0]
    free=shutil.disk_usage("/tmp").free
    state.update(available_kib=avail,tmp_free=free,cpu=len(cpus),load=load)
    require(load<1.15*len(cpus) and avail>16*1024**2 and free>=1024**3,"resource limits")
    os.sched_setaffinity(0,{max(cpus)})
    state.update(jobs=len(os.sched_getaffinity(0)),nice=os.nice(0))
    require(state["jobs"]==1 and state["nice"]>=15,"one low-priority cpu")
    state["version"]=subprocess.check_output(["/tool/bin/rustc","--version"],timeout=5,text=True).strip()
    require(state["version"]=="rustc 1.96.0 (ac68faa20 2026-05-25)" and "HCSN_NATIVE_RESULTS" not in os.environ,"toolchain and no export")
    ws=Path("/tmp/ws")
    ws.mkdir()
    d["overlay"](Path("/orig"),ws,[],state)
    deps={}
    for k,(file,h,_) in params["artifacts"].items():
        f=Path("/deps")/file
        require(sha(f.read_bytes())==h,"dependency artifact")
        deps[k]=f
    require(set(deps)=={"codex_hepta_types","pretty_assertions","serde","serde_json"},"dependencies")
    infer=d["build"](state,ws,A,{k:v for k,v in deps.items() if k!="pretty_assertions"})
    return ws,dict(deps,codex_hepta_infer_core=infer)
def build(state,ws,name,deps,lib=False):
    root=ws/B
    os.environ.update(CARGO_CRATE_NAME=name,CARGO_PKG_NAME="codex-hepta-neuron",CARGO_MANIFEST_DIR=str(root),CARGO_PKG_VERSION="0.0.0")
    output=ws/("lib"+name+".rlib" if lib else name)
    source=root/"src/lib.rs" if lib else root/"tests"/(name+".rs")
    dep=ws/(name+".d")
    cmd=["/tool/bin/rustc","--edition=2024","--error-format=json","--crate-name",name,"--crate-type=rlib" if lib else "--test",
         "-C","debuginfo=0","-C","codegen-units=16","-C","linker=/usr/bin/gcc","-L","dependency="+str(ws),"-L","dependency=/deps",
         "--emit","link,dep-info="+str(dep),"-o",str(output)]
    for k,f in sorted(deps.items()):cmd+=["--extern",k+"="+str(f)]
    cmd.append(str(source))
    run(state,"build",cmd,75 if lib else 35,root)
    entries=shlex.split(dep.read_text().splitlines()[0].split(": ",1)[1])
    files=[(root/f).resolve(strict=True) for f in entries]
    require(len(set(files))==len(files) and all(f.is_relative_to(root) for f in files),"dep-info inputs")
    state["build"].update(image=[output.stat().st_size,sha(output.read_bytes())],inputs=len(files),
         inputs_sha=sha("".join(str(f.relative_to(ws))+"\0"+sha(f.read_bytes())+"\n" for f in sorted(files)).encode()))
    return output
def one(row,ws,name,deps):
    source,count,keys,selected=REG[name]
    root=ws/B
    row["blob"]=gitid("blob",(root/"tests"/(name+".rs")).read_bytes())
    require(row["blob"]==source,"integration revision")
    image=build(row,ws,name,deps)
    result=run(row,"listing",[str(image),"--list","--format","terse"],10,root)
    require(sha(result)==keys and len(result.splitlines())==count,"upstream coverage")
    ignored=run(row,"ignored",[str(image),"--list","--ignored","--format","terse"],10,root)
    require(not ignored,"ignored list")
    raw=run(row,"test",[str(image),"--exact","--test-threads=1","--format","pretty","--show-output",*selected],110,root)
    row["passed"]=d["passed"](raw,selected,count-len(selected))
    lines=[s for s in raw.decode().splitlines() if s.startswith(("frozen raw rows=","held=48 ","HCSN_NATIVE_PARITY ","HCSN_TRAINED_PARITY "))]
    require(len(lines)==(2 if count==1 else 1),"expected aggregate output")
    row["aggregate"]=lines
    row["stdout"]=raw.decode()
    require(sha(image.read_bytes())==row["build"]["image"][1],"image unchanged")
    row.update(complete=True,listed=count)
def integrations(state,params):
    ws,deps=setup(state,params)
    old=Path("/orig")/B
    state.update(original_tests=tree(old/"tests"),frozen_tree=tree(old/"fixtures"))
    require(state["original_tests"]==OLD_TESTS and state["frozen_tree"]==FIXTURES,"fixture and upstream integration trees")
    shutil.copytree(old/"tests",ws/B/"tests",copy_function=shutil.copy)
    shutil.copytree(old/"fixtures",ws/B/"fixtures",copy_function=shutil.copy)
    (ws/B/"tests/hcsn_pen_phase.rs").write_bytes((P/"hcsn_pen_phase.rs").read_bytes())
    require(gitid("blob",(ws/B/"tests/hcsn_pen_phase.rs").read_bytes())==REG["hcsn_pen_phase"][0],"pen version")
    state["current_tests"]=tree(ws/B/"tests")
    state[B]={}
    lib=build(state[B],ws,"codex_hepta_neuron",{k:v for k,v in deps.items() if k!="pretty_assertions"},True)
    tests=state["targets"]={}
    for name in REG:
        row=tests[name]={"complete":False}
        try:one(row,ws,name,dict(deps,codex_hepta_neuron=lib))
        except Exception as error:failed(row,error)
    state["complete"]=all(s["complete"] for s in tests.values())
def failed(state,error):
    tb=error.__traceback__
    while tb.tb_next:tb=tb.tb_next
    state.update(failure=type(error).__name__,file=Path(tb.tb_frame.f_code.co_filename).name,line=tb.tb_lineno,detail=str(error) if type(error)==ValueError else None)
def outer(root,target,program,extras):
    pre=inspect(root,target)
    out=dict(complete=False,preflight=pre,driver=sha((P/"driver.py").read_bytes()),pre=sha(d["PRE"]),plan=sha(d["PLAN"]),launcher=sha((P/program).read_bytes()))
    if not pre["ready"]:return out
    ws,dbg=paths(root,target)
    tool=Path(subprocess.check_output(["rustc","--print","sysroot"],cwd=ws,text=True,timeout=10,env={**os.environ,"RUSTUP_AUTO_INSTALL":"0","CARGO_NET_OFFLINE":"true"}).strip()).resolve(strict=True)
    args=["nice","-n","19","bwrap","--die-with-parent","--new-session","--unshare-net","--unshare-pid","--unshare-ipc"]
    for f in ("/usr","/lib","/lib64","/bin"):args+=["--ro-bind",f,f]
    for src,dest in [(tool,"/tool"),(dbg/"deps","/deps"),(ws/A,"/orig/"+A),(ws/B,"/orig/"+B)]:
        args+=["--ro-bind",str(src),dest]
    for n in ["driver.py","pre.py","plan.json","payload.gz","extend.py"]+extras:
        args+=["--ro-bind",str(P/n),"/support/"+n]
    args+=["--dev","/dev","--proc","/proc","--tmpfs","/tmp","--dir","/tmp/home","--chdir","/tmp","--clearenv"]
    for k,v in dict(HOME="/tmp/home",TMPDIR="/tmp",PATH="/tool/bin:/usr/bin:/bin",LANG="C.UTF-8",CARGO_NET_OFFLINE="true",RUST_MIN_STACK="8388608",RAYON_NUM_THREADS="1").items():
        args+=["--setenv",k,v]
    args+=["--","/usr/bin/python3","-ISBO","/support/"+program,"inner"]
    proc=subprocess.run(args,input=json.dumps(dict(artifacts=pre["artifacts"])).encode(),capture_output=True,timeout=300)
    out["sandbox"]={"rc":proc.returncode,"stderr_sha":sha(proc.stderr)}
    if proc.returncode==0:out.update(json.loads(proc.stdout))
    out["lock_after"]=sha((ws/"Cargo.lock").read_bytes())
    require(out["lock_after"]==pre["lock"],"lock identity")
    return out
def main(inner,program,extras):
    if sys.argv[1:]==["inner"]:
        state={"complete":False}
        try:inner(state,json.load(sys.stdin))
        except Exception as error:failed(state,error)
    else:state=outer(Path(sys.argv[1]).resolve(strict=True),Path(sys.argv[2]).resolve(strict=True),program,extras)
    print(json.dumps(state,sort_keys=True))
if __name__=="__main__":main(integrations,"extend.py",["hcsn_pen_phase.rs"])
