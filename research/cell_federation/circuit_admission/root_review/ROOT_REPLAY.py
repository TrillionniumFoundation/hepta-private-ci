"""Independent exact replay of stored affine-admission verdicts; no generator import."""
import hashlib,itertools,json,pathlib,tarfile,sys
from datetime import datetime,timezone
from fractions import Fraction as Q

if sys.flags.optimize != 0:
 raise RuntimeError('Independent replay requires optimization disabled')

BASE=pathlib.Path('/Users/qianqi/hepta-f83-cell-research-20261227')
SRC=BASE/'recovery-tracking-admission'
OUT=BASE/'recovery-reviews/affine-admission-root-review-v2.json'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(SRC/'affine_admission.py')=='6c6db5e367939692becc91626d12e9a89f4d4895137f6e1832575449c0029d98'
assert sha(SRC/'qualify.py')=='cfe1929606a8d34c7eddfda29d23faffe0ab4fa288dda32d86d5884b93212361'
assert sha(SRC/'delivery.tar.gz')=='f9af708467dfd2b147811a35460a31b671a76f025c11e8d629391c2bdfc0fe60'
members=[]
with tarfile.open(SRC/'delivery.tar.gz','r:gz') as tf:
 for m in tf:
  assert m.isfile() and not m.name.startswith('/') and '..' not in pathlib.PurePosixPath(m.name).parts
  b=tf.extractfile(m).read()
  assert b==(SRC/m.name).read_bytes()
  members.append(dict(path=m.name,bytes=len(b),sha256=hashlib.sha256(b).hexdigest()))
raw=json.loads((SRC/'results_mac_v1/RESULTS.json').read_text())
assert raw['case_count']==raw['passed']==len(raw['records'])==22 and raw['failed']==0
assert all(x['status']=='passed' for x in raw['records'])
def identity(kind,value):
 return hashlib.sha256(json.dumps(dict(schema='f83-bounded-affine-admission-v1',kind=kind,value=value),
  sort_keys=True,ensure_ascii=True,separators=(',',':')).encode('ascii')).hexdigest()
verdicts=[]
def visit(value,where):
 if type(value) is dict:
  if 'verified_inputs' in value and 'nu_pair' in value:
   verdicts.append((where,value))
   return
  for k,v in value.items():visit(v,where+'/'+k)
 elif type(value) is list:
  for i,v in enumerate(value):visit(v,where+'/'+str(i))
visit(raw['records'],'records')
def frac(v):return None if v is None else Q(v)
def evaluate(m,x):
 return [Q(m['bias'][i])+sum((Q(m['matrix'][i][j])*x[j] for j in range(len(x))),Q(0)) for i in range(len(x))]
