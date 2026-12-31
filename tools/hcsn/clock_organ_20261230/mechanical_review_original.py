"""Declared deterministic software controls; never invokes random generators or the final panel."""
import hashlib,json,math,sys
from pathlib import Path
from unittest.mock import patch
import numpy as np
ROOT=Path('/workspace/scratch/127ab2eff1ed/hepta-private-ci')
sys.path.insert(0,str(ROOT))
from tools.hcsn.clock_organ_20261230.model import ClockOrgan,ExpertGate,UnknownBayesBank,weights
from tools.hcsn.clock_organ_20261230.qualify import consume
from tools.hcsn.leased_stem_20261230.model import Stem

SOURCE=ROOT/'tools/hcsn/clock_organ_20261230'
BEFORE={name:hashlib.sha256((SOURCE/name).read_bytes()).hexdigest() for name in ('model.py','qualify.py')}
EXPECTED={'model.py':'8b1412f6ad9de1c63eaf61ded07ab0e4e0d06fbb045865c326e036b47e9d49f6','qualify.py':'e3dd407838a1e896f4bde7dfd46445931f116d3cad0e54b5d0711c65406bc5a3'}
assert BEFORE==EXPECTED
COUNTS={'stem_step_attempts':0,'stem_step_successes':0,'bayes_updates':0,'gate_only_updates':0}
CHECKS={}
ORIGINAL_STEP=Stem.step

def counted_step(self,*args,**kwargs):
 COUNTS['stem_step_attempts']+=1
 result=ORIGINAL_STEP(self,*args,**kwargs)
 COUNTS['stem_step_successes']+=1
 return result

def encoded(value):
 if isinstance(value,np.ndarray):
  return dict(dtype=value.dtype.str,shape=list(value.shape),bits=value.tobytes().hex())
 if isinstance(value,np.generic):return encoded(value.item())
 if isinstance(value,float):return {'float_hex':value.hex()}
 if isinstance(value,(str,int,bool,type(None))):return value
 if isinstance(value,dict):return {str(k):encoded(v) for k,v in sorted(value.items())}
 if isinstance(value,(tuple,list)):return [encoded(v) for v in value]
 if hasattr(value,'__dict__'):return encoded(value.__dict__)
 raise TypeError(type(value))

def semantic(organ):
 values={k:v for k,v in organ.__dict__.items() if k not in ('cells','forward_calls')}
 values['model_ids']={k:v.identity for k,v in organ.cells.items()}
 return json.dumps(encoded(values),sort_keys=True,separators=(',',':'))

def event(sign):
 x=np.zeros(32);x[0]=sign;return x

def packet(signs):
 x=np.zeros((len(signs)+1,32));x[:-1,0]=signs;return x

def rejects(fn):
 try:fn()
 except ValueError:return
 raise AssertionError('expected ValueError')

class InjectedFault(RuntimeError):pass

