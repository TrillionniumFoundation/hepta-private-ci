"""Exact after-only causal audit of every joint-regression world."""
import os,resource,signal,time
resource.setrlimit(resource.RLIMIT_CPU,(20,21));resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
resource.setrlimit(resource.RLIMIT_FSIZE,(4194304,4194304));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
signal.alarm(30)
from pathlib import Path
from fractions import Fraction as F
import collections,gzip,hashlib,importlib,json,stat,struct,sys
sys.set_int_max_str_digits(0)
ROOT=Path('/home/qian-qi/.local/share/hepta-research/wsp601614-four-arm-full-policy-v96-v1')
OUT=ROOT/'causal_joint_regressions_v1'
OUT.mkdir(mode=0o700)
START,CPU=time.monotonic(),time.process_time()
COUNTS=collections.Counter();READS={};OUTPUTS={}
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def token(st):return tuple(getattr(st,k) for k in ('st_dev','st_ino','st_mode','st_nlink','st_size','st_mtime_ns','st_ctime_ns'))
def read(p,e):
 st=p.lstat();assert stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_size<=4<<20
 with os.fdopen(os.open(p,os.O_RDONLY|os.O_NOFOLLOW),'rb') as f:
  assert token(os.fstat(f.fileno()))==token(st)
  b=f.read(st.st_size+1)
  assert token(os.fstat(f.fileno()))==token(st)
 assert token(p.lstat())==token(st) and pin(b)=={k:e[k] for k in ('bytes','sha256')}
 READS[str(p)]={**pin(b),'token':list(token(st))};return b
def load(p,e):
 b=read(p,e)
 return json.loads(gzip.decompress(b) if b.startswith(b'\x1f\x8b') else b)
