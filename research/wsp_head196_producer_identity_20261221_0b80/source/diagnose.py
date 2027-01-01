"""One first-case, two-kernel head diagnostic; no Actor, teacher, fit or DP."""
from pathlib import Path
import ast,copy,ctypes,gzip,hashlib,json,os,platform,resource,sys,time,traceback
from event_io import Writer,need,pin,read,json_read,jb
from io_contract import install_scope
THREADS=('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS')
IMPLEMENTATIONS=('original_matmult','v1_checked_sum')
FIELDS={'w1_dot':48,'preactivation':48,'hidden':48,'w2_dot':4,'out4':4,'out8':8}

def file_pin(path):
 h=hashlib.sha256();size=0
 with Path(path).open('rb') as stream:
  for b in iter(lambda:stream.read(1048576),b''):h.update(b);size+=len(b)
 return dict(bytes=size,sha256=h.hexdigest())

def profile(np):
 need(all(os.environ.get(k)=='1' for k in THREADS),'all numerical thread variables fixed1')
 libraries=sorted({line.split()[-1] for line in Path('/proc/self/maps').read_text().splitlines()
  if '/' in line and any(t in line for t in ('libblas','liblapack','openblas','libm.so','libgomp','libgfortran','libquadmath'))})
 providers=[]
 for path in libraries:
  if 'libopenblas' not in Path(path).name:continue
  lib=ctypes.CDLL(path);threads=lib.openblas_get_num_threads;threads.restype=ctypes.c_int
  config=lib.openblas_get_config;config.restype=ctypes.c_char_p
  core=lib.openblas_get_corename;core.restype=ctypes.c_char_p
  providers.append(dict(path=path,num_threads=threads(),config=config().decode(),core=core().decode()))
 need(providers and all(x['num_threads']==1 for x in providers),'actual loaded OpenBLAS one thread')
 need(ctypes.CDLL(None).fegetround()==0,'FE_TONEAREST')
 gradual=float.fromhex('0x1p-1022')*.5==float.fromhex('0x0.8p-1022');need(gradual,'gradual-underflow representative')
 return dict(python=sys.version,executable=file_pin(Path(sys.executable).resolve()),numpy=np.__version__,
  numpy_core=file_pin(Path(np._core._multiarray_umath.__file__).resolve()),byteorder=sys.byteorder,machine=platform.machine(),
  loaded_libraries={p:file_pin(p) for p in libraries},openblas=providers,thread_environment={k:os.environ[k] for k in THREADS},
  FE_TONEAREST=True,gradual_underflow_representative=gradual)

def definitions(path,names,constants,ns):
 tree=ast.parse(read(path),filename=str(path));selected=[];found=set()
 for n in tree.body:
  if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name in names:selected.append(n);found.add(n.name)
  if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id in constants:
   selected.append(n);found.add(n.targets[0].id)
 need(found==set(names)|set(constants),'exact definition whitelist')
 module=ast.Module(body=selected,type_ignores=[]);exec(compile(module,str(path),'exec'),ns)
 return ns,module

class CaptureStages(ast.NodeTransformer):
 @staticmethod
 def wrap(label,node):
  return ast.copy_location(ast.Call(func=ast.Name(id='capture',ctx=ast.Load()),args=[ast.Constant(label),node],keywords=[]),node)
 @staticmethod
 def matrix_name(node):
  return node.slice.value if isinstance(node,ast.Subscript) and isinstance(node.value,ast.Name) and node.value.id=='n' and isinstance(node.slice,ast.Constant) else None
 def visit_BinOp(self,node):
  self.generic_visit(node)
  if isinstance(node.op,ast.MatMult):
   label={'w1':'w1_dot','w2':'w2_dot'}.get(self.matrix_name(node.left));need(label is not None,'only original two matrices')
   return self.wrap(label,node)
  return node
 def visit_Call(self,node):
  self.generic_visit(node)
  if isinstance(node.func,ast.Name) and node.func.id=='checked_mm':
   label={'w1':'w1_dot','w2':'w2_dot'}.get(self.matrix_name(node.args[0]));need(label is not None,'only checked two matrices')
   return self.wrap(label,node)
  if isinstance(node.func,ast.Attribute) and isinstance(node.func.value,ast.Name) and node.func.value.id=='np' and node.func.attr=='tanh':
   need(len(node.args)==1,'one original tanh argument');node.args[0]=self.wrap('preactivation',node.args[0]);return self.wrap('hidden',node)
  return node

