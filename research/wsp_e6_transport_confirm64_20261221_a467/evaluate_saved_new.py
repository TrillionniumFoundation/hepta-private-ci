"""New8 exact DP with checked immutable E6 and old-comparator reuse."""
from benchmark_common import *
import argparse


def run(expected):
    start,cpu=time.monotonic(),time.process_time();mc.bounds(600,720);sys.set_int_max_str_digits(50000)
    family,models,nets=family_inputs(expected);all_arms=list(models)
    manifest=mc.load(DEP/'INPUT_MANIFEST.json');checked(DEP/'INPUT_MANIFEST.json',family['saved_input_manifest'])
    reader=mc.Reader(HERE.parent/'materialized/Hepta_OwnC_Head196_Complete_Comparison_20261221_0b80.private.zip',manifest)
    prior=HERE.parent/'e6_comparison_v1/old_evaluation'
    prior_raw=checked(prior/'OUTPUT_MANIFEST.json',family['predecessor_evaluation_manifest'])
    prior_pins={r['name']:r for r in json.loads(prior_raw)}
    reused={}
    def old(name):
        raw=checked(prior/name,prior_pins[name]);reused[name]=prior_pins[name]
        return json.loads(gzip.decompress(raw) if raw[:2]==b'\x1f\x8b' else raw)
    applied=HERE/'old_applied';assert mc.load(applied/'RESULT.json')['completed']
    seal=mc.load(applied/'ACTION_SEAL.json');assert seal['family_sha256']==expected
    arms=seal['arms'];assert arms==family['new_transport_models']
    writer=mc.Writer(HERE/'old_evaluation');rows=[];counts={};base_checks=0
    for case in manifest['cases']:
        reader.clear_world_cache();name=case['output_name'];world=reader.json(case['full_world'])
        ap=seal['worlds'][name]['actions'];raw=checked(applied/ap['name'],ap)
        matrix=np.frombuffer(raw,dtype='u1').reshape(case['states'],len(arms))
        actions={'e6':reader.raw(case['baselines']['e6']['actions'])}
        actions.update({a:matrix[:,j].tobytes() for j,a in enumerate(arms)})
        old_detail=old(name+'/EXACT_DETAILS.json.gz');old_summary=old(name+'/SUMMARY.json')
        cached={}
        for law in mc.LAWS:
            data=old_detail[law]['e6'];summ=old_summary['laws'][law]['e6']
            values=list(map(F,data['values']));calls=list(map(F,data['calls']))
            canonical=list(map(F,reader.json(case['baselines']['e6']['canonical'][law])['values_exact']))
            assert values==canonical;base_checks+=1
            legacy=list(map(F,reader.json(case['baselines']['e6']['legacy'][law])['values_exact']))
            pmf=dict(occupancy=list(map(F,data['occupancy'])),payoff={F(p['payoff']):F(p['mass']) for p in data['payoff']},
                cvar95=F(summ['root_cvar95']['exact']),fees=F(summ['fees']['exact']))
            assert sum(pmf['payoff'].values(),F(0))==1
            assert sum((v*p for v,p in pmf['payoff'].items()),F(0))==values[0]
            cached[law]=(values,calls,legacy,pmf)
        report,detail,cc=eval_world(world,actions,cached_e6=cached)
        for law in mc.LAWS:
            assert report[law]['e6']==old_summary['laws'][law]['e6']
            for arm in all_arms:
                if arm not in report[law]:report[law][arm]=old_summary['laws'][law][arm]
        row=dict(world=name,group=case['group'],split=case['split'],states=case['states'],laws=report)
        writer.json(name+'/EXACT_DETAILS_NEW8_AND_E6.json.gz',detail)
        writer.json(name+'/SUMMARY.json',row);rows.append(row)
        for k,v in cc.items():counts[k]=counts.get(k,0)+v
        if len(rows)%25==0:print(json.dumps(dict(phase='evaluate-new8-saved',worlds=len(rows))),flush=True)
    assert len(rows)==305
    writer.json('AGGREGATES.json',aggregates(rows,all_arms));writer.json('ALL_SUMMARIES.json.gz',rows)
    writer.json('REUSED_COMPARATOR_INPUTS.json',reused);reader.assert_stable()
    writer.json('READ_INPUTS.json',sorted(reader.read_files));reader.close()
    result=dict(completed=True,family_sha256=expected,worlds=305,counts=counts,new_model_DP_arms=8,
        old_comparator_DP_calls=0,saved_E6_value_equalities=base_checks,old_comparator_aggregates_reused=8,
        retrospective_only=True,new_worlds=0,new_fit_steps=0,production_adoption=False,
        CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start)
    writer.json('RESULT.json',result);writer.finish();print(json.dumps(result),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--family-sha256',required=True)
    run(p.parse_args().family_sha256)
