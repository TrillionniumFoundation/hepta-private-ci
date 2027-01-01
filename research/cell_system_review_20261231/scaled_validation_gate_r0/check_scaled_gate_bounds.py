"""Exact fixed-constant and exponent-tree checks; no data or model execution."""
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,struct,sys,time
START=time.monotonic()
Q=1<<24;D5=7372800;NMAX=16384;M=1920
u=F(1,1<<53);C=1+F(1,1<<38);k=2*NMAX-1
checks=[]
def need(ok,name):
    if not ok:raise AssertionError(name)
    checks.append(name)
need(Q*D5 < 1<<47,'numerator_exact_binary64_integer_domain')
need(k==32767 and k*u<1,'positive_geometric_denominator')
need(1/(1-k*u)<=C,'max_error_geometric_bound')
need(F.from_float(float(C))==C,'correction_exact_binary64')
threshold=M*C
need(threshold==1920+F(15,1<<31),'exact_threshold_identity')
need(F.from_float(float(M)*float(C))==threshold,'threshold_product_exact_binary64')
need(23*NMAX+1<400000,'conservative_exponent_capacity')
need(47*NMAX+11==770059,'integer_threshold_product_bits')
need((770059+15)//16==48129,'expanded_integer_threshold_limb_bound')
max_actual=0;rows=[]
for n in range(1,NMAX+1):
    remaining=n;base=(1,0);acc=None;actual=0;peak=1
    while remaining:
        if remaining&1:
            if acc is None:acc=base
            else:acc=(acc[0]+base[0],acc[1]+base[1]+1);actual+=1
            peak=max(peak,acc[0])
        remaining>>=1
        if remaining:
            base=(2*base[0],2*base[1]+1);actual+=1
            peak=max(peak,base[0])
    if acc!=(n,n-1) or peak>n or actual>28:raise AssertionError(('expression_tree',n,acc,actual,peak))
    max_actual=max(max_actual,actual)
    if n in (1,2,3,8191,8192,16383,16384):rows.append({'n':n,'expanded_leaves':acc[0],'expanded_multiply_errors':acc[1],'actual_multiplies':actual,'peak_leaf_count':peak})
need(32*28+31==927,'conservative_all_rows_steps')
result={'schema':'hepta.scaled-gate.fixed-bound-check.r0','checks':checks,'all_exponents_checked':NMAX,
        'maximum_observed_row_multiply_count':max_actual,'selected_expression_trees':rows,
        'u':[str(u.numerator),str(u.denominator)],'C':[str(C.numerator),str(C.denominator)],
        'threshold':[str(threshold.numerator),str(threshold.denominator)],
        'threshold_f64_hex_le':struct.pack('<d',float(threshold)).hex(),
        'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'scope':'fixed constants and symbolic expression-tree multiplicities only',
        'RNG_draws':0,'model_calls':0,'native_calls':0,'new_observations':0,
        'python_version':sys.version,'elapsed_seconds_before_serialization':time.monotonic()-START}
out=Path(__file__).with_name('SCALED_GATE_FIXED_BOUND_RESULT_R0.json')
with out.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
print(json.dumps({'fixed_checks':len(checks),'exponents':NMAX,'maximum_row_multiply_count':max_actual,'native_calls':0,'model_calls':0,'result_sha256':hashlib.sha256(out.read_bytes()).hexdigest()},sort_keys=True))
