"""Pure metadata builder. Root admission remains false until root supplies it."""
import argparse,hashlib,json,os,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0,str(ROOT/'source'))
import route_contract as C

def enc(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def write(p,b):
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 try:
  at=0
  while at<len(b):
   n=os.write(fd,b[at:])
   if n<=0:raise OSError('Write progress')
   at+=n
  os.fsync(fd)
 finally:os.close(fd)
 if p.read_bytes()!=b:raise ValueError('Full builder byte readback')
p=argparse.ArgumentParser();p.add_argument('--environment-descriptor',required=True)
p.add_argument('--review-original');p.add_argument('--output',required=True);args=p.parse_args()
out=Path(args.output)
if out.exists() or not out.parent.is_dir():raise ValueError('New builder output directory')
out.mkdir(mode=0o700)
mf=(ROOT/'SOURCE_MANIFEST.json').read_bytes();sha=pin(mf)['sha256']
env=json.loads(Path(args.environment_descriptor).read_bytes())
if (set(env)!={'path','bytes','sha256'} or env['path']!=str(C.REMOTE/'CURRENT_ENVIRONMENT.original.json')
    or type(env['bytes']) is not int or not 1<=env['bytes']<=1<<20
    or re.fullmatch('[0-9a-f]{64}',env['sha256']) is None):raise ValueError('Complete actual environment descriptor')
point=json.loads((ROOT/'provenance/PREPARE_TEN_INPUT.original.json').read_bytes())['point']
b={'schema':C.PROFILE+'.binding','source_manifest_sha256':sha,'sampler_manifest_sha256':C.SAMPLER_SHA,
   'point':point,'current_environment':env}
review={'schema':C.PROFILE+'.review','source_manifest_sha256':sha,
    'binding_without_review_sha256':pin(enc(b))['sha256'],**{k:False for k in C.ROOT_FLAGS},
    'global_first_run_assertion':None,'new_target_access_authorized':False,
    'new_generation_or_training_authorized':False}
if args.review_original:
 rr=Path(args.review_original).read_bytes();rv=json.loads(rr)
 expected=dict(review,**{k:True for k in C.ROOT_FLAGS})
 if enc(rv)!=enc(expected):raise ValueError('Exact independently completed root review required')
 write(out/'ROOT_REVIEW.json',rr)
else:
 rr=enc(review);write(out/'ROOT_REVIEW.DRAFT.json',rr)
b['root_review']={'path':str(C.REMOTE/'ROOT_REVIEW.json'),**pin(rr)}
raw=enc(b);write(out/('BINDING.json' if args.review_original else 'BINDING.DRAFT.json'),raw)
normal={'host':'desktop','executable':C.PYTHON,'args':['-I','-B','-u',str(C.SOURCE/'ENTRY.py'),
    '--source-sha',sha,'--binding',str(C.REMOTE/'BINDING.json'),'--binding-sha',pin(raw)['sha256'],
    '--output',str(C.OUTPUT)],'cwd':str(C.REMOTE),'idempotency_key':C.KEY,
    'timeout_seconds':780,'memory_max_bytes':2<<30,'cpu_quota_percent':100,'nice':15}
write(out/('NORMAL_REQUEST.json' if args.review_original else 'NORMAL_REQUEST.DRAFT.json'),enc(normal))
fd=os.open(out,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
fd=os.open(out.parent,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
print(json.dumps({'finalized':bool(args.review_original),'source_sha256':sha,'output':str(out),
    'root_flags_automatically_promoted':False,'candidate_executions':0}),flush=True)
