"""One bounded original-byte mapping audit. No model, head, optimizer or DP."""
from pathlib import Path
import ast, copy, gzip, hashlib, io, json, os, resource, signal, struct, time, zipfile

ROOT = Path(__file__).resolve().parent
KEY = 'wsp601614-f64-saved13452-mapping-20261220-v1'
SPECS = (
 ('Hepta_Q147_Fixed_Point_Validation_20261220_R1_Private_Result.zip',7270540,'2a8f821d18ba3a3955e61590e2195c5286a78257c7cda273dc0e9d27b1c2b820'),
 ('Hepta_Joint196_Analytic_Ray_20261220_R3_Private_Evidence.zip',23396976,'36b37500c7bd5ac54b82895366613cc4b5afe485d5cd16dc7abad9941d5cd51f'),
 ('Joint196_V1_Diagnostics_Complete_Private_20261217.zip',24171850,'831cf07655e0446f68dad464c8f9a5f0b9fc25ad79a1a4911ef802e17fdffd63'),
)
def sha(b): return hashlib.sha256(b).hexdigest()
def dump(p,d):
 with p.open('x') as f:
  json.dump(d,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
def need(x,m):
 if not x: raise ValueError(m)
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def expire(_s,_f):raise TimeoutError('frozen 20-second wall bound')
def file_pin(spec):
 name,n,h=spec;p=ROOT/name;raw=p.read_bytes();need(len(raw)==n and sha(raw)==h,'archive identity '+name)
 return {'path':name,'bytes':n,'sha256':h}
MEMBERS=[]
def member(z,n):
 raw=z.read(n);MEMBERS.append({'archive':Path(z.filename).name,'member':n,'bytes':len(raw),'sha256':sha(raw)});return raw
def js(z,n):
 raw=member(z,n)
 return json.loads(gzip.decompress(raw) if n.endswith('.gz') else raw)
def npy(npz,name,shape,descr):
 with npz.open(name+'.npy') as f:
  prefix=f.read(8);need(prefix[:6]==b'\x93NUMPY' and prefix[6] in (1,2),'npy magic')
  count=2 if prefix[6]==1 else 4
  size=struct.unpack('<H' if count==2 else '<I',f.read(count))[0];need(size<=4096,'header bound')
  h=ast.literal_eval(f.read(size).decode('latin1'));need(h=={'descr':descr,'fortran_order':False,'shape':shape},'npy contract '+name)
  raw=f.read();extent=1
  for v in shape:extent*=v
  width=1 if descr=='|b1' else 8;need(len(raw)==extent*width,'npy byte extent '+name)
  return raw
def body(model):
 d=copy.deepcopy(model);d['network'].pop('w2');d['network'].pop('b2');return canonical(d)
def word_head(model):
 n=model['network'];need(len(n['w2'])==len(n['b2'])==4,'head rows');out=[]
 for w,b in zip(n['w2'],n['b2']):
  need(len(w)==48,'head width')
  for x in list(w)+[b]:
   need(type(x) in (float,int),'numeric head');raw=struct.pack('<d',x);v=struct.unpack('<Q',raw)[0]
   need((v&0x7fffffffffffffff)<=0x5f30000000000000,'finite declared weight domain');out.append(raw)
 return b''.join(out)
def main():
 resource.setrlimit(resource.RLIMIT_CPU,(5,6));resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,)*2)
 signal.signal(signal.SIGALRM,expire);signal.alarm(20)
 cpu=time.process_time();wall=time.monotonic();out=ROOT/'mapping_execution_v1';out.mkdir(exist_ok=False)
 dump(out/'INTENT.json',{'key':KEY,'PID':os.getpid(),'source_sha256':sha(Path(__file__).read_bytes()),'CPU_soft_hard':[5,6],'wall_seconds':20,'AS_bytes':512*1024**2,'model_head_H_recompute_Actor_DP_optimizer':0})
 result={'schema':'hepta.f64.saved13452.mapping-audit.v1','key':KEY,'status':'STARTED','model_forward_calls':0,'hidden_recomputations':0,'head_evaluations':0,'Actor_calls':0,'DP_calls':0,'optimizer_calls':0,'native_calls':0,'new_candidates':0,'new_checkpoint_files_written':0}
 try:
  result['initial_archives']=[file_pin(s) for s in SPECS]
  with zipfile.ZipFile(ROOT/SPECS[0][0]) as positive,zipfile.ZipFile(ROOT/SPECS[1][0]) as r3,zipfile.ZipFile(ROOT/SPECS[2][0]) as diag:
   drep=member(diag,'diagnostics_v1/DESIGN_REPRESENTATIONS.npz');rrep=member(r3,'r3/inputs/base/diagnostics_v1/DESIGN_REPRESENTATIONS.npz');need(drep==rrep,'original and R3 saved representation bytes')
   metadata=js(r3,'r3/inputs/base/diagnostics_v1/STATE_METADATA.json');need(len(metadata)==13452,'state metadata extent')
   original_metadata=member(diag,'diagnostics_v1/STATE_METADATA.json')
   need(json.loads(original_metadata)==metadata,'original metadata equality')
   prior=js(r3,'r3/inputs/base/results/design33/PRE_SOLVER_RECEIPT.json');need(len(prior['inputs'])==33 and prior['states']==13452,'original world-order receipt')
   with zipfile.ZipFile(io.BytesIO(rrep)) as n:
    h=npy(n,'hidden49',(13452,49),'<f8');masks=npy(n,'masks',(13452,6),'|b1');raw85=npy(n,'raw85',(13452,85),'<f8')
   need(all(v in (0,1) for v in masks),'boolean masks')
   one=struct.pack('<Q',0x3ff0000000000000)
   for i in range(13452):
    row=h[i*392:(i+1)*392];need(row[-8:]==one,'exact +1 bias')
    need(all((v[0]&0x7fffffffffffffff)<=0x3ff0000000000000 for v in struct.iter_unpack('<Q',row[:-8])),'finite unit hidden')
   with zipfile.ZipFile(io.BytesIO(member(r3,'r3/precheck_recompiled/PROBLEM_NUMERIC.npz'))) as n:
    grouped=npy(n,'H',(8202,49),'<f8')
   exact=js(r3,'r3/precheck_recompiled/EXACT_COEFFICIENTS.json.gz');centers=exact['centers'];need(len(centers)==8202,'center extent');seen=bytearray(13452);ids=set()
   for gi,c in enumerate(centers):
    need(c['group'] not in ids,'unique group');ids.add(c['group']);need(c['members'],'nonempty group')
    first=c['members'][0];need(0<=first<13452,'member range');mask=masks[first*6:first*6+6]
    need([a for a,v in enumerate(mask) if v]==c['legal'],'group legal identity')
    for j in c['members']:
     need(type(j) is int and 0<=j<13452 and seen[j]==0,'partition membership');seen[j]=1
     need(h[j*392:(j+1)*392]==grouped[gi*392:(gi+1)*392],'raw H group equality')
     need(masks[j*6:(j+1)*6]==mask and metadata[j]['old_group']==c['group'],'member mask/id equality')
   need(all(seen),'full partition')
   parent=js(r3,'r3/inputs/base/private/source/private/fit_53_A.json.gz');ref=js(r3,'r3/inputs/base/factorial_safeset_v1/closest_highest/PRIVATE_CANDIDATE_BEFORE_REPLAY.json.gz');source=js(r3,'r3/candidate/CANDIDATE_FROZEN_PRIVATE.json.gz');candidate=js(positive,'event/private/inputs/lp/private/CANDIDATE_FROZEN.private.json.gz')
   for row in parent['network']['w1']:row[3]=0.0
   need(body(parent)==body(ref)==body(source)==body(candidate),'original captured upstream/body identity')
   sh,ch=word_head(source),word_head(candidate);need(sh[147*8:]==ch[147*8:],'same49 Belief raw words');changed=sum(sh[i:i+8]!=ch[i:i+8] for i in range(0,147*8,8));need(changed==147,'original 147 Q edits')
   original_source=member(diag,'src/diagnose_joint196_infeasibility.py');freeze=js(diag,'DIAGNOSTIC_CODE_FREEZE.json');need(sha(original_source)==freeze['source_sha256'],'original hidden-capture source binding')
   need(member(diag,'private/source/original_sources/joint_deploy.py')==member(r3,'r3/inputs/base/private/source/original_sources/joint_deploy.py'),'same Actor source')
   offset=0;world_records=[];terminal_compared=0
   for wi,item in enumerate(prior['inputs']):
    short=f"{item['phase']}_{item['index']:02d}";prefix=f'{wi:02d}_{short}';name=f'r3/inputs/base/private/worlds/{short}_inputs.json.gz';wr=member(r3,name);need(sha(wr)==item['sha256'],'world source identity');w=json.loads(gzip.decompress(wr));n=len(w['states'])
    need(len(w['masks'])==n and 0<=w['root']<n,'world state/mask/root')
    flat=bytes(int(x) for row in w['masks'] for x in row);need(len(flat)==n*6 and masks[offset*6:(offset+n)*6]==flat,'world legal masks')
    for si,state in enumerate(w['states']):
     meta=metadata[offset+si];need(meta['world']==wi and meta['state']==si and meta['phase']==item['phase'] and meta['world_index']==item['index'] and meta['tick']==state['tick'],'complete state ordering')
    with zipfile.ZipFile(io.BytesIO(member(positive,f'event/private/replay/{prefix}_forward.private.npz'))) as np:
     q=npy(np,'q',(n,6),'<f8');actions=npy(np,'actions',(n,),'<i8')
    with zipfile.ZipFile(io.BytesIO(member(r3,f'r3/replay/{prefix}_forward.npz'))) as np:oldq=npy(np,'q',(n,6),'<f8')
    for si in range(n):
     action=struct.unpack_from('<q',actions,si*8)[0];need(0<=action<6 and flat[si*6+action]==1,'saved accepted legal action')
     for a in (0,4,5):need(q[(si*6+a)*8:(si*6+a+1)*8]==oldq[(si*6+a)*8:(si*6+a+1)*8],'fixed terminal raw word');terminal_compared+=1
    world_records.append({'world':wi,'phase':item['phase'],'index':item['index'],'states':n,'first':offset,'world_sha256':sha(wr),'accepted_q_raw_sha256':sha(q),'accepted_actions_raw_sha256':sha(actions)});offset+=n
   need(offset==13452 and terminal_compared==40356,'complete saved output extent')
   result.update(status='SAVED_ORIGINAL_MAPPING_VERIFIED',states=13452,groups=8202,worlds=world_records,hidden_raw_sha256=sha(h),masks_raw_sha256=sha(masks),raw85_sha256=sha(raw85),group_hidden_raw_sha256=sha(grouped),original_body_canonical_sha256=sha(body(candidate)),R3_head_raw_sha256=sha(sh),candidate_head_raw_sha256=sha(ch),Q_words_changed=changed,Belief_words_changed=0,fixed_terminal_words_compared=terminal_compared,original_capture_source_sha256=sha(original_source),original_capture_uses_parent_with_W1_column3_zero=True,source_static_reads=4,head_words_statically_projected=392,full_13452_saved_membership_and_order_verified=True,current_platform_hidden_forward_equality_claimed=False,native_action_or_value_transfer_claimed=False)
  result['final_archives']=[file_pin(s) for s in SPECS];need(result['initial_archives']==result['final_archives'],'input archive mutation')
 except BaseException as e:
  result.update(status='STATIC_MAPPING_AUDIT_FAILED',error_type=type(e).__name__,error=str(e))
 finally:
  signal.alarm(0);result['members_read']=MEMBERS;result['runtime']={'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-wall,'maxrss_KiB_linux':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss};dump(out/'RESULT.json',result)
 print(json.dumps({k:v for k,v in result.items() if k in ['status','error','runtime','states','groups','Q_words_changed','fixed_terminal_words_compared']}),flush=True)
 return 0 if result['status']=='SAVED_ORIGINAL_MAPPING_VERIFIED' else 2
if __name__=='__main__':raise SystemExit(main())
