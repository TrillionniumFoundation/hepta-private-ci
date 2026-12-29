"""Test-only addition in a private projection. Verify Rust integer references, without HIA execution."""
from pathlib import Path
import runpy,hashlib,json,sys
P=Path(__file__).resolve().parent
def sha(v):return hashlib.sha256(v).hexdigest()
def ck(x,name):
    if not x:raise ValueError(name)
PIN='1939dfeb9908db94929491d1545d71da9c6162c9c28d3dd82d735b84aa54e4f1'
ck(sha((P/'plan400.json').read_bytes())==PIN,"plan")
ck(sha((P/"upstream389.py").read_bytes())=="676c31b3894fe6cb96aa8ca05f8958a01a216149a96f48a68918bfd81570be42","upstream projector")
v=json.loads((P/'plan400.json').read_bytes())
u=runpy.run_path(str(P/'upstream389.py'))
d,e,B=u["d"],u["e"],u["B"]
extra=['numerical400.rs','states400.bin']
selected={'integer':[v["key"]]}
for f in extra:ck(sha((P/f).read_bytes())==v["extra"][f],f)
def inner(state,params):
    ws,deps=u["setup"](state,params)
    root=ws/B
    src=root/"src"
    for f in extra:
        with (src/f).open("xb")as fd:fd.write((P/f).read_bytes())
    with (src/'temporal_trace_v2.rs').open("ab")as fd:fd.write(v["tail"].encode())
    state.update(compiled_source=d["tree"](src),lib_blob=state['upstream_lib'],plan400=PIN,
                 extra={k:sha((src/k).read_bytes()) for k in v["extra"]})
    ck(state["compiled_source"]==v["tree"] and state["extra"]==v["extra"],"independent projection")
    img=d["build"](state,ws,B,deps)
    ck(state[B]["inputs"]==116,"compiler inputs")
    raw=d["run"](state,"listing",[str(img),"--list","--format","terse"],12,root)
    keys=u["labels"](raw)
    state["listing"]["count"]=len(keys)
    ck(len(keys)==345 and sha(raw)==v["listing"],"new key")
    u["check_names"](keys-{v["key"]},u["plan"]["labels"]["current"])
    ignored=d["run"](state,"ignored",[str(img),"--list","--ignored","--format","terse"],12,root)
    ck(not ignored,'not ignored')
    state["groups"]={}
    u["single"](state,root,img,"integer",selected["integer"],len(keys))
    state['complete']=state["groups"]["integer"]["complete"]
def verify(path):
    r=u['audit'](path,'numeric400.py')
    ck(r['compiled_source']==v["tree"] and r['extra']==v["extra"] and r['plan400']==PIN and r[B]["inputs"]==116,'build')
    ck(r["upstream_source"]==v["upstream"] and r["upstream_lib"]==r["lib_blob"],"fixed projection")
    s=r["listing"]
    ck(s['stdout_sha']==v['listing'] and s['count']==345 and s['stdout_bytes']==v['bytes'],'listing')
    ck(u["recount"](r,selected,345)==dict(integer=1),"passes")
    return dict(rust_keys=1,unselected=344,tree=v['tree'],upstream=v["upstream"],
                rust_rows=(P/'states400.bin').stat().st_size//64,historical_hia_execution=0,
                image=r[B]["image"],receipt=sha(path.read_bytes()),plan=PIN)
if __name__=='__main__':
    if sys.argv[1:2]==["--verify"]:print(json.dumps(verify(Path(sys.argv[2])),sort_keys=True,indent=2))
    else:e["main"](inner,"numeric400.py",u["SUPPORT"]+extra+["numeric400.py","plan400.json"])
