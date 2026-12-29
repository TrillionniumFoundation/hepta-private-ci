"""Bind a new positive table to a fresh synthetic owner. Check the independent reference offline."""
from pathlib import Path
import gzip, hashlib, json, runpy, struct, sys

P = Path(__file__).resolve().parent
KEY = "weighted433::hot_cold_weighted"
PLAN = "1f550c6a17bbd815ad6616592096c130315d00b2d6c1b7f1e5bf049a8e0c4f0c"
BUNDLE = "612d0d0f6985476ad25a048c46ab700b0ad934eb6335cb1e0af00fdc219af843"
PIN = "d613cc71f340fc81d9099f84e10f0c673bbd0b9a9956d1e082a90004b9fbde5f"
WEIGHTS = "913a9dd113e996ad8b70f6c4b0511843721608941f39218b5fc27820080a0e73"
MS = ["relaxation","temporal_trace_anchored","rate_reader","weight_reader","weighted433"]
LABELS = ("q120", "q72", "q61", "q24", "per_coordinate_q61", "per_coordinate_q24")
SNAP = 6973
TIMES = (10,20,39,65)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(ok,name):
    if not ok:
        raise ValueError(name)


def append(lib):
    return lib + b"".join(("\n" + ("#[cfg(test)]\n" if m == MS[-1] else "pub ") +
                            "mod " + m + ";\n").encode() for m in MS)


def projected(files):
    out = dict(files)
    out["relaxation.rs"] = files["relaxation.rs"].partition(b"fn main() {")[0]
    return out


def load():
    plan = (P/"plan433.json").read_bytes()
    require(sha(plan) == PLAN, "new registration")
    conf = json.loads(plan)
    require(conf["config"] == PIN and conf["bundle"] == BUNDLE and conf["weights"] == WEIGHTS, "new identities")
    files = {m+".rs":(P/(m+".rs")).read_bytes() for m in MS}
    module = projected(files)
    require({k:sha(v) for k,v in files.items()} == conf["files"], "frozen source")
    require({k:sha(v) for k,v in module.items()} == conf["installed"], "projected modules")
    require(sha((P/"upstream389.py").read_bytes())=="676c31b3894fe6cb96aa8ca05f8958a01a216149a96f48a68918bfd81570be42","launcher")
    u = runpy.run_path(str(P/"upstream389.py"))
    require(conf["base"]==u["plan"]["compiled_source"],"P389 projection")
    return conf,files,module,u


def extract(path):
    with gzip.open(path,"rb") as stream:
        b = stream.read(1067)
    require(sha(b) == BUNDLE, "P432 bundle")
    target = P/"bundle433.bin"
    if not target.exists():
        with target.open("xb") as f:
            f.write(b)
        target.chmod(0o600)
    require(target.read_bytes()==b,"private input")
    return dict(bytes=len(b),sha256=sha(b))


def frames(data,prefix,conf,pin,n):
    result = []
    prev = bytes(32)
    for i,ref in enumerate(conf["ticks"][:n]):
        raw = data[prefix+"-"+str(i)]
        snap,hidden,signal,values = raw[:SNAP],raw[SNAP:SNAP+4096],raw[SNAP+4096:SNAP+6144],raw[SNAP+6144:]
        require(len(values)==96 and snap[:5]==b"HTE5\x01" and snap[5:37]==pin, "binding and bytes")
        require(snap[37:69].hex()==WEIGHTS and snap[69:101]==prev,"weights and lineage")
        require(struct.unpack(">QQQ",snap[261:285])==(i+1,TIMES[i],256),"clock")
        require(sha(snap[:-32])==snap[-32:].hex(),"checkpoint identity")
        prev = snap[-32:]
        out = struct.unpack(">256q",signal)
        state = [int.from_bytes(hidden[j:j+16],"big",signed=True) for j in range(0,4096,16)]
        detail = dict(rows=sha(snap[285:-32]),hidden=sha(hidden),visible=sha(signal),
                      sequence=i+1,micros=TIMES[i],positive=sum(x>0 for x in out),
                      negative=sum(x<0 for x in out),hidden_only=sum(x!=0 and y==0 for x,y in zip(state,out)))
        for j,key in enumerate(LABELS):
            detail[key] = int.from_bytes(values[16*j:16*j+16],"big",signed=True)
        require(detail==ref, "reference including aggregate")
        result.append(dict(**detail,checkpoint=sha(snap),checkpoint_id=prev.hex()))
    return result

def stamp(data):
    return dict(bytes=len(data),sha256=sha(data))
def files_at(root):
    return {p.relative_to(root).as_posix():p.read_bytes() for p in root.rglob("*") if p.is_file()}
def held(files):
    return {k:stamp(v) for k,v in files.items()}
def stage(data,dirs):
    require(set(data)==set(dirs),"temporary file inventory")
