"""Exact algebra on four already-saved two-atom PMFs; no model or DP."""
from fractions import Fraction as F
from pathlib import Path
import gzip, hashlib, json, time

ROOT = Path(__file__).resolve().parent
TAU = F(1, 20)

def scalar(x): return {'exact': str(x), 'display': float(x)}
def cvar(q, fee):
    return 1 + fee if q >= TAU else fee - 1 + 2*q/TAU
def read_pmf(name):
    p = ROOT/'risk_case_inputs'/name
    b = p.read_bytes(); x = json.loads(gzip.decompress(b))
    atoms = sorted((F(r['payoff']), F(r['mass'])) for r in x['payoff'])
    assert len(atoms) == 2 and atoms[1][0]-atoms[0][0] == 2
    assert sum(v for _,v in atoms) == 1
    fee, q = 1-atoms[1][0], atoms[0][1]
    assert cvar(q,fee) == F(x['cvar95']['exact'])
    return q, fee, {'name': name, 'bytes':len(b), 'sha256':hashlib.sha256(b).hexdigest()}

def main():
    start=time.process_time(); rows=[]; inputs=[]
    for law in ('learned','independent'):
        q0,f0,p0=read_pmf('e6_'+law+'_COMPLETE_PMF.json.gz')
        q1,f1,p1=read_pmf('joint_C_'+law+'_COMPLETE_PMF.json.gz')
        inputs.extend((p0,p1)); b=cvar(q0,f0)
        assert q0>=TAU and q1>=TAU and f1>f0 and f1-f0<2
        qmax=TAU*(b+1-f1)/2
        assert 0<=qmax<TAU and cvar(qmax,f1)==b
        # Both component failure probabilities exceed tau, so the worst tail
        # first fills with higher-fee C failures, then baseline failures.
        mixture=[]
        for t in (F(0),F(1,100),F(1,10),F(1,2),F(1)):
            tail=b+(f1-f0)*min(t*q1,TAU)/TAU
            mixture.append({'t':str(t),'cvar95':scalar(tail)})
        rows.append({'law':law,'baseline_failure_probability':scalar(q0),
            'candidate_failure_probability':scalar(q1),'baseline_fee':scalar(f0),
            'candidate_fee':scalar(f1),'risk_ceiling':scalar(b),
            'required_failure_probability_at_fixed_candidate_fee':scalar(qmax),
            'required_absolute_error_reduction':scalar(q1-qmax),
            'required_relative_error_reduction':scalar((q1-qmax)/q1),
            'mixture_tail_saturation_probability':scalar(TAU/q1),'mixtures':mixture})
    out={'schema':'wsp.fixed-fee-cvar-threshold.v1','source':'existing ordinal0 saved complete PMFs',
         'new_Actor':0,'new_DP':0,'new_policy_execution':0,'alpha':'19/20',
         'inputs':inputs,'rows':rows,'cpu_seconds':time.process_time()-start}
    raw=(json.dumps(out,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    p=ROOT/'Fixed_Fee_CVaR_Threshold_Exact.json'
    with p.open('xb') as f:f.write(raw)
    print(json.dumps({'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),
        'rows':[{k:(v['display'] if isinstance(v,dict) and 'display' in v else v)
                 for k,v in r.items() if k!='mixtures'} for r in rows],
        'cpu_seconds':out['cpu_seconds']}))

if __name__=='__main__': main()
