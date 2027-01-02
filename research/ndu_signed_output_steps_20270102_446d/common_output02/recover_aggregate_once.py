"""Recover deterministic aggregates lost with /tmp; no new model or coordinate work."""
import argparse,datetime,json,resource,signal,struct,sys,time
from pathlib import Path
from fractions import Fraction as Q
from exact_helpers import require,sha,fraction,encode,units,write_once
ROOT=Path(__file__).resolve().parent
BETA=Q(3602879701896397,1<<55)
GROUPS=('george','jackson','lucas','nicolas')
def qword(r):
 w=int(r['word_hex'],16);v=struct.unpack('<d',struct.pack('<Q',w))[0]
 require(v.hex()==r['float_hex'],'saved word binding');return Q(units(w),1<<1074)
def solve(D):
 a=[list(r)+[Q(1)] for r in D];swaps=0
 for j in range(4):
  pivot=next((k for k in range(j,4) if a[k][j]),None)
  require(pivot is not None,'singular fixed D: no common candidate')
  if pivot!=j:a[j],a[pivot]=a[pivot],a[j];swaps+=1
  scale=a[j][j];a[j]=[x/scale for x in a[j]]
  for k in range(4):
   if k!=j:
    scale=a[k][j];a[k]=[x-scale*y for x,y in zip(a[k],a[j])]
 v=[r[4] for r in a]
 require(all(sum((D[i][j]*v[j] for j in range(4)),Q(0))==1 for i in range(4)),'linear residual')
 return v,swaps
def run(data,result):
 saved=json.loads(data['EXACT_OOF_RAYS.private.json']);manifest=json.loads(data['INPUT_MANIFEST.json'])
 previous=json.loads(data['PREVIOUS_ROUNDING_RESULT.json'])
 require(previous['passed'] and previous['input_identity_before_after_equal'],'prior actual complete')
 require(previous['work']['source_words_checked']==1048576 and previous['work']['target_words_verified']==219723,'prior range checks')
 require(len(saved['rays'])==4 and len(saved['lengths'])==64,'fixed rays')
 records=manifest['speech']['split_records']['train']['selected_records'];require(len(records)==64,'metadata rows')
 indices={g:[i for i,r in enumerate(records) if r['speaker']==g] for g in GROUPS}
 require(all(len(ii)==16 for ii in indices.values()),'four sources of sixteen')
 require(sorted(i for ii in indices.values() for i in ii)==list(range(64)),'partition')
 A=[];q=[];C=[fraction(x) for x in saved['rays'][0]['mse_C']]
 require(len(C)==64 and all(0<=x<=1 for x in C),'target range')
 Y=[-Q(1,4)-x/2 for x in C]
 for k,ray in enumerate(saved['rays']):
  require(ray['index']==k,'ray order');require([fraction(x) for x in ray['mse_C']]==C,'common C')
  require([fraction(x) for x in ray['speech_y_zero']]==Y,'common baseline')
  aa=[fraction(x) for x in ray['mse_A']];qq=[fraction(x) for x in ray['mse_Q']]
  require(len(aa)==len(qq)==64 and all(0<=x<=1 for x in qq),'ray range')
  require(all(aa[i]*aa[i]<=C[i]*qq[i] for i in range(64)),'Cauchy')
  A.append(aa);q.append(qq)
 y0=[qword(x) for x in previous['baseline_quality_words']]
 require(len(y0)==64 and all(-4<=x<=0 for x in y0),'baseline box');diagnostic=[]
 for k,row in enumerate(previous['rows']):
  require(row['index']==k and len(row['row_results'])==64,'prior order')
  y1=[qword(x['quality']) for x in row['row_results']];require(all(-4<=x<=0 for x in y1),'candidate box')
  for g,ii in indices.items():
   s=sum((y0[i] for i in ii),Q(0))/16;delta=[y1[i]-y0[i] for i in ii]
   d=sum(delta,Q(0))/32;h=sum((y0[i]*z for i,z in zip(ii,delta)),Q(0))/32
   e2=sum((z*z for z in delta),Q(0))/32
   vm=[2*h+e2-2*mu*d-d*d for mu in ((s-4)/2,s/2)];vlo,vhi=min(vm),max(vm)
   lo=d-(BETA*vhi/2 if vhi>=0 else 2*BETA*vhi/9)
   hi=d-(2*BETA*vlo/9 if vlo>=0 else BETA*vlo/2);require(lo<=hi,'interval')
   diagnostic.append({'ray_index':k,'group':g,'F_lower':lo,'F_upper':hi,
    'sign':'positive' if lo>0 else 'negative' if hi<0 else 'unresolved',
    'display_lower':format(float(lo),'.17g'),'display_upper':format(float(hi),'.17g')})
 result['recovered_previous_actual_groups']=diagnostic
 D=[];H=[];Qs=[];S=[]
 for g in GROUPS:
  ii=indices[g]
  D.append([sum((A[k][i] for i in ii),Q(0))/32 for k in range(4)])
  H.append([sum((Y[i]*A[k][i] for i in ii),Q(0))/32 for k in range(4)])
  Qs.append([sum((q[k][i] for i in ii),Q(0))/32 for k in range(4)])
  S.append(sum((Y[i] for i in ii),Q(0))/16)
 v,swaps=solve(D);norm=sum(map(abs,v),Q(0));require(norm>0,'norm')
 exact_w=[x/norm for x in v];scaled=[int(x*(1<<52)) for x in exact_w]
 binary_w=[Q(x,1<<52) for x in scaled];candidates=[]
 for label,w in [('exact_normalized',exact_w),('binary52_towards_zero',binary_w)]:
  l1=sum(map(abs,w),Q(0));require(0<l1<=1,'l1');groups=[]
  for gi,g in enumerate(GROUPS):
   d=sum((D[gi][j]*w[j] for j in range(4)),Q(0));h=sum((H[gi][j]*w[j] for j in range(4)),Q(0))
   qb=l1*sum((abs(w[j])*Qs[gi][j] for j in range(4)),Q(0))
   gamma=min((1+th*mu)*d-th*h for th in (4*BETA/9,BETA) for mu in ((S[gi]-4)/2,S[gi]/2))
   groups.append({'name':g,'d':d,'h':h,'q_cauchy':qb,'gamma_own_box':gamma})
  mubox=((min(S)-4)/2,max(S)/2)
  ga=min((1+th*mu)*g['d']-th*g['h'] for g in groups for th in (4*BETA/9,BETA) for mu in mubox)
  dm=min(g['d'] for g in groups);qm=max(g['q_cauchy'] for g in groups);alpha=None;lo=None
  if ga>0 and dm>0 and qm>0:
   cap=min(Q(1),ga/((1+8*BETA)*qm),dm/qm);alpha=Q(1)
   while alpha>cap:alpha/=2
   lo=alpha*ga-(1+8*BETA)*qm*alpha*alpha/2
  candidates.append({'label':label,'weights':w,'l1':l1,'groups':groups,'uniform_mu_box':mubox,
   'uniform_gamma':ga,'uniform_cauchy_alpha':alpha,'uniform_cauchy_F_lower':lo,
   'display_weights':[format(float(x),'.17g') for x in w]})
 result.update(group_indices=indices,group_order=GROUPS,D=D,H=H,Q_by_group_and_ray=Qs,
  baseline_source_means=S,candidates=candidates,binary52_integer_coefficients=scaled,
  exact_D_residual_zero=True,row_swaps=swaps,recovery_only=True,
  new_independent_scientific_replication=False,
  work={'recovered_saved_quality_words':320,'recovered_saved_group_intervals':16,
   'recovered_exact_4_by_4_solves':1,'raw_coordinate_products':0,'new_model_calls':0,
   'new_training':0,'new_validation_test_numeric_reads':0})