checked=[]
for where,v in verdicts:
 c,s,t=v['verified_inputs'];n=len(c['coordinates'])
 assert n in (1,2),('unexpected dimension for exhaustive vertices',n)
 w=list(map(Q,c['weights']));R=Q(c['radius']);eps=Q(c['epsilon']);E=Q(c['error_budget'])
 corners=[tuple(Q(sign[j])*R*w[j] for j in range(n)) for sign in itertools.product((-1,1),repeat=n)]
 out_s=[evaluate(s,x) for x in corners];out_t=[evaluate(t,x) for x in corners]
 norm=lambda x:max(abs(x[i])/w[i] for i in range(n))
 observed=max(norm([out_t[k][i]-out_s[k][i] for i in range(n)]) for k in range(len(corners)))
 assert observed==Q(v['nu_pair'])
 A=[[Q(a) for a in row] for row in c['gain_upper']]
 alpha=max(norm([sum((A[i][j]*x[j] for j in range(n)),Q(0)) for i in range(n)])/R for x in corners)
 assert alpha==Q(v['alpha'])
 ci,si,ti=identity('contract',c),identity('affine_map',s),identity('affine_map',t)
 assert (ci,si,ti)==(v['contract_identity'],v['source_identity'],v['candidate_identity'])
 assert s['contract_identity']==t['contract_identity']==ci
 assert s['coordinates']==t['coordinates']==c['coordinates']
 reasons=set()
 if t['generation']!=s['generation']+1:reasons.add('generation_not_successor')
 if t['parent_identity']!=si:reasons.add('parent_identity_mismatch')
 for map_index,(label,m,outputs) in enumerate([('source',s,out_s),('candidate',t,out_t)]):
  if any(abs(Q(m['matrix'][i][j]))>A[i][j] for i in range(n) for j in range(n)):
   reasons.add(label+'_gain_exceeds_common_upper')
  ordinary=[];robust=[]
  for i in range(n):
   maximum=max(abs(y[i]) for y in outputs)
   margin=R*w[i]-maximum
   physical=margin-eps*w[i]
   row=v['invariance_rows'][map_index*n+i]
   assert row['map_label']==label and row['coordinate']==c['coordinates'][i]
   assert (Q(row['maximum_output_magnitude']),Q(row['box_limit']),Q(row['ordinary_margin']),Q(row['physical_error_margin']))==(maximum,R*w[i],margin,physical)
   ordinary.append(margin);robust.append(physical)
  if min(ordinary)<0:reasons.add(label+'_not_box_invariant')
  if min(robust)<0:reasons.add(label+'_physical_error_not_box_invariant')
 if alpha>=1:
  reasons.add('common_upper_not_contractive')
  assert all(v[k] is None for k in ('nu_max','computed_pair_floor','computed_budget_floor'))
 else:
  gap=1-alpha
  floor=lambda nu:(Q(c['H'])+alpha*c['D'])*nu/(gap*gap)+(eps+c['P']*nu)/gap
  assert frac(v['computed_pair_floor'])==floor(observed)
  if floor(Q(0))>E:
   reasons.add('infeasible_error_budget')
   assert v['nu_max'] is None and v['computed_budget_floor'] is None
  else:
   cap=Q(v['nu_max'])
   assert cap>=0 and floor(cap)==Q(v['computed_budget_floor'])==E
   if floor(observed)>E:reasons.add('drift_budget_exceeded')
 assert set(v['rejection_codes'])==reasons
 assert v['accepted']==(not reasons)
 assert v['production_adoption'] is False
 checked.append(dict(path=where,dimension=n,vertices=len(corners),accepted=v['accepted'],
  nu_pair=str(observed),rejection_codes=sorted(reasons)))
report=dict(schema='hepta.affine-admission.independent-saved-verdict-review.v1',
 reviewed_utc=datetime.now(timezone.utc).isoformat(),python_optimize=sys.flags.optimize,python_version=sys.version,
 prior_review_sha256='d75a5c909c657f711c08e2b3b6aee30f71be284cf380dd8181666aac2eb6dc88',
 prior_review_scope='Preceding stored-verdict pass retained; its runtime optimization flag was not recorded. This controlled replay supplies the final arithmetic validation.',reviewer='root; distinct from the implementation author',
 source_sha256=sha(SRC/'affine_admission.py'),qualifier_sha256=sha(SRC/'qualify.py'),
 raw_results_sha256=sha(SRC/'results_mac_v1/RESULTS.json'),raw_results_bytes=(SRC/'results_mac_v1/RESULTS.json').stat().st_size,
 source_archive_sha256=sha(SRC/'delivery.tar.gz'),archive_member_bytes_verified=members,
 original_author_groups=22,original_author_failures=0,
 saved_verdicts_recomputed=len(checked),total_vertex_sets_evaluated=sum(x['vertices'] for x in checked),
 method='Enumerate every box vertex for each stored 1D/2D verdict; independently evaluate both affine maps, difference supremum, robust domain margins, full data identities and direct tracking-floor policy.',
 cases=checked,all_checks_passed=True,blocking_findings=[],
 proof_review=['Weighted-box difference formula is exact.',
 'Common gain and actual physical-error invariance are checked for both maps.',
 'Budget inversion has a positive denominator, rejects negative numerator and handles alpha=0.',
 'A same-clock aggregate change must be tested as one endpoint change.',
 'Uniform sequence bound requires the same full contract, real current parent, and externally enforced H/D/P/error/history assumptions.',
 'P times nu is a comparison error, not an additional physical perturbation for domain checks.'],
 limits=['Original malformed-input and 64-dimensional checks were read, not rerun by root.',
 'The author test plan was not rerun; no new trajectories, models, native calls or training.',
 'The checker is advisory and does not enforce runtime adoption, task quality, semantic alignment or scheduling.',
 'Stored verdict recomputations and vertices are arithmetic checks, not independent scientific samples.'],
 verifier_source_sha256=sha(pathlib.Path(__file__)))
OUT.write_text(json.dumps(report,ensure_ascii=True,indent=2,sort_keys=True)+'\n')
print(json.dumps(dict(all_checks_passed=True,saved_verdicts=len(checked),vertex_sets=sum(x['vertices'] for x in checked),
 report_bytes=OUT.stat().st_size,report_sha256=sha(OUT)),sort_keys=True))