class RemoveCaptures(ast.NodeTransformer):
 def visit_Call(self,node):
  self.generic_visit(node)
  if isinstance(node.func,ast.Name) and node.func.id=='capture':return node.args[1]
  return node

def build_programs(root,np,out):
 checked,_=definitions(root/'pinned/checked_replay.py',{'checked_mm','MM'},{'AUDIT'},{'np':np,'ast':ast})
 legacy,old_ast=definitions(root/'pinned/legacy_task.py',{'public_features'},set(),{'np':np})
 public,pub_ast=definitions(root/'pinned/joint_task.py',{'public_features'},set(),{'np':np,'legacy_public_features':legacy['public_features']})
 need(not any(isinstance(n,ast.MatMult) for t in (old_ast,pub_ast) for n in ast.walk(t)),'public feature source has no MatMult; same arithmetic in both loaders')
 tree=ast.parse(read(root/'pinned/joint_deploy.py'));cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='NumpyPolicy')
 predict=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='predict')
 heads=[n for n in predict.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='out' for t in n.targets)]
 need(len(heads)==1 and sum(isinstance(n,ast.MatMult) for n in ast.walk(heads[0]))==2,'original two-MatMult out assignment')
 sigmoid=copy.deepcopy(next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='sigmoid'))
 need(len(sigmoid.decorator_list)==1 and isinstance(sigmoid.decorator_list[0],ast.Name) and sigmoid.decorator_list[0].id=='staticmethod','original static sigmoid')
 sigmoid.decorator_list=[];ns={'np':np};exec(compile(ast.Module(body=[sigmoid],type_ignores=[]),str(root/'pinned/joint_deploy.py'),'exec'),ns)
 programs={};identities={}
 for name in IMPLEMENTATIONS:
  plain=ast.Module(body=[copy.deepcopy(heads[0])],type_ignores=[])
  if name=='v1_checked_sum':plain=checked['MM']().visit(plain)
  plain=ast.fix_missing_locations(plain);instrumented=ast.fix_missing_locations(CaptureStages().visit(copy.deepcopy(plain)))
  need(ast.dump(RemoveCaptures().visit(copy.deepcopy(instrumented)))==ast.dump(plain),'captures preserve arithmetic AST')
  mm=sum(isinstance(n,ast.MatMult) for n in ast.walk(plain))
  cm=sum(isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='checked_mm' for n in ast.walk(plain))
  need((mm,cm)==((2,0) if name=='original_matmult' else (0,2)),'fixed kernel selection')
  record=out.save(name+'_INSTRUMENTED_HEAD.py',(ast.unparse(instrumented)+'\n').encode())
  programs[name]=compile(instrumented,str(out.root/record['name']),'exec')
  identities[name]=dict(source=record,uninstrumented_AST_sha256=hashlib.sha256(ast.dump(plain).encode()).hexdigest(),
   instrumented_AST_sha256=hashlib.sha256(ast.dump(instrumented).encode()).hexdigest(),arithmetic_AST_preserved=True,
   MatMult_nodes=mm,checked_mm_nodes=cm,execution='out assignment only; no NumpyPolicy construction/predict/represent')
 return programs,identities,public['public_features'],ns['sigmoid'],checked

def first(q,mask):
 legal=[a for a,m in enumerate(mask) if m];need(legal,'nonempty legal mask');best=legal[0]
 for a in legal[1:]:
  if q[a]>q[best]:best=a
 return best

def words(a,np):return np.asarray(a,dtype='<f8').tobytes()

def difference(a,b,np):
 need(a.shape==b.shape,'same comparison axes');au=np.asarray(a,dtype='<f8').view('<u8');bu=np.asarray(b,dtype='<f8').view('<u8');where=np.argwhere(au!=bu)
 return dict(rows=len(a),words=int(a.size),bit_unequal_words=int(np.count_nonzero(au!=bu)),numeric_unequal_words=int(np.count_nonzero(a!=b)),
  rows_with_word_difference=int(np.count_nonzero(np.any(au!=bu,axis=1))),maximum_absolute_difference=float(np.max(np.abs(a-b))) if a.size else None,
  first=None if not len(where) else dict(row=int(where[0,0]),column=int(where[0,1]),current_word_le=words(a[tuple(where[0])],np).hex(),reference_word_le=words(b[tuple(where[0])],np).hex()))

