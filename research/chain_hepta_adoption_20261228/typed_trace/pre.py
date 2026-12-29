"""Read-only target selector. Pass the P196 root and optional P321 target directory."""
from pathlib import Path
import hashlib,json,os,shutil,sys
LOCK="7fb40fdd6a468b3fde0dd359b1740ffa945fcc8f2f5149e045102ed8cae2119a"
IMAGE="a32e746b6003613f2e307fc22a32ff1b653f508b9a9a2aa41c7977d0da891dcb"
ROOTS={"serde","serde_json","codex_hepta_types","pretty_assertions","codex_hepta_infer_core"}
def require(ok,label):
    if not ok:raise ValueError(label)
def sha(data):return hashlib.sha256(data).hexdigest()
def stamp(p):
    value=bytes.fromhex(p.with_suffix("").read_text().strip())
    require(len(value)==8,"stamp size")
    return int.from_bytes(value,"little")
def gitid(kind,b):return hashlib.sha1(kind.encode()+b" %d\0"%len(b)+b).hexdigest()
def tree(p):
    rows=[]
    for f in p.iterdir():
        require(not f.is_symlink(),"symlink in source")
        k=f.name.encode()
        if f.is_dir():m,b,s=b"40000",tree(f),b"/"
        else:m,b,s=(b"100755" if f.stat().st_mode & 0o111 else b"100644"),gitid("blob",f.read_bytes()),b""
        rows.append((k+s,m+b" "+k+b"\0"+bytes.fromhex(b)))
    return gitid("tree",b"".join(x for _,x in sorted(rows)))
def deps(p):
    j=json.loads(p.read_bytes())
    require(j["rustc"]==int("e7b4249aed1bea10",16),"rustc fingerprint")
    require(j["features"]=="[]" and j["rustflags"]==[],"features or flags")
    return {x[1]:x[-1] for x in j["deps"]}
def paths(root,target):
    dbg=target if target.name=="debug" else target/"debug"
    return root/"workspace"/"codex-rs",dbg
def inspect(root,target):
    ws,dbg=paths(root,target)
    req={"ready":False,"lock":sha((ws/"Cargo.lock").read_bytes()),"target_exists":dbg.is_dir()}
    req["sources"]={k:tree(ws/k/"src") if (ws/k/"src").is_dir() else None for k in ["hepta-neuron","hepta-infer-core"]}
    req["tools"]={k:bool(shutil.which(k)) for k in ["rustc","bwrap","gcc"]}
    if not dbg.is_dir():return req
    fp=dbg/".fingerprint"
    bins=[x for x in (dbg/"deps").glob("codex_hepta_neuron-*") if x.is_file() and x.stat().st_size==9079360 and sha(x.read_bytes())==IMAGE]
    req["matched"]=len(bins)
    if len(bins)!=1:return req
    p=fp/("codex-hepta-neuron-"+bins[0].name.split("-")[-1])/"test-lib-codex_hepta_neuron.json"
    req["fingerprint"]=p.is_file()
    if not p.is_file():return req
    req.update(old_image=IMAGE,fp_sha=sha(p.read_bytes()),key="%016x"%stamp(p),artifacts={},missing=[])
    need=deps(p)
    require(set(need)==ROOTS,"direct dependency labels")
    for k,v in sorted(need.items()):
        hits=[z for z in fp.glob("*/lib-"+k+".json") if z.with_suffix("").is_file() and z.with_suffix("").stat().st_size==16 and stamp(z)==v]
        if len(hits)!=1:req["missing"].append(k+"-fingerprint");continue
        z=hits[0]
        if k=="codex_hepta_infer_core":
            require(deps(z)=={a:need[a] for a in ("serde","serde_json","codex_hepta_types")},"common dependencies")
            req["rebuild_infer_from_source"]=True
            continue
        f=dbg/"deps"/("lib"+k+"-"+z.parent.name.split("-")[-1]+".rlib")
        if not f.is_file():req["missing"].append(k+"-rlib");continue
        req["artifacts"][k]=[f.name,sha(f.read_bytes()),"%016x"%v]
    req["ready"]=(not req["missing"] and all(req["tools"].values()) and req["lock"]==LOCK and
        req["sources"]=={"hepta-neuron":"00857ec93f9a078d943ed1cb5ec21470245c19c9","hepta-infer-core":"c007c2d1a96f88bded2adb887a0fa5671d9f33a5"})
    return req
if __name__=="__main__":
    root=Path(sys.argv[1]).resolve(strict=True)
    targets=[Path(z).resolve() for z in sys.argv[2:]] or [root/"building"/"p171-support"]
    for t in targets:
        try:print(json.dumps(inspect(root,t),sort_keys=True))
        except (OSError,ValueError,KeyError) as e:
            print(json.dumps({"ready":False,"status":type(e).__name__,"at":e.__traceback__.tb_next.tb_lineno,"detail":str(e) if type(e)==ValueError else None}))