def save(name,obj):
 b=(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
 assert len(b)<=4<<20 and sum(x['bytes'] for x in OUTPUTS.values())+len(b)<=8<<20
 with (OUT/name).open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 OUTPUTS[name]=pin(b);return pin(b)
def scalar(v):return {'exact':str(v),'display':float(v)}
r=load(ROOT/'evaluation/RESULT.json',{'bytes':30932,'sha256':'8c7efe13b5d081cb3955bde67dd30424a6277161f01cc34c3f3e1493579ce285'})
cfg=load(ROOT/'evaluation/CONFIGURATION.json',r['artifacts_before_result']['CONFIGURATION.json'])
droot=Path(cfg['dataset_root']);d=load(droot/cfg['dataset']['file'],cfg['dataset'])
mroot=Path(cfg['materials_root'])/'evaluator'
pins={'value_core.py':{'bytes':14774,'sha256':'2f0127f8c9207a15047ec1a46fb6ecefcede8eab64f24c9f616bb2d701c0e82f'},'exact_graph.py':{'bytes':4131,'sha256':'9f94551099b699562c22769e67b5433daed2c62de7ebdf66d7b1bfa077786e7a'}}
for n,e in pins.items():read(mroot/n,e)
sys.path.insert(0,str(mroot))
import value_core as core
import exact_graph as graph
assert Path(core.__file__)==mroot/'value_core.py' and Path(graph.__file__)==mroot/'exact_graph.py'
names=('parent','q','b','qb')
acts={n:read(ROOT/'evaluation'/r['actions'][n]['file'],r['actions'][n]) for n in names}
scores={n:gzip.decompress(read(ROOT/'evaluation'/r['scores'][n]['artifact']['file'],r['scores'][n]['artifact'])) for n in names}
selected=[]
for case in d['cases']:
 name='worlds/'+case['name']+'.json.gz'
 row=load(ROOT/'evaluation'/name,r['artifacts_before_result'][name])
 bad=[law for law in ('learned','independent') if F(row['laws'][law]['qb']['value'])<F(row['laws'][law]['parent']['value'])]
 if bad:selected.append((case,row,bad))
assert 1<=len(selected)<=9
save('PROTOCOL_ACTUAL_SELECTION.json',{'schema':'all-negative-joint-worlds-causal-v1','selection_rule':'All original177 worlds where QB root mean is lower than parent under either fixed law; no endpoint change.',
 'selected':[{'name':c['name'],'laws':laws,'states':c['states']} for c,row,laws in selected],
 'max_worlds':9,'max_backward_passes':72,'max_forward_occupancy_passes':72,'max_firsthit_passes':54,
 'new_Actor_or_feature_or_PMF_calls':0,'new_training_or_weights':0,'CPU_soft_hard':[20,21],'wall_seconds':30})
def occupancy(law,policy):
 COUNTS['forward_occupancy_passes']+=1
 assert COUNTS['forward_occupancy_passes']<=72
 dd=[F(0)]*law['n'];dd[0]=F(1)
 for i,a in enumerate(policy):
  if a not in (0,4,5):
   for probability,j,fee in law['edges'][i][a]:dd[j]=core.bounded(dd[j]+dd[i]*probability)
 return dd
def firsthit(law,policy,base):
 COUNTS['firsthit_passes']+=1;assert COUNTS['firsthit_passes']<=54
 dd=[F(0)]*law['n'];dd[0]=F(1);hits={}
 for i,a in enumerate(policy):
  if a!=base[i]:
   if dd[i]:hits[i]=dd[i]
   dd[i]=F(0)
  elif a not in (0,4,5):
   for probability,j,fee in law['edges'][i][a]:dd[j]=core.bounded(dd[j]+dd[i]*probability)
 return hits
def action_adv(law,i,a,V):
 if a in (0,4,5):return law['rewards'][i][a]-V[i]
 return core.bounded(sum((p*(V[j]-fee) for p,j,fee in law['edges'][i][a]),F(0))-V[i])
summaries=[]
for case,saved,negative_laws in selected:
 assert time.process_time()<18 and time.monotonic()-START<27
 world=load(droot/case['world']['file'],case['world'])
 start,n=case['start'],case['states'];pol={k:acts[k][start:start+n] for k in names}
 detail={'name':case['name'],'states':n,'negative_laws':negative_laws,'laws':{}}
 for lawname in ('learned','independent'):
  posterior=[F(x) for x in world['raw_laws'][lawname]['posterior']]
  law=graph.posterior_canonical(core.parse_law(world['raw_laws'][lawname],world['states'],world['masks']),posterior)
  COUNTS['law_parses']+=1
  values={};occ={}
  for k in names:
   COUNTS['backward_passes']+=1;assert COUNTS['backward_passes']<=72
   V,hit,calls,continuation=core.evaluate_policy(law,pol[k],set())
   assert V[0]==F(saved['laws'][lawname][k]['value']) and calls[0]==F(saved['laws'][lawname][k]['calls'])
   values[k]=V;occ[k]=occupancy(law,pol[k])
   assert sum(occ[k],F(0))==calls[0]
  A={k:[action_adv(law,i,a,values['parent']) for i,a in enumerate(pol[k])] for k in names}
  assert all(x==0 for x in A['parent'])
  for k in names:
   assert sum((dd*aa for dd,aa in zip(occ[k],A[k])),F(0))==values[k][0]-values['parent'][0]
  action_term=sum((dd*(aa-aq-ab) for dd,aa,aq,ab in zip(occ['qb'],A['qb'],A['q'],A['b'])),F(0))
  q_occ=sum(((a-b)*v for a,b,v in zip(occ['qb'],occ['q'],A['q'])),F(0))
  b_occ=sum(((a-b)*v for a,b,v in zip(occ['qb'],occ['b'],A['b'])),F(0))
  interaction=values['qb'][0]-values['q'][0]-values['b'][0]+values['parent'][0]
  assert action_term+q_occ+b_occ==interaction
  hits={k:firsthit(law,pol['qb'],pol[k]) for k in ('parent','q','b')}
  rows=[]
  for i in range(n):
   if occ['qb'][i]>0 and A['qb'][i]<0:
    rows.append({'state_index':i,'global_state_index':start+i,'state':world['states'][i],
     'actions':{k:pol[k][i] for k in names},
     'scores':{k:list(struct.unpack_from('<6d',scores[k],48*(start+i))) for k in names},
     'occupancy':{k:scalar(occ[k][i]) for k in names},'parent_advantage':{k:scalar(A[k][i]) for k in names},
     'joint_weighted_parent_advantage':scalar(occ['qb'][i]*A['qb'][i]),
     'joint_first_disagreement_mass':{k:scalar(hits[k].get(i,F(0))) for k in hits},
     'joint_only_new_action':pol['parent'][i]==pol['q'][i]==pol['b'][i] and pol['qb'][i]!=pol['parent'][i],
     'parent_action_has_exact_zero_parent_advantage':True})
  neg=sum((occ['qb'][i]*A['qb'][i] for i in range(n) if A['qb'][i]<0),F(0))
  pos=sum((occ['qb'][i]*A['qb'][i] for i in range(n) if A['qb'][i]>0),F(0))
  assert neg+pos==values['qb'][0]-values['parent'][0]
  item={'root_values':{k:scalar(values[k][0]) for k in names},'joint_minus_parent':scalar(neg+pos),
   'negative_occupancy_advantage':scalar(neg),'positive_occupancy_advantage':scalar(pos),
   'interaction':scalar(interaction),'same_state_action_competition':scalar(action_term),
   'Q_occupancy_migration':scalar(q_occ),'B_occupancy_migration':scalar(b_occ),
   'first_disagreement_probability':{k:scalar(sum(v.values(),F(0))) for k,v in hits.items()},
   'reachable_joint_negative_advantage_states':len(rows),
   'reachable_joint_only_negative_states':sum(x['joint_only_new_action'] for x in rows),
   'negative_contributors':rows}
  detail['laws'][lawname]=item
  summaries.append({'world':case['name'],'law':lawname,**{k:v for k,v in item.items() if k!='negative_contributors'}})
 save(case['name']+'.json',detail)
for path,e in READS.items():assert list(token(Path(path).lstat()))==e['token']
result={'schema':'exact-four-arm-joint-regression-causality-v1','completed':True,'source_result':pin((ROOT/'evaluation/RESULT.json').read_bytes()),
 'selection_is_exposed_development_diagnostic':True,'new_Actor_or_hidden_or_PMF_calls':0,'new_weights_or_training':0,
 'counts':dict(COUNTS),'worlds':len(selected),'summaries':summaries,'reads':READS,'outputs_before_result':OUTPUTS.copy(),
 'CPU_seconds':time.process_time()-CPU,'wall_seconds':time.monotonic()-START,
 'scope':'Expected reward and expected calls only. This unaugmented occupancy decomposition does not assert a CVaR decomposition.'}
assert time.process_time()<19 and time.monotonic()-START<29
identity=save('RESULT.json',result)
print(json.dumps({'completed':True,'result':identity,'worlds':len(selected),'counts':dict(COUNTS),'CPU_seconds':time.process_time()-CPU,'wall_seconds':time.monotonic()-START},sort_keys=True))
