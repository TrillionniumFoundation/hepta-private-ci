"""Synthetic stats, saved-word checks, two old-seed replays; no fresh sample."""
from pathlib import Path
from fractions import Fraction as F
import argparse,gzip,json,time
from root_scope_actor import Policies,LABELS,wire,pin,read,need,put
from root_scope_run import Stats,CountedRng

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--request',required=True);ap.add_argument('--output',required=True);a=ap.parse_args()
 cpu,wall=time.process_time(),time.monotonic();r=json.loads(read(a.request));here=Path(__file__).parent;out=Path(a.output);out.mkdir(exist_ok=False,parents=True)
 put(out/'PROTOCOL.public.json',wire({'frozen_unix_ns':time.time_ns(),'new_entropy':0,'new_Actor_calls':0,'old_seed_replays':2,
   'sources':{n:pin((here/n).read_bytes()) for n in ('root_scope_run.py','root_scope_core.py',Path(__file__).name)}}))
 stats=Stats();g={law:{l:F(2) for l in LABELS} for law in ('learned','independent')};t={law:F(3,4) for law in g}
 for i in range(64):stats.update(g,t)
 need(all(m.passed() for m in stats.models.values()),'SYNTHETIC_COORDINATES_CROSS')
 need(not any(q['conditional_model_quality_pass'] for q in stats.record(False)['quality']),'NO_EARLY_QUALITY_PASS')
 try:stats.record(True)
 except ValueError:pass
 else:raise AssertionError('incomplete sample declared complete')
 before=wire(stats.record(False));model=stats.models['independent','tail'];ctx=model.context
 class Fail:
  def __getattr__(self,name):return getattr(ctx,name)
  def multiply(self,a,b):raise ArithmeticError('injected last coordinate failure')
 model.context=Fail()
 try:stats.update(g,t)
 except ArithmeticError:pass
 else:raise AssertionError('injection did not occur')
 model.context=ctx;need(wire(stats.record(False))==before,'ALL_TEN_COORDINATES_ATOMIC')
 rawobs=read(str((here/'actor_mechanics_v1/OBSERVATIONS.private.json.gz').resolve()))
 observations=json.loads(gzip.decompress(rawobs));need(len(observations)==32,'FIXED_OBSERVATIONS');word_checks=0
 for item,fixture in zip(observations,r['old_fixtures']):
  rows=[json.loads(x) for x in gzip.decompress(read(fixture['actions']['path'],fixture['actions']['identity'])).splitlines()]
  old=next(x for x in rows if x['label']=='e6' and x['tick']==0)['prediction_f64le_hex']
  old50={'q':old['q6'],'belief':old['belief'],'mass':old['mass'],'bank':old['bank'],'logit':old['out4'][48:]}
  need(old50==item['decision']['complete_prediction_f64le_hex']['e6'],'SAVED_FIFTY_WORD_IDENTITY');word_checks+=50
 policies=Policies(r);oldroot=Path(r['old_fixtures'][0]['worlds']['path']).parents[2]
 manifest=json.loads((oldroot/'OUTPUT_MANIFEST.private.json').read_bytes())['files']
 tape=read(str(oldroot/'ENTROPY.private.bin'),manifest['ENTROPY.private.bin']);replays=[]
 for slot,cohort in enumerate(('iid','ood')):
  fixture=next(x for x in r['old_fixtures'] if x['cohort']==cohort and x['index']==0)
  expected=json.loads(gzip.decompress(read(fixture['worlds']['path'],fixture['worlds']['identity'])).splitlines()[0])['public']
  namespace=expected['id'].rsplit('/',2)[0];rng=CountedRng(policies.np.random.default_rng(int.from_bytes(tape[16*slot:16*(slot+1)],'big')))
  ctx=policies.interfaces.ctx;dom=ctx.protocol['train_domain' if cohort=='iid' else 'ood_domain']
  public=policies.interfaces.draw({'namespace':namespace,'prior_distances':ctx.protocol['prior_distances']},ctx,dom,rng,cohort,0)
  need(wire(public)==wire(expected) and rng.calls==6,'ORIGINAL_SEED_PROPOSAL_EXACT')
  replays.append({'cohort':cohort,'public_identity':pin(wire(public)),'original_choice_calls':rng.calls})
 policies.verify_unchanged();need(all(policies.counts[l+'_predict_returns']==0 for l in ('e6',)+LABELS),'NO_NEW_ACTOR_CALLS')
 result={'schema':'hepta.root-scope.integration-qualification.v3','passed':True,'synthetic_updates':64,
  'late_coordinate_failure_atomic_rollback':True,'no_early_pass_or_latching':True,'old_saved_words_exact':word_checks,
  'original_seed_replays':replays,'new_Actor_calls':0,'new_endpoint_calls':0,'new_PMFs':0,'new_worlds':0,'new_entropy':0,
  'original_generator_calls_on_already_saved_seeds':2,'source':pin(Path(__file__).read_bytes()),
  'implementation':{n:pin((here/n).read_bytes()) for n in ('root_scope_run.py','root_scope_actor.py','root_scope_core.py')},
  'saved_observations':pin(rawobs),'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-wall}
 put(out/'RESULT.public.json',wire(result));print(json.dumps(result,sort_keys=True),flush=True)
if __name__=='__main__':main()
