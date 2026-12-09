"""Exact largest simultaneous relative slope margin on each observed 6x3 matrix."""
from fractions import Fraction as F
from itertools import combinations
from pathlib import Path
import hashlib, json, os, struct, time
BASE=Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
SOURCE=BASE/"native_same_cut_conditional_jacobian_v1/results/RESULT.json"
OUT=BASE/"native_single_axis_coupled_plan_root_v1"
ROWS=["J","risk_0_0","risk_0_1","risk_1_0","risk_1_1","mesh"]
AXES=["conditional_post_cut_self","conditional_post_cut_cross","conditional_post_cut_log_rate"]
def dot(a,b): return sum(u*v for u,v in zip(a,b,strict=True))
def save(path,b):
    with path.open("xb") as f:
        if f.write(b)!=len(b):raise OSError("short original")
        f.flush();os.fsync(f.fileno())
    assert path.read_bytes()==b
def encode(obj):return (json.dumps(obj,sort_keys=True,indent=2)+"\n").encode()
def solve_eq(a,b):
    t=[list(map(F,row))+[F(v)] for row,v in zip(a,b,strict=True)]
    for j in range(4):
        q=next((i for i in range(j,4) if t[i][j]),None)
        if q is None:return None
        t[j],t[q]=t[q],t[j];p=t[j][j];t[j]=[v/p for v in t[j]]
        for i in range(4):
            if i==j or not t[i][j]:continue
            p=t[i][j];t[i]=[u-p*v for u,v in zip(t[i],t[j],strict=True)]
    return [row[-1] for row in t]
def margin(rows):
    scales=[sum(map(abs,r)) for r in rows]
    # The source has no zero row. If that changes, keep the undefined
    # row normalization explicit rather than silently dropping a protector.
    assert all(scales)
    normalized=[[x/s for x in row] for row,s in zip(rows,scales,strict=True)]
    a=[r+[F(1)] for r in normalized]; b=[F(0)]*6
    names=ROWS[:]
    for i in range(3):
        for sign in (-1,1):
            r=[F(0)]*4;r[i]=F(sign);a.append(r);b.append(F(1))
            names.append(("minus_" if sign<0 else "plus_")+AXES[i])
    examined=0
    for subset in combinations(range(12),4):
        examined+=1
        active=[a[i] for i in subset];x=solve_eq(active,[b[i] for i in subset])
        if x is None or any(dot(r,x)>bound for r,bound in zip(a,b,strict=True)):continue
        weights=solve_eq(list(zip(*active,strict=True)),[0,0,0,1])
        if weights is None or min(weights)<0:continue
        dual=[F(0)]*12
        for j,w in zip(subset,weights):dual[j]=w
        assert sum(dual[:6])==1
        v=[sum(w*r[j] for w,r in zip(dual[:6],normalized,strict=True)) for j in range(3)]
        d,t=x[:3],x[3]
        slopes=[-dot(r,d) for r in normalized]
        assert max(map(abs,d))<=1 and min(slopes)==t and t>=0
        assert dot(dual,b)==sum(map(abs,v))==t
        assert all(sum(w*r[j] for w,r in zip(dual,a,strict=True))==[0,0,0,1][j] for j in range(4))
        return {"exact_margin":str(t),"margin_approx":float(t),"direction":list(map(str,d)),
            "normalized_descent_by_row":list(map(str,slopes)),"original_derivatives":list(map(str,[dot(r,d) for r in rows])),
            "positive_row_scales":list(map(str,scales)),"risk_mix":list(map(str,dual[:6])),
            "mixture_gradient":list(map(str,v)),"box_multipliers":list(map(str,dual[6:])),
            "active_basis":[names[i] for i in subset],"bases_examined":examined,
            "primal_and_dual_exact_match":True}
    raise ArithmeticError("no certified primal-dual pair; do not infer margin")

