"""Frozen old128 normalized-law replay. Archived actions; no new network forward."""
from pathlib import Path
from fractions import Fraction as F
import ast,gzip,hashlib,io,json,math,os,resource,struct,subprocess,sys,time,zipfile
ARCHIVE_SHA='5466a067bad6f75bbbf8e877461b56632fbcaffe6fa2af9dd3248842428e2dca'
MODEL_SHA='56f1440b6ac62ed8c35edbeabfff7503e8aab4c5d739f9dc1487f6845890e437'
ARMS=['KEEP','EDIT','GD128_FULL','GD128_EIGHTH','REPAIR_EDIT','REPAIR_GD128_EIGHTH','SIGN_SELECTOR_CONTROL','RAW_SOURCE_TEACHER_CONTROL']
NETWORK_ARMS=ARMS[:6]
def sha(b):return hashlib.sha256(b).hexdigest()
def write(path,value):
 with path.open('x') as f:
  json.dump(value,f,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
def words(values):return struct.pack('<'+'d'*len(values),*values)
def uints(*values):return struct.pack('<'+'I'*len(values),*values)
def matrix_npy(raw):
 assert raw[:6]==b'\x93NUMPY' and raw[6] in [1,2,3]
 size=2 if raw[6]==1 else 4;n=int.from_bytes(raw[8:8+size],'little')
 h=ast.literal_eval(raw[8+size:8+size+n].decode().strip())
 assert h['descr']=='<f8' and not h['fortran_order'] and len(h['shape'])==2 and h['shape'][1]==6
 b=raw[8+size+n:];assert len(b)==math.prod(h['shape'])*8
 return [list(row) for row in struct.iter_unpack('<6d',b)]
def choose(scores,mask):
 best=0
 for i in range(1,6):
  if mask[i] and scores[i]>scores[best]:best=i
 return best
def clean_scores(scores,masks):
 assert len(scores)==len(masks)
 out=[[v if mask[i] else 0. for i,v in enumerate(row)] for row,mask in zip(scores,masks)]
 assert all(len(r)==6 and all(math.isfinite(x) for x in r) for r in out)
 return out
def get_world(archive,index):
 prefix=f'repair/confirmation/world_{index:03d}'
 gr=gzip.decompress(archive.read(prefix+'/graph.private.json.gz'));ar=archive.read(prefix+'/arrays.private.npz');g=json.loads(gr)
 masks=g['masks'];n=len(g['states'])
 assert n==len(masks)==len(g['edges'])==len(g['posterior'])
 with zipfile.ZipFile(io.BytesIO(ar)) as arrays:
  scores={arm:clean_scores(matrix_npy(arrays.read(arm+'_scores.npy')),masks) for arm in NETWORK_ARMS}
 actions=[choose(row,mask) for row,mask in zip(scores['KEEP'],masks)]
 sign=[];teacher=[]
 for i,old in enumerate(actions):
  p=g['posterior'][i];action=old
  if old in [4,5] and p!=.5:action=5 if p>.5 else 4
  sign.append([float(j==action) for j in range(6)])
  action=choose(g['qstar'][i],masks[i]);teacher.append([float(j==action) for j in range(6)])
 scores[ARMS[6]],scores[ARMS[7]]=sign,teacher
 return g,scores,dict(world=index,graph_sha256=sha(gr),arrays_sha256=sha(ar),states=n,state_order_sha256=g['state_order_sha256'])
def history(state):
 h=state['history'];ticks=[x['observation_tick'] for x in h]
 assert len(ticks)<=3 and ticks==sorted(set(ticks)) and all(1<=x<=state['tick'] for x in ticks)
 return len(ticks),ticks[-1] if ticks else 0
def pack_world(g,scores,arms=ARMS):
 n=len(g['states']);failure=g['public']['failure_probability']
 b=bytearray(uints(n,g['initial'])+words([failure]))
 for i,state in enumerate(g['states']):
  m,ell=history(state);mask=sum(1<<j for j,enabled in enumerate(g['masks'][i]) if enabled)
  b+=uints(state['tick'],mask,m,ell)+words(scores['KEEP'][i]+[g['posterior'][i]])
  for row in g['edges'][i]:
   b+=uints(len(row))
   for mass,nxt,fee in row:
    target=g['states'][nxt];nm,nell=history(target)
    assert target['tick']==state['tick']+1
    assert struct.pack('<d',fee)==struct.pack('<d',target['charges']-state['charges'])
    if len(row)==1:
     assert mass==1. and target['history']==state['history'];kind=0
    elif nm==m+1:
     assert nell==target['tick'] and target['history'][:-1]==state['history']
     kind=2+target['history'][-1]['observation']
    else:
     assert nm==m and nell==ell and target['history']==state['history'] and mass==failure;kind=1
    b+=uints(kind)+words([mass])+uints(nxt)+words([fee])
 for arm in arms:
  for row in scores[arm]:b+=words(row)
 return bytes(b)
def raw_value(g,actions):
 n=len(actions);v=[F(0)]*n
 for i in sorted(range(n),key=lambda j:(g['states'][j]['tick'],j),reverse=True):
  a=actions[i]
  if a in [0,4,5]:v[i]=F(g['terminal'][i][a])
  else:v[i]=sum((F(p)*(v[nxt]-F(fee)) for p,nxt,fee in g['edges'][i][a-1]),F(0))
 return v
def raw_comparison(g,scores):
 acts={a:[choose(row,mask) for row,mask in zip(scores[a],g['masks'])] for a in ARMS}
 base=raw_value(g,acts['KEEP']);root=g['initial'];out={}
 for arm in ARMS:
  val=base if arm=='KEEP' else raw_value(g,acts[arm]);delta=[v-u for u,v in zip(base,val)]
  out[arm]=dict(root_delta=str(delta[root]),root_delta_float=float(delta[root]),
   all_state_noninferior=all(x>=0 for x in delta),negative_states=sum(x<0 for x in delta),
   changed_actions=sum(x!=y for x,y in zip(acts['KEEP'],acts[arm])))
 return out
def prepare(archive_path,out):
 assert archive_path.stat().st_size==52410014
 with archive_path.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==ARCHIVE_SHA
 pins={};raw_results=[];sources=[]
 with zipfile.ZipFile(archive_path) as archive:
  raw=gzip.decompress(archive.read('repair/candidates/KEEP.MODEL.json.gz'));assert sha(raw)==MODEL_SHA;model=json.loads(raw)
  for arm in NETWORK_ARMS:
   raw=archive.read('repair/candidates/'+arm+'.MODEL.json.gz')
   pins[arm]=dict(gzip_sha256=sha(raw),json_sha256=sha(gzip.decompress(raw)))
  tables=model['core']['tables'];selectors={(t['dt'],t['drive']) for t in tables}
  with (out/'INPUT.bin').open('xb') as target:
   target.write(b'HNDPv001'+uints(len(tables)))
   for table in tables:
    assert len(table['matrix'])==33 and all(len(row)==33 for row in table['matrix'])
    for row in table['matrix']:target.write(words(row))
   for row in model['confusion']:target.write(words(row))
   target.write(uints(128,len(ARMS)))
   for index in range(128):
    g,scores,identity=get_world(archive,index)
    assert all((dt,drive) in selectors for dt,drive in zip(g['public']['duration'],g['public']['drive']))
    assert g['public']['deadline']==g['public']['target_tick']==6 and all(.5<=r<=1 for r in g['public']['reliability'])
    target.write(pack_world(g,scores));sources.append(identity)
    raw_results.append(dict(world=index,arms=raw_comparison(g,scores)))
   target.flush();os.fsync(target.fileno())
 write(out/'INPUT_LINEAGE.json',dict(archive_sha256=ARCHIVE_SHA,model_sha256=MODEL_SHA,checkpoint_pins=pins,
  arms=ARMS,worlds=sources,input_sha256=sha((out/'INPUT.bin').read_bytes()),
  data_status='previously disclosed old128 only',new_network_forwards=0,new_training_steps=0,new_empirical_worlds=0,
  archived_scores_not_new_native_model_execution=True))
 write(out/'RAW_EXACT_COMPARISON.json',raw_results)
 return raw_results
class Reader:
 def __init__(self,stream):self.stream=stream
 def take(self,n):
  b=self.stream.read(n);assert len(b)==n;return b
 def word(self):return struct.unpack('<I',self.take(4))[0]
 def number(self):
  x=struct.unpack('<d',self.take(8))[0];assert math.isfinite(x);return x
 def band(self):
  lo,hi=self.number(),self.number();assert lo<=hi;return lo,hi
def outward(x,upper):
 y=float(x)
 if F(y)<x if upper else F(y)>x:y=math.nextafter(y,math.inf if upper else -math.inf)
 assert (F(y)>=x if upper else F(y)<=x)
 return y
def summarize(archive_path,out,raw_results):
 results=[];fixture=[]
 with zipfile.ZipFile(archive_path) as archive,(out/'OUTPUT.bin').open('rb') as stream:
  r=Reader(stream);assert r.take(8)==b'HNDOv001' and r.word()==128 and r.word()==len(ARMS)
  extrema=[r.number() for _ in range(4)]
  for world in range(128):
   g,scores,identity=get_world(archive,world);n,root=r.word(),r.word();assert n==len(g['states']) and root==g['initial']
   posterior=[];edges=[]
   for i in range(n):
    posterior.append(r.band());er=[]
    for row in g['edges'][i]:
     assert r.word()==len(row);rr=[]
     for _ in row:
      lo,hi=r.band();assert 0<=lo<=hi<=1;rr.append((lo,hi))
     er.append(rr)
    edges.append(er)
   baseline=[r.band() for _ in range(n)]
   for arm in ARMS:
    native=[]
    for i in range(n):
     assert r.take(1)[0]==choose(scores[arm][i],g['masks'][i])
     native.append([r.band() for _ in range(5)])
    d=native[root][4];ni=all(x[4][0]>=0 for x in native)
    if arm=='KEEP':assert ni and all(x[4]==(0.,0.) for x in native)
    results.append(dict(world=world,domain='IID' if world<64 else 'OOD',arm=arm,states=n,
     root_gain_lower=d[0],root_gain_upper=d[1],all_state_normalized_law_noninferior=ni,
     certified_negative_states=sum(x[4][1]<0 for x in native),unresolved_states=sum(x[4][0]<0<=x[4][1] for x in native),
     negative_one_step_compensated_states=sum(x[1][1]<0 and x[4][0]>=0 for x in native),
     raw_represented_law=raw_results[world]['arms'][arm]))
    if world==112 and arm in ['KEEP','GD128_FULL']:
     fixture.append(dict(world=world,arm=arm,graph_sha256=identity['graph_sha256'],
      posterior=posterior,edge_probability_bands=edges,baseline=baseline,state_bands=native))
  assert stream.read(1)==b''
 write(out/'WORLD112_INTERVALS.json',fixture)
 groups=[]
 for domain in ['IID','OOD']:
  for arm in ARMS:
   group=[x for x in results if x['domain']==domain and x['arm']==arm];assert len(group)==64
   raw_mean=sum((F(x['raw_represented_law']['root_delta']) for x in group),F(0))/64
   lower=sum((F(x['root_gain_lower']) for x in group),F(0))/64
   upper=sum((F(x['root_gain_upper']) for x in group),F(0))/64
   groups.append(dict(domain=domain,arm=arm,worlds=64,
    normalized_certified_worlds=sum(x['all_state_normalized_law_noninferior'] for x in group),
    raw_exact_noninferior_worlds=sum(x['raw_represented_law']['all_state_noninferior'] for x in group),
    mean_root_lower=outward(lower,False),mean_root_upper=outward(upper,True),
    mean_raw_root_gain=float(raw_mean),mean_raw_root_gain_exact=str(raw_mean),
    normalized_negative_states=sum(x['certified_negative_states'] for x in group),
    normalized_unresolved_states=sum(x['unresolved_states'] for x in group)))
 result=dict(schema='hepta.normalized-law-old128-interval-replay.v1',worlds=128,
  states=sum(x['states'] for x in results if x['arm']=='KEEP'),arms=ARMS,
  law_row_extrema=dict(zip(['T_min_lower','T_max_upper','C_min_lower','C_max_upper'],extrema)),
  new_empirical_worlds=0,new_network_forwards=0,new_training_steps=0,
  actual_normalized_world112_exact_verifier='separate independent task; not claimed by this summary',
  no_market_or_fresh_holdout_claim=True,grouped=groups,rows=results)
 write(out/'RESULT.json',result);return result
def run(archive,binary,out):
 out.mkdir(exist_ok=False);t=time.process_time();raw_results=prepare(archive,out)
 write(out/'PREPARATION_RECEIPT.json',dict(cpu_seconds=time.process_time()-t,raw_exact_policy_dps=128*8,
  binary_sha256=sha(binary.read_bytes()),input_sha256=sha((out/'INPUT.bin').read_bytes())))
 before=resource.getrusage(resource.RUSAGE_CHILDREN);wall=time.monotonic()
 p=subprocess.run([str(binary),str(out/'INPUT.bin'),str(out/'OUTPUT.bin')],capture_output=True,timeout=60)
 after=resource.getrusage(resource.RUSAGE_CHILDREN)
 (out/'NATIVE.stdout').write_bytes(p.stdout);(out/'NATIVE.stderr').write_bytes(p.stderr)
 write(out/'NATIVE_RECEIPT.json',dict(returncode=p.returncode,wall_seconds=time.monotonic()-wall,
  cpu_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
  output_sha256=sha((out/'OUTPUT.bin').read_bytes()) if (out/'OUTPUT.bin').exists() else None))
 assert p.returncode==0,p.stderr
 result=summarize(archive,out,raw_results);print(json.dumps({k:v for k,v in result.items() if k!='rows'},indent=2))
if __name__=='__main__':run(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve(),Path(sys.argv[3]).resolve())
