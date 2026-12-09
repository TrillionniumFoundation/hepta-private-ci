"""Bound the effect of original scalar arithmetic on all twenty registered tail inversions."""
import hashlib,json,sys
from decimal import Decimal as D, localcontext
from fractions import Fraction as F
from pathlib import Path
def read(p):return json.loads(p.read_bytes())
def de(q):
    if isinstance(q,F):return D(q.numerator)/D(q.denominator)
    return D.from_float(q) if isinstance(q,float) else D(q)
def main(study,rows_file,frozen_file,output):
    registered=read(study/'fixed-final-readout-v1/RESULT.json')
    rows=read(rows_file);frozen=read(frozen_file)
    fp=study.parent/'solved-v2/FIT-POLICY.json'
    table=read(fp);hs=[()]
    for j in range(4):
        children=[]
        for h in hs:
            a=table.get(json.dumps(h,separators=(',',':')),'stop')
            assert a==('stop' if j==3 else 'text')
            if j<3:children.extend(h+(('text',v),) for v in (0,1))
        hs=children
    groups={};all_media=0;per_error=[F()]*4
    for i in range(4):
        result=read(study/'independent-interval-native-v1'/f'RESULT-{i}.json')
        s=study/f'shard-{i}'
        for k,n,errors in result['groupwise_errors']:
            g=read(s/f'group-{k:03d}.json');fs=list(map(F,errors))
            assert k not in groups and n==g['allocation']==len(g['clusters']) and g['weight']==rows[k]['prior']
            assert g['options']==[4,frozen[k]['choices']['encoder']]
            groups[k]=(n,g,fs);per_error=[max(a,b) for a,b in zip(per_error,fs)]
        all_media+=result['physical_media_verified']
    assert len(groups)==243 and sum(n for n,_,_ in groups.values())==3186 and all_media==50976
    guard=de(registered['numeric_reporting_guard']);penalties={}
    for j,key in enumerate(['R','inverse_lower','inverse_upper']):
        record=registered['all_registered_wagers'][key];inflation=[]
        for cand in record['lambda_witnesses']:
            lam=de(cand['lambda']);mean=variance=D(0)
            for n,g,err in groups.values():
                a=de(F(*map(int,g['weight']))/n)
                low,high=map(de,g['ranges'][j]);width=high-low+D('2e-10')
                e=de(err[j]);v=lam*a*width
                assert D(0)<v<1 and width>0
                psi=-(1-v).ln()-v
                mean+=n*a*e
                # Both interval-verified true x and measured x are inside the registered range.
                # The standardized squared distance to a clipped center is 2/width-Lipschitz.
                variance+=n*psi*2*e/width
            inflation.append(str(mean+variance/lam+D('1e-29')))
        penalties[key]=inflation
        assert max(map(D,inflation))<guard
    def domains(choice):
        d,c=[(0,65),(3,140),(3,155)][choice//3];b=F(d,16);fee=F(190-c,760)
        z=lambda v:v/(1+b*v)
        return (z(1/(2+fee)),z(1/(1+fee)))
    domain=[[F(),F()],[F(),F()]]
    for r,record in zip(rows,frozen):
        w=F(*map(int,r['prior']))
        for z,q in enumerate([4,record['choices']['encoder']]):
            a,b=domains(q)
            domain[z][0]+=w*a;domain[z][1]+=w*b
    products=[domain[0][j]*domain[1][j] for j in (0,1)]
    dlo,dhi=map(F,registered['joint_familywise_95']['recursive_inverse_difference'])
    u=[-v/f for v in (dlo,dhi) for f in products]
    result={'raw_original_configuration_groups':len(groups),'outward_cluster_intervals':3186,'all_original_deliveries':all_media,
            'maximum_absolute_risk_lower_upper_and_terminal_error_fractions':[str(a) for a in per_error],
            'maximum_absolute_errors':[float(a) for a in per_error],
            'maximum_all_20_interval_inflation':str(max(D(v) for a in penalties.values() for v in a)),
            'inflation_per_registered_fraction':penalties,'published_guard':str(guard),
            'population_bounds_from_published_finite_family':registered['joint_familywise_95'],
            'utility_candidate_minus_reference_95_exact_fractions':[str(min(u)),str(max(u))],
            'utility_candidate_minus_reference_95_approx':[float(min(u)),float(max(u))],
            'interpretation':'Numerical bridge to the mathematical categorical and kernel scoring of actual stored native outcomes. Statistical independence and the stipulated conditional generative law of the fresh draws remain model assumptions.'}
    with output.open('x') as f:json.dump(result,f,indent=2);f.write('\n')
    print(result['maximum_all_20_interval_inflation'],result['utility_candidate_minus_reference_95_approx'],flush=True)
if __name__=='__main__':
    with localcontext() as ctx:
        ctx.prec=90
        main(*(Path(s) for s in sys.argv[1:]))

