"""Verify the one-byte width correction and the unchanged preflight, selection and compiler arguments."""
import hashlib,json,runpy,sys
from pathlib import Path
P=Path(__file__).resolve().parent
C="temporal_trace_cross"
def h(b):return hashlib.sha256(b).hexdigest()
def req(v,label):
    if not v:raise ValueError(label)
def delta(left,right):
    x=json.loads(left.read_bytes())
    y=json.loads(right.read_bytes())
    old_plan=(P/"cross_initial_plan.json").read_bytes()
    new_plan=(P/"cross_plan.json").read_bytes()
    a,b=map(json.loads,[old_plan,new_plan])
    req(h(old_plan)==x["cross_plan"]=="f805d8ccb913b38f5703374ff77b7c966ef576384d274c857f975984f0c2edb2","initial plan")
    req(h(new_plan)==y["cross_plan"]=="fb9a360dd6c61794e8c7c9ea6756ba9f76e964de5c47180376b5867c807b5c43","final plan")
    new=(P/(C+".rs")).read_bytes()
    old=new.replace(b"[8, 151, 196]",b"[8, 151, 197]")
    change=[i for i,(u,v) in enumerate(zip(old,new)) if u!=v]
    req(len(old)==len(new) and len(change)==1 and h(old)==a["extra"][C] and h(new)==b["extra"][C],"one-byte correction")
    req(a["extra"]==x["extra"] and b["extra"]==y["extra"],"module pins")
    for case,plan in [(x,a),(y,b)]:
        for key in ("compiled_source","lib_blob"):req(case[key]==plan[key],key)
        req(case["listing"]["count"]==340 and case["listing"]["stdout_sha"]==plan["listing"],"registry")
        req(case["selected"]==plan["selection"] and len(case["selected"])==1,"one case")
        req(case["jobs"]==1 and case["nice"]>=15,"one cpu")
        req(all(case[k]["rc"]==0 for k in ["listing","ignored","hepta-neuron","hepta-infer-core","sandbox"]),"compile and sandbox")
    a["extra"][C]=b["extra"][C]
    a["compiled_source"]=b["compiled_source"]
    req(a==b,"only the new module changes")
    req(x["launcher"]==y["launcher"]==h((P/"cross.py").read_bytes()),"unchanged runner")
    for k in ["driver","pre","plan","mode","lock_after","selected","preflight","version","lib_blob"]:
        req(x[k]==y[k],k)
    for k in ["argv_sha","image","inputs","inputs_sha"]:
        req(x["hepta-infer-core"][k]==y["hepta-infer-core"][k],"infer identity")
    for k in ["argv_sha","inputs"]:
        req(x["hepta-neuron"][k]==y["hepta-neuron"][k],"libtest flags")
    req(x["hepta-neuron"]["inputs"]==114 and x["hepta-neuron"]["inputs_sha"]!=y["hepta-neuron"]["inputs_sha"],"114 inputs")
    req(not x["complete"] and x["test"]["rc"]==101 and x["test"]["passed"]==[],"failed first run")
    req(y["complete"] and y["test"]["rc"]==0 and y["test"]["passed"]==y["selected"],"fixed run")
    for mod in ("temporal_trace_exponential","temporal_trace_precise"):
        raw=(P/(mod+".rs")).read_bytes()
        req(x["extra"][mod]==y["extra"][mod]==h(raw),"kernel identity")
        for pattern in (b"const HEADER: usize = 5 + 8 * 32 + 3 * 8;", b"const ROW: usize = 16 + 4 + 4 + 16;",
                        b"const MAX_WIDTH: usize = (8192 - HEADER - 32) / ROW;",b"!(1..=MAX_WIDTH).contains(&self.rates_q102.len())",
                        b"config.digest()?;",b"return Err(InvalidDefinition);"):
            req(pattern in raw,"source width condition")
    header=5+8*32+3*8
    fixed=header+32
    step=16+4+4+16
    cap=(8192-fixed)//step
    req(cap==196,"capacity")
    return dict(initial=h(left.read_bytes()),retry=h(right.read_bytes()),test_status=[101,0],selected=y["selected"],
                delta_bytes=len(change),delta_offset=change[0],max_width=cap,requested=[197,196],
                calculated_bytes=[fixed+step*n for n in [197,196]],initial_failure_output_archived=False,
                initial_failure_output_sha256=x["test"]["stdout_sha"],source_width_proof=True)
if __name__=="__main__":
    if len(sys.argv)!=3:raise SystemExit("cross_delta.py FIRST.json SECOND.json")
    print(json.dumps(delta(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True,indent=2))
