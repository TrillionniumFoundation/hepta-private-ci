"""One in-memory cargo-free rustc libtest run. No network, target writes, or source edits."""
from pathlib import Path
import gzip,json,os,re,shlex,shutil,subprocess,sys,time
HERE=Path(__file__).resolve().parent
PRE=(HERE/"pre.py").read_bytes()
scope={"__name__":"selector"}
exec(PRE,scope)
require,sha,tree,inspect,paths,gitid=(scope[k] for k in ("require","sha","tree","inspect","paths","gitid"))
PLAN=(HERE/"plan.json").read_bytes()
require(sha(PLAN)=="6d4e2d0f82106c2173178be3ff0b5c3d894cd149f461ac05f6d54bdc9df9fd28","plan")
plan=json.loads(PLAN)
A="hepta-infer-core"
B="hepta-neuron"
BASE=[
"cell_journal::tests::kernel_compat::default_sparse_owner_preserves_frozen_journal_bytes",
"cell_journal::tests::kernel_compat::original_sparse_journal_recovers_without_model_dispatch",
"cell_journal::tests::temporal::role_bound_trace_retains_the_real_typed_checkpoint_across_reopen",
"cell_journal::tests::temporal::typed_trace_cold_reopen_replays_without_model_and_next_encoder_consumes_state",
"cell_journal::tests::temporal::mixed::mixed_reopen_preserves_both_trace_histories_and_all_five_sparse_outputs",
"temporal_trace::tests::elapsed_time_changes_retention_and_extreme_intervals_stay_bounded",
"temporal_trace::tests::temporal_steps_match_native_hia_at_clock_and_rounding_boundaries"]
V2="temporal_trace_v2"
EXT={V2:("193278fd1984edc1bfbc0a5577671e9a06748f92a5c6abe397d6b198638aafe8",
    ["restored_vector_continues_exactly","both_rules_preserve_hidden_state","full_width_clock_and_drive_limits"])}
PACKED="temporal_trace_packed"
EXT[PACKED]=(None,["full_width_owner_decisions","lossless_transfer_keeps_source","new_journal_reopens_without_model"])
MODES={"base":[],"--v2":[V2],"--packed":[V2,PACKED]}
def pin_packed(digest):
    require(re.fullmatch("[0-9a-f]{64}",digest),"supply SHA256 of reviewed packed extension")
    EXT[PACKED]=(digest,EXT[PACKED][1])
def tests(ext):return [m+"::tests::"+s for m in ext for s in EXT[m][1]]
def check_listing(raw,extra,selected):
    lines=raw.decode().splitlines()
    require(all(k.endswith(": test") for k in lines),"libtest kinds")
    names={k[:-6] for k in lines}
    require(len(lines)==len(names) and set(selected+extra)<=names,"unique selected keys")
    original=sorted(names-set(extra))
    digest=sha("".join(k+": test\n" for k in original).encode())
    require(len(original)==plan["tests"] and digest==plan["listing"],"match all 329 upstream keys")
    return digest
def passed(raw,selected,other):
    names=re.findall(r"(?m)^test (\S+) \.\.\. ok$",raw.decode())
    expected=f"test result: ok. {len(selected)} passed; 0 failed; 0 ignored; 0 measured; {other} filtered out;"
    require(sorted(names)==sorted(selected) and expected in raw.decode(),"exact positive tests")
    return names
def overlay(base,ws,ext,out):
    data=gzip.decompress((HERE/"payload.gz").read_bytes())
    require(sha(data)==plan["payload_sha"],"payload")
    files=json.loads(data)
    require(len(files)==plan["delta_files"],"delta count")
    for c in [A,B]:
        require(tree(base/c/"src")==plan["before"][c],"original src")
        shutil.copytree(base/c/"src",ws/c/"src",copy_function=shutil.copy)
        toml=(base/c/"Cargo.toml").read_bytes()
        require(gitid("blob",toml)==plan["manifests"][c],"package manifest")
        (ws/c/"Cargo.toml").write_bytes(toml)
    (ws/A/"src/fixture.rs").unlink()
    for p,s in files.items():
        f=ws/p
        require(f.parent in (ws/A/"src",ws/B/"src") and f.suffix==".rs","source namespace")
        f.write_bytes(s.encode())
    out["after"]={c:tree(ws/c/"src") for c in [A,B]}
    require(out["after"]==plan["after"],"rebuilt package trees")
    out["extra"]={}
    for name in ext:
        path=ws/B/"src"/(name+".rs")
        extra=(HERE/path.name).read_bytes()
        require(sha(extra)==EXT[name][0] and not path.exists(),"extension identity")
        path.write_bytes(extra)
        with (path.parent/"lib.rs").open("ab") as lib:lib.write(("\npub mod "+name+";\n").encode())
        out["extra"][name]=sha(extra)
    out["compiled_source"]=tree(ws/B/"src")
    out["lib_blob"]=gitid("blob",(ws/B/"src/lib.rs").read_bytes())
