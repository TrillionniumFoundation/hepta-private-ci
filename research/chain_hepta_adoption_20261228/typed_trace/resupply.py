"""Check a sparse P196 checkout plus explicit private additions against Git trees before compilation."""
from pathlib import Path
import json,posixpath,re,runpy
P=Path(__file__).resolve().parent
e=runpy.run_path(str(P/"extend.py"))
d=e["d"]
require,gitid,sha,B=(d[k] for k in ("require","gitid","sha","B"))
OLD={"tests/hcsn_pen_phase.rs":"770f1ff562946ab36c437ba6cb23aab1c61dec0f","tests/plasticity_allocation_probe.rs":"5a9b25cd0a529e665f610207c54aa49561c2bba2"}
OLD.update({"tests/"+name+".rs":v[0] for name,v in e["REG"].items() if name!="hcsn_pen_phase"})
CURRENT="dd2bd56b70ce83fdfe2a9b52c65a2321d21b5139"
def project(items):
    groups={}
    for path,h in items.items():
        require(re.fullmatch("[A-Za-z0-9_./-]+",path) and not path.startswith("/") and all(x not in ("",".","..") for x in path.split("/")),"path")
        require(re.fullmatch("[0-9a-f]{40}",h),"file Git ID")
        k,sep,tail=path.partition("/")
        node=groups.setdefault(k,{})
        node[tail]=h
    rows=[]
    for k,dct in groups.items():
        if "" in dct:
            require(len(dct)==1,"unique path modes")
            sortname,mode,oid=k,"100644",dct[""]
        else:sortname,mode,oid=k+"/","40000",project(dct)
        rows.append((sortname,(mode+" "+k+"\0").encode()+bytes.fromhex(oid)))
    return gitid("tree",b"".join(b for _,b in sorted(rows)))
def manifest(raw):
    parts=json.loads(raw)
    require(all(k.startswith(("fixtures/","tests/fixtures/")) for k in parts),"fixture namespaces")
    full={**parts,**OLD}
    def root(k):
        return project({p.removeprefix(k+"/"):h for p,h in full.items() if p.startswith(k+"/")})
    require(root("fixtures")==e["FIXTURES"] and root("tests")==e["OLD_TESTS"],"upstream Git fixture and test trees")
    full["tests/hcsn_pen_phase.rs"]=e["REG"]["hcsn_pen_phase"][0]
    require(root("tests")==CURRENT,"restored test tree")
    return full
def edges(src):
    return sorted({posixpath.normpath(posixpath.join("tests",n)) for n in re.findall(r'include_(?:bytes|str)!\("([^"]+)"\)',src.decode())})
def prepare(old,add,root,pen,table):
    counts={"p196":0,"extra":0,"restored":0}
    installed=set()
    def put(path):
        if path in installed:return True
        require(path in table,"entry identity")
        if path=="tests/hcsn_pen_phase.rs":opts=[("restored",pen)]
        else:opts=[("p196",old/path),("extra",add/path)]
        for group,src in opts:
            if not src.is_file():continue
            require(not src.is_symlink(),"regular file")
            data=src.read_bytes()
            require(gitid("blob",data)==table[path],"physical Git blob")
            dst=root/path
            dst.parent.mkdir(parents=True,exist_ok=True)
            dst.write_bytes(data)
            counts[group]+=1
            installed.add(path)
            return True
        return False
    availability={}
    for name in e["REG"]:
        src="tests/"+name+".rs"
        if not put(src):availability[name]=None;continue
        needed=edges((root/src).read_bytes())
        require(len(needed)=={"hcsn_pen_phase":2,"hcsn_qvi_golden":12,"hcsn_qvi_trained_predictions":5,"hcsn_shadow_readout":3}[name],"include count")
        have=[put(n) for n in needed]
        availability[name]=[len(needed),sum(have)]
    return dict(sources=counts,available=availability,installed=project({p:table[p] for p in sorted(installed)}))
def execute(state,params):
    ws,deps=e["setup"](state,params)
    old=Path("/orig")/B
    observed=[d["tree"](old/"tests"),d["tree"](old/"fixtures")]
    require(observed==["d543a528035bd7a0517c8bf9ba4855d29cd78ef3","fad946e088d52560142ed44edf08635c274686fc"],"original sparse copy")
    raw=(P/"fixture_ids.json").read_bytes()
    table=manifest(raw)
    state.update(sparse=observed,original_tests=e["OLD_TESTS"],current_tests=CURRENT,frozen_tree=e["FIXTURES"],manifest_sha=sha(raw))
    state["prepared"]=prepare(old,P/"supplement",ws/B,P/"hcsn_pen_phase.rs",table)
    state[B]={}
    lib=e["build"](state[B],ws,"codex_hepta_neuron",{k:v for k,v in deps.items() if k!="pretty_assertions"},True)
    tests=state["targets"]={}
    for name in e["REG"]:
        row=tests[name]={"complete":False}
        n=state["prepared"]["available"][name]
        if not n or n[0]!=n[1]:
            row["detail"]="source or retained fixture unavailable"
            continue
        try:e["one"](row,ws,name,dict(deps,codex_hepta_neuron=lib))
        except Exception as error:e["failed"](row,error)
    state["complete"]=all(s["complete"] for s in tests.values())
if __name__=="__main__":e["main"](execute,"resupply.py",["resupply.py","fixture_ids.json","hcsn_pen_phase.rs","supplement"])