with patch.object(Stem,'step',counted_step):
 a,b=ClockOrgan(),ClockOrgan()
 before=semantic(a)
 rejects(lambda:a.observe(event(1)))
 assert semantic(a)==before
 issued=a.predict();before=semantic(a)
 assert all(abs(p-.5)<2e-15 for p in issued['probabilities'].values())
 rejects(a.predict);rejects(a.terminal_query)
 bad=event(1).astype(complex);bad[2]=.03j
 rejects(lambda:a.observe(bad))
 badpack=packet([1]).astype(complex);badpack[0,2]=.04j
 rejects(lambda:consume(badpack))
 assert semantic(a)==before and COUNTS['stem_step_successes']==0
 CHECKS['phase_and_complex_rejections_precede_forward']=True
 issued['probabilities']['hcsn_mix']=.9
 assert a.pending['probabilities']['hcsn_mix']==.5
 CHECKS['returned_forecast_does_not_mutate_locked_prediction']=True
 calls=[0];original_gate=ExpertGate.observe
 def fail_second_gate(self,*args,**kwargs):
  calls[0]+=1
  if calls[0]==2:raise InjectedFault('second gate proposal')
  return original_gate(self,*args,**kwargs)
 with patch.object(ExpertGate,'observe',fail_second_gate):
  try:a.observe(event(1))
  except InjectedFault:pass
  else:raise AssertionError('fault did not fire')
 assert calls[0]==2 and semantic(a)==before and a.forward_calls==2
 CHECKS['second_gate_failure_preserves_all_semantic_state']=True
 a.observe(event(1));b.predict();b.observe(event(1))
 assert semantic(a)==semantic(b)
 CHECKS['failed_observation_retry_matches_clean_reference']=True
 before=semantic(a)
 def fail_terminal(self):raise InjectedFault('terminal latent read')
 with patch.object(UnknownBayesBank,'latent_score',fail_terminal):
  try:a.terminal_query()
  except InjectedFault:pass
  else:raise AssertionError('fault did not fire')
 assert semantic(a)==before and a.forward_calls==6
 CHECKS['terminal_failure_preserves_all_semantic_state']=True
 ra,rb=a.terminal_query(),b.terminal_query()
 assert semantic(a)==semantic(b)
 assert {k:v for k,v in ra.items() if k!='actual_forward_calls'}=={k:v for k,v in rb.items() if k!='actual_forward_calls'}
 assert ra['gate_weights_unchanged_by_query'] is True
 rejects(a.predict);rejects(lambda:a.observe(event(-1)));rejects(a.terminal_query)
 CHECKS['terminal_retry_complete_states_match_and_query_does_not_learn']=True
 assert COUNTS['stem_step_successes']==12
 short=consume(packet([1,-1,1]));long=consume(packet([1,-1,1,-1,1]))
 assert short['transcript']==long['transcript'][:3]
 assert all(short['checks'].values()) and all(long['checks'].values())
 CHECKS['common_prefix_is_invariant_to_future_values_and_terminal_length']=True
 assert COUNTS['stem_step_successes']==32

bank=UnknownBayesBank()
for obs in [1]*256+[-1]*512:
 forecast=bank.forecast();bank.observe(forecast,obs);COUNTS['bayes_updates']+=1
active=bank.h==0
expected=-256*np.log(bank.p[active]/(1-bank.p[active]))
error=float(np.max(abs(bank.log_odds[active]-expected)))
assert error<1e-10 and np.all(bank.log_odds[active]<0) and np.isfinite(bank.log_weights).all()
CHECKS['zero_hazard_components_recover_opposing_evidence_after_saturation']=True

gate=ExpertGate();underflow=False
for i,obs in enumerate([1]*256+[-1]*2048):
 forecast=gate.forecast((2.,-2.));gate.observe(forecast,obs);COUNTS['gate_only_updates']+=1
 if i==255:
  underflow=bool(weights(gate.log_weights)[1]==0.)
  assert underflow and np.isfinite(gate.log_weights).all()
assert weights(gate.log_weights)[1]>.99 and np.isfinite(gate.log_weights).all()
identity=gate.mixture_loss-(math.log(3)-float(np.logaddexp.reduce(-gate.expert_loss)))
assert math.isfinite(identity)
CHECKS['log_weight_storage_recovers_numerically_zero_displayed_expert']=True
AFTER={name:hashlib.sha256((SOURCE/name).read_bytes()).hexdigest() for name in EXPECTED}
assert BEFORE==AFTER
CHECKS['reviewed_model_and_runner_sources_unchanged']=True
report=dict(schema='hepta.clock-organ.deterministic-pre-run-mechanical-review.v1',
 scope='Fixed software controls only; no new-seed generation or final panel, no fitting or weight edit.',
 source_sha256=BEFORE,checks=CHECKS,actual_execution_counts=COUNTS,
 deterministic_core_sequences=[[1],[1,-1,1],[1,-1,1,-1,1]],
 injected_failures=['second ExpertGate.observe proposal','terminal UnknownBayesBank.latent_score'],
 cost_counter_exception='Completed forward cost remains recorded on a failed semantic event; all semantic state must remain unchanged.',
 h0_log_odds_max_error=error,gate_display_underflow_observed=underflow,gate_identity_residual=identity,
 random_generator_calls=0,final_panel_calls=0,optimizer_steps=0,
 script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
out=Path('/workspace/scratch/127ab2eff1ed/audit_notes/clock_organ_mechanical_review.json')
out.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
print(json.dumps(report,indent=2,sort_keys=True))
print('RESULT_SHA256',hashlib.sha256(out.read_bytes()).hexdigest())
