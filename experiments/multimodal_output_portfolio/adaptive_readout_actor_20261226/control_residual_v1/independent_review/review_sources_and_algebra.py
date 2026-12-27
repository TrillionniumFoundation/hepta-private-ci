"""Read-only source/AST identities and exact algebra for an actor overlay.

No candidate import, forward, VJP, reference, qualifier or model execution.
No mutation of the reviewed candidate or of its published parent.
"""
from pathlib import Path
from fractions import Fraction as Q
import ast
import difflib
import hashlib
import json
import sys

ROOT=Path(__file__).resolve().parent
WS=ROOT.parent
C=WS/'root_adaptive_actor_v1'
P=WS/'repo_audit_adaptive_readout_v1/source'
BASE=WS/'repo_audit_adaptive_readout_v1/baseline_stage427'
PAIRS=(
 ('natural400_walsh_readout_core.py','natural400_adaptive_actor_core.py'),
 ('natural400_walsh_readout_adjoint.py','natural400_adaptive_actor_adjoint.py'),
 ('natural400_objective_walsh_readout_native.py','natural400_objective_adaptive_actor_native.py'),
 ('native_walsh_readout_entry.py','native_adaptive_actor_entry.py'),
 ('walsh_readout_math.py','adaptive_actor_math.py'),
 ('walsh_readout_parameters.py','adaptive_actor_parameters.py'))
CHECKS=[]

def sha(b):return hashlib.sha256(b).hexdigest()
def pin(p):
 b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':sha(b)}
def check(name,condition):
 CHECKS.append({'name':name,'passed':bool(condition)})
 if not condition:raise AssertionError(name)
def funcs(text):
 t=ast.parse(text)
 return {x.name:ast.dump(x,include_attributes=False) for x in t.body if isinstance(x,(ast.FunctionDef,ast.ClassDef))}
def literal_assignment(text,name):
 for x in ast.parse(text).body:
  if isinstance(x,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in x.targets):
   return ast.literal_eval(x.value)
 raise ValueError(name)
