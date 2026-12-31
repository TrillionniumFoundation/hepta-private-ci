"""Conditional certificate on stored binary32 coefficients, with real evaluation of the recurrence."""
from pathlib import Path
import json,math
from fractions import Fraction as F
from hashlib import sha256
from mpmath import iv

D=Path(__file__).resolve().parent
J=D.parent/"joint_scale"
iv.dps=55
def v(x):return iv.mpf(str(x))
def rational(x):return v(x.numerator)/x.denominator
def high(x):return math.nextafter(float(x.b),math.inf)
def low(x):return math.nextafter(float(x.a),-math.inf)
def square(x):return x*x
exp=iv.exp
sqrt=iv.sqrt
log=iv.log

# Open margins for binary64 contractions. Second element bounds the measurement error.
CAPS={
    "head_base":("3.5e-5","5e-8"),"blend_gram_row":("2e-8","3e-11"),
    "reader_row_norm":("4097","1e-8"),"input_output_overlap":("1e-8","1e-12"),
    "source_gram":("4e-8","1e-12"),"query_gram_l1":("7e-8","2e-10"),
    "column_norm":(".03","1e-12"),"unread_column_norm":("2e-9","1e-10"),
    "kernel_l1":("52","1e-9"),"delta_kernel_l1":("51","2e-9"),
    "kernel_entry":("6","3e-11"),
    "storage_residual":("7e-8","2e-9"),"delta_storage_residual":("8e-8","4e-9"),
    "drive_norm_source":(".81","1e-11"),"drive_norm_query":(".24","1e-11"),
    "time_norm_source":(".21","1e-11"),"time_norm_query":(".06","1e-11"),
    "gate_norm_source":("133","1e-9"),"gate_norm_query":("37","1e-9"),
    "drive_source":("3.5e-8","1e-11"),"drive_query":("2e-9","1e-11"),
    "time_source":("9e-9","1e-11"),"time_query":("7e-10","1e-11"),
    "gate_source":("5e-7","1e-9"),"gate_query":("6e-7","1e-9"),
    "drive_bias":("1e-15","0"),"time_bias":("1.5e-8","1e-13"),"gate_bias":("1.2e-6","1e-12")
}

def anchor(x):
    # The prescribed three source drives, then one query with zero drive. No clipped branch here.
    t0=log(v(6)/13)
    b=a=v(".5")
    for d in (v(x),v(0)):
        dt=v(".05")+v(".95")/(1+exp(-(t0+d/4)))
        y=v(".825")-d
        r=exp(-y)
        c=square(1-r)*(v(469)/2474*(2+r)+v(2944)/11133*(3+2*r+r*r))
        c+=v(640)/3711*(y*r**4-(1-r))
        p=(1+3*y)*exp(-3*y)
        h=(v(".625")+y/2)*r*r
        assert c>0 and c<1 and p>0 and p<1
        lam=v(".5")+h
        equilibrium=v(".5")/lam
        steady=(3*c+9*p+4*equilibrium*h)/16
        db=exp(-v(".75")*dt)
        da=exp(-lam*dt)
        g=v(".1875")*h*(da-db)/(v(".75")-lam)
        b,a=db*b+(1-db)*steady+g*(a-equilibrium),da*a+(1-da)*equilibrium
    return 6*(b-v(".375"))

def check_caps(metrics):
    assert set(CAPS)==set(metrics)
    for name,(cap,pad) in CAPS.items():
        assert v(metrics[name])+v(pad)<v(cap),name
    # Conventional binary64 dot-product lemma with no overflow and optional FMA.
    eps=v(2)**(-53)
    gamma=5120*eps/(1-5120*eps)
    assert gamma<v("6e-13")
    assert 13*4097*v("1.0001")*gamma<v("5e-8")
    assert 4097*v(".03")*gamma/5<v("2e-11")
    assert 13*37*v("1.0001")*gamma<v("5e-10")
    assert 169*v("1.0001")*gamma<v("2e-10")

def profile(edit):
    coeff=[F(1,1)]+[F(129,128)/(1+128**(2*j-1)) for j in range(1,8)]
    for j in range(7):
        assert coeff[j]>sum(math.comb(7,k)*coeff[k] for k in range(j+1,8))
    eta=sum(math.comb(7,j)*coeff[j] for j in range(1,8))
    shifts=[]
    for field,ref in (("nearest_profile","ideal_protected"),("retained_profile","ideal_any_retained")):
        n=edit[field]
        assert n[0]==0 and all(0<=z<=math.comb(7,j) for j,z in enumerate(n))
        val=2*sum(a*b for a,b in zip(n,coeff))
        assert abs(float(val)-edit[ref])<1e-12
        shifts.append(val)
    return tuple(map(rational,[eta,*shifts]))

def affine(m,e,source):
    # RMS radius before and after prior residuals, for source or query.
    k=1 if source else m+7
    suffix="_source" if source else "_query"
    gram=v(CAPS["source_gram" if source else "query_gram_l1"][0])
    r=(gram+2*sqrt(k+gram)*e+e*e)/k
    f=1/sqrt(1-r)
    assert f<v("1.001")
    def error(which,ideal):
        cap=lambda name:v(CAPS[name][0])
        return cap(which+"_bias")+f*(cap(which+suffix)+cap(which+"_norm"+suffix)*e)+(f-1)*ideal
    return (error("drive",v(".8") if source else v(0)),
        v(".2375")*error("time",v(".2") if source else v(0)),
        error("gate",v(0) if source else (m*14+7*log(v(128)))))

def flow(s,q):
    # Propagate perturbations through both intervals; see the exact ODE argument.
    return 6*(v("3.15")*s[0]+v("1.2")*s[1]+3*q[0]+q[1])

