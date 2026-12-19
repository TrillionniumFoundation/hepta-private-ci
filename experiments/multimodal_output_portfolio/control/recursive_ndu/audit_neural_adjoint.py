#!/usr/bin/env python3
"""CPU adjoints of all recorded fixed-T neural policies; no neural training."""
import argparse,hashlib,json,math,platform,time
from pathlib import Path
import numpy as np
from recursive_adjoint import fixed_policy_adjoint

CORE_SHA="ae228ee9057389905bfe0ea8ef293161b439e54c21abf5d22f50de3ddf600c87"
RISK_SHA="dfcc5a541a51e7507f897a31c5ebaa95c8929b7c761f45ba748161ac77261825"
RAW_SHA="61980a77e711e395d1a2118851f5e5f94af5f0cfd761c8cecf9e821393128091"
RAW_MANIFEST="038ca6c0b4526e295544ee43bdc7e11da3cf593a0584bcb1e511d929136c3b80"
FIXED_SHA="92da24f2810eb76441ee492030d6db107b70a72718400839024df5b5827fbef8"
FIXED_MANIFEST="79b1bee04251ba26a872a746797a3fb4e7cefd2a8861bc00e0929d6a6999ab2d"
PROFILES={"neutral":(0.,0.,0.),"constant":(4.,4.,4.),"increasing":(2.,4.,8.)}
BUDGETS=(13872,17376,25184)
INITIAL=10368; COSTS=(3504,3504,3600,5328); PRICE=.01/18336
TOL=2e-12; FD_TOL=5e-9

def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()

class Checks:
    def __init__(self): self.counts={};self.maximum={};self.failures=[]
    def truth(self,name,ok,detail=""):
        self.counts[name]=self.counts.get(name,0)+1
        if not bool(ok):
            self.failures.append({"group":name,"detail":detail})
            if len(self.failures)>=20: raise ValueError("twenty validation failures")
    def close(self,name,a,b,tolerance=TOL):
        a,b=np.asarray(a),np.asarray(b)
        if a.shape!=b.shape: raise ValueError(name+" shape mismatch")
        error=float(np.max(np.abs(a-b))) if a.size else 0.
        self.maximum[name]=max(self.maximum.get(name,0.),error)
        self.truth(name,np.isfinite(a).all() and np.isfinite(b).all() and error<=tolerance,
                   "error="+str(error))

PROTOCOL_SHA="367034a2e96edffff2ff362073f8bea7debfcf443df81bef94292d7f6a0ec86d"

def flatten_weights(u,p,terminal,spent,eta):
    terminal=np.asarray(terminal,dtype=int)
    returns=u[terminal]-PRICE*(INITIAL+spent[terminal])[:,None]
    logp=np.full(p.shape,-np.inf);np.log(p,out=logp,where=p>0)
    power=logp[None,:]-math.log(4.)-eta*returns
    weights=np.exp(power-power.max());weights/=weights.sum()
    out=np.zeros_like(u,dtype=np.float64);np.add.at(out,terminal,weights)
    return out

def bind_manifest(directory,checks):
    manifest=json.loads((directory/"artifact-manifest.json").read_text())
    seen=set()
    for row in manifest["files"]:
        name=row["path"]
        if Path(name).name!=name or name in seen: raise ValueError("noncanonical manifest")
        seen.add(name);p=directory/name
        checks.truth("manifest_bytes",p.stat().st_size==row["bytes"],name)
        checks.truth("manifest_sha256",sha(p)==row["sha256"],name)
    return seen