def js(name,value):
 raw=(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
 with (ROOT/name).open('xb') as f:f.write(raw)
 check('output_readback:'+name,(ROOT/name).read_bytes()==raw)
 return pin(ROOT/name)
def frac(q):
 q=Q(q);return {'numerator':str(q.numerator),'denominator':str(q.denominator)}

def main():
 m=json.loads((C/'MANIFEST.json').read_bytes())
 pins=[];diffs=[]
 for before,after in PAIRS:
  old=P/before;new=C/'source'/after
  for path,expected in ((old,m['parent_files'][before]),(new,m['files'][after])):
   record=pin(path);pins.append(record)
   check('identity:'+str(path.relative_to(WS)),all(record[k]==expected[k] for k in ('bytes','sha256')))
   ast.parse(path.read_bytes(),filename=str(path))
  diffs.append(''.join(difflib.unified_diff(old.read_text().splitlines(True),new.read_text().splitlines(True),
      fromfile='published442/'+before,tofile='candidate/'+after)))
 check('complete_exact_diff','\n'.join(diffs).encode()==(C/'SOURCE_DIFFS.patch').read_bytes())
 obj=(C/'source/natural400_objective_adaptive_actor_native.py').read_text()
 oldobj=(P/'natural400_objective_walsh_readout_native.py').read_text()
 check('all_objective_functions_classes_unchanged',funcs(obj)==funcs(oldobj))
 check('whole_objective_only_core_import',obj==oldobj.replace('import natural400_walsh_readout_core as core','import natural400_adaptive_actor_core as core'))
 check('fee_check_AST_unchanged',funcs((C/'source/adaptive_actor_math.py').read_text())['fee_check']==funcs((P/'walsh_readout_math.py').read_text())['fee_check'])
 oldcore=(P/'natural400_walsh_readout_core.py').read_text()
 newcore=(C/'source/natural400_adaptive_actor_core.py').read_text()
 a=literal_assignment(oldcore,'SHAPES');b=literal_assignment(newcore,'SHAPES')
 check('control_shapes_extension_only',dict(a,actor_mass=(8,3))==b)
 check('manifest_parameter_identity',m['blocks']==23 and m['parameter_words']==825327+792+3136+8+24==829287 and m['new_actor_words']==24)
 newactor=ast.parse(newcore)
 actor=next(x for x in newactor.body if isinstance(x,ast.FunctionDef) and x.name=='actor')
 check('actor_exact_argument_layout',[x.arg for x in actor.args.args]==['owner','boundary_features','mass_features','encoded','depth','static'])
 check('zero_residual_forward_guard','if np.any(owner.actor_mass!=0):\n            logits=logits+mass_features@owner.actor_mass' in newcore)
 adj=(C/'source/natural400_adaptive_actor_adjoint.py').read_text()
 check('Rbar_once_unconditional',adj.count('result["actor_mass"]+=node.readout_tape.output[:,8:].T@rawbar')==1)
 check('ubar_once_nonzero_R',adj.count('feature_bar[:,8:]+=rawbar@owner.actor_mass.T')==1)
 check('one_readout_reverse_site',adj.count('readout.pullback(node.readout_tape,feature_bar)')==1)
 check('one_initial_and_one_input_reverse_site',adj.count('initial.pullback(')==adj.count('inp.pullback(')==1)
 check('kernel_old15_input','signal=innovation_kernel.evaluate(af,action)' in newcore and 'visible_bar+=tree.kernel.pullback(' in adj)
 check('hard_and_external_native_guard', 'raise ValueError("No hard-quality or deployment-cost certification in this profile")' in obj and 'Native research entry is recursive_ndu only' in obj)

 dependency_paths=[P/'learned_mass_readout.py',P/'natural400_learned_composed.py',
 BASE/'research/walsh_tree_parameters.py',BASE/'research/initial_walsh_field.py',
 BASE/'vendor_c0/legacy/ntrain_parameters.py',BASE/'vendor_c0/legacy/natural400_readout.py',
 BASE/'vendor_c0/legacy/ndu_weighted_driver.py',
 WS/'ndu_learned8_native_chain_review_20261226_v1/baseline/vendor_c0/research/native_weighted_adapter.py',
 WS/'ndu_learned8_native_chain_review_20261226_v1/baseline/vendor_c0/legacy/natural400_kernel.py',
 WS/'ndu_learned8_native_chain_review_20261226_v1/baseline/research/integration_math.py']
 pins.extend(pin(p) for p in dependency_paths)
 pins.extend(pin(C/n) for n in ('MANIFEST.json','SOURCE_DIFFS.patch','build_overlay.py'))

 # Closed-form rational calculations only; no exp/log or candidate evaluation.
 w2,w7,w12=(Q(2*j+1,80) for j in (2,7,12))
 check('old_moment_collision',(w2+w12)/2==w7==Q(3,16))
 check('old_feature',2*w7-1==Q(-5,8))
 floor,interior=Q(1,16),Q(13,16)
 check('finite_new_policy',tuple(floor+interior*x for x in (Q(1,13),Q(11,13),Q(1,13)))==(Q(1,8),Q(3,4),Q(1,8)))
 poly=lambda e:-3*e*e+23*e-28
 check('gain_polynomial_endpoints',poly(Q(8,3))==12 and poly(Q(3))==14)
 check('gain_polynomial_increasing',-6*Q(3)+23==5)
 check('gain_fraction_bound',Q(12,32)==Q(3,8))
 fixed_F=lambda x:Q(35,32)*x+Q(1,32)*x**3
 box_F=lambda x:Q(9,8)*x+Q(1,16)*x**3
 feeC,feeE=Q(18,2000),Q(9,2000)
 check('C0_input_under_point8',Q(3,4)+feeC<Q(4,5))
 check('fixed_coeff_child_bound',fixed_F(Q(4,5))+feeE==Q(1791,2000)<1)
 check('any_mapped_coeff_child_bound',box_F(Q(4,5))+feeE==Q(1873,2000)<1)
 check('C0_two_atom_fullrank',Q(1,2)*(-1)**2+Q(1,2)*1**2==1)
 check('monotonic_box_margin',1-2*Q(1,4)*Q(27,20)==Q(13,40)>0)
 # The proposed rational coefficients are box-admissible, but the cubic
 # 1/32 is not supplied by the actual bounded visible map automatically.
 driver=(BASE/'vendor_c0/legacy/ndu_weighted_driver.py').read_text()
 parsed=ast.parse(driver)
 assignments={}
 for x in parsed.body:
  if isinstance(x,ast.Assign):
   for t in x.targets:
    if isinstance(t,ast.Name) and t.id=='WEIGHT':assignments['WEIGHT']=ast.literal_eval(x.value)
    if isinstance(t,ast.Tuple) and [n.id for n in t.elts]==['BIAS','BASE','SCALE']:
     assignments.update(zip(('BIAS','BASE','SCALE'),ast.literal_eval(x.value)))
 raw_lower=Q(assignments['BIAS'][1])-sum((abs(Q(row[1])) for row in assignments['WEIGHT']),Q())
 desired_sigmoid=(Q(1,32)-Q(assignments['BASE'][1]))/Q(assignments['SCALE'][1])
 check('mapped_cubic_not_the_rational_example',raw_lower> -1 and desired_sigmoid<Q(4,15))
 # e < 11/4 follows from degree4 and a geometric positive tail.
 check('elementary_e_upper',Q(65,24)+Q(1,100)<Q(11,4)<Q(25,9))
 for name in ('numpy','natural400_adaptive_actor_core','natural400_adaptive_actor_adjoint','natural400_objective_adaptive_actor_native','learned_mass_readout'):
  check('no_candidate_import:'+name,name not in sys.modules)
 algebra={'old_weights':list(map(frac,(w2,w7,w12))),'old_feature':frac(Q(-5,8)),
  'new_policy':list(map(frac,(Q(1,8),Q(3,4),Q(1,8)))),
  'gain_polynomial_interval':['8/3','3'],'polynomial_minimum':frac(12),
  'scaled_moment_gap_lower':'3*exp(-3)/8',
  'fixed_coeff_C0_gross_bound':frac(Q(1791,2000)),
  'actual_map_box_C0_gross_bound':frac(Q(1873,2000)),
  'saved_word_raw_cubic_lower_bound_on_feature_box':frac(raw_lower),
  'rational_kappa_desired_sigmoid':frac(desired_sigmoid),
  'strict_gain_not_a_natural_reachability_or_IEEE_claim':True,
  'candidate_exp_log_forward_VJP_LP_model_calls':0}
 report=js('SOURCE_AND_ALGEBRA_REVIEW.json',{'schema':'ndu.adaptive-actor.readonly-source-algebra-review.v1',
   'pins':pins,'checks':CHECKS,'check_count':len(CHECKS),'algebra':algebra,
   'candidate_changed':False,'scientific_modules_imported':False,'scientific_calls':0,
   'review_scope':'Six-file additive source overlay; mathematical constructed profile; no execution qualification or full cache consumer.'})
 print(json.dumps({'report':report,'checks':len(CHECKS),'new_science':0},sort_keys=True))

if __name__=='__main__':main()
