"""Bounded custody regression; no compiler or numerical model imports."""
import ast,hashlib,importlib.util,json,os,resource,signal,sys,time
from pathlib import Path
START=time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU,(10,12))
resource.setrlimit(resource.RLIMIT_AS,(256*1024*1024,)*2)
signal.signal(signal.SIGALRM,signal.SIG_DFL)
signal.signal(signal.SIGXCPU,signal.SIG_DFL)
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU})
signal.alarm(15)
ROOT=Path(sys.argv[1]).resolve(strict=True)
PRAW=Path(sys.argv[2]).read_bytes();P=json.loads(PRAW)
CAP=ROOT/'preparation_r0/capsule'
OUT=ROOT/'authoring/mechanical_r2_actual';OUT.mkdir(mode=0o700)
CHECKS=[]
def add(name,ok,scope='ordinary-file-mechanical'):
 if not ok:raise RuntimeError(name)
 CHECKS.append({'name':name,'passed':True,'scope':scope})
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path)
 m=importlib.util.module_from_spec(spec);sys.modules[name]=m;spec.loader.exec_module(m);return m
for n,w in P['files'].items():
 add('pin:'+n,pin((ROOT/n).read_bytes())==w,'source-only')
add('self',pin(Path(__file__).read_bytes())['sha256']==P['script_sha256'],'source-only')
C=load('custody',CAP/'controls/custody.py')
Q=load('qualification_common',CAP/'controls/qualification_common.py')
def reject(name,f):
 try:f()
 except (RuntimeError,ValueError,TypeError,FileNotFoundError):add(name,True);return
 raise RuntimeError('unexpected acceptance:'+name)
