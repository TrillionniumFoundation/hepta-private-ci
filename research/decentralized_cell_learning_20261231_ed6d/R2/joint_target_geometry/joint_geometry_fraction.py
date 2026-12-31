#!/usr/bin/env python3
"""Joint rate/Fano geometry: finite rational controls and saved-output arithmetic."""
from fractions import Fraction as Q
from pathlib import Path
import argparse, hashlib, json, struct, sys
if hasattr(sys, "set_int_max_str_digits"):
    sys.set_int_max_str_digits(100000)
H=Q(1,5)
def wire(x):
    if isinstance(x,Q): return str(x)
    if isinstance(x,dict): return {k:wire(v) for k,v in x.items()}
    if isinstance(x,(tuple,list)): return [wire(v) for v in x]
    return x
def interval(xs): return tuple(Q(x) for x in xs)
def residual(box,target): return max(abs(x-target) for x in box)
def rf(m,v,s,h=H):
    d=h+s*m
    assert m>0 and v>0 and s>0 and d>0
    return 1/d,s*s*v/(d*d)
def jac(m,v,mp,vp,s,h=H):
    d=h+s*m
    return ((-s*mp/d**2,-m/d**2),
            (s*s*vp/d**2-2*s**3*v*mp/d**3,2*s*v*h/d**3))
def det(a): return a[0][0]*a[1][1]-a[0][1]*a[1][0]
def mm(a,b):
    return tuple(tuple(sum((a[i][k]*b[k][j] for k in range(2)),Q(0))
                       for j in range(2)) for i in range(2))
def inverse_jac(m,mp,cp,r,f,h=H):
    q=1-h*r
    cr,cf=2*h*f/(q**3*cp),1/(q*q*cp)
    s=(1/r-h)/m
    return ((cr,cf),(-1/(r*r*m)-s*mp*cr/m,-s*mp*cf/m))
def moments(c):
    m=2+c; C=1+c
    return m,m*m*C,Q(1),2*m*C+m*m
def toy_inverse(r,f):
    assert r>0 and 1-H*r>0
    c=f/(1-H*r)**2-1
    return c,(1/r-H)/(2+c)
def boxes(mb,vb,s,h=H):
    ml,mu=mb;vl,vu=vb
    assert 0<ml<=mu and 0<vl<=vu and s>0
    dl,du=h+s*ml,h+s*mu
    assert dl>0
    return {"rate":(1/du,1/dl),
            "fano":(s*s*vl/du**2,s*s*vu/dl**2),
            "normalized":(vl/mu**2,vu/ml**2)}
def coupling(er,ec,rs,cs,h=H):
    qs=1-h*rs
    assert qs>0 and er>=0 and ec>=0
    return ec*(qs+h*er)**2+abs(cs)*h*er*(2*qs+h*er)
def nearest_grid(x,n):
    q,r=divmod(x.numerator*n,x.denominator)
    if 2*r>x.denominator or (2*r==x.denominator and q%2):q+=1
    return Q(q,n)