def handoff(state,image,root,conf,files,u):
    import re,subprocess,time
    d=u["d"]
    temp=Path("/tmp/owner433")
    temp.mkdir()
    bundle=(P/"bundle433.bin").read_bytes()
    require(len(bundle)==1067 and sha(bundle)==BUNDLE,"bundle")
    require(bundle[110:142].hex()==PIN and bundle[70:102].hex()==WEIGHTS,"pinned weights")
    pair={"bundle433.bin":bundle,"expected.pin":bytes.fromhex(PIN)}
    state["sidecars"]=held(pair)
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
    pin=pair["expected.pin"]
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
        state.update(compiled_source=d["tree"](src),lib_blob=d["gitid"]("blob",lib.read_bytes()),weighted_plan=PLAN,
                     installed={k:sha((src/k).read_bytes()) for k in module})
        require(state["compiled_source"]==conf["tree"] and state["lib_blob"]==conf["lib"],"extended projection")
        image=d["build"](state,ws,B,deps)
        require(state[B]["inputs"]==119,"114 upstream + five modules")
        raw=d["run"](state,"listing",[str(image),"--list","--format","terse"],12,root)
        keys=u["labels"](raw)
        state["listing"]["count"]=len(keys)
        require(sha(raw)==conf["registration"] and len(keys)==351,"full libtest list")
        u["check_names"](keys-set(sum(conf["inserted"].values(),[])),u["plan"]["labels"]["current"])
        ignored=d["run"](state,"ignored",[str(image),"--list","--ignored","--format","terse"],12,root)
        require(not ignored,"no ignored tests")
        handoff(state,image,root,conf,files,u)
        state["complete"]=True
    e["main"](inner,"drive433.py",u["SUPPORT"]+["drive433.py","plan433.json","bundle433.bin"]+list(files))
def verify(path,projection):
    conf,files,module,u=load()
    s=u["audit"](path,"drive433.py")
    d,B=u["d"],u["B"]
    require(s["weighted_plan"]==PLAN and s["installed"]==conf["installed"],"materialized code")
    require(s["compiled_source"]==conf["tree"] and s["lib_blob"]==conf["lib"],"experiment version")
    require(s[B]["inputs"]==119,"compiled files")
    l=s["listing"]
    require(l["count"]==351 and l["stdout_sha"]==conf["registration"] and l["stdout_bytes"]==conf["listing_bytes"],"keys")
    ref=runpy.run_path(str(P/"reference433.py"))
    require(sha((P/"reference433.py").read_bytes())==conf["reference"],"independent reference program")
    expected=ref["ref"](projection)
    require(conf["ticks"]==expected,"independent numerical values")
    require(s["sidecars"]=={"bundle433.bin":dict(bytes=1067,sha256=BUNDLE),
                             "expected.pin":stamp(bytes.fromhex(PIN))},"reloaded inputs")
    for role in ["writer","reader"]:
        row=s[role]
        raw=row["stdout"].encode()
        require(row["rc"]==0 and row["elapsed_ns"]>0 and len(raw)==row["stdout_bytes"] and sha(raw)==row["stdout_sha"],"phase")
        require(row["passed"]==d["passed"](raw,[KEY],350),"one handoff")
    require(s["control"]==s["resumed"] and s["cold"]==s["control"][:2] and len(s["control"])==4,"state continuity")
    require(s["control_files"]==s["resumed_files"] and set(s["control_files"])=={"journal","witness"},"storage identity")
    require(set(s["prefix"])=={"query-0","query-1","journal","witness"},"only prefix and queries")
    for k in ["query-0","query-1"]:require(s["prefix"][k]["bytes"]==72,"lookup data")
    require(0<s["prefix"]["journal"]["bytes"]<s["resumed_files"]["journal"]["bytes"],"appended records")
    for frame,ref in zip(s["control"],conf["ticks"]):
        require(all(frame[k]==ref[k] for k in ref),"256 coordinates")
    require(len({frame["checkpoint_id"] for frame in s["control"]})==4,"four distinct states")
    return dict(commit=s["upstream"],source=conf["base"],compiled=conf["tree"],registered=351,
                distinct_selected=1,unselected=350,processes=2,images=s[B]["image"],
                inputs=[s[d["A"]]["inputs"],s[B]["inputs"]],configuration=PIN,weights=WEIGHTS,
                configuration_table=896,weight_table=171,config_pin=32,external_bytes=1099,
                checkpoint_bytes=6973,with_external=8072,control_calls=4,stopped_calls=2,
                reopen_calls=0,resumed_calls=2,queries_before_append=[2,1],queries_after_append=[4,3,2,1],
                observed_q61=[x["q61"] for x in s["control"]],observed_q24=[x["q24"] for x in s["control"]],
                checkpoint_ids=[x["checkpoint_id"] for x in s["control"]],
                q61_residual_using_q24_only=[x["q61"]-(x["q24"]<<37) for x in s["control"]],
                cold_handoff_B=1099+sum(row["bytes"] for row in s["prefix"].values()),
                prefix=s["prefix"],identical_control_and_resumed=s["control_files"],
                whole_control_and_sidecars_B=1099+sum(row["bytes"] for row in s["control_files"].values()),
                receipt=sha(path.read_bytes()),plan=PLAN)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--extract"]:
        print(json.dumps(extract(Path(sys.argv[2])),sort_keys=True))
    elif sys.argv[1:2] == ["--verify"]:
        source = Path(sys.argv[3]) if len(sys.argv) > 3 else P.parent/"work427/inputs427.json"
        print(json.dumps(verify(Path(sys.argv[2]),source),indent=2,sort_keys=True))
    else:
        execute()
