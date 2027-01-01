"""Exact conditional NDU regions over the complete frozen candidate family."""
from benchmark_common import *
import argparse

def mean(values):
    total=F(0)
    for v in values:
        total+=v
        assert max(total.numerator.bit_length(),total.denominator.bit_length())<1000000
    return total/len(values)

def axis_region(arm,means,axis):
    lower=F(0);upper=None;impossible=[]
    for other,value in means.items():
        if other==arm:continue
        du=means[arm]['U']-value['U'];dc=means[arm][axis]-value[axis]
        if dc>0:
            cap=du/dc;upper=cap if upper is None else min(upper,cap)
        elif dc<0:lower=max(lower,du/dc)
        elif du<0:impossible.append(other)
    feasible=not impossible and (upper is None or lower<=upper)
    return dict(nonempty=feasible,lower=mc.scalar(lower),upper=None if upper is None else mc.scalar(upper),
        constant_objective_blockers=impossible,scope='maximizes observed mean J over this fixed family at zero price for the other axis')

def run(directory):
    start,cpu=time.monotonic(),time.process_time();mc.bounds(120,150);sys.set_int_max_str_digits(50000)
    rows=mc.load(directory/'ALL_SUMMARIES.json.gz');groups={'all':rows}
    for name in sorted({r['group'] for r in rows}):groups[name]=[r for r in rows if r['group']==name]
    for name in sorted({r['split'] for r in rows}):groups['split_'+name]=[r for r in rows if r['split']==name]
    writer=mc.Writer(directory/'ndu_regions');result={}
    for group,chosen in groups.items():
        result[group]={};arms=list(chosen[0]['laws']['learned'])
        for law in mc.LAWS:
            means={}
            for arm in arms:
                data=[r['laws'][law][arm] for r in chosen]
                means[arm]=dict(U=mean([F(d['canonical_vs_e6']['root']['exact']) for d in data]),
                    N=mean([F(d['calls_vs_e6']['root']['exact']) for d in data]),
                    R=mean([F(d['cvar95_delta']['exact']) for d in data]))
            out={}
            for arm,m in means.items():
                dominating=[]
                for other,z in means.items():
                    if other!=arm and z['U']>=m['U'] and z['N']<=m['N'] and z['R']<=m['R'] and z!=m:dominating.append(other)
                out[arm]=dict(mean_gain={k:mc.scalar(v) for k,v in m.items()},
                    condition_vs_e6='U-c*N-lambda*R >=0, c>=0 lambda>=0',pareto_dominated_by=dominating,
                    optimal_compute_price_at_zero_risk=axis_region(arm,means,'N'),
                    optimal_risk_price_at_zero_compute=axis_region(arm,means,'R'))
            writer.json(group+'_'+law+'_EXACT.json.gz',out)
            result[group][law]={a:dict(means={k:float(v) for k,v in means[a].items()},
                pareto_dominated_by=out[a]['pareto_dominated_by'],
                compute_interval={k:(v['display'] if isinstance(v,dict) and 'display' in v else v) for k,v in out[a]['optimal_compute_price_at_zero_risk'].items()}) for a in arms}
    writer.json('REGIONS.json',result)
    writer.json('RESULT.json',dict(completed=True,objective='J=mean canonical utility-c mean inclusive calls-lambda mean per-world lossCVaR95',
        risk_is_not_pooled_CVaR=True,no_population_guarantee=True,no_adoption=True,
        exact_Fraction_comparisons=True,CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start))
    writer.finish();print(json.dumps(dict(completed=True,groups=len(groups),CPU_seconds=time.process_time()-cpu)),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--evaluation-directory',type=Path,required=True)
    run(p.parse_args().evaluation_directory.resolve())