def run(state,label,cmd,wall,cwd):
    start=time.monotonic_ns()
    try:
        proc=subprocess.run(cmd,capture_output=True,timeout=wall,cwd=cwd)
        rc,stdout,err=proc.returncode,proc.stdout,proc.stderr
    except subprocess.TimeoutExpired as exc:rc,stdout,err=None,exc.stdout or b"",exc.stderr or b""
    row=state[label]=dict(elapsed_ns=time.monotonic_ns()-start,rc=rc,limit_s=wall,stdout_sha=sha(stdout),stderr_sha=sha(err),stdout_bytes=len(stdout),stderr_bytes=len(err))
    if rc!=0:
        row["rust"]=[]
        for line in err.splitlines():
            try:msg=json.loads(line)
            except ValueError:continue
            if msg.get("level")!="error":continue
            primary=[s for s in msg["spans"] if s["is_primary"]]
            item={"code":(msg.get("code") or {}).get("code"),"at":[[Path(x["file_name"]).name,x["line_start"],x["column_start"]] for x in primary]}
            row["rust"].append(item)
        row["markers"]=[t for t in ["linker","not found","No such file","permission denied","can't find crate","couldn't read","unresolved import","mismatched types","error writing","failed to run"] if t.encode() in err]
        row["passed"]=re.findall(r"(?m)^test (\S+) \.\.\. ok$",stdout.decode(errors="replace"))
        raise ValueError(label+" failed")
    return stdout
def build(state,ws,c,extern):
    name="codex_"+c.replace("-","_")
    os.environ.update(CARGO_CRATE_NAME=name,CARGO_PKG_NAME=name.replace("_","-"),CARGO_MANIFEST_DIR=str(ws/c),CARGO_PKG_VERSION="0.0.0")
    output=ws/("lib"+name+".rlib" if c==A else "neuron")
    dep=ws/(name+".d")
    cmd=["/tool/bin/rustc","--edition=2024","--error-format=json","--crate-name",name,"--crate-type=rlib" if c==A else "--test",
         "-C","debuginfo=0","-C","codegen-units=16","-C","linker=/usr/bin/gcc","-L","dependency=/deps",
         "--emit","link,dep-info="+str(dep),"-o",str(output)]
    for k,v in sorted(extern.items()):cmd.extend(["--extern",k+"="+str(v)])
    cmd.append(str(ws/c/"src/lib.rs"))
    run(state,c,cmd,45 if c==A else 100,ws/c)
    row=state[c]
    row.update(image=[output.stat().st_size,sha(output.read_bytes())],argv_sha=sha(b"\0".join(x.encode() for x in cmd)))
    entries=shlex.split(dep.read_text().splitlines()[0].split(": ",1)[1])
    files=[(ws/c/f).resolve(strict=True) for f in entries]
    require(len(files)==len(set(files)) and all(f.is_relative_to(ws/c/"src") for f in files),"project input paths")
    row["inputs"]=len(files)
    row["inputs_sha"]=sha("".join(str(f.relative_to(ws))+"\0"+sha(f.read_bytes())+"\n" for f in sorted(files)).encode())
    return output