def audit(args,checks,started):
    raw=Path(args.results);fixed=Path(args.fixed_results);out=Path(args.output_dir)
    here=Path(__file__).parent
    for path,expected in ((here/"recursive_adjoint.py",CORE_SHA),(here/"risk_reference.py",RISK_SHA),
        (Path(args.protocol),PROTOCOL_SHA),(raw/"result.json",RAW_SHA),
        (raw/"artifact-manifest.json",RAW_MANIFEST),(fixed/"analysis.json",FIXED_SHA),
        (fixed/"artifact-manifest.json",FIXED_MANIFEST)):
        checks.truth("input_binding",sha(path)==expected,str(path))
    raw_names=bind_manifest(raw,checks);fixed_names=bind_manifest(fixed,checks)
    checks.truth("manifest_counts",len(raw_names)==38 and len(fixed_names)==37)
    if checks.failures: raise ValueError("input binding failed")
    result=json.loads((raw/"result.json").read_text())
    fixed_report=json.loads((fixed/"analysis.json").read_text())
    checks.truth("fixed_audit_passed",fixed_report["complete"] and not fixed_report["failures"])
    fixed_by_raw={row["source_tree"]:row for row in fixed_report["array_files"]}
    with np.load(raw/"conditional_data.npz",allow_pickle=False) as data:
        posterior=data["posterior"];children=data["children"].tolist()
        depths=data["node_depth"].tolist();spent=data["node_spent"]
    direction=np.cos((np.arange(73)[:,None]+1)*(np.arange(60)[None,:]+1)/7)
    rows=[];files=[];requests=0
    for model in result["runs"]:
        for noise in model["noise_runs"]:
            if time.perf_counter()-started>180: raise TimeoutError("180 second source bound")
            raw_name=noise["tree_file"];frow=fixed_by_raw[raw_name]
            arrays={}
            with np.load(raw/raw_name,allow_pickle=False) as ua, np.load(fixed/frow["path"],allow_pickle=False) as fa:
                uall=ua["utility"]
                checks.truth("utility_shape",uall.shape==(73,32,60))
                for profile,eta in PROFILES.items():
                    for budget in BUDGETS:
                        prefix=f"{profile}_{budget}__"
                        policy=fa[prefix+"action"];terminal=fa[prefix+"terminals"]
                        weight=np.zeros((73,32,60));adj=np.zeros((73,32));values=np.zeros((73,32))
                        reach=np.zeros((73,32));visited=np.zeros((73,32),dtype=bool)
                        cost_grad=np.zeros((73,32));root_values=np.zeros(32)
                        flat_root_error=np.zeros(32);flat_terminal_error=np.zeros(32)
                        sums=np.zeros(32);expected=np.zeros(32);maximum=np.zeros(32,dtype=np.int64)
                        fd_error=0.;fd_expected=0.;fd_actual=0.
                        for request in range(32):
                            u=np.asarray(uall[:,request,:],dtype=np.float64)
                            p=np.asarray(posterior[request],dtype=np.float64)
                            chosen=policy[:,request].tolist()
                            kwargs=dict(budget=budget,initial_mac=INITIAL,price=PRICE)
                            r=fixed_policy_adjoint(u,p,chosen,children,depths,eta,COSTS,**kwargs)
                            w=np.asarray(r["utility_weights"])
                            weight[:,request]=w;adj[:,request]=r["node_adjoint"]
                            reach[:,request]=r["physical_reach_probability"]
                            cost_grad[:,request]=r["action_mac_derivatives"]
                            for i in r["visited_nodes"]:
                                visited[i,request]=True;values[i,request]=r["node_values"][i]
                            root_values[request]=r["root_value"];sums[request]=r["weights_sum"]
                            expected[request]=r["expected_generation_mac"];maximum[request]=r["maximum_generation_mac"]
                            checks.truth("nonnegative_weights",bool(np.all(w>=0)))
                            checks.truth("same_terminal_nodes",set(r["terminal_nodes"])==set(int(t) for t in terminal[request]))
                            fr=flatten_weights(u,p,terminal[request],spent,eta[0])
                            ft=flatten_weights(u,p,terminal[request],spent,eta[-1])
                            flat_root_error[request]=float(np.max(np.abs(w-fr)))
                            flat_terminal_error[request]=float(np.max(np.abs(w-ft)))
                            if eta[0]==eta[1]==eta[2]: checks.close("constant_flat_weights",w,fr)
                            if request==0:
                                plus=fixed_policy_adjoint(u+1e-6*direction,p,chosen,children,depths,eta,COSTS,**kwargs)
                                minus=fixed_policy_adjoint(u-1e-6*direction,p,chosen,children,depths,eta,COSTS,**kwargs)
                                fd_actual=(plus["root_value"]-minus["root_value"])/2e-6
                                fd_expected=float(np.sum(w*direction))
                                fd_error=abs(fd_actual-fd_expected)
                                checks.close("fixed_policy_directional_derivative",fd_actual,fd_expected,FD_TOL)
                            requests+=1
                        checks.close("weight_mass",sums,np.ones(32))
                        checks.close("saved_root_value",root_values,fa[prefix+"value"][0]-PRICE*INITIAL)
                        checks.close("physical_expected_mac",expected,fa[prefix+"expected_generation_mac"],0.)
                        checks.close("physical_maximum_mac",maximum,fa[prefix+"maximum_generation_mac"],0.)
                        checks.truth("all_path_budgets",bool(np.all(maximum<=budget)))
                        arrays.update({prefix+k:v for k,v in dict(
                            utility_weights=weight,node_adjoint=adj,node_value=values,node_visited=visited,
                            physical_reach_probability=reach,action_mac_derivative=cost_grad,
                            root_value=root_values,weight_sum=sums,expected_generation_mac=expected,
                            maximum_generation_mac=maximum,flat_root_eta_error=flat_root_error,
                            flat_terminal_eta_error=flat_terminal_error).items()})
                        rows.append(dict(seed=model["seed"],mode=model["mode"],arm=model["arm"],
                            noise_norm=noise["noise_norm"],profile=profile,budget=budget,requests=32,
                            maximum_weight_mass_error=float(np.max(np.abs(sums-1))),
                            maximum_flat_root_eta_weight_difference=float(flat_root_error.max()),
                            maximum_flat_terminal_eta_weight_difference=float(flat_terminal_error.max()),
                            finite_difference_request=0,directional_derivative=fd_expected,
                            directional_finite_difference=fd_actual,directional_error=fd_error))
            name="adjoint_"+raw_name;path=out/name
            np.savez_compressed(path,**arrays)
            files.append(dict(path=name,bytes=path.stat().st_size,sha256=sha(path),
                source_tree=raw_name,source_tree_sha256=noise["tree_sha256"],
                fixed_policy_tree=frow["path"],fixed_policy_tree_sha256=frow["sha256"]))
    checks.truth("group_count",len(rows)==324)
    checks.truth("request_policies",requests==10368)
    checks.truth("gradient_files",len(files)==36)
    return dict(groups=rows,array_files=files,request_policies=requests,
        original_result_sha256=RAW_SHA,original_manifest_sha256=RAW_MANIFEST,
        fixed_analysis_sha256=FIXED_SHA,fixed_manifest_sha256=FIXED_MANIFEST,
        core_sha256=CORE_SHA,risk_reference_sha256=RISK_SHA,protocol_sha256=PROTOCOL_SHA,
        new_training_steps=0,new_neural_forward_calls=0)

