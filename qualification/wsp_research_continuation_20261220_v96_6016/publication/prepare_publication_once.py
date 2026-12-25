from pathlib import Path
import hashlib,json,os,resource,signal,stat,sys,zipfile
resource.setrlimit(resource.RLIMIT_CPU,(10,12));resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912));resource.setrlimit(resource.RLIMIT_FSIZE,(16777216,16777216));signal.alarm(30);os.umask(0o077)
R=Path('/home/qian-qi/.local/wsp601614-v96-publication-format-20261220')
N=Path('/home/qian-qi/.local/share/hepta-research/wsp601614-q147-native-preflight-quality-v13-r3-public-v1/public')
P='qualification/wsp_research_continuation_20261220_v96_6016/'
C='qualification/wsp_current_checkpoint_study_20261218_6016/Hepta_Weight_Space_Programming_Research_20261218_ZH.md'
def need(x,s):
 if not x:raise ValueError(s)
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(o):return (json.dumps(o,sort_keys=True,ensure_ascii=False,indent=2)+'\n').encode()
def save(p,b):
 p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
def row(p,b):return dict(path=p,bytes=len(b),sha256=sha(b),git_blob_sha1=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest())
raw=sys.stdin.buffer.read(1048577);need(len(raw)<=1048576,'input cap');d=json.loads(raw);R.mkdir(mode=0o700)
need(d['base_commit']=='f582fa6ecf53c168291a247a52d7d60aa43b0335','base')
save(R/'PREPARATION_INPUTS.private.json',raw);save(R/'prepare_publication_once.py',sys.orig_argv[2].encode())
pub={P+k:v.encode() for k,v in d['public_text'].items()}
for x in d['native_index']['files']:
 p=N/x['path'];need(p.parent==N and x['size']<=131072,'native flat cap')
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
 with os.fdopen(fd,'rb') as f:
  a=os.fstat(f.fileno());b=f.read(x['size']+1);z=os.fstat(f.fileno())
 need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and all(getattr(a,k)==getattr(z,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')),'stable regular')
 need((len(b),sha(b))==(x['size'],x['sha256']),'native pin');b.decode();pub[P+'native_hia_v13r3/'+x['path']]=b
pub[P+'native_hia_v13r3/index.json']=d['native_index_text'].encode()
old=d['old_canonical'].encode();new=d['new_canonical'].encode();h=old.split(b'\n\n',1)[0]+b'\n\n'
need((len(old),sha(old))==(96981,'d95ae6544e8f0b7adb3d9f87f838ae5aef105b54268144d89c39e175d9f16f57'),'old report');need(new.startswith(h) and new.endswith(old[len(h):]),'history')
pub[C]=new;pub[P+'publication/prepare_publication_once.py']=sys.orig_argv[2].encode();pub[P+'publication/format_publication_once.py']=d['format_source'].encode()
pins={'AGENTS.md':(22519,'c3f80e8386eb170b00af1e21de40d770c4941e464915687e728e2d14a7e79480'),'justfile':(7838,'74f869224eba12fc4212b043428e7f5b35b551d26f5b06161c25d8aca525f124'),'scripts/format.py':(18117,'40078eb696c3a4ca278c308de5d5ea80644db50b367da5d0d6dec3fe31a6dab5'),'scripts/just-shell.py':(2030,'444d6b328d44abf6453b77b6acce2a0c881fc162ff30b20f352c85067797fbe9')}
need(set(d['support'])==set(pins),'support set');base={}
for p,s in d['support'].items():
 b=s.encode();need((len(b),sha(b))==pins[p],'support pin');base[p]=b
base[C]=old
pub[P+'PUBLICATION_INDEX.json']=enc(dict(schema='wsp-v96-publication-index-v1',base_commit=d['base_commit'],index_self_excluded=True,private_payloads_published=False,files=[row(p,b) for p,b in sorted(pub.items())]))
need(len(pub)<230 and sum(map(len,pub.values()))<8388608,'pub bound')
members={};items=[]
for role,fs in [('baseline',base),('publication',pub)]:
 for p,b in sorted(fs.items()):
  pp=Path(p);need(not pp.is_absolute() and '..' not in pp.parts,'relative')
  m=role+'/'+p;members[m]=b;items.append(dict(member=m,path=p,role=role,bytes=len(b),sha256=sha(b)))
  if role=='publication':save(R/'publication_tree'/p,b)
mi=dict(schema='wsp-v96-format-fixture-v1',base_commit=d['base_commit'],canonical_report_path=C,files=items);members['FORMAT_INPUT_MANIFEST.json']=enc(mi)
need(len(members)<250 and sum(map(len,members.values()))<16777216,'zip bound')
with zipfile.ZipFile(R/'FORMAT_INPUTS.zip','x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as zz:
 for n,b in sorted(members.items()):
  z=zipfile.ZipInfo(n,(2026,12,20,0,0,0));z.compress_type=zipfile.ZIP_DEFLATED;z.external_attr=0o100600<<16;zz.writestr(z,b)
bb=(R/'FORMAT_INPUTS.zip').read_bytes();need(len(bb)<=8388608,'bundle cap')
save(R/'format_publication_once.py',d['format_source'].encode());save(R/'PUBLICATION_FILES.json',enc({p:b.decode() for p,b in sorted(pub.items())}))
mp=[row(p,b) for p,b in sorted(pub.items())];save(R/'PUBLICATION_MAP.json',enc(mp));save(R/'FORMAT_INPUT_MANIFEST.json',enc(mi))
result=dict(completed=True,science_calls=0,publication_files=len(pub),publication_bytes=sum(map(len,pub.values())),bundle_bytes=len(bb),bundle_sha256=sha(bb),canonical=next(x for x in mp if x['path']==C),format_source=row('format_publication_once.py',d['format_source'].encode()))
save(R/'PREPARATION_RESULT.json',enc(result));fd=os.open(R,os.O_RDONLY);os.fsync(fd);os.close(fd);signal.alarm(0);print(json.dumps(result))
