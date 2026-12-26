"""Independent after-only audit of all fixed four-arm outputs; stdlib only."""
import os,resource,signal,time
resource.setrlimit(resource.RLIMIT_CPU,(20,21))
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
resource.setrlimit(resource.RLIMIT_FSIZE,(4194304,4194304))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
signal.alarm(30)
from pathlib import Path
import array,collections,gzip,hashlib,json,math,stat,sys,zipfile
from fractions import Fraction as F
sys.set_int_max_str_digits(0)
START,CPU=time.monotonic(),time.process_time()
ROOT=Path('/home/qian-qi/.local/share/hepta-research/wsp601614-four-arm-full-policy-v96-v1')
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def read(path,entry,cap=16<<20):
 st=path.lstat();assert stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_size<=cap
 b=path.read_bytes();after=path.lstat()
 assert all(getattr(after,k)==getattr(st,k) for k in ('st_mode','st_ino','st_dev','st_nlink','st_uid','st_gid','st_size','st_mtime_ns','st_ctime_ns')) and pin(b)=={k:entry[k] for k in ('bytes','sha256')}
 return b
archive=read(ROOT/'COMPLETE_OUTPUT_ORIGINALS_v1.private.zip',{'bytes':6884966,'sha256':'85664b84c8f3bf915b8cd9125e8621b9ad9835bebd57848611ee7ec6d586dd85'})
with zipfile.ZipFile(ROOT/'COMPLETE_OUTPUT_ORIGINALS_v1.private.zip') as z:
 assert z.testzip() is None and len(z.infolist())==198
 manifest=json.loads(z.read('ORIGINAL_OUTPUT_MANIFEST.json'))
 data={n:z.read(n) for n in manifest['files']}
 for n,b in data.items():assert pin(b)==manifest['files'][n] and b==(ROOT/'evaluation'/n).read_bytes()
assert len(data)==197
r=json.loads(data['RESULT.json']);final=json.loads(data['FINALIZATION.json']);cfg=json.loads(data['CONFIGURATION.json'])
assert r['completed'] and final['completed'] and final['science_after_RESULT'] is False
assert {k:final['result'][k] for k in ('bytes','sha256')}==pin(data['RESULT.json'])
dr=Path(cfg['dataset_root'])
dataset=json.loads(read(dr/cfg['dataset']['file'],cfg['dataset']))
maskentry=dataset['global_arrays']['masks'];masks=read(dr/maskentry['file'],maskentry,4<<20)
assert len(masks)==76984*6
bad={law:gzip.decompress(read(dr/e['file'],e,4<<20)) for law,e in cfg['bad_masks'].items()}
acts={n:data['actions/'+n+'.u8'] for n in ('parent','q','b','qb')}
scores={}
scorebytes={}
for n in acts:
 b=gzip.decompress(data['scores/'+n+'.f64le.gz'])
 assert pin(b)==r['scores'][n]['uncompressed'] and len(b)==76984*48
 scorebytes[n]=b
 aa=array.array('d');aa.frombytes(b)
 assert aa.itemsize==8 and sys.byteorder=='little'
 scores[n]=aa
 assert len(acts[n])==76984
cnt=collections.Counter();badcounts={n:{law:0 for law in bad} for n in acts}
novel=cancelled=impossible=eligible=0
for i in range(76984):
 row=6*i;off=48*i
 for n in acts:
  q=scores[n][row:row+6];assert all(math.isfinite(v) for v in q)
  legal=[j for j in range(6) if masks[row+j]]
  winner=max(legal,key=lambda j:q[j]);assert winner==acts[n][i]
  for law in bad:badcounts[n][law]+=bad[law][row+winner]
 for x,y in (('parent','b'),('q','qb')):
  assert scorebytes[x][off:off+32]==scorebytes[y][off:off+32]
 for x,y in (('parent','q'),('b','qb')):
  assert scorebytes[x][off+32:off+48]==scorebytes[y][off+32:off+48]
 t=tuple(acts[n][i] for n in ('parent','q','b','qb'));cnt[t]+=1
 novel+=t[0]==t[1]==t[2] and t[3]!=t[0]
 cancelled+=t[3]==t[0] and (t[1]!=t[0] or t[2]!=t[0])
 if masks[row] and masks[row+4] and masks[row+5] and all(scores[n][row]==0 and scores[n][row+4]==-scores[n][row+5] for n in acts):
  eligible+=1;impossible+=t[1]!=t[0] and t[2]!=t[0] and t[3]==t[0]
assert badcounts==r['actual_BAD_counts']
assert [{'actions':list(k),'count':v} for k,v in sorted(cnt.items())]==r['action_contingency_parent_q_b_qb']
assert impossible==0
stats=json.loads(gzip.decompress(data['ALL_COMPARISONS.json.gz']))
rows=[json.loads(gzip.decompress(data['worlds/'+c['name']+'.json.gz'])) for c in dataset['cases']]
def cvar(pmf):
 left=F(1,20);loss=F(0)
 for reward,mass in sorted(pmf.items()):
  take=min(left,mass);loss-=reward*take;left-=take
  if left==0:return loss*20
 raise ValueError('incomplete tail')