def main():
    ap=argparse.ArgumentParser()
    for name in ("results","fixed-results","output-dir"): ap.add_argument("--"+name,required=True)
    ap.add_argument("--protocol",default=str(Path(__file__).with_name("NEURAL_ADJOINT_PROTOCOL.md")))
    args=ap.parse_args();out=Path(args.output_dir).resolve()
    for p in (Path(args.results).resolve(),Path(args.fixed_results).resolve()):
        if out==p or out.is_relative_to(p) or p.is_relative_to(out):
            raise ValueError("output overlaps frozen inputs")
    if out.exists() and any(out.iterdir()): raise ValueError("refusing to overwrite nonempty output")
    out.mkdir(parents=True,exist_ok=True);started=time.perf_counter();checks=Checks()
    report=dict(schema="neural-fixed-policy-adjoint-audit-v1",complete=False,
        driver_sha256=sha(__file__),python=platform.python_version(),numpy=np.__version__,
        value_gradient_tolerance=TOL,directional_tolerance=FD_TOL)
    try:
        report.update(audit(args,checks,started));report["complete"]=not checks.failures
    except Exception as error: report["exception"]=type(error).__name__+": "+str(error)
    report.update(check_counts=checks.counts,maximum_errors=checks.maximum,failures=checks.failures,
        seconds=time.perf_counter()-started,
        limits=["Fixed deterministic policy and probabilities, not an actor gradient.",
                "Terminal utility weights require a separate true-quality neural VJP.",
                "This audit does not backpropagate through actual frozen Torch checkpoints.",
                "No global model-weight optimum or belief calibration claim.",
                "Floating checks are not outward-rounded certificates.",
                "Offline full-tree derivatives do not make the enumerating planner free."])
    analysis=out/"analysis.json"
    analysis.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    summary={k:v for k,v in report.items() if k not in ("groups","array_files")}
    summary.update(analysis_sha256=sha(analysis),analysis_bytes=analysis.stat().st_size,
        gradient_file_count=len(report.get("array_files",[])),
        gradient_array_bytes=sum(row["bytes"] for row in report.get("array_files",[])),
        profile_noise_groups=[])
    for profile in PROFILES:
        for sigma in (0.,.05,.2):
            rows=[r for r in report.get("groups",[]) if r["profile"]==profile and r["noise_norm"]==sigma]
            if rows:
                summary["profile_noise_groups"].append(dict(profile=profile,noise_norm=sigma,groups=len(rows),
                    maximum_flat_root_eta_weight_difference=max(r["maximum_flat_root_eta_weight_difference"] for r in rows),
                    maximum_flat_terminal_eta_weight_difference=max(r["maximum_flat_terminal_eta_weight_difference"] for r in rows),
                    maximum_directional_error=max(r["directional_error"] for r in rows)))
    small=out/"summary.json";small.write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n")
    members=[{k:row[k] for k in ("path","bytes","sha256")} for row in report.get("array_files",[])]
    members.extend(dict(path=p.name,bytes=p.stat().st_size,sha256=sha(p)) for p in (analysis,small))
    manifest=out/"artifact-manifest.json"
    manifest.write_text(json.dumps(dict(schema="neural-adjoint-artifacts-v1",files=members),indent=2)+"\n")
    print(json.dumps(dict(complete=report["complete"],failures=len(checks.failures),
        exception=report.get("exception"),seconds=report["seconds"],
        analysis_sha256=sha(analysis),summary_sha256=sha(small),manifest_sha256=sha(manifest))))
    return 0 if report["complete"] else 1

if __name__=="__main__": raise SystemExit(main())

