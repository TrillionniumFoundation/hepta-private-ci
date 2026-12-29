"""An opt-in typed exponential Cell extension using the original isolated libtest launcher."""
import hashlib,json,re,runpy,sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
MODE="--exponential"
MODS=("temporal_trace_v2","coefficient","temporal_trace_exponential")
KEYS=["spectrum_151_exact","signed_resume_and_advance","owner_reopens_and_replays"]
PINS={
    "pre.py":"1ac1d1508b82c49b73b7a5ff32b4c482f991f5ee140672a56cc57bba2b24c7c0",
    "driver.py":"ec0d77c5186fe7a4e270f1a6c617a4af8d6fe142c1cbdb2151cc21977c3faa37",
    "extend.py":"edfd4d55b0841d1991987d7bc6e88eb2720c8aaa56a1ad367771a1baba4dee6c",
    "plan.json":"6d4e2d0f82106c2173178be3ff0b5c3d894cd149f461ac05f6d54bdc9df9fd28"}
V2="193278fd1984edc1bfbc0a5577671e9a06748f92a5c6abe397d6b198638aafe8"
FULL="94ed03e6cc2126567e738c9b989ff3b5ad965ebe2c85a7cb60be62767eb25e3f"
PREFIX="3726d8ec2039a13d20fe0ebb7045dab809ab71d6b3f3cba7866d93e69604a9c0"
def require(value,msg):
    if not value:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def describe(src):return {"sha256":sha(src),"bytes":len(src)}
def convert(original):
    require(sha(original)==FULL,"P377 coefficient source")
    numeric,sep,_=original.partition(b"fn main() {")
    require(len(numeric)==1426 and sha(numeric)==PREFIX and sep,"coefficient prefix")
    return numeric
def append(lib):
    return lib+b"".join(("\npub mod "+m+";\n").encode() for m in MODS)
def project(inputs):
    require(sha(inputs[MODS[0]])==V2,"P367 module")
    cfg=dict(inputs)
    cfg["coefficient"]=convert(inputs["coefficient"])
    return cfg
def keys():
    return [MODS[2]+"::tests::"+s for s in KEYS]
def inspect():
    for f,digest in PINS.items():require(sha((HERE/f).read_bytes())==digest,"launcher dependency")
    raw=(HERE/"exponential_plan.json").read_bytes()
    cfg=json.loads(raw)
    require(cfg["modules"]==list(MODS) and cfg["selected"]==keys(),"enrollment")
    original={k:(HERE/(k+".rs")).read_bytes() for k in MODS}
    projected=project(original)
    for field,data in (("supplied",original),("installed",projected)):
        require({k:describe(b) for k,b in data.items()}==cfg[field],"source pins")
    return cfg,projected,sha(raw)
def configure(driver,cfg):
    driver["EXT"][MODS[1]]=(PREFIX,[])
    driver["EXT"][MODS[2]]=(cfg["installed"][MODS[2]]["sha256"],KEYS)
    driver["MODES"][MODE]=list(MODS)
def launch():
    cfg,projected,certificate=inspect()
    ext=runpy.run_path(str(HERE/"extend.py"))
    d=ext["d"]
    configure(d,cfg)
    def inner(state,params):
        state.update(mode=MODE,selected=keys(),exponential_plan=certificate)
        ws,deps=ext["setup"](state,params)
        root=ws/d["B"]
        src=root/"src"
        lib=src/"lib.rs"
        for k,data in projected.items():
            module=src/(k+".rs")
            require(not module.exists(),"new module")
            module.write_bytes(data)
        lib.write_bytes(append(lib.read_bytes()))
        state.update(compiled_source=d["tree"](src),lib_blob=d["gitid"]("blob",lib.read_bytes()),
                     extra={k:sha(v) for k,v in projected.items()})
        for field in ("compiled_source","lib_blob"):require(state[field]==cfg[field],"projected Git identities")
        image=d["build"](state,ws,d["B"],deps)
        require(state[d["B"]]["inputs"]==111,"108 original inputs and three additions")
        listing=d["run"](state,"listing",[str(image),"--list","--format","terse"],12,root)
        state["listing"]["count"]=len(listing.splitlines())
        state["listing"]["baseline"]=d["check_listing"](listing,d["tests"](MODS),keys())
        require(describe(listing)==cfg["listing"],"full sorted registry")
        ignored=d["run"](state,"ignored",[str(image),"--list","--ignored","--format","terse"],12,root)
        require(not ignored,"no ignored cases")
        out=d["run"](state,"test",[str(image),"--exact","--format","pretty","--test-threads=1",*keys()],30,root)
        state["test"]["passed"]=d["passed"](out,keys(),len(listing.splitlines())-len(keys()))
        state["test"]["stdout"]=out.decode()
        require(sha(image.read_bytes())==state[d["B"]]["image"][1],"executable unchanged")
        state["complete"]=True
    if sys.argv[1:]!=["inner"]:require(len(sys.argv)==4 and sys.argv[3]==MODE,"append --exponential")
    ext["main"](inner,"exponential.py",["exponential.py","exponential_plan.json"]+[k+".rs" for k in MODS])
def verify(path):
    cfg,projected,certificate=inspect()
    v=runpy.run_path(str(HERE/"verify.py"))
    d=v["d"]
    configure(d,cfg)
    base=HERE/"base.json"
    previous=json.loads(base.read_bytes())
    r=json.loads(path.read_bytes())
    require(r["launcher"]==sha((HERE/"exponential.py").read_bytes()) and r["exponential_plan"]==certificate,"candidate receipt")
    require(r["mode"]==MODE and r["selected"]==keys() and r["extra"]=={k:sha(v) for k,v in projected.items()},"exact candidate")
    require(r["preflight"]==previous["preflight"],"matching retained inputs")
    for k in ("inputs_sha","inputs","argv_sha","image"):require(r[d["A"]][k]==previous[d["A"]][k],"same infer build")
    for k in ("lib_blob","compiled_source"):require(r[k]==cfg[k],"projected identity")
    require(r["listing"]["count"]==335 and cfg["listing"]=={"sha256":r["listing"]["stdout_sha"],"bytes":r["listing"]["stdout_bytes"]},"observed complete registry")
    v["calculate"]([base])
    summary=v["calculate"]([path])
    summary.update(module_projection=cfg["installed"],coefficient_supplied=cfg["supplied"]["coefficient"],
                   selected=keys(),registered=335,filtered=332,origin_sha256=sha(base.read_bytes()),plan=certificate)
    print(json.dumps(summary,sort_keys=True,indent=2))
if __name__=="__main__":
    if sys.argv[1:2]==["--verify"]:verify(Path(sys.argv[2]))
    else:launch()
