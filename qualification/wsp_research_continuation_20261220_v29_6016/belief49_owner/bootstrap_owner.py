"""One create-only transport followed by same-PID exec of a pinned local driver."""
import base64,hashlib,io,json,os,sys,zipfile
from pathlib import Path
KEY='wsp601614-belief49-actual-f32-owner-20261220-v1'
ROOT=Path('/home/qian-qi/.local/state/hepta-research/wsp601614-belief49-owner-20261220-v1')
def need(v,m):
 if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def write(p,v):
 b=v if isinstance(v,bytes) else (json.dumps(v,sort_keys=True,indent=2)+'\n').encode()
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
need(len(sys.argv)==3,'frozen protocol and package hashes')
protocol_sha,package_sha=sys.argv[1:];need(len(protocol_sha)==len(package_sha)==64,'complete SHA values')
raw=sys.stdin.buffer.read(1048577);need(len(raw)<=1048576,'bounded complete one-shot transport')
p=json.loads(raw);need(set(p)=={'key','root','package_sha256','protocol_sha256','members','archive_b64'},'closed transport schema')
need(p['key']==KEY and p['root']==str(ROOT) and p['protocol_sha256']==protocol_sha and p['package_sha256']==package_sha,'frozen identities')
archive=base64.b64decode(p['archive_b64'],validate=True);need(sha(archive)==package_sha,'whole transport archive identity')
os.umask(0o077);ROOT.mkdir(mode=0o700,exist_ok=False)
write(ROOT/'BOOTSTRAP_CLAIM.json',{'key':KEY,'package_sha256':package_sha,'protocol_sha256':protocol_sha,'transport_SHA':sha(raw),
 'pid':os.getpid(),'automatic_retry':False,'scientific_child_started':False,'next_step':'same PID exec of pinned driver, followed by at most one MCP child'})
assets=ROOT/'assets';assets.mkdir(mode=0o700)
with zipfile.ZipFile(io.BytesIO(archive)) as z:
 names=z.namelist();need(len(names)==len(set(names))==len(p['members']) and 0<len(names)<=32,'bounded unique exact members')
 need(set(names)==set(p['members']),'all original asset names')
 need(sum(v['bytes'] for v in p['members'].values())<=2<<20,'bounded complete expansion')
 for n in sorted(names):
  need(Path(n).name==n and n not in ('.','..'),'safe flat asset')
  spec=p['members'][n];info=z.getinfo(n);need(info.file_size==spec['bytes']<=1<<20 and not info.flag_bits&1,'exact bounded member')
  b=z.read(n);need(sha(b)==spec['sha256'],'original asset bytes');target=assets/n;write(target,b);target.chmod(0o400)
  need(target.read_bytes()==b,'complete asset readback')
need(sha((assets/'PROTOCOL_FROZEN.json').read_bytes())==protocol_sha,'original execution protocol')
write(ROOT/'BOOTSTRAP_ASSETS_RECEIPT.json',{'key':KEY,'complete_package_sha256':package_sha,'members':p['members'],'all_bytes_verified':True,
 'MCP_processes_started_at_transport_boundary':0,'same_PID_driver_exec_next':True})
os.chdir(ROOT)
os.execv(sys.executable,[sys.executable,'-I','-S',str(assets/'run_b49_owner.py'),'--protocol',str(assets/'PROTOCOL_FROZEN.json'),'--sha256',protocol_sha])
