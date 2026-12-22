"""All-state and full binary-payoff evaluation; no new fitting or forward."""
from benchmark_common import *
import argparse

def run(expected):
    start,cpu=time.monotonic(),time.process_time();mc.bounds(900,1000);sys.set_int_max_str_digits(50000)
    family,models,nets=family_inputs(expected)
    manifest=mc.load(DEP/'INPUT_MANIFEST.json');checked(DEP/'INPUT_MANIFEST.json',family['saved_input_manifest'])
    reader=mc.Reader(HERE.parent/'materialized/Hepta_OwnC_Head196_Complete_Comparison_20261221_0b80.private.zip',manifest)
    applied=HERE/'old_applied';assert mc.load(applied/'RESULT.json')['completed']
    seal=mc.load(applied/'ACTION_SEAL.json');assert seal['family_sha256']==expected
    arms=seal['arms'];writer=mc.Writer(HERE/'old_evaluation');rows=[];counts={};baseline_checks=0
    for case in manifest['cases']:
        reader.clear_world_cache();name=case['output_name'];world=reader.json(case['full_world'])
        pin=seal['worlds'][name]['actions'];raw=checked(applied/pin['name'],pin)
        matrix=np.frombuffer(raw,dtype='u1').reshape(case['states'],len(arms))
        actions={a:matrix[:,j].tobytes() for j,a in enumerate(arms)}
        actions.setdefault('r3',reader.raw(case['baselines']['r3']['actions']))
        report,detail,cc=eval_world(world,actions)
        for law in mc.LAWS:
            saved=reader.json(case['baselines']['e6']['canonical'][law])['values_exact']
            assert list(map(F,saved))==list(map(F,detail[law]['e6']['values']));baseline_checks+=1
            if case['fit']:
                for arm in ('utility_minimum_norm_read49','cost_minimum_norm_read49'):
                    assert report[law][arm]['canonical_vs_e6']['negative_states']==0,(name,law,arm)
                    assert report[law][arm]['negative_one_step_utility_states']==0,(name,law,arm)
                assert report[law]['cost_minimum_norm_read49']['calls_vs_e6']['positive_states']==0
        if name=='development_052':
            fit=mc.load(HERE.parent/'e6_improvement_v1/fit_padded/RESULT.json')
            for arm in ('utility_minimum_norm_read49','cost_minimum_norm_read49'):
                for law in mc.LAWS:
                    lower=F(fit['arms'][arm]['root_target_gain_lower_bounds'][law]['exact'])
                    assert F(report[law][arm]['canonical_vs_e6']['root']['exact'])>=lower
        row=dict(world=name,group=case['group'],split=case['split'],states=case['states'],laws=report)
        writer.json(name+'/EXACT_DETAILS.json.gz',detail);writer.json(name+'/SUMMARY.json',row)
        rows.append(row)
        for k,v in cc.items():counts[k]=counts.get(k,0)+v
        if len(rows)%25==0:print(json.dumps(dict(phase='evaluate-saved',worlds=len(rows))),flush=True)
    report=aggregates(rows,list(actions));writer.json('AGGREGATES.json',report)
    writer.json('ALL_SUMMARIES.json.gz',rows);reader.assert_stable()
    writer.json('READ_INPUTS.json',sorted(reader.read_files));reader.close()
    result=dict(completed=True,family_sha256=expected,worlds=len(rows),counts=counts,
        saved_E6_value_equalities=baseline_checks,all_development_guard_proofs_verified=True,
        retrospective_only=True,new_worlds=0,CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start)
    writer.json('RESULT.json',result);writer.finish();print(json.dumps(result),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--family-sha256',required=True)
    run(p.parse_args().family_sha256)
