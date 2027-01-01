"""Complete old development144 rows for a1024-line capacity fixture; no forward."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key]='1'
from collections import defaultdict
from fractions import Fraction as F
import time
import common as c
import root_eval


def main():
    wall,cpu=time.monotonic(),time.process_time()
    c.bounds(120,180)
    p=c.load(c.HERE/'PROTOCOL.json')
    index=c.load(c.HERE/'AUDIT_INPUT_MANIFEST.json')
    mc,core,graph,unused=c.source_modules(p)
    cases=[case for case in index['cases'] if case['split'] in ('iid','ood')]
    assert len(cases)==144
    out=c.HERE/'statistics_capacity_v1'
    c.save(out/'PREPARATION_PROTOCOL.json',dict(schema='hepta-neuron-statistics-capacity-inputs-v1',
        source=c.pin((c.HERE/'prepare_statistics_capacity.py').read_bytes()),
        cases=[case['name'] for case in cases],new_worlds=0,entropy_calls=0,
        Actor_predict_calls=0,parameter_updates=0,
        replication='512 per domain; cycle original72 name order; capacity only, not IID evidence'))
    counts=defaultdict(int)
    rows=[]
    reader=mc.Reader(p['archive_path'],index)
    for case in cases:
        reader.clear_world_cache()
        world=reader.json(case['world'])
        old=c.load(c.HERE/'audit_v1/worlds'/(case['name']+'.json.gz'))
        reference=c.load(c.HERE/'c_reference_v1/worlds'/(case['name']+'.json.gz'))
        parent=reader.raw(case['baselines']['e6']['actions'])
        row=dict(name=case['name'],split=case['split'],laws={})
        laws,post,optimal={}, {}, {}
        for law_name in ('learned','independent'):
            raw=world['raw_laws'][law_name]
            post[law_name]=[F(x) for x in raw['posterior']]
            laws[law_name]=graph.posterior_canonical(core.parse_law(raw,world['states'],world['masks']),post[law_name])
            optimal[law_name],_=graph.max_dp(laws[law_name])
            counts['optimal_DPs']+=1
        for law_name in ('learned','independent'):
            law=laws[law_name]
            values,_,_,_=core.evaluate_policy(law,parent,set())
            counts['parent_DPs']+=1
            assert values[0]==F(old['laws'][law_name]['e6']['value'])
            row['laws'][law_name]={}
            for arm,value in old['laws'][law_name].items():
                copy=dict(value)
                copy['pmf']=copy.pop('payoff')
                row['laws'][law_name][arm]=copy
            actions={'C_own':optimal['learned']}
            if law_name=='independent': actions['C_independent']=optimal[law_name]
            for arm,action in actions.items():
                summary=root_eval.evaluate(law,action,parent,values,counts,core.bounded)
                pmf=graph.complete_pmf(law,post[law_name],action,set())
                counts['binary_PMFs']+=1
                assert F(summary['value'])==pmf['mean'] and F(summary['calls'])==pmf['calls']
                expected='C_own_value' if arm=='C_own' else 'per_law_oracle_value'
                assert F(summary['value'])==F(reference['laws'][law_name][expected])
                summary.update(cvar95=str(pmf['cvar95']),pmf=[dict(payoff=str(v),mass=str(m)) for v,m in sorted(pmf['payoff'].items())])
                row['laws'][law_name][arm]=summary
        rows.append(row)
    reader.assert_stable()
    reader.close()
    rows.sort(key=lambda x:(x['split'],x['name']))
    c.save(out/'DEVELOPMENT144_COMPLETE.json.gz',rows)
    result=dict(completed=True,original_worlds=144,new_worlds=0,entropy_calls=0,
        Actor_predict_calls=0,parameter_updates=0,counts=dict(counts),
        CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-wall,
        data=c.pin((out/'DEVELOPMENT144_COMPLETE.json.gz').read_bytes()))
    c.save(out/'PREPARATION_RESULT.json',result)
    print(result,flush=True)


if __name__=='__main__': main()
