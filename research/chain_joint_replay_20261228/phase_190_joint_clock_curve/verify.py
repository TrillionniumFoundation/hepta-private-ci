"""Offline receipt and high-precision curve checks. Does not run the model."""
from pathlib import Path
from decimal import Decimal as D,localcontext
import base64,hashlib,io,csv,json,zlib
here=Path(__file__).resolve().parent
def need(t,n):
 if not t:raise ValueError(n)
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+bytes([0])+b).hexdigest()
def validate_curve(rows,sig):
 # Avoid the quadratic root formula. Solve the first-order condition directly on [0,1/4].
 need(len(rows)==401,'grid size')
 with localcontext()as ctx:
  ctx.prec=54
  K=D(55)/144;A=D(51)/160;Z=(-A/4).exp();crit=K*K*A*(1-Z)/2
  def terminal(x):return K*K*((-A*x).exp()-Z)**2
  def derivative(x,p):
   u=(-A*x).exp()
   return p-K*K*A*u*(u-Z)/2
  one=(terminal(D(1))+3*terminal(D(0)))/4
  errors={};before=None;gain=None;residual=D(0)
  for i,r in enumerate(rows):
   need(r['source_theory_sha256']==sig,'theory')
   frac=D(i)/400;p=crit*frac
   lo=D(0);hi=D(1)/4
   for _ in range(81):
    q=(lo+hi)/2
    if derivative(q,p)>0:hi=q
    else:lo=q
   q=D(0)if i==400 else D(1)/4 if i==0 else (lo+hi)/2
   cost=terminal(q)+p*q*4
   vals=[frac,p,crit,1,1,q,q,q,q,1-4*q,4*q,terminal(q),p*q*4,cost,one,one+p]
   names='normalized_price service_price price_critical service_budget horizon q_text q_audio q_image q_video q_idle service_spent mean_terminal_error service_charge total_cost onehot_mean_terminal_error onehot_total_cost'.split()
   for name,v in zip(names,vals,strict=True):
    delta=abs(D(r[name])-v)
    need(delta< D('2e-15'),name)
    errors[name]=max(delta,errors.get(name,D(0)))
   z=D(r['q_text'])
   residual=max(residual,abs(derivative(z,p)))
   need(before is None or before>z,'monotone');before=z
   need(r['solution_kind']==('relative_face_boundary_limit' if i==0 else 'idle_vertex_boundary_limit' if i==400 else 'finite_softmax_interior'),'endpoint')
   need(cost<one+p,'cost')
   gain=one+p-cost if gain is None else min(gain,one+p-cost)
  return dict(points=len(rows),columns=len(names),max_abs=float(max(errors.values())),max_derivative=float(residual),min_onehot_gap=float(gain))
def check(b):
 obj=lambda p:json.loads(b[p])
 pins=[]
 for i in [189,190]:
  d=obj('delta'+str(i)+'.json')
  need(d['newh']==obj('mains'+str(i)+'.json')['heads'][1][1] and d['total']==len(d['changes']) and d['changes'][-1]==d['newh'],'head')
  for t in d['files']:need(blob(b[t['filename']])==t['sha'],'git '+t['filename'])
  pins.append([d['newh'],d['total'],len(d['files'])])
 need(obj('delta190.json')['oldh']==pins[0][0],'linear')
 path='experiments/multimodal_output_portfolio/joint_clock_hcsn_20261228/'
 a=obj(path+'ARTIFACTS_SHA256.json');c=obj(path+'CLOUD_VERIFICATION.json')
 r=obj(c['public_execution_receipt']['path']);q=obj(path+'QUALIFICATION.json')
 for sub,group in [('files',path),('dependencies',''),('related_files','')]:
  for n,t in a[sub].items():
   f=b[group+n];need(t==dict(bytes=len(f),sha256=sha(f)),n)
 for n,v in c['sources'].items():
  need(r['scientific_source_sha256']['science_repo/'+n]==v['sha256']==sha(b[n]),'source')
 for n,v in c['archives'].items():
  need(r['artifact_manifest'][n]==dict(sha256=v['sha256'],size=v['bytes']),'archive declarations')
 need(r['state']=='COLLECTED'and r['outcome']['compute_succeeded']is True and len(r['qualification_steps'])==1,'cloud')
 t=r['qualification_steps'][0]
 need(t['exit_code']==0 and t['timed_out']is False,'exit')
 for s in ['stdout','stderr']:need(t[s+'_sha256']==sha(b[path+'qualification_'+s+'.log']),'log')
 u=obj(path+'qualification_stdout.log')
 need(q['passed']is True and q['source_sha256']==u['source_sha256']and q['simultaneous_calibration']==u['calibration'],'summary')
 need([(i['horizon'],i['masks'])for i in q['structural']['profiles']]==[(1,15),(5,15),(64,15)],'profiles')
 fd=q['gradient']['finite_difference']
 need([x['eta']for x in fd]==[0,1e-8,1.0],'risks')
 for x in fd:
  e=x['directions'];need(len({v['parameter']for v in e})==x['directions_checked']==len(e)==29,'directions')
  need(all(abs(v['directional_autograd']-v['five_point_difference'])==v['absolute_error']for v in e),'delta')
  need(max(v['absolute_error']for v in e)==x['maximum_absolute_error'],'max')
 need(max(x['maximum_absolute_error']for x in fd)==u['directional_gradient_error'],'max reported')
 need(max(i['max_matrix_exp_state_error']for i in q['structural']['profiles'])==u['matrix_state_error'],'state')
 train=[]
 for x in q['finite_input_training']['runs']:
  h=x['history'];need([i['step']for i in h]==list(range(26)) and x['update_count']==25 and x['uniform_input_count']==15,'steps')
  need(x['gradient_tensor_counts']==[29]*25,'grads')
  need(all(0<=v['mean_service_spent']<=1 for v in h),'spent')
  costs=[v['root_cost']for v in h]
  need(sum(m<n for m,n in zip(costs,costs[1:]))==x['root_cost_increases'] and x['final_cost_improved']==(costs[-1]<costs[0]),'history')
  train.append([x['seed'],costs[0],costs[-1]])
 need([x[1:]for x in train]==u['training_cost_pairs'],'pairs')
 rows=list(csv.DictReader(io.StringIO(b[path+'analytic_service_portfolio.csv'].decode())))
 curve=validate_curve(rows,sha(b[path+'THEORY_ZH.md']))
 return dict(heads=pins,curve=curve,training_only=train,held_out_generations=0,events=87,archive_payload_rechecked=False,source_manifest_entries=sum(len(a[k])for k in ['files','dependencies','related_files']),rerun_training=False,release=False)
def load():
 d=json.loads(zlib.decompress(base64.b64decode((here/'inputs.zb64').read_bytes(),validate=True)))
 return {k:base64.b64decode(v,validate=True)for k,v in d.items()}
if __name__=='__main__':print(json.dumps(check(load()),sort_keys=True,indent=2))