def main():
 p=argparse.ArgumentParser();p.add_argument('--freeze-sha256',required=True);args=p.parse_args()
 raw=(ROOT/'RECOVERY_FREEZE.json').read_bytes();require(sha(raw)==args.freeze_sha256,'freeze')
 fr=json.loads(raw)
 for n,pin in fr['sources'].items():
  b=(ROOT/n).read_bytes();require(len(b)==pin['bytes'] and sha(b)==pin['sha256'],'source '+n)
 out=ROOT/'recovery_execution01';out.mkdir(exist_ok=False);t=time.perf_counter();cpu=time.process_time()
 write_once(out/'STARTED.json',{'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
  'freeze_sha256':args.freeze_sha256,'automatic_retry':False,'recovery_only':True})
 res={'schema':'hepta.m02.temp-loss-deterministic-recovery.v2','passed':False,'freeze_sha256':args.freeze_sha256}
 try:
  resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20));resource.setrlimit(resource.RLIMIT_CPU,(10,10))
  signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('wall limit')));signal.alarm(20)
  data={}
  for n,pin in fr['inputs'].items():
   b=Path(pin['path']).read_bytes();require(len(b)==pin['bytes'] and sha(b)==pin['sha256'],'input '+n);data[n]=b
  run(data,res)
  require(all(Path(fr['inputs'][n]['path']).read_bytes()==b for n,b in data.items()),'input changed')
  require(all(sha((ROOT/n).read_bytes())==p['sha256'] for n,p in fr['sources'].items()),'source changed')
  res.update(passed=True,error=None,input_identity_before_after_equal=True)
 except BaseException as e:
  res['error']=type(e).__name__+': '+str(e);raise
 finally:
  signal.alarm(0);res['runtime']={'seconds':time.perf_counter()-t,'cpu_seconds':time.process_time()-cpu,'python':sys.version}
  write_once(out/'RESULT.json',res)
 print(json.dumps({'passed':True,'recovery_only':True,'group_counts':{s:sum(x['sign']==s for x in res['recovered_previous_actual_groups']) for s in ('positive','negative','unresolved')},'weights':res['candidates'][1]['display_weights'],'seconds':res['runtime']['seconds']}))
if __name__=='__main__':main()
