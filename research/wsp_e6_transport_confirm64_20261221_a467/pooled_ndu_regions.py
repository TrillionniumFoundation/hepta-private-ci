"""Exact observed-family halfspaces for the predeclared pooled-risk objective."""
from benchmark_common import *
from analyze_ndu import axis_region
import argparse


def run(directory):
    start,cpu=time.monotonic(),time.process_time();mc.bounds(120,150);sys.set_int_max_str_digits(500000)
    risk=mc.load(directory/'pooled_risk/EXACT.json.gz')['aggregates']
    assert mc.load(directory/'pooled_risk/RESULT.json')['completed']
    assert mc.load(directory/'ndu_regions/RESULT.json')['completed']
    writer=mc.Writer(directory/'pooled_ndu_regions');summary={};both={}
    for law in mc.LAWS:
        old=mc.load(directory/('ndu_regions/all_'+law+'_EXACT.json.gz'))
        means={}
        for arm,data in old.items():
            x=risk[law+'/'+arm];u=F(x['mean_utility_delta'])
            assert u==F(data['mean_gain']['U']['exact'])
            means[arm]=dict(U=u,N=F(data['mean_gain']['N']['exact']),R=F(x['pooled_CVaR95_loss_delta']))
            both.setdefault(arm,{})[law]={k:str(v) for k,v in means[arm].items()}
        detail={};summary[law]={}
        for arm,m in means.items():
            halfspaces={other:{k:str(m[k]-z[k]) for k in ('U','N','R')} for other,z in means.items() if other!=arm}
            dominating=[other for other,z in means.items() if other!=arm and z['U']>=m['U'] and z['N']<=m['N'] and z['R']<=m['R'] and z!=m]
            compute=axis_region(arm,means,'N');risk_axis=axis_region(arm,means,'R')
            detail[arm]=dict(means={k:mc.scalar(v) for k,v in m.items()},all_competitor_halfspaces=halfspaces,
                halfspace_semantics='U-c*N-lambda*R >=0 for every competitor; c>=0,lambda>=0',
                pareto_dominated_by=dominating,compute_axis=compute,risk_axis=risk_axis)
            summary[law][arm]=dict(means={k:float(v) for k,v in m.items()},pareto_dominated_by=dominating,
                compute_axis={k:(v['display'] if isinstance(v,dict) and 'display' in v else v) for k,v in compute.items()},
                risk_axis={k:(v['display'] if isinstance(v,dict) and 'display' in v else v) for k,v in risk_axis.items()})
        writer.json(law+'_ALL_HALFSPACES_EXACT.json.gz',detail)
    writer.json('BOTH_LAWS_E6_NONREGRESSION_HALFSPACES.json.gz',dict(coefficients=both,
        semantics='For a chosen candidate require U-c*N-lambda*R >=0 in each law separately, with nonnegative prices. This is not an uncomputed minimax ranking.'))
    writer.json('REGIONS.json',summary)
    result=dict(completed=True,objective='equal-world mean utility-c*equal-world mean inclusive calls-lambda*pooled equal-world lossCVaR95',
        cost_inside_tail=False,scope='complete pairwise halfspace representation of the observed finite family; no new fit, policy, sample or population guarantee',
        production_adoption=False,CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start)
    writer.json('RESULT.json',result);writer.finish();print(json.dumps(result),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--evaluation-directory',type=Path,required=True)
    run(p.parse_args().evaluation_directory.resolve())
