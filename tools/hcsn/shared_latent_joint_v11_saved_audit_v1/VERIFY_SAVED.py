#!/usr/bin/env python3
"""Saved-only independent v1.1 audit; never imports any candidate/native module."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
sys.dont_write_bytecode = True
from audit_math import (F, N, J, constant, add, scale, total, quotient, closed_gate,
                        pair_bounds, ndu, saved_ndu, radical_nonnegative, serial)


class Checks:
    def __init__(self,path):
        self.handle=path.open("xb");self.count=self.failed=self.size=0
    def eq(self,ident,a,b):
        passed=a==b
        raw=(json.dumps(serial({"id":ident,"pass":passed,"actual":a,"expected":b}),
                        sort_keys=True,separators=(",",":"))+"\n").encode("ascii")
        if self.size+len(raw)>4194304: raise ValueError("audit output cap")
        self.handle.write(raw);self.size+=len(raw);self.count+=1;self.failed+=not passed


def digest(path):
    if path.is_symlink(): raise ValueError("symlink input is not accepted")
    raw=path.read_bytes()
    if len(raw)>4194304: raise ValueError("saved input cap")
    return raw,{"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--input-pins",required=True)
    p.add_argument("--input-pins-sha256",required=True)
    p.add_argument("--output",required=True)
    a=p.parse_args()
    raw,pin=digest(Path(a.input_pins))
    if pin["sha256"]!=a.input_pins_sha256: raise ValueError("frozen input pins mismatch")
    manifest=json.loads(raw)
    data,before={},{}
    for item in manifest["inputs"]:
        raw,actual=digest(Path(item["path"]))
        if actual!={"bytes":item["bytes"],"sha256":item["sha256"]}:
            raise ValueError("saved input identity: "+item["role"])
        before[item["role"]]=actual
        if item.get("parse",True):
            data[item["role"]]=([json.loads(v) for v in raw.splitlines()]
                                if item["path"].endswith(".jsonl") else json.loads(raw))
    out=Path(a.output).resolve()
    if any(out==Path(r["path"]).parent or Path(r["path"]).parent in out.parents
           for r in manifest["inputs"]):
        raise ValueError("audit outputs must be outside original directories")
    out.mkdir(parents=False,exist_ok=False)
    q=Checks(out/"AUDIT_CHECKS.jsonl")
    checks=data["checks"]
    q.eq("count:original_checks",len(checks),419)
    q.eq("count:unique_original_checks",len({r["id"] for r in checks}),419)
    for i,row in enumerate(checks):
        q.eq("original:"+str(i),row["pass"] is True and row["actual"]==row["expected"],True)
    identity=data["source_identity"]
    q.eq("source:menu_pin",identity["menu_sha256"],before["menu"]["sha256"])
    for kind,role in (("v1","v1_source_pins"),("v11","v11_source_pins")):
        q.eq("source:"+kind+":pins",identity[kind+"_pins_sha256"],before[role]["sha256"])
        expected={r["path"]:(r["bytes"],r["sha256"]) for r in data[role]["files"]}
        for side in ("before","after"):
            rows=identity[side][kind]
            actual={r["path"]:(r["bytes"],r["sha256"]) for r in rows}
            q.eq("source:"+kind+":"+side,actual,expected)
            q.eq("source:"+kind+":"+side+":unique",len(rows),len(expected))
            q.eq("source:"+kind+":"+side+":match",all(r["match"] is True for r in rows),True)
    q.eq("source:before_after",identity["before"],identity["after"])
    q.eq("count:pairs",len(data["pairs"]),6)
    for row,spec in zip(data["pairs"],data["menu"]["pair_cases"]):
        q.eq(spec["id"]+":id",row["case_id"],spec["id"])
        q.eq(spec["id"]+":input",row["raw_curve_bounds"],spec["raw"])
        old,new=pair_bounds(spec["raw"])
        for i in range(2):
            for field in old[i]:
                q.eq(spec["id"]+":old:"+str(i)+":"+field,F(row["old"][i][field]),old[i][field])
                q.eq(spec["id"]+":tight:"+str(i)+":"+field,F(row["tight"][i][field]),new[i][field])
    step=data["step"]
    q.eq("count:endpoints",len(step["endpoints"]),2)
    derived=[]
    for k,endpoint in enumerate(step["endpoints"]):
        t=(F(1,4),F(33,128))[k];w=closed_gate(t)
        mean=add(constant(F(-3,4)),scale(w,F(1,2)))
        from audit_math import multiply
        between=scale(multiply(w,add(constant(1),scale(w,-1))),F(1,4))
        variance=add(constant(F(3,32)),between)
        tag="endpoint:"+str(k)
        q.eq(tag+":t",F(endpoint["t"]),t)
        q.eq(tag+":w0",J(endpoint["gate"][0]),w)
        q.eq(tag+":w1",J(endpoint["gate"][1]),add(constant(1),scale(w,-1)))
        q.eq(tag+":mean",J(endpoint["mean"]),mean)
        q.eq(tag+":variance",J(endpoint["variance"]),variance)
        q.eq(tag+":NDU",saved_ndu(endpoint["ndu"]),ndu(mean,variance))
        q.eq(tag+":outcomes",[r["y"] for r in endpoint["atoms"]],[[0,0],[0,1],[1,0],[1,1]])
        q.eq(tag+":payoff_count",len(endpoint["payoffs"]),4)
        for atom,payoff in zip(endpoint["atoms"],endpoint["payoffs"]):
            y=atom["y"];sub=tag+":"+str(y)
            q.eq(sub+":payoff",J(payoff),constant(-F(sum(y),2)))
            components=[]
            for h,p0 in enumerate((F(1,4),F(3,4))):
                weight=(p0 if y[0] else 1-p0)*(p0 if y[1] else 1-p0)
                components.append(scale((w,add(constant(1),scale(w,-1)))[h],weight))
                q.eq(sub+":component:"+str(h),J(atom["components"][h]),components[h])
            probability=total(components)
            q.eq(sub+":q",J(atom["q"]),probability)
            s=tuple(probability[1][i]/probability[0] for i in range(N))
            log_h=tuple(tuple(probability[2][i][j]/probability[0]-s[i]*s[j]
                              for j in range(N)) for i in range(N))
            q.eq(sub+":score",tuple(F(v) for v in atom["s"]),s)
            q.eq(sub+":log_hessian",tuple(tuple(F(v) for v in r) for r in atom["t"]),log_h)
            component_s=[tuple(c[1][i]/c[0] for i in range(N)) for c in components]
            component_h=[tuple(tuple(c[2][i][j]/c[0]-component_s[h][i]*component_s[h][j]
                                      for j in range(N)) for i in range(N))
                         for h,c in enumerate(components)]
            posterior=[c[0]/probability[0] for c in components]
            mean_h=tuple(tuple(sum(posterior[h]*component_h[h][i][j] for h in range(2))
                               for j in range(N)) for i in range(N))
            covariance=tuple(tuple(sum(posterior[h]*(component_s[h][i]-s[i])*(component_s[h][j]-s[j])
                                       for h in range(2)) for j in range(N)) for i in range(N))
            q.eq(sub+":mixture_hessian",log_h,
                 tuple(tuple(mean_h[i][j]+covariance[i][j] for j in range(N)) for i in range(N)))
            q.eq(sub+":posterior_covariance",
                 tuple(tuple(F(v) for v in r) for r in atom["posterior_score_covariance"]),covariance)
            for h in range(2):
                q.eq(sub+":posterior:"+str(h),J(atom["posterior"][h]),quotient(components[h],probability))
        q.eq(tag+":normalization",total(J(r["q"]) for r in endpoint["atoms"]),constant(1))
        cov=endpoint["full_covariance"]
        for i in range(2):
            for j in range(2):
                q.eq(tag+":cov:"+str(i)+str(j),J(cov[i][j]),
                     add(between,constant(F(3,16) if i==j else 0)))
        coefs=(add(variance,constant(F(3,32))),constant(F(-3,8)),constant(F(3,8)))
        q.eq(tag+":portfolio_polynomial",tuple(J(v) for v in endpoint["portfolio_variance_coefficients_in_b0"]),coefs)
        derived.append((mean,variance))
    mean0,var0=derived[0];mean1,var1=derived[1]
    gain,dv=mean1[0]-mean0[0],var1[0]-var0[0]
    q.eq("exact_mean_gain",gain,F(1982,1117281))
    q.eq("saved_mean_gain",F(step["mean_gain"]),gain)
    q.eq("saved_variance_change",F(step["variance_change"]),dv)
    q.eq("strict_monotone_gain",gain>0 and dv<0,True)
    beta,delta,distance=F(1,8),F(1),F(1,128)
    e=beta*(-var0[1][0])/4;estimate=mean0[1][0]+e
    L=F(9,2)+beta*9/8+beta+beta/16
    lower=(estimate-e)*distance-L*distance**2/2
    s23=step["S23"]
    for field,expected in (("gradient_estimate",estimate),("gradient_error_radius",e),
                           ("full_segment_second_bound",L),("strict_gain_lower",lower)):
        q.eq("S23:"+field,F(s23[field]),expected)
    q.eq("S23_positive",lower>0 and e>0,True)
    D=1+var0[0];true_pair=(mean0[1][0],-beta*var0[1][0]/(2*D))
    q.eq("true_gradient_symbolic",tuple(F(v) for v in s23["true_gradient_symbolic_pair"]),true_pair)
    q.eq("true_gradient_interval",
         radical_nonnegative(true_pair[0]-(estimate-e),true_pair[1],D)
         and radical_nonnegative((estimate+e)-true_pair[0],-true_pair[1],D),True)
    q.eq("head_operator_constant",
         F(step["conditional_head_operator_theorem_constant"]["objective_second"]),F(10557,256))
    q.eq("candidate_status",data["summary"]["status"],"PASS_FIXED_LINK_AND_C04")
    q.eq("owner:normal_provider_incomplete",data["owner_receipt"]["normal_provider_qualification_complete"],False)
    q.eq("owner:no_normal_dispatch",data["owner_receipt"]["normal_hepta_runtime_or_colab_request_dispatched"],False)
    q.eq("owner:returncode",data["owner_receipt"]["returncode"],0)
    q.eq("wrapper:no_normal_provenance",data["wrapper_receipt"]["normal_provider_provenance_claimed_inside_wrapper"],False)
    for field in ("native_model_calls","native_head_updates","training_steps","optimizer_steps"):
        q.eq("wrapper:"+field,data["wrapper_receipt"][field],0)
    after={item["role"]:digest(Path(item["path"]))[1] for item in manifest["inputs"]}
    q.eq("original_input_bytes_unchanged",before,after)
    q.eq("normal_provider_gate_retained",manifest["normal_provider_qualification_complete"],False)
    q.handle.close()
    report={"schema":"hepta.joint_link_v11.saved_audit.v1","status":"PASS_SAVED_ARITHMETIC" if q.failed==0 else "FAILED",
            "checks":q.count,"failed":q.failed,"input_pins_sha256":pin["sha256"],"input_before":before,"input_after":after,
            "normal_provider_qualification_complete":False,"execution_mode_of_original":"local_provisional_fallback",
            "candidate_imports":0,"candidate_replays":0,"native_F_or_B":0,"training":0,"numerical_roots":0,
            "provider_calls":0,"independent_scope":"closed rational C04 jets, full latent posterior Hessian, covariance, symbolic NDU, exact gain/S23, saved bound formulas",
            "conditional_uniform_proof":"ADDENDUM A1-A15; finite saved checks do not establish supremum or full-body differentiability",
            "receipt_only":["original process/provider provenance","elapsed/resource counters"],
            "full_recursive_or_native_training_claim":False}
    with (out/"AUDIT_REPORT.json").open("x") as handle:
        json.dump(report,handle,sort_keys=True,indent=2);handle.write("\n")
    print(json.dumps(report,sort_keys=True))
    return 0 if q.failed==0 else 1


if __name__=="__main__":
    raise SystemExit(main())
