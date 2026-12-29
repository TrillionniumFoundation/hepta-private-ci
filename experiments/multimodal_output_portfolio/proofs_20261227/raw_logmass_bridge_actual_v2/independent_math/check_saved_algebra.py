"""Read-only exact algebra on already saved proof reports; no exp or model."""
from fractions import Fraction as F
import hashlib,json,pathlib,struct

BASE=pathlib.Path('/workspace/scratch/29c21622cfa1')
SRC=BASE/'repo_audit_logmass_actual_application_v1'
OUT=pathlib.Path(__file__).resolve().parent
PINS={}

def read(name):
    p=SRC/name;b=p.read_bytes()
    PINS[name]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
    return json.loads(b)

def f(x):return F(int(x['numerator']),int(x['denominator']))
def pack(x):return {'numerator':str(x.numerator),'denominator':str(x.denominator)}
def w(x):
    raw=bytes.fromhex(x.get('raw_le_hex',x.get('ieee754_le_hex','')))
    assert len(raw)==8
    value=struct.unpack('<d',raw)[0];assert value.hex()==x['f64_hex']
    return F.from_float(value)

def main():
    ready=read('READY_V2.json');r=read('first_application_v2/RESULT.json')
    assert PINS['first_application_v2/RESULT.json']=={k:ready['result'][k] for k in ('bytes','sha256')}
    ps=read('first_application_v2/POLICY_MASS_INTERVALS.json')['complete_prefix']
    ls=read('first_application_v2/C0_LAW_BINDINGS.json')['complete_prefix']
    gs=read('first_application_v2/TERMINAL_GAIN_WORDS.json')['complete_prefix']
    ss=read('first_application_v2/STRICT_STATIC_ADVANTAGE.json')['complete_prefix']
    assert [len(x) for x in (ps,ls,gs,ss)]==[44,20,42,2]
    roots={};hs=[]
    for x in ps:
        lo=sum(f(a['lower']) for a in x['exp_intervals']);hi=sum(f(a['upper']) for a in x['exp_intervals'])
        assert (lo,hi)==(f(x['mass_interval']['lower']),f(x['mass_interval']['upper']))
        eps=max(abs(lo-1),abs(hi-1));assert 0<lo<=hi and eps<1
        assert f(x['epsilon'])==eps and f(x['log_mass_abs_upper'])==eps/(1-eps)
        assert f(x['eta'])==4 and f(x['h'])==eps/(4*(1-eps));hs.append(f(x['h']))
        if x['forced_Emit']:assert lo==hi==1 and x['h']['numerator']=='0'
        if x['tree_kind']=='dynamic_tree' and x['path']==[]:roots[x['row']]=x
    h=max(hs);assert h==f(r['max_h'])
    margins=[];normdiff=[];raw_masses=[]
    for x in ls:
        a=x['original_common_words'];p=w(a['probability_plus']);q=w(a['complement']);z0,z1=map(w,a['increments']['tuple'])
        rho,kappa,A=map(w,a['coefficients']['tuple']);mass=p+q;pn=p/mass;qn=q/mass;dx=z1-z0
        assert min(p,q)>0 and dx>0 and F(1,20)<=rho<=F(1,8) and F(1,50)<=kappa<=F(1,16) and F(1,10)<=A<=F(1,4)
        left=min(pn,qn)*dx*dx;right=2*A*F(27,20)
        assert left>right and left==f(x['M2_left']) and right==f(x['M2_right']) and left-right==f(x['M2_margin'])
        assert mass==f(x['raw_mass']) and (pn,qn)==(f(x['exact_normalized_plus']),f(x['exact_normalized_minus']))
        assert pn*qn*dx*dx==f(x['exact_covariance']) and 1+rho+3*kappa<=F(21,16)
        assert -(1+rho)-kappa<F(-7,20)-A and (1+rho)+kappa>1
        margins.append(left-right);raw_masses.append(mass)
        for v in x['original_native_steps'].values():
            returned=list(map(f,v['actual_returned_normalized_values']))
            diff=[returned[0]-qn,returned[1]-pn]
            assert diff==list(map(f,v['actual_return_minus_exact_raw_normalization']))
            normdiff.extend(diff)
    assert len(normdiff)==80 and max(map(abs,normdiff))==f(r['raw_normalization_vs_actual_return']['maximum_absolute_difference'])
    deltas=[];exact=[]
    for x in gs:
        a,b=f(x['base_gross_word_exact']),f(x['new_gross_word_exact'])
        assert F.from_float(struct.unpack('<d',bytes.fromhex(x['base_gross_original_bytes']))[0])==a
        assert F.from_float(struct.unpack('<d',bytes.fromhex(x['new_gross_original_bytes']))[0])==b
        de=f(x['new_exact_quality'])-f(x['base_exact_quality'])
        assert 0<=a<=1 and 0<=b<=1 and b-a==f(x['word_gain'])>F(1,5) and de==f(x['exact_quality_gain'])>F(1,5)
        deltas.append(b-a);exact.append(de)
    keep=F(16,21);lower=F(1,5)*keep**2
    assert lower==F(256,2205)==f(r['gain']['saved_word_real_root_gain_strict_lower'])
    assert min(deltas)*keep**2==f(r['gain']['saved_word_real_root_gain_non_strict_lower'])
    assert min(exact)*keep**2==f(r['gain']['exact_quality_real_root_gain_non_strict_lower'])
    stop=[];detail=[];fmin=F(21,20)*F(15,16)+F(1,50)*F(15,16)**3
    assert fmin==F(8199,8192)>1
    for x in ss:
        ce,cr=f(x['emit_fee']),f(x['refine_fee']);pr=roots[x['row']]
        assert fmin>1-ce+h and f(x['R_star'])==F(15,16)-cr
        d=f(x['dynamic_combined_root_fee'])-f(x['static_combined_root_fee'])
        sc=sum(f(pr['exp_intervals'][a]['lower']) for a in (1,2))/f(pr['mass_interval']['upper'])
        gap=f(x['g'])-ce-(F(15,16)-cr);val=d+sc*gap-f(pr['h'])
        assert d==f(x['d_actual_combined_word_difference'])>0 and sc==f(x['s_C_lower'])>0 and gap==f(x['g_minus_cE_minus_R_star'])>0
        assert val==f(x['static_minus_dynamic_lower'])>0;stop.append(val)
        detail.append({'row':x['row'],'d':pack(d),'sC_lower':pack(sc),'gap':pack(gap),'strict_advantage_lower':pack(val)})
        lo=min(-ce,-F(1,3)-cr)-h;hi=max(1-ce,F(20,21)-cr)+h
        assert F(-7,20)<lo<hi<1
    assert min(stop)==f(r['global_static_minus_dynamic_real_lower'])
    out={'schema':'ndu.raw-logmass.independent-algebra.v1','passed':True,'scope':'Existing report endpoint algebra, not a replay of its exponentiation or full provenance audit.',
        'source_reports':PINS,'policy_rows':44,'common_law_rows':20,'native_normalization_words':80,'native_normalization_nonzero_differences':sum(x!=0 for x in normdiff),
        'all_raw_masses_exactly_one':all(x==1 for x in raw_masses),'max_normalization_word_difference':pack(max(map(abs,normdiff))),
        'minimum_M2_margin':pack(min(margins)),'maximum_h':pack(h),'strict_gain_lower':pack(lower),'minimum_word_gain':pack(min(deltas)),
        'gain_retention':pack(keep),'minimum_exact_quality_gain':pack(min(exact)),'stopping_rows':detail,
        'scientific_calls':0,'target_body_reads':0,'exp_log_tanh_sqrt_calls':0,'application_imports':0}
    raw=(json.dumps(out,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
    with (OUT/'ALGEBRA_READBACK.json').open('xb') as f0:f0.write(raw)
    print(json.dumps({'passed':True,'path':str(OUT/'ALGEBRA_READBACK.json'),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}))

if __name__=='__main__':main()