def main(root,expected_protocol_sha):
 root=Path(root).resolve();wall=time.monotonic();out=Writer(root/'actual',cap=16777216)
 result=dict(schema='hepta.firstcase-two-producer-diagnostic.result.v1',completed=False,diagnostic_only=True,
  full_Actor_calls=0,teacher_calls=0,fit_calls=0,DP_calls=0,candidate_parameters_created=0,scientific_retry_of_v1=False,
  implementations={},production_NDU_qualified=False,full_kernel_equivalence_proven=False)
 events=[];opened=set();arrays={};active_row=None;active_impl=None;stage={}
 def budget():
  need(time.monotonic()-wall<58 and time.process_time()<29,'CPU/wall cap with final-record reserve')
 try:
  raw=read(root/'PROTOCOL.json');need(pin(raw)['sha256']==expected_protocol_sha,'reviewed diagnostic protocol')
  protocol=json.loads(raw);manifest=json_read(root/'INPUT_MANIFEST.json')
  for name,identity in protocol['files'].items():read(root/name,identity)
  resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912));resource.setrlimit(resource.RLIMIT_CPU,(30,30))
  resource.setrlimit(resource.RLIMIT_FSIZE,(16777216,16777216))
  affinity=sorted(os.sched_getaffinity(0));need(affinity,'existing CPU affinity');os.sched_setaffinity(0,{affinity[0]})
  for key in THREADS:os.environ[key]='1'
  import numpy as np
  expected=json_read(root/'inputs/ORIGINAL_NUMERIC_PROFILE.json');actual=profile(np)
  need(actual==expected,'exact recorded original NumPy/BLAS profile; no tolerance fallback');out.json('PROFILE_BEFORE.json',actual)
  out.json('EXTRA_CURRENT_NUMERIC_OBSERVATIONS.json',dict(affinity=sorted(os.sched_getaffinity(0)),
   numpy_cpu_features=np._core._multiarray_umath.__cpu_features__,NPY_DISABLE_CPU_FEATURES=os.environ.get('NPY_DISABLE_CPU_FEATURES'),
   numpy_error_policy=np.geterr(),scope='extra current observations; original profile did not record these fields or full floating environment'))
  permitted=[root/name for name in protocol['files']]+[root/'PROTOCOL.json',Path('/proc/self/maps'),Path('/usr/bin/python3.14'),Path(np._core._multiarray_umath.__file__).resolve()]
  permitted+=list(expected['loaded_libraries'])
  events,opened=install_scope(permitted,out.root,('/usr/lib/python3.14','/usr/lib/python3/dist-packages/numpy'))
  for name,identity in manifest['inputs'].items():read(root/name,identity)
  world=json_read(root/'inputs/WORLD.json.gz');model=json_read(root/'inputs/e6.json.gz')
  need(set(world)=={'public','states','masks','root'} and world['root']==0 and len(world['states'])==len(world['masks'])==368,'fixed allowed world')
  need(model['schema']=='joint-policy-v1' and model['head_dimensions']==[85,48,4] and model['public_dimensions']==43,'original model shape')
  net={k:np.asarray(v) for k,v in model['network'].items()}
  need(all(a.dtype==np.dtype('float64') and np.isfinite(a).all() for a in net.values()),'actual original network dtype/finite')
  need(net['w1'].shape==(48,85) and net['b1'].shape==(48,) and net['w2'].shape==(4,48) and net['b2'].shape==(4,),'original tensor axes')
  x=np.frombuffer(gzip.decompress(read(root/'inputs/E6_X85.f64le.gz')),dtype='<f8').reshape(368,85)
  cached=np.frombuffer(gzip.decompress(read(root/'inputs/E6_FORWARD50.f64le.gz')),dtype='<f8').reshape(368,50);parent_actions=read(root/'inputs/E6_ACTIONS.u8')
  need(np.isfinite(x).all() and np.isfinite(cached).all() and len(parent_actions)==368,'complete finite cached axes')
  need(words(x[:,43:76],np)==words(cached[:,8:41],np) and words(x[:,76:85],np)==words(cached[:,41:50],np),'same cached mass/bank words')
  need(parent_actions==bytes(first(row[:6],mask) for row,mask in zip(cached,world['masks'])),'saved parent action identity')
  programs,program_ids,pub_fn,sigmoid,checked=build_programs(root,np,out);out.json('PROGRAM_IDENTITIES.json',program_ids)
  out.json('NETWORK_LAYOUTS.json',{k:dict(shape=list(v.shape),strides=list(v.strides),dtype=str(v.dtype),C_contiguous=bool(v.flags.c_contiguous),F_contiguous=bool(v.flags.f_contiguous)) for k,v in net.items()})
  pub=np.empty((368,43));public_started=0;public_cpu=time.process_time()
  for i,state in enumerate(world['states']):
   active_row=i;public_started+=1;pub[i]=pub_fn(world['public'],state);budget()
  result['public_feature_rows']=public_started;result['public_feature_CPU_seconds']=time.process_time()-public_cpu
  result['public_reconstruction_vs_cache']=difference(pub,x[:,:43],np)
  out.save('PUBLIC_RECONSTRUCTED43.f64le.gz',gzip.compress(words(pub,np),mtime=0))
  for name in IMPLEMENTATIONS:
   active_impl=name;counts=dict(rows_started=0,rows_completed=0,w1_dot_completed=0,w2_dot_completed=0,tanh_completed=0,sigmoid_completed=0)
   result['implementations'][name]=counts;stage={};data={k:np.empty((368,width)) for k,width in FIELDS.items()};actions=bytearray()
   arrays[name]=data;cpu=time.process_time();audit_start=checked['AUDIT']['count']
   def capture(label,value):
    need(label in ('w1_dot','preactivation','hidden','w2_dot') and label not in stage,'single capture per stage')
    need(isinstance(value,np.ndarray) and value.dtype==np.dtype('float64') and value.shape==(FIELDS[label],) and np.isfinite(value).all(),'finite original intermediate')
    stage[label]=value.copy()
    if label=='w1_dot':counts['w1_dot_completed']+=1
    if label=='w2_dot':counts['w2_dot_completed']+=1
    if label=='hidden':counts['tanh_completed']+=1
    return value
   ns=dict(np=np,n=net,checked_mm=checked['checked_mm'],capture=capture)
   for i,mask in enumerate(world['masks']):
    active_row=i;budget();stage.clear();counts['rows_started']+=1
    ns.update(pub=x[i,:43],mass=x[i,43:76],bank=x[i,76:85]);exec(programs[name],ns)
    old=ns['out'];need(old.shape==(4,) and np.isfinite(old).all(),'finite original out4');stage['out4']=old.copy()
    p=float(sigmoid(old[3]));counts['sigmoid_completed']+=1
    stage['out8']=np.asarray([0.,*old[:3].tolist(),1-2*p,2*p-1,p,float(old[3])],dtype='<f8')
    need(set(stage)==set(FIELDS),'complete recorded stages')
    for key in FIELDS:data[key][i]=stage[key]
    actions.append(first(stage['out8'][:6],mask));counts['rows_completed']+=1
   counts.update(CPU_seconds=time.process_time()-cpu,checked_mm_successes=checked['AUDIT']['count']-audit_start,
    BLAS_dot_completions=counts['w1_dot_completed']+counts['w2_dot_completed'],
    BLAS_role='actual original head operations' if name=='original_matmult' else 'validation inside successful checked_mm calls')
   counts['out4_vs_saved']=difference(data['out4'],cached[:,[1,2,3,7]],np);counts['out8_vs_saved']=difference(data['out8'],cached[:,:8],np)
   counts['action_differences_from_saved']=sum(a!=b for a,b in zip(actions,parent_actions))
   counts['first_action_difference']=next((i for i,(a,b) in enumerate(zip(actions,parent_actions)) if a!=b),None)
   counts['finite_case_output_word_identity']=counts['out8_vs_saved']['bit_unequal_words']==0
   for key in FIELDS:out.save(name+'/'+key+'.f64le.gz',gzip.compress(words(data[key],np),mtime=0))
   out.save(name+'/ACTIONS.u8',bytes(actions))
  cross={key:difference(arrays['v1_checked_sum'][key],arrays['original_matmult'][key],np) for key in FIELDS};result['cross_implementation']=cross
  first_rows={d['first']['row'] for d in cross.values() if d['first'] is not None}
  first_rows.update(v['out8_vs_saved']['first']['row'] for v in result['implementations'].values() if v['out8_vs_saved']['first'] is not None)
  if first_rows:
   i=min(first_rows);out.json('FIRST_DIFFERENCE.json',dict(row=i,state=world['states'][i],mask=world['masks'][i],
    cached_X85_words_le=words(x[i],np).hex(),cached_forward50_words_le=words(cached[i],np).hex(),reconstructed_public43_words_le=words(pub[i],np).hex(),
    parent_action=parent_actions[i],implementations={name:dict(stages={key:words(data[key][i],np).hex() for key in FIELDS},action=first(data['out8'][i,:6],world['masks'][i])) for name,data in arrays.items()}))
  after=profile(np);need(after==expected,'original recorded profile unchanged after both implementations');out.json('PROFILE_AFTER.json',after)
  need(all(v['rows_started']==v['rows_completed']==368 for v in result['implementations'].values()),'one368-row pass per implementation')
  need(checked['AUDIT']['count']==736,'exactly736 successful checked dot calls')
  for name,identity in manifest['inputs'].items():read(root/name,identity)
  result.update(completed=True,checked_arithmetic_audit=checked['AUDIT'],input_identity_stable=True,
   numeric_scope='original recorded profile matched; originally unrecorded dispatch/FPE fields remain unknown; conclusions limited to finite saved words')
 except BaseException as error:
  result['completed']=False
  result['error']=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc(),active_implementation=active_impl,active_row=active_row)
  if active_impl in result['implementations'] and result['implementations'][active_impl]['rows_completed']<368:
   result['implementations'][active_impl]['CPU_seconds_until_failure']=time.process_time()-cpu
   result['implementations'][active_impl]['checked_mm_successes_until_failure']=checked['AUDIT']['count']-audit_start
  if arrays and 'np' in locals():
   for name,data in arrays.items():
    done=result['implementations'][name]['rows_completed']
    for key in FIELDS:
     if not (out.root/name/(key+'.f64le.gz')).exists():out.save(name+'/'+key+'_COMPLETED_PREFIX.f64le.gz',gzip.compress(words(data[key][:done],np),mtime=0))
  if stage and 'np' in locals():out.json('FAILURE_INTERMEDIATES.json',dict(row=active_row,implementation=active_impl,stages={k:words(v,np).hex() for k,v in stage.items()}))
 result.update(CPU_seconds_including_interpreter_start=time.process_time(),wall_seconds=time.monotonic()-wall,max_RSS_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
 if result['CPU_seconds_including_interpreter_start']>30 or result['wall_seconds']>60:result['completed']=False;result['resource_failure']=True
 snapshot=len(events);out.json('PYTHON_OPEN_AUDIT.json.gz',dict(events=events.copy(),read_files=sorted(opened),scope='snapshot before final metadata writes'))
 result['python_open_events']=snapshot;out.json('RESULT.json',result);out.finish()
 final=dict(CPU_seconds=time.process_time(),wall_seconds=time.monotonic()-wall,output_bytes=sum(p.stat().st_size for p in out.root.rglob('*') if p.is_file()))
 final['resource_qualified']=final['CPU_seconds']<=30 and final['wall_seconds']<=60 and final['output_bytes']<=16777216
 out.json('TERMINAL_RESOURCE_CHECK.json',final)
 print(json.dumps(dict(completed=result['completed'],resource_qualified=final['resource_qualified'],implementations=result['implementations'],error=result.get('error'))),flush=True)
 return 0 if result['completed'] and final['resource_qualified'] else 1
if __name__=='__main__':
 need(len(sys.argv)==3,'ROOT REVIEWED_PROTOCOL_SHA256 required');raise SystemExit(main(sys.argv[1],sys.argv[2]))