def inner(state,params):
    ext=MODES[params["mode"]]
    if PACKED in ext:pin_packed(params["packed"])
    extra=tests(ext)
    selected=BASE if not ext else tests(ext[-1:])
    cpus=os.sched_getaffinity(0)
    avail=next(int(l.split()[1]) for l in Path("/proc/meminfo").read_text().splitlines() if l.startswith("MemAvailable:"))
    load=os.getloadavg()[0]
    free=shutil.disk_usage("/tmp").free
    state.update(mode=params["mode"],available_kib=avail,tmp_free=free,cpu=len(cpus),load=load,selected=selected)
    require(load<1.15*len(cpus) and avail>16*1024**2 and free>=1024**3,"resource limits")
    os.sched_setaffinity(0,{max(cpus)})
    state.update(jobs=len(os.sched_getaffinity(0)),nice=os.nice(0))
    require(state["jobs"]==1 and state["nice"]>=15,"one low-priority cpu")
    state["version"]=subprocess.check_output(["/tool/bin/rustc","--version"],timeout=5,text=True).strip()
    require(state["version"]=="rustc 1.96.0 (ac68faa20 2026-05-25)","toolchain")
    ws=Path("/tmp/ws")
    ws.mkdir()
    overlay(Path("/orig"),ws,ext,state)
    deps={}
    for k,(file,h,_) in params["artifacts"].items():
        f=Path("/deps")/file
        require(sha(f.read_bytes())==h,"dependency artifact")
        deps[k]=f
    require(set(deps)=={"codex_hepta_types","pretty_assertions","serde","serde_json"},"dependencies")
    infer=build(state,ws,A,{k:v for k,v in deps.items() if k!="pretty_assertions"})
    test=build(state,ws,B,dict(deps,codex_hepta_infer_core=infer))
    all_keys=run(state,"listing",[str(test),"--list","--format","terse"],12,ws/B)
    state["listing"]["count"]=len(all_keys.splitlines())
    state["listing"]["baseline"]=check_listing(all_keys,extra,selected)
    ignored=run(state,"ignored",[str(test),"--list","--ignored","--format","terse"],12,ws/B)
    require(not ignored.strip(),"expected no ignored tests")
    raw=run(state,"test",[str(test),"--exact","--format","pretty","--test-threads=1",*selected],25,ws/B)
    state["test"]["passed"]=passed(raw,selected,len(all_keys.splitlines())-len(selected))
    state["test"]["stdout"]=raw.decode()
    require(sha(test.read_bytes())==state[B]["image"][1],"unchanged test binary")
    state["complete"]=True
def outer(root,target,mode):
    ext=MODES[mode]
    if PACKED in ext:pin_packed(sys.argv[4])
    check=inspect(root,target)
    out=dict(complete=False,preflight=check,mode=mode,driver=sha(Path(__file__).read_bytes()),pre=sha(PRE),plan=sha(PLAN))
    if not check["ready"]:return out
    ws,dbg=paths(root,target)
    tool=Path(subprocess.check_output(["rustc","--print","sysroot"],cwd=ws,text=True,timeout=10,
          env={**os.environ,"RUSTUP_AUTO_INSTALL":"0","CARGO_NET_OFFLINE":"true"}).strip()).resolve(strict=True)
    args=["nice","-n","19","bwrap","--die-with-parent","--new-session","--unshare-net","--unshare-pid","--unshare-ipc"]
    for f in ("/usr","/lib","/lib64","/bin"):args+=["--ro-bind",f,f]
    for src,dest in [(tool,"/tool"),(dbg/"deps","/deps"),(ws/A,"/orig/"+A),(ws/B,"/orig/"+B)]:
        args+=["--ro-bind",str(src),dest]
    for n in ["driver.py","pre.py","plan.json","payload.gz"]+[v+".rs" for v in ext]:
        args+=["--ro-bind",str(HERE/n),"/support/"+n]
    args+=["--dev","/dev","--proc","/proc","--tmpfs","/tmp","--dir","/tmp/home","--chdir","/tmp","--clearenv"]
    for k,v in dict(HOME="/tmp/home",TMPDIR="/tmp",PATH="/tool/bin:/usr/bin:/bin",LANG="C.UTF-8",CARGO_NET_OFFLINE="true",RUST_MIN_STACK="8388608",RAYON_NUM_THREADS="1").items():
        args+=["--setenv",k,v]
    args+=["--","/usr/bin/python3","-ISBO","/support/driver.py","inner"]
    runplan=json.dumps(dict(mode=mode,artifacts=check["artifacts"],packed=EXT[PACKED][0])).encode()
    proc=subprocess.run(args,input=runplan,capture_output=True,timeout=230)
    out["sandbox"]={"rc":proc.returncode,"stderr_sha":sha(proc.stderr)}
    if proc.returncode==0:out.update(json.loads(proc.stdout))
    out["lock_after"]=sha((ws/"Cargo.lock").read_bytes())
    require(out["lock_after"]==check["lock"],"lock identity")
    return out
if __name__=="__main__":
    if sys.argv[1:]==["inner"]:
        state={"complete":False}
        try:inner(state,json.load(sys.stdin))
        except Exception as e:
            tb=e.__traceback__
            while tb.tb_next and tb.tb_next.tb_frame.f_code.co_filename==__file__:tb=tb.tb_next
            state.update(failure=type(e).__name__,line=tb.tb_lineno,detail=str(e) if type(e)==ValueError else None)
    else:state=outer(Path(sys.argv[1]).resolve(strict=True),Path(sys.argv[2]).resolve(strict=True),sys.argv[3] if len(sys.argv)>3 else "base")
    print(json.dumps(state,sort_keys=True))
