"""One prospective family evaluation; every negative world is retained."""
from benchmark_common import *
from apply_fresh import generation_inputs
import argparse

def run(expected,generation_root):
    start,cpu=time.monotonic(),time.process_time();mc.bounds(600,700);sys.set_int_max_str_digits(50000)
    family,models,nets=family_inputs(expected);gen,gseal=generation_inputs(generation_root,expected)
    applied=HERE/'fresh_applied';assert mc.load(applied/'RESULT.json')['completed']
    seal=mc.load(applied/'ACTION_SEAL.json');assert seal['family_sha256']==expected
    assert mc.pin((gen/'ALL_GRAPHS_BEFORE_ACTOR.json').read_bytes())==seal['generation_seal']
    arms=seal['arms'];writer=mc.Writer(HERE/'fresh_evaluation');rows=[];counts={}
    for case in gseal['cases']:
        name=case['output_name'];raw=checked(gen/case['world'],case['world_pin'])
        world=json.loads(gzip.decompress(raw));n=case['states']
        pin=seal['worlds'][name]['actions'];action_raw=checked(applied/pin['name'],pin)
        matrix=np.frombuffer(action_raw,dtype='u1').reshape(n,len(arms))
        actions={a:matrix[:,j].tobytes() for j,a in enumerate(arms)}
        report,detail,cc=eval_world(world,actions)
        for law in mc.LAWS:
            for arm in arms:
                assert all(-3<=F(p['payoff'])<=1 for p in detail[law][arm]['payoff'])
                assert -4<=F(report[law][arm]['canonical_vs_e6']['root']['exact'])<=4
        row=dict(world=name,group=case['group'],split=case['split'],states=n,laws=report)
        writer.json(name+'/EXACT_DETAILS.json.gz',detail);writer.json(name+'/SUMMARY.json',row);rows.append(row)
        for k,v in cc.items():counts[k]=counts.get(k,0)+v
        if len(rows)%16==0:print(json.dumps(dict(phase='evaluate-fresh',worlds=len(rows))),flush=True)
    assert len(rows)==64;report=aggregates(rows,arms)
    ci={};radius=8*math.sqrt(math.log(12/.05)/(2*64))
    for arm in family['primary_comparisons']:
        ci[arm]={}
        for law in mc.LAWS:
            mean=report['all']['arms'][arm][law]['mean_utility_gain']['display']
            ci[arm][law]=dict(mean_display=mean,simultaneous95_Hoeffding_lower_display=max(-4.,mean-radius),
                positive_population_mean_confirmed=mean-radius>0)
    writer.json('SIMULTANEOUS_POPULATION_BOUNDS.json',dict(
        method='One-sided bounded independent-draw Hoeffding, union bound over12 predeclared primary arm-law means',
        n=64,draws='32iid+32ood; target is equal domain mixture conditional on frozen4368 blacklist',
        paired_gain_range=[-4,4],range_derivation='six transitions, per-transition fees<=0.3; terminal reward in[-1,1]; utility in[-3,1]',
        alpha=.05,comparisons=12,radius=radius,arms=ci,
        no_universal_world_guarantee=True,no_model_selection_after_this_evaluation=True))
    writer.json('AGGREGATES.json',report);writer.json('ALL_SUMMARIES.json.gz',rows)
    result=dict(completed=True,family_sha256=expected,worlds=64,counts=counts,new_worlds=64,new_fit_steps=0,
        one_prospective_family=True,all_negative_worlds_retained=True,production_adoption=False,
        CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start)
    writer.json('RESULT.json',result);writer.finish();print(json.dumps(result),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--family-sha256',required=True);p.add_argument('--generation-root',type=Path,required=True)
    a=p.parse_args();run(a.family_sha256,a.generation_root.resolve())