def scalar(x):
 scale=10**15;lo=x.numerator*scale//x.denominator;hi=-((-x.numerator*scale)//x.denominator)
 return {'display':float(x),'lower_exact':str(F(lo,scale)),'upper_exact':str(F(hi,scale))}
report={}
for law in ('learned','independent'):
 metrics={};values={}
 for name in (*acts,'adam'):
  pool=collections.defaultdict(F);vs=[]
  for row in rows:
   value=row['laws'][law][name];pmf={F(a['payoff']):F(a['mass']) for a in value['pmf']}
   assert len(pmf)==len(value['pmf']) and sum(pmf.values(),F(0))==1
   assert all(-3<=x<=1 and p>=0 for x,p in pmf.items())
   mean=sum((x*p for x,p in pmf.items()),F(0))
   assert mean==F(value['value']) and cvar(pmf)==F(value['cvar95']) and 1<=F(value['calls'])<=7
   for x,p in pmf.items():pool[x]+=p/177
   vs.append(value)
  metrics[name]={'mean':sum((F(v['value']) for v in vs),F(0))/177,
   'calls':sum((F(v['calls']) for v in vs),F(0))/177,'pooled_CVaR95_loss':cvar(pool)}
  values[name]=vs
  for key,value in metrics[name].items():assert value==F(stats[law]['endpoints'][name][key]['exact'])
 comparisons={}
 for name in ('q','b','qb'):
  comparisons[name]={}
  for base in ('parent','adam'):
   m,base_m=metrics[name],metrics[base]
   co={'constant_mean':m['mean']-base_m['mean'],'kappa_coefficient':base_m['pooled_CVaR95_loss']-m['pooled_CVaR95_loss'],'call_cost_coefficient':base_m['calls']-m['calls']}
   old=stats[law]['comparisons'][name][base]
   for k,v in co.items():assert v==F(old['NDU_difference'][k]['exact'])
   dv=[F(v['value'])-F(b['value']) for v,b in zip(values[name],values[base])]
   rv=[F(v['cvar95'])-F(b['cvar95']) for v,b in zip(values[name],values[base])]
   neg=sum(v<0 for v in dv);pos=sum(v>0 for v in dv);risk=sum(v>0 for v in rv)
   assert (neg,pos,risk)==(old['negative_mean_roots'],old['positive_mean_roots'],old['roots_with_CVaR95_increase'])
   worst=min(range(177),key=lambda i:dv[i])
   comparisons[name][base]={'NDU_difference':{k:scalar(v) for k,v in co.items()},
    'dominates_for_all_nonnegative_kappa_call_cost_on_uniform177':all(v>=0 for v in co.values()) and any(v>0 for v in co.values()),
    'positive_mean_worlds':pos,'negative_mean_worlds':neg,'zero_mean_worlds':177-neg-pos,
    'worst_mean_world':rows[worst]['name'],'worst_mean_delta':scalar(dv[worst]),
    'worlds_CVaR95_worsened':risk,'maximum_world_CVaR95_increase':scalar(max(rv))}
 inter={k:metrics['qb'][k]-metrics['q'][k]-metrics['b'][k]+metrics['parent'][k] for k in metrics['parent']}
 for k,v in inter.items():assert v==F(stats[law]['joint_interaction'][k]['exact'])
 report[law]={'endpoints':{n:{k:scalar(v) for k,v in m.items()} for n,m in metrics.items()},
 'comparisons':comparisons,'interaction':{k:scalar(v) for k,v in inter.items()}}
out={'schema':'root-v96-full-policy-saved-output-independent-audit-v1','completed':True,'original_archive':pin(archive),
 'original_files_verified':197,'states_recomputed':76984,'saved_world_endpoint_PMFs_checked':177*2*5,
 'new_Actor_hidden_graph_or_PMF_calls':0,'new_gradient_or_solver_calls':0,
 'numerical_profile_before_after_equal':data['NUMERIC_PROFILE_BEFORE.json']==data['NUMERIC_PROFILE_AFTER.json'],
 'new_joint_only_action_states':novel,'single_change_cancelled_by_joint_states':cancelled,
 'no_return_theorem_applicable_states':eligible,'no_return_theorem_violations':impossible,
 'BAD_counts_recomputed':badcounts,'both_laws':report,'original_finalization':final,
 'scope':'after-only exact audit of exposed development177; no population confirmation or deployment',
 'CPU_seconds':time.process_time()-CPU,'wall_seconds':time.monotonic()-START}
raw=(json.dumps(out,sort_keys=True,indent=2)+'\n').encode()
assert len(raw)<4194304 and time.process_time()<20 and time.monotonic()-START<29
with (ROOT/'SAVED_FULL_FOUR_ARM_ROOT_AUDIT.json').open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
print(json.dumps({'completed':True,'result':pin(raw),'CPU_seconds':time.process_time()-CPU,'wall_seconds':time.monotonic()-START,
 'new_joint_only_states':novel,'cancelled_states':cancelled,'theorem_applicable':eligible,'violations':impossible},sort_keys=True))