try:
 rev='f9357e12607725ac29e957b7dc683a20b9009025'
 argv=['/usr/bin/git','-C','/fixture/source','ls-tree','-r','-z',rev]
 for label in ('source_base_tree','compiler_base_tree'):
  add(label+':9031132',C.control_stream_bound(argv,label,9031132)==16*C.MiB)
  add(label+':16MiB',C.control_stream_bound(argv,label,16*C.MiB)==16*C.MiB)
  reject(label+':over16',lambda label=label:C.control_stream_bound(argv,label,16*C.MiB+1))
 add('ordinary4MiB',C.control_stream_bound(['git','status'],'status',4*C.MiB)==4*C.MiB)
 reject('ordinary_over4',lambda:C.control_stream_bound(['git','status'],'status',4*C.MiB+1))
 for name,a in [('command',argv[:3]+['status','-r','-z',rev]),('relative',argv[:2]+['relative']+argv[3:]),('extra',argv+['x']),('revision',argv[:-1]+['g'*40]),('executable',['git-wrapper']+argv[1:])]:
  reject(name,lambda a=a:C.control_stream_bound(a,'source_base_tree',16*C.MiB))
 for x in (0,-1,True,16*C.MiB+1):
  reject('cap:'+repr(x),lambda x=x:C.control_stream_bound(argv,'source_base_tree',x))
 big=OUT/'synthetic_9031132.bin'
 with big.open('xb') as f:f.truncate(9031132);f.flush();os.fsync(f.fileno())
 add('synthetic9031132_read16MiB',len(C.read(big,16*C.MiB))==9031132)
 reject('synthetic9031132_read4MiB',lambda:C.read(big,4*C.MiB))
 native=OUT/'ordinary_products';native.mkdir()
 C.write_new(native/'one.txt',b'original one\n');C.write_new(native/'two.bin',bytes(range(32)))
 archive=OUT/'COMPLETE_FORMAL_NATIVE.zip';receipt=OUT/'FORMAL_CUSTODY.json'
 r=Q.seal_tree(native,archive,C.MiB);C.save(receipt,r)
 raw=archive.read_bytes();rr=receipt.read_bytes()
 def verified():return Q.verified_native_custody(archive,receipt,native,cap=C.MiB)['verified']
 add('complete',verified() is True)
 receipt.unlink();add('no_receipt',verified() is False)
 add('unclosed_original_preserved',archive.read_bytes()==raw)
 partial=OUT/'PARTIAL_FORMAL_NATIVE.zip'
 if not verified():p=Q.seal_tree(native,partial,C.MiB)
 add('separate_partial',p['payloads']==2 and partial.exists() and archive.read_bytes()==raw)
 C.write_new(receipt,rr)
 for key,value in [('archive',{'bytes':len(raw),'sha256':'0'*64}),('members',r['members']+1)]:
  bad=json.loads(rr);bad[key]=value;receipt.write_bytes(C.encode(bad))
  add('bad_receipt:'+key,verified() is False);receipt.write_bytes(rr)
 (native/'one.txt').write_bytes(b'changed one\n');add('changed_original',verified() is False)
 (native/'one.txt').write_bytes(b'original one\n')
 C.write_new(native/'extra',b'x');add('extra_original',verified() is False);(native/'extra').unlink()
 archive.write_bytes(raw[:-12]);add('truncated',verified() is False);archive.write_bytes(raw)
 add('restored_same_original',verified() is True)
 text=(CAP/'controls/verify_download.py').read_text()
 main=next(x for x in ast.parse(text).body if isinstance(x,ast.FunctionDef) and x.name=='main')
 nodes=[]
 for n in main.body:
  s=ast.get_source_segment(text,n)
  if s.startswith('signal.alarm('):break
  if 'signal.signal(' in s or 'signal.pthread_sigmask(' in s or 'actual unblocked wall and CPU signals' in s:nodes.append(n)
 add('exact5 mask statements',len(nodes)==5,'source-only')
 original_mask=signal.pthread_sigmask(signal.SIG_BLOCK,{signal.SIGALRM,signal.SIGXCPU,signal.SIGUSR1})
 try:
  ns={'signal':signal,'C':C}
  exec(compile(ast.Module(body=nodes,type_ignores=[]),'exact-five-reader-mask-statements','exec'),ns)
  mask=signal.pthread_sigmask(signal.SIG_BLOCK,set())
  add('actual unblock ALRM CPU',not ({signal.SIGALRM,signal.SIGXCPU}&mask))
  add('unrelated inherited mask retained',signal.SIGUSR1 in mask)
 finally:signal.pthread_sigmask(signal.SIG_SETMASK,original_mask)
 tail=[ast.get_source_segment(text,n) for n in main.body[-3:]]
 add('save fsync finalwall order',tail[0].startswith('C.save(') and tail[1].startswith('C.fsync_dir(') and 'post-save/fsync wall bound' in tail[2],'source-only')
 mode_root=OUT/'mode_fixture';mode_root.mkdir();x=mode_root/'x'
 C.write_new(x,b'unchanged bytes');x.chmod(0o644)
 row={'path':'x','mode':'100644',**Q.stream_pin(x,32,True)}
 inv={'files':[row]}
 add('source exact mode accepts',Q.recheck_inventory(mode_root,inv)['files']==1)
 x.chmod(0o755)
 reject('same bytes executable-mode drift',lambda:Q.recheck_inventory(mode_root,inv))
 x.chmod(0o644)
 for path in sorted((CAP/'controls').glob('*.py')):
  ast.parse(path.read_bytes());add('AST:'+path.name,True,'source-only')
 reuse=json.loads((CAP/'REUSED_CONTROL_FRAGMENTS_R1.json').read_bytes())
 add('35 exact1 narrow',len(reuse['exact_functions'])==35 and len(reuse['modified_functions'])==1,'source-only')
 for n,w in P['files'].items():add('after:'+n,pin((ROOT/n).read_bytes())==w,'source-only')
 add('bounded check count',len(CHECKS)<200,'source-only')
 result={'schema':'fee-act.production.control-authoring-mechanical.r2','status':'passed',
  'checks':CHECKS,'check_count':len(CHECKS),'synthetic_bytes':9031132,
  'official_calls':0,'compiler_calls':0,'application_native_calls':0,
  'model_or_math_algorithm_calls':0,'cgroup_qualification':False,
  'alarm_expiry_qualification':False,'source_namespace':'two reviewed ordinary-file helpers only',
  'elapsed_seconds':time.monotonic()-START}
 C.need(result['elapsed_seconds']<15,'authoring wall')
 C.save(OUT/'RESULT.json',result,2*C.MiB);C.fsync_dir(OUT)
 C.need(time.monotonic()-START<15,'authoring post-fsync wall')
 print(json.dumps({'status':'passed','checks':len(CHECKS),'elapsed_seconds':result['elapsed_seconds']},sort_keys=True))
except BaseException as e:
 C.save(OUT/'FAILURE.json',{'type':type(e).__name__,'message':str(e),'checks':CHECKS})
 raise