def main():
    start=time.perf_counter_ns();cpu=time.process_time_ns()
    gp=BASE/'native_same_cut_actual_fourth_readout_gain_root_v1/RESULT.json';cp=BASE/'native_same_cut_actual_family_contrast_root_v1/RESULT.json'
    ga=gp.read_bytes();ct=cp.read_bytes();assert hashlib.sha256(ga).hexdigest()=='54caad25080cc0ee6a7a0ecf3080ffad0d5f4d3d27eba7bb2fc7234d3cfec7a1' and hashlib.sha256(ct).hexdigest()=='fb3ea9728d1a9fd4118c0e591794740d529a5db1bdbbd52656b0a96d1b801be2'
    old=json.loads(ga)['rows'];con=json.loads(ct)['rows'];assert len(old)==len(con)==12
    OUT.mkdir(mode=0o700);save(OUT/'analysis.py',Path(__file__).read_bytes());save(OUT/'PROTOCOL.md',Path(__import__('sys').argv[1]).read_bytes())
    results=[]
    for u,v in zip(old,con,strict=True):
        assert u['point']==v['point'] and u['source_words']==v['source_words'] and u['original_metrics']['center']==v['original_metrics']['center']
        extract=lambda word:F.from_float(struct.unpack('<d',bytes.fromhex(word))[0])
        for col,axis in enumerate(('self','cross','theta')):
            AXES[:]=[axis,'common_gain','family_contrast']
            G=[[extract(a[col]),extract(b),extract(c)] for a,b,c in zip(u['source_words'],u['analytic_words'],v['analytic_words'],strict=True)]
            assert max(map(abs,G[0][1:]))<F(1,10**13)
            A=[r[:] for r in G];A[0][1:]=[F(0),F(0)]
            cert=margin(A);d=list(map(F,cert['direction']));actual=[dot(r,d) for r in G]
            rec={'point':u['point'],'axis':axis,'synthesis_J_head_entries':'set to zero because near a TRAIN stationary point','exact_cert':cert,'unaltered_directional_slopes':list(map(str,actual)),'unaltered_slopes_approx':list(map(float,actual)),'approx_direction':list(map(float,d))}
            floor=G[0][0]*d[0]+sum(map(abs,d[1:]))/10**13
            rec['empirical_conservative_J_upper']=str(floor)
            if F(cert['exact_margin'])==0:rec['decision']='NO_STRICT_RESTRICTED_DIRECTION'
            elif not d[0]:rec['decision']='NO_LIVE_DYNAMIC_COMPONENT'
            elif floor>=0 or max(actual)>=0:rec['decision']='DIRECTION_FAILS_STATIONARITY_ALLOWANCE'
            else:
                step=F.from_float(5e-5 if col==2 else 2**-11);scale=step/abs(d[0])
                delta=[v*scale for v in d];f0=delta[1]+delta[2];f1=delta[1]-delta[2]
                rec.update(exact_parameter_deltas=list(map(str,delta)),parameter_deltas=list(map(float,delta)),
                    family_gain_change=[float(f0),float(f1)],predicted_linear_changes=list(map(float,[v*scale for v in actual])),
                    endpoint=('plus_half' if d[0]>0 else 'minus_half'),recorded_native_step=float(step))
                rec['decision']='ELIGIBLE' if max(abs(f0),abs(f1))<=F(1,64) else 'GAIN_CAP_REJECT'
            results.append(rec)
    from collections import Counter
    counts={n:dict(Counter(r['decision'] for r in results if r['axis']==n)) for n in ('self','cross','theta')}
    out={'schema':'hepta.finite-common-contrast-single-axis.prior-plan.v1','counts':counts,'rows':results,'physical_endpoint_features_opened':0,'objective_evaluations':0,'new_fit':0,'authority':'UNANCHORED','adoption':False,'wall_before_output_ns':time.perf_counter_ns()-start,'cpu_before_output_ns':time.process_time_ns()-cpu}
    b=encode(out);save(OUT/'PLAN.json',b);print(json.dumps({'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'counts':counts,'wall_ns':time.perf_counter_ns()-start,'cpu_ns':time.process_time_ns()-cpu,'eligible':[[r['point'],r['axis'],r['parameter_deltas']] for r in results if r['decision']=='ELIGIBLE']}))
if __name__=='__main__':main()
