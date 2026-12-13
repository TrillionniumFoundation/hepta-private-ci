"""Self-contained checks of the published aggregate tables. No model or ticks."""
from pathlib import Path
import numpy as np,json,csv,sys,hashlib
D=Path(__file__).resolve().parent
get=lambda p:json.loads((D/p).read_bytes())
def table(p):
 with (D/p).open()as f:return list(csv.DictReader(f))
r=table('device.csv');act=table('actions.csv');c=get('conditional_expanded.json')
assert len(r)==113 and len(act)==83*4*4 and len(set(k['canonical']for k in r))==83
assert {k['canonical']for k in r}==set(c['names'][1:])
byname={k['name']:k for k in r}
for i,n in enumerate(c['names'][1:],1):
 for part in 'BCF':
  assert abs(float(byname[n][part+'_nll'])-c[part]['nll'][i])<1.e-9
for k in act:
 assert 0<=float(k['relative'])<=float(k['absolute'])<=12
 assert float(k['ndu_lo'])<=float(k['ndu_hi'])+1.e-10
 if k['readout']=='v8':assert not float(k['calls'])
 if k['panel'].startswith('F'):assert not float(k['absolute'])
assert c['selected']==['0_joint_2.0','histogram']
assert min(p for p,v in zip(c['F']['adjusted'],c['F']['conditional']) if v<-1.e-10)>.47
g=get('joint_threshold.json');q=get('coupled_bounds.json')
assert g['probe_upper_at_lo']<0<g['margin_at_hi']
assert g['hessian_multiplier_residual'][1]>g['hessian_multiplier_residual'][0]
assert q['coupled_lower']<g['threshold'][0]<g['threshold'][1]<q['first_possible']<q['radius']
assert q['actual_margin']>0 and q['restored']
m=get('mixture.json');M=np.array(m['matrix']);w=np.array(m['primal']);d=np.array(m['dual'])
assert m['total']==332 and m['missing']+sum(p['instances']for p in m['paths'])==332
assert np.isclose(w.sum(),1) and np.isclose(d.sum(),1) and min(w)>=0 and min(d)>=0
assert abs((M@w).min()-(d@M).max())<1e-12 and abs((M@w).min()-m['expectation'])<1e-12
for f in D.glob('qwen_*.receipt.json'):
 a=get(f.name.replace('.receipt',''))
 assert sum(k['changed']for k in a['matrices'])==130188
 assert all(k['source']==k['restored'] for k in a['matrices'])
 b=a['results']
 for k in b['base']:
  if k!='seconds':assert b['base'][k]==b['restore'][k]
 assert hashlib.sha256((D.parent/'cloud/final_tokens.py').read_bytes()).hexdigest()==get(f.name)['source_sha256']
assert hashlib.sha256((D.parent/'cloud/multi_repair.py').read_bytes()).hexdigest()==get('fashion.receipt.json')['source_sha256']
for k,v in get('fashion.json')['methods'].items():
 assert abs(np.mean([r['test']-r['base']for r in v['rows']])-v['average_pp'])<1.e-10
 assert sum(r['strict']for r in v['rows'])==v['retained']
print('Verified 113 runs, 83 distinct weights, 3984 F scenarios, bounds, dual objective and cloud aggregates.')
s=get('siblings.json');assert s['num']==s['distinct']==114
assert all(z['possible_flips']==0 for z in s['panels'].values())
assert s['panels']['F']['omniscient_hits']==17
f=get('free_front.json');assert f[2]['threshold'][1]<g['threshold'][0]
assert f[2]['probe_upper_at_lo']<0<f[2]['margin_at_hi']
assert np.linalg.norm(s['effective_delta'][-1][:2])<f[2]['threshold'][0]
u=get('reach.json')
assert u['call_max']<0 and min(u['critical_mix'][0])>u['alpha']
assert abs(u['unrestricted']['utility']['optimum'][-1]-m['unrestricted']['nominal'])<1.e-8
a=get('alpha.json')
assert sum(v['F']['tested']for v in a.values())==117760
for v in a.values():
 assert v['F']['passing']==v['BC']['passing']==0 and v['C']['passing']>0
 assert v['best']['C']['F'][2]>0
for v in get('calibrate.json').values():
 assert v['F']['selected']>v['F']['histogram']>v['F']['oracle']['min_value']
 assert v['F']['oracle']['gap']<1.e-10
rr=get('routing.json')
assert rr['tables']==4**8 and rr['panels']['F']['distinct_pass']==1 and not rr['joint']['BCF']['passing']
print('Verified 114 sibling summaries, relaxed intervention, policy envelopes, routing and calibration.')
n=get('native.json')
assert n['changed']==675 and n['source']==n['restored'] and n['live_writes']==0
assert n['f']['vs_source']==9 and n['f']['candidate']['hits']==148
assert n['independent_oracle']['changed_f_labels_kept_plan']
assert n['independent_oracle']['torch_hia']['mask']==n['f']['vs_source']
assert n['independent_oracle']['candidate_sha']==n['selected']
assert np.max(n['independent_oracle']['base_and_replayed_max_abs'])<5.e-5
for k in ['v8','sym10','sym25','raw']:assert n['trades'][k+'_F'][1][6]==0
assert sum(c['F']['tested']for c in n['sweep'].values())==3164
assert all(not c['F']['passing']for c in n['sweep'].values())
print('Verified native choice, separate forward and settlement controls.')
q=get('matched_native.json');a=q['methods']['accelerated'];b=q['methods']['dual']
assert q['rounds']==15 and len(q['order'])==15
assert a['selected']==b['selected']==n['selected'] and a['effective_l2_vs_dual']==0
for k,v in q['methods'].items():
 assert len(v['ns'])==q['rounds'] and np.median(v['ns'])==v['median_ns'] and v['restored']
assert a['f']==b['f'] and a['reject_source']==b['reject_source']==9 and a['reject_hist']==b['reject_hist']==63
assert np.all(np.array(a['ns'])>np.array(b['ns']))
assert abs(np.median(np.array(a['ns'])/np.array(b['ns']))-1.45484677346)<1.e-9
v=get('paired.json')['F'];assert len(v)==12
assert v['native_2.0 minus constant']['loss'][1]>0
assert v['native_2.0 minus pgd_ce_2.0']['loss'][1]<0<v['native_2.0 minus pgd_ce_2.0']['loss'][2]
print('Verified 75 timed runs, matched adapter identity and paired score contrasts.')