def coarse(x,den=10**12):
    x=Q(x);n=x.numerator*den;d=x.denominator
    return (Q(n//d,den),Q(-((-n)//d),den))
def exact_identity(path):
    b=path.read_bytes()
    return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),
            "git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+bytes([0])+b).hexdigest()}
def controls():
    out=[]
    def put(name,values):out.append({"name":name,"status":"PASS","exact":values})
    rows=[]
    for c,s,h in [(Q(1,3),Q(5,4),H),(Q(1,4),Q(7,6),H),(Q(1,3),Q(5,4),Q(0))]:
        m,v,mp,vp=moments(c);r,f=rf(m,v,s,h);cp=(m*vp-2*v*mp)/m**3
        J=jac(m,v,mp,vp,s,h);expected=s*s*m**3*cp/(h+s*m)**4
        assert det(J)==expected and expected>0
        assert mm(inverse_jac(m,mp,cp,r,f,h),J)==((Q(1),Q(0)),(Q(0),Q(1)))
        rows.append(dict(c=c,s=s,h=h,rate=r,fano=f,jacobian=J,determinant=expected))
    put("jacobian_and_inverse_identity",rows)
    c,s=Q(1,3),Q(5,4);m,v,mp,vp=moments(c);r,f=rf(m,v,s)
    assert toy_inverse(r,f)==(c,s)
    badr=Q(1,10);badf=Q(3,2)*(1-H*badr)**2;badc,bads=toy_inverse(badr,badf)
    assert badc==Q(1,2) and bads==Q(98,25)>Q(3,2)
    put("unique_inverse_requires_clock_constraint",dict(valid=(r,f,c,s),rejected=(badr,badf,badc,bads)))
    r2,f2=rf(m,v,Q(7,5))
    assert f2/(1-H*r2)**2==f/(1-H*r)**2 and (r2,f2)!=(r,f)
    put("normalized_hit_is_not_joint_hit",dict(C=v/m**2,targets=(r,f),wrong_pair_observables=(r2,f2)))
    collision=[rf(Q(1),1+t*t,Q(1)) for t in (Q(-1,2),Q(1,2))]
    assert collision[0]==collision[1]
    put("nonmonotone_C_collision",dict(c=(-Q(1,2),Q(1,2)),C="1+c^2",pairs=collision))
    flatJ=jac(Q(1),Q(2),Q(0),Q(0),Q(1))
    assert det(flatJ)==0 and [2+x**3 for x in (Q(-1,2),Q(0),Q(1,2))]==[Q(15,8),Q(2),Q(17,8)]
    put("strict_monotone_flat_point_not_local_diffeomorphism",dict(C="2+c^3",at_c=0,determinant=det(flatJ)))
    mb=(m-Q(1,100),m+Q(1,100));vb=(v-Q(1,100),v+Q(1,100));b=boxes(mb,vb,s)
    assert b["rate"][0]<r<b["rate"][1] and b["fano"][0]<f<b["fano"][1]
    errors=(residual(b["rate"],r),residual(b["fano"],f))
    assert all(e>Q(1,10**6) for e in errors)
    put("actual_moment_interval_joint_gate",dict(center_hits_target=True,certified_errors=errors,gate=Q(1,10**6),interval_qualification=False))
    ch=nearest_grid(c,64);mh,vh,_,_=moments(ch);eta=Q(1,10000)
    tstar=1/r-H;sp=tstar/mh;sh=nearest_grid(sp,256)
    er_bound_cycle=sh*eta+abs(sh-sp)*mh;dstar=1/r
    assert er_bound_cycle<dstar
    er_bound=er_bound_cycle/(dstar*(dstar-er_bound_cycle))
    bb=boxes((mh-eta,mh+eta),(vh-eta,vh+eta),sh)
    assert residual(bb["rate"],r)<=er_bound
    put("encoded_clock_and_moment_error_budget",dict(c_exact=c,c_encoded=ch,clock_proposed=sp,clock_encoded=sh,cycle_error_bound=er_bound_cycle,rate_error_bound=er_bound,actual_interval_rate_error=residual(bb["rate"],r)))
    er=residual(bb["rate"],r);ec=residual(bb["normalized"],v/m**2)
    bound=coupling(er,ec,r,v/m**2)
    assert residual(bb["fano"],f)<=bound
    put("normalized_rate_joint_error_propagation",dict(rate_error=er,normalized_error=ec,fano_error_bound=bound,interval_fano_error=residual(bb["fano"],f)))
    rr=Q(2,5);cc=Q(7,4);ff=cc*(1-H*rr)**2
    ci,si=toy_inverse(rr,ff)
    assert Q(10,47)<rr<Q(5,11) and 1<cc<2 and si==Q(46,55)<1
    put("bounding_rectangle_is_not_exact_image",dict(rate=rr,C=cc,unreachable_clock=si))
    valid=[]
    for rr in (Q(8,25),Q(9,25)):
        for cc in (Q(11,10),Q(7,5)):
            ff=cc*(1-H*rr)**2;ci,si=toy_inverse(rr,ff)
            assert 0<ci<Q(1,2) and 1<si<Q(3,2)
            valid.append((rr,ff,ci,si))
    put("safe_inner_domain_four_fixed_targets",dict(common_rate=(Q(5,16),Q(10,27)),C=(Q(1),Q(3,2)),targets=valid))
    target=Q(1);actual=target+Q(1,10**6);tol=Q(1,10**8)
    assert nearest_grid(actual,1000)==nearest_grid(target,1000) and abs(actual-target)>tol
    put("rounded_display_is_not_a_gate",dict(target=target,actual=actual,shown_at_1e3=nearest_grid(actual,1000),tolerance=tol,exact_gate=False))
    return out
def source_analysis(root):
    src=root/"source";manifest=[]
    for p in sorted(src.iterdir()):
        if p.is_file():manifest.append(dict(path="source/"+p.name,**exact_identity(p)))
    byname={Path(r["path"]).name:r for r in manifest}
    expected={
      "variance_core.py":"cdf685c52bfc02a44bb315f861692807b25ec1ac0d7eff9dfe1dedd6eeb49623",
      "editor.py":"3c6843f13427461d60816349a0734383d2e7925f82363f86b3f2cf6fa85627e7",
      "monotone_domain.py":"ef2ab72f001b95ffffcbd37ec6dba287fa7491de6c7c80532631a8188a330e9d",
      "FINITE_INVERSE_RESULTS.json":"bb31ab2c609893e95478488d87712ab40f9eba5c5b85e2506e0425151e9f9ac8",
      "MONOTONE_RESULTS.json":"38028d60ff7bf162b5291ac9eeff89909b67d6df3bcf313ef1b6edaa4c27e30d",
      "NEWTON_RESULTS.json":"00b0fec50ead5a2893e64253624091b10e27567921aa8883718cf19a1b12b2b6",
      "ROOT_COMPACT_RESULT.json":"f25aa9453a62c80d9846b16912fbf5d2149304094689a8be513092b228ef74b6"}
    for name,digest in expected.items():assert byname[name]["sha256"]==digest
    load=lambda name:json.loads((src/name).read_text())
    finite,mono,newton,compact=(load(x) for x in ("FINITE_INVERSE_RESULTS.json","MONOTONE_RESULTS.json","NEWTON_RESULTS.json","ROOT_COMPACT_RESULT.json"))
    assert all(x["accepted"] is True for x in (finite,mono,newton))
    assert mono["baseline_sha256"]==expected["FINITE_INVERSE_RESULTS.json"]
    assert mono["source_sha256"]==expected["monotone_domain.py"]
    assert compact["result_sha256"]==expected["NEWTON_RESULTS.json"]
    d0,d1=finite["domain"],mono["domain"]
    c0=Q(d0["point_c"]);rho=Q(d1["fixed_radius"]);ml,mu=interval(d1["mean_domain"])
    Lj=Q(d1["J_lipschitz"]);j0l,j0u=interval(d0["ideal_J_interval"]);k=Q(d1["cv2_derivative_lower"])
    beta=Q(d1["uniform_beta"]);M1=Q(d1["uniform_mean_derivative_bound"])
    assert rho==Q(1,200) and interval(d1["drift_domain"])==(c0-rho,c0+rho)
    assert beta==-c0-rho and M1==Q(17,20)/beta**2
    assert Lj==38*Q(8,25)*Q(17,20)**2/beta**6
    jlo=j0l-Lj*rho;ju=j0u+Lj*rho
    assert jlo==Q(d1["uniform_J_lower"])>0 and 0<ml<=mu
    assert k==jlo/mu**3
    clo0,chi0=interval(d0["ideal_cv2_interval"])
    assert interval(d1["normalized_target_domain"])==(chi0-k*rho,clo0+k*rho)
    assert interval(d1["rate_domain"])==(1/(H+Q(3,2)*ml),1/(H+mu))
    K=ju/ml**3
    Cmin=clo0-K*rho;Cmax=chi0+K*rho
    assert Cmin>0
    Vmax=Cmax*mu**2;V1=K*mu**2+2*Cmax*mu*M1
    rate_outer=(1/(H+Q(3,2)*mu),1/(H+ml))
    domains=[]
    for label,d,Cinner in (("finite",d0,(Q(1729198,10**6),Q(1729211,10**6))),
                            ("monotone",d1,(Q(17153,10000),Q(17431,10000)))):
        rlo,rhi=interval(d["rate_domain"]);clo,chi=interval(d["normalized_target_domain"])
        assert rlo<Q(9,25)<Q(12,25)<rhi and clo<Cinner[0]<Cinner[1]<chi
        kk=Q(d.get("absolute_cv2_derivative_lower",d.get("cv2_derivative_lower")))
        assert kk>0
        domains.append({"name":label,"source_sha256":expected["FINITE_INVERSE_RESULTS.json" if label=="finite" else "MONOTONE_RESULTS.json"],
          "exact_drift_domain":d["drift_domain"],"exact_common_rate_domain":d["rate_domain"],
          "exact_normalized_domain":d["normalized_target_domain"],
          "coarse_exact_inner_rate":(Q(9,25),Q(12,25)),"coarse_exact_inner_normalized":Cinner,
          "C_prime_lower":kk,"mean_bounds":d["mean_domain"],
          "outward_display_only":{key:tuple(coarse(Q(x)) for x in d[key]) for key in ("drift_domain","rate_domain","normalized_target_domain","mean_domain")}})
    assert Q(d0["rate_domain"][0])<Q(d1["rate_domain"][0]) and Q(d1["rate_domain"][1])<Q(d0["rate_domain"][1])
    assert Q(d1["normalized_target_domain"][0])<Q(d0["normalized_target_domain"][0])<Q(d0["normalized_target_domain"][1])<Q(d1["normalized_target_domain"][1])
    parameters=(ml,mu,M1,Vmax,V1)
    Dmin=H+ml
    uniform_forward={"rate_c":Q(3,2)*M1/Dmin**2,"rate_s":mu/Dmin**2,
      "fano_c":Q(3,2)**2*V1/Dmin**2+2*Q(3,2)**3*Vmax*M1/Dmin**3,
      "fano_s":2*Q(3,2)*Vmax*H/Dmin**3}
    domain_result={"domains":domains,"expanded_C_does_not_contain_entire_old_2D_domain":True,
      "whole_C_BOX_qualified":False,"uniform_bound_dependency":"Frozen monotone-domain kernel/field assumptions; this run only checks saved exact algebra and derives consequences, not a new ODE or field proof.",
      "derived_broad_uniform":{"J_upper":ju,"C_prime_upper":K,"C_range_outer":(Cmin,Cmax),"mean":(ml,mu),"mean_derivative_absolute_upper":M1,"variance_upper":Vmax,"variance_derivative_absolute_upper":V1,"global_rate_outer":rate_outer,"forward_coordinate_lipschitz":uniform_forward}}
    edit=newton["edit"];target={k:Q(v) for k,v in edit["targets"].items()}
    assert target["rate"]==Q(21,50)
    assert target["normalized"]==(Q(d0["ideal_cv2_interval"][1])+Q(d0["normalized_target_domain"][1]))/2
    assert target["fano"]==target["normalized"]*(1-H*target["rate"])**2
    points=[]
    for f in edit["formats"]:
        code="d" if f["format"]=="F64" else "f"
        raw=bytes.fromhex(f["proposed_storage_hex"])
        ch,sh=(Q.from_float(x) for x in struct.unpack("<2"+code,raw))
        assert ch==Q(f["stored_c"])==Q(f["actual_c"]) and sh==Q(f["stored_s"])
        row=edit["point_calls"][f["point_call_index"]]["query"]
        assert ch==Q(row["c"])
        mb=interval(row["ideal_intervals"]["r"]);vb=interval(row["ideal_intervals"]["w"])
        b=boxes(mb,vb,sh)
        assert b["rate"]==interval(f["observation"]["ideal_intervals"]["rate"])
        assert b["fano"]==interval(f["observation"]["ideal_intervals"]["fano"])
        assert b["normalized"]==interval(f["observation"]["ideal_intervals"]["cv2"])
        er=residual(b["rate"],target["rate"]);ef=residual(b["fano"],target["fano"]);ec=residual(b["normalized"],target["normalized"])
        assert er==Q(f["rate_error_upper"]) and ef==Q(f["fano_error_upper"]) and ec==Q(f["normalized_error_upper"])
        gate=Q(f["rate_error_gate"]);assert gate==Q(f["fano_error_gate"]) and max(er,ef)<=gate
        mid=sum(mb,Q(0))/2;eta=(mb[1]-mb[0])/2
        sp=(1/target["rate"]-H)/mid;assert sp==Q(f["proposed_s"])
        B=sh*eta+abs(sh-sp)*mid;Dstar=1/target["rate"];assert B<Dstar
        er_clock=B/(Dstar*(Dstar-B));assert er<=er_clock
        ef_coupled=coupling(er,ec,target["rate"],target["normalized"]);assert ef<=ef_coupled<=gate
        assert Q(d0["drift_domain"][0])<ch<Q(d0["drift_domain"][1]) and 1<sh<Q(3,2)
        points.append({"format":f["format"],"stored_c":ch,"stored_s":sh,"bytes_hex":raw.hex(),
          "parameter_sha256":hashlib.sha256(raw).hexdigest(),"moment_intervals":{"mean":mb,"variance":vb},
          "rate_interval":b["rate"],"fano_interval":b["fano"],"normalized_interval":b["normalized"],
          "errors":{"rate":er,"fano":ef,"normalized":ec},"gate":gate,"joint_gate_passed":True,
          "new_derived_clock_budget":{"cycle_error":B,"rate_error":er_clock},
          "new_derived_coupled_fano_bound":ef_coupled,"new_ODE_solves":0})
    assert len(points)==2
    return {"source_identities":manifest,"domain_analysis":domain_result,
      "saved_point_analysis":{"target":target,"formats":points,"raw_result_identity":expected["NEWTON_RESULTS.json"],
        "historical_science_seconds":newton["scientific_seconds_through_final_checks"],
        "historical_counts":edit["budget"]["counts"],"new_scientific_solves":0}}
def main():
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    protocol=json.loads((a.root/"PROTOCOL.json").read_text())
    result={"schema":"joint-rate-fano-geometry-results-v1","new_solves":0,"new_training":0,"new_model_calls":0,
            "production_activation":False,"imported_scientific_modules":0,"controls":controls()}
    assert [r["name"] for r in result["controls"]]==protocol["controls"]
    result["controls_passed"]=len(result["controls"])
    result.update(source_analysis(a.root))
    a.output.write_text(json.dumps(wire(result),ensure_ascii=False,indent=2)+"\n")
    print("PASS: 11 exact Fraction controls; 2 saved-point joint interval rechecks; 2 saved-domain algebra checks; 0 new solves/training.")
if __name__=="__main__":main()