def prove(info,additional):
    n=info["width"]//128
    m=5 if n==16 else 6
    l=info["layers"]
    check_caps(info["measured"])
    lam=v(1)/sqrt(v(l))
    eta=v(1)/4096
    B=v("1.00000002")
    H=v(129)/128
    S,protected,retained=profile(info["edit"])
    # An optional additive perturbation on every out.weight column, all other matrices fixed.
    radius=v(additional)
    entry=4097*lam*radius
    storage=v("7e-8")+v("4.1")*entry
    K=v(52)+n*entry
    E=v("2e-9")+radius
    source_budget=v("1e-37")
    pre_budget=v("1.5e-12")
    all_budget=v(".0015")
    state_source=affine(m,source_budget,True)
    early=affine(m,pre_budget,False)
    late=affine(m,all_budget,False)
    # Sum of query gates before and after the matching block.
    total=exp(early[2])*(1+S)/H
    off=exp(late[2])*128*(1+v(128)**-2)**7*((1+exp(v(-28)))**m-1)
    src_gate=l*128*exp(-6*log(v(128))-14*m+state_source[2])
    du=flow(state_source,early)
    du_late=flow(state_source,late)
    def latent(gates,score):
        return B*eta*sqrt(v(28))*score+lam*E*n*v("3.75")*gates
    src_inc=latent(src_gate,v("3.75")*K*src_gate)
    off_score=(H+storage+K*du_late)*off
    off_inc=latent(off,off_score)
    active_score=(H+storage+K*du)*total
    active_inc=latent(total,active_score)
    # Bootstrap: every prefix is bounded by the same sum over a superset of its layers.
    assert src_inc<source_budget and off_inc<pre_budget and off_inc+active_inc<all_budget
    on_error=(storage+K*du)*total+(1+S)*(exp(early[2])-1)
    base=v("3.5e-5")
    legal=1-S-base-on_error-off_score
    invalid=base+off_score
    assert legal>v(".94") and invalid<v(".000036")
    result=dict(column_radius=additional,source_feedback_norm=high(src_inc),
        pre_match_feedback_norm=high(off_inc),total_feedback_norm=high(active_inc+off_inc),
        storage_residual=high(storage),source_drive_error=high(state_source[0]),
        source_duration_error=high(state_source[1]),pre_query_drive_error=high(early[0]),
        pre_query_duration_error=high(early[1]),pre_gate_error=high(early[2]),post_gate_error=high(late[2]),
        pre_response_error=high(du),post_response_error=high(du_late),off_gate_sum=high(off),
        same_tag_neighbor_sum=high(S),active_score_error=high(on_error),off_score=high(off_score),
        signed_floor=low(legal),invalid_peak=high(invalid))
    if radius==0:
        delta_error=(v("8e-8")+51*du)*total+2*(1+S)*(exp(early[2])-1)+2*off_score
        # For any other matching layer the same K is used. Only the prior off-tag history differs.
        ds=2*source_budget*v("1.001")
        dq=2*pre_budget*v("1.001")
        pair=flow((v(".81")*ds,v(".2375")*v(".21")*ds),
                  (v(".24")*dq,v(".2375")*v(".06")*dq))
        cross=2*off_score+K*pair*total+active_score*(exp(37*dq)-1)
        if l==30:cross=2*off_score
        assert cross<v("4e-9") and protected+delta_error<v(".0626")
        probe=info["feedback64"]
        assert probe["other_tag_peak"]<high(cross)
        assert probe["outside_delta"]<high(delta_error)
        assert probe["pre_feedback"]<high(off_inc) and probe["total_feedback"]<high(off_inc+active_inc)
        assert probe["min_signed"]>low(legal) and probe["invalid_max"]<high(invalid)
        result["edit"]=dict(ideal_outside=high(protected),ideal_any_retained=high(retained),
            calibrated_shift_error=high(delta_error),outside_patch=high(protected+delta_error),
            any_unchanged=high(retained+delta_error),changed_min=low(2-delta_error),
            other_tag=high(cross),earlier_or_invalid=high(2*off_score))
        width=info["width"]
        u=v(2)**-24
        head=2*width*u/(1-2*width*u)*4097*(sqrt(m+7+v("7e-8"))+all_budget)
        result["naive_f32_head_rounding_upper"]=high(head)
        result["additional_score_budget"]="0.009"
        assert legal-v(".009")>v(".90") and invalid+v(".009")<v(".01")
    return result

def main():
    raw=(D/"MEASURED.json").read_bytes()
    data=json.loads(raw)
    reference=json.loads((J/"GEOMETRY.json").read_bytes())
    anchors=[anchor(x) for x in (".8","0","-.8")]
    for key in ("05","10"):
        row=reference[key]["response"]
        expected=[anchors[0]]+[anchors[1]]*(len(row)-2)+[anchors[1] if key=="05" else anchors[2]]
        assert all(abs(a-v(b))<v("1e-13") for a,b in zip(expected,row))
        assert sum(expected)<v("4.1")
    for key,info in data.items():
        assert (info["layers"],info["width"],info["tensors"],info["scalars"])=={
            "05":(30,2048,256,503687196),"10":(38,2560,320,996692508)}[key]
    report={k:dict(stored=prove(t,"0"),perturbed=prove(t,"1e-6")) for k,t in data.items()}
    print(json.dumps(dict(evaluation="real arithmetic on checked F32 tensors",tiers=report,
        measured_sha=sha256(raw).hexdigest(),anchors=[[low(a),high(a)] for a in anchors]),indent=1,sort_keys=True))
if __name__=="__main__":
    if not __debug__:raise RuntimeError
    main()
