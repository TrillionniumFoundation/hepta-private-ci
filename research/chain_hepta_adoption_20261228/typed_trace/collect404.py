"""Re-run P398 unaltered, return only the four synthetic 317-byte outer frames."""
from pathlib import Path
import base64,hashlib,json,runpy,sys
P=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,k):
    if not ok:raise ValueError(k)
need(sha((P/"cold398.py").read_bytes())=="2a116232034a125f2eba67bd3ff4392b49804ea171d411b391fca4ab4d6274e2","original driver")
c=runpy.run_path(str(P/"cold398.py"))
conf,files,module,u=c["load"]()
d,e,B=u["d"],u["e"],u["B"]
IMAGE=[18300264,"a0c23ec291138ea3b39b676723c3643c890a73034f749b9135533c8058202667"]
FIXED={
 "control":"06ba8e35da0560bacde13721ae9a7d9e6a08e0dc61702e34251cc1b468e495fe",
 "cold":"c062424f05b2ace5cd99d0207f98e30782387445591c45ce9dac44556404457d",
 "control_files":"ff4a90021886fc6ed60cbc3704cec082df539079931f1cfa2b552e5dbc229760",
 "prefix":"fe78097b09939bed6a77bc3aba49245408276690a73f48b939b4253df8633a0a"}
def original(state):
    need(state[B]["image"]==IMAGE and state["control"]==state["resumed"] and state["control_files"]==state["resumed_files"],"P398 repeated")
    for k,expected in FIXED.items():
        need(sha(json.dumps(state[k],sort_keys=True,separators=(",",":")).encode())==expected,"original "+k)
def inner(state,params):
    ws,deps=u["setup"](state,params)
    root=ws/B
    src=root/"src"
    lib=src/"lib.rs"
    for k,b in module.items():
        dest=src/k
        need(not dest.exists(),"new module")
        dest.write_bytes(b)
    lib.write_bytes(c["append"](lib.read_bytes()))
    state.update(compiled_source=d["tree"](src),lib_blob=d["gitid"]("blob",lib.read_bytes()),cold_plan=c["PLAN"],
                 installed={k:sha((src/k).read_bytes()) for k in module})
    need(state["compiled_source"]==conf["tree"] and state["lib_blob"]==conf["lib"],"P398 projection")
    image=d["build"](state,ws,B,deps)
    need(state[B]["inputs"]==120 and state[B]["image"]==IMAGE,"same Rust image")
    raw=d["run"](state,"listing",[str(image),"--list","--format","terse"],12,root)
    keys=u["labels"](raw)
    state["listing"]["count"]=len(keys)
    need(sha(raw)==conf["registration"] and len(keys)==352,"libtest list")
    u["check_names"](keys-set(sum(conf["inserted"].values(),[])),u["plan"]["labels"]["current"])
    ignored=d["run"](state,"ignored",[str(image),"--list","--ignored","--format","terse"],12,root)
    need(not ignored,"no ignored cases")
    c["handoff"](state,image,root,conf,files,u)
    original(state)
    values=[]
    for i,item in enumerate(state["control"]):
        data=(Path("/tmp/owner398/stopped")/("after-"+str(i))).read_bytes()[:c["SNAP"]]
        need(len(data)==6973 and sha(data)==item["checkpoint"] and sha(data[285:-32])==item["rows"],"known synthetic identity")
        values.append(base64.b64encode(data[:285]+data[-32:]).decode())
    state["outer317"]=values
    state["complete"]=True
def verify(path):
    prior=P/"cold398.json"
    need(sha(prior.read_bytes())=="fc4751f56bff4778ced2cb6a8831cd0da8ef2fbc87ac2a19b68a7a93a1eb7e77","original receipt")
    c["verify"](prior)
    q=json.loads(prior.read_bytes())
    s=u["audit"](path,"collect404.py")
    original(s)
    for k in ("compiled_source","lib_blob","cold_plan","installed","control","cold","resumed","prefix","control_files","resumed_files"):
        need(s[k]==q[k],"exact P398 "+k)
    for k in ("inputs","inputs_sha","image","argv_sha"):need(s[B][k]==q[B][k],"same build")
    need(s["listing"]["count"]==352 and s["listing"]["stdout_sha"]==conf["registration"],"registry")
    for r in ("writer","reader"):
        item=s[r]
        raw=item["stdout"].encode()
        need(item["rc"]==0 and item["elapsed_ns"]>0 and len(raw)==item["stdout_bytes"] and sha(raw)==item["stdout_sha"],"execution")
        need(d["passed"](raw,[c["KEY"]],351)==item["passed"],"same key")
    outer=[base64.b64decode(b,validate=True) for b in s["outer317"]]
    need(len(outer)==4 and all(len(b)==317 and b[-32:].hex()==ref["checkpoint_id"] for b,ref in zip(outer,s["control"])),"outer identities")
    return s,outer
if __name__=="__main__":
    if sys.argv[1:2]==["--verify"]:
        r,outer=verify(Path(sys.argv[2]))
        print(c["json_out"](dict(p398_image=r[B]["image"],distinct_keys=1,new_keys=0,outer=[c["stamp"](b) for b in outer])))
    else:e["main"](inner,"collect404.py",u["SUPPORT"]+["collect404.py","cold398.py","cold_plan.json"]+list(files))
