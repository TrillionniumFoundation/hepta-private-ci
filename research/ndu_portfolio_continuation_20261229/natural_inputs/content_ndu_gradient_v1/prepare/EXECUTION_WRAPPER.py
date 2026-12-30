import hashlib,json,os,pathlib,resource,time
S=pathlib.Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/content_ndu_gradient_qualification_source_v1')
E=pathlib.Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/content_ndu_gradient_batch4_prepare_v1')
source=S/'prepare_train_batch4.py';decl=S/'PREPARE_INVOCATION_CANDIDATE_V1.json'
def identity(p):
 b=p.read_bytes();return dict(path=str(p),bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
assert identity(source)['sha256']=='5732dca24f57058982d5115efeb585e7d06a48d975dca5f7665c5b0adc07684d'
assert identity(decl)['sha256']=='2ef1411c61b5deab272068bbbd13adf8b3ec5eaaa381bfa11659ef4d2440c822'
v=json.loads(decl.read_text());argv=v['argv']
assert argv[:5]==['/usr/bin/python3','-I','-S','-B',str(source)]
assert v['cpu_affinity_count']==1 and v['memory_request_bytes']==268435456 and v['timeout_seconds']==30
assert not E.exists();out=pathlib.Path(argv[argv.index('--output')+1]);assert not out.exists()
os.umask(0o077);E.mkdir(mode=0o700)
allowed=sorted(os.sched_getaffinity(0));assert allowed
os.sched_setaffinity(0,{allowed[0]});resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
assert len(os.sched_getaffinity(0))==1 and resource.getrlimit(resource.RLIMIT_AS)==(268435456,268435456)
inputs={
'fashion_container':(argv[argv.index('--fashion-container')+1],4935850,'4013e3658c21cf8fe0aaffcfa248cee5e13375852ad555eaff37f3e803cf3e0b'),
'fsdd_subset':(argv[argv.index('--fsdd-subset')+1],1944999,'a3b4cd020fba3a776e2a5ade622128e0dfabc9312881ffc92e2892cb4418cbf9')}
modeldir=pathlib.Path(argv[argv.index('--model-directory')+1])
for name,size,sha in [('image.pt',282357,'d15731bcec16ef98f802b2a0f996966b5b7064917d1a5113c723ac5710c73185'),('image.config.json',1267,'15e1ea37abf65fdcc5bbb32b3e5d9a0fcb989b5845bf4f97e950f5932520c6d9'),('speech.pt',1148085,'3ec3adad97fc8c462ba53115d631481f27079d483b7c2a8a9ef5589d4deee018'),('speech.config.json',1388,'d066de8b22d6d6865e252a40343853c46ca3a5cdaab3f860814af934181bb5a1')]:
 inputs[name]=(str(modeldir/name),size,sha)
checks={}
for name,(path,size,sha) in inputs.items():
 q=pathlib.Path(path);assert q.is_file() and not q.is_symlink();x=identity(q);assert x['bytes']==size and x['sha256']==sha;checks[name]=x
cgroup={'requested_memory_max_bytes':268435456,'enforced_aggregate_observation':None}
try:
 for line in pathlib.Path('/proc/self/cgroup').read_text().splitlines():
  if line.startswith('0::'):
   rel=line.split('::',1)[1];cg=pathlib.Path('/sys/fs/cgroup')/rel.lstrip('/')
   cgroup.update(unified_path=rel,memory_max=(cg/'memory.max').read_text().strip(),own_pid_in_membership=os.getpid() in [int(s) for s in (cg/'cgroup.procs').read_text().split()])
except OSError as error:cgroup['observation_error']=type(error).__name__
receipt=dict(schema='hepta.content-gradient-batch4-execution-preflight.v1',source=identity(source),approved_invocation_candidate=identity(decl),actual_exact_child_argv=argv,execution_method='execv replaces this isolated H process with the approved argv after resource and identity checks',source_candidate_flags_preserved=True,authorization='Root authorized exactly one fixed-row pure-stdlib preparation after source and input identity checks',input_before=checks,private_output=str(out),resource=dict(affinity=sorted(os.sched_getaffinity(0)),rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),cgroup=cgroup),model_calls=0,native_calls=0,torch_imports=0,prepared_output_existed_before=False)
with (E/'EXECUTION_PREFLIGHT.json').open('x') as f:json.dump(receipt,f,sort_keys=True,indent=2);f.write('\n')
with (E/'ORIGINAL_APPROVED_ARGV.json').open('x') as f:json.dump(argv,f,indent=2);f.write('\n')
os.environ['PYTHONDONTWRITEBYTECODE']='1'
os.execv(argv[0],argv)
