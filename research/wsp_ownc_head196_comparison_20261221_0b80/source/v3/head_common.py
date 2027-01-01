"""Shared frozen-head primitives; original full Actor is never invoked."""
from pathlib import Path
from fractions import Fraction as F
import ctypes,gzip,hashlib,json,math,os,platform,sys,sysconfig,time
import numpy as np
import numpy.linalg
import numpy.linalg._umath_linalg
import head_programs
import numeric_profile as producer_profile
from io_contract import install_scope
from event_io import need,read,json_read,jb,pin,scalar
from bounded_io import Writer
from resource_contract import PHASE_CAPS
ARMS=('direct_q147','direct_belief49','direct_joint196','pgd20','pgd100','pgd500','pgd2000')
THREAD_KEYS=('BLIS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS')
def words(x):return np.asarray(x,dtype='<f8').tobytes(order='C')
def array(raw,shape):
 a=np.frombuffer(raw,dtype='<f8').reshape(shape)
 need(np.isfinite(a).all(),'finite saved binary64');return a
def first(q,mask):
 valid=[i for i,m in enumerate(mask) if m];need(valid and all(math.isfinite(float(q[i])) for i in valid),'finite legal Q')
 best=valid[0]
 for i in valid[1:]:
  if q[i]>q[best]:best=i
 return best
def out8(out4,interfaces):
 need(np.isfinite(out4).all(),'finite raw four-head outputs')
 p=float(interfaces.sigmoid(out4[3]))
 return np.array([0.,float(out4[0]),float(out4[1]),float(out4[2]),1-2*p,2*p-1,p,float(out4[3])],dtype=np.float64)
def numerical_profile(root):
 expected_raw=read(root/'inputs/ORIGINAL_NUMERIC_PROFILE.json')
 need(pin(expected_raw)['sha256']=='184e362b2f4514bbf97f27f2ca5b90d91ed812b68c5f2e65012201d5be8beba8','original recorded numeric profile identity')
 expected=json.loads(expected_raw);actual=producer_profile.profile(np)
 need(actual==expected,'all recorded original NumPy/BLAS fields')
 loaded=dict(actual['loaded_libraries'])
 loaded[str(Path(sys.executable).resolve())]=actual['executable']
 loaded[str(Path(np._core._multiarray_umath.__file__).resolve())]=actual['numpy_core']
 protocol=json_read(root/'PROTOCOL.json')
 extra=protocol['additional_numeric_files']
 need(str(Path(np.linalg._umath_linalg.__file__).resolve()) in extra,'explicit eigh extension identity')
 for path,identity in extra.items():
  b=Path(path).read_bytes();need(pin(b)==identity,'numeric runtime file '+path);loaded[path]=identity
 return dict(original_recorded_profile=actual,loaded_files=loaded,prior_profile_sha256=pin(expected_raw)['sha256'],
  current_CPU_features=np._core._multiarray_umath.__cpu_features__,current_numpy_error_policy=np.geterr(),
  full_historical_dispatch_or_FPE_identity_proven=False)
def scoped_opens(root,manifest,phase,out,extra_reads=()):
 permitted={str((root/p).resolve()) for p in manifest[phase+'_inputs']}
 permitted.update(str(Path(p).resolve()) for p in extra_reads)
 protocol=json_read(root/'PROTOCOL.json')
 for name,identity in protocol['source_files'].items():
  read(root/name,identity);permitted.add(str((root/name).resolve()))
 permitted.add(str((root/'PROTOCOL.json').resolve()))
 permitted.add('/proc/self/maps')
 deps=tuple(manifest['dependency_read_directories'])
 need(deps==(str(Path(sysconfig.get_path('stdlib')).resolve()),str(Path(np.__file__).resolve().parent)),'declared Python/NumPy roots')
 return install_scope(permitted,out.root,deps)
def load_network(root):
 model=json_read(root/'inputs/e6.json.gz')
 need(model['schema']=='joint-policy-v1' and model['public_dimensions']==43 and model['head_dimensions']==[85,48,4],'original E6 architecture')
 n={k:np.asarray(v,dtype=np.float64) for k,v in model['network'].items()}
 need(n['w1'].shape==(48,85) and n['b1'].shape==(48,) and n['w2'].shape==(4,48) and n['b2'].shape==(4,),'fixed head shapes')
 need(all(v.flags.c_contiguous for v in n.values()),'original network contiguous layout')
 return model,n,head_programs.load(root/'pinned',np)
def reconstruct(root,case,network,interfaces,counts):
 start=time.process_time();world=json_read(root/case['world']);n=case['states']
 need(set(world)=={'public','states','masks','root'} and world['root']==0 and len(world['states'])==len(world['masks'])==n,'allowed world contract')
 need(all(len(row)==6 and any(row) for row in world['masks']),'six-action legal masks')
 fwd=array(gzip.decompress(read(root/case['forward50'])),(n,50));hidden=np.empty((n,48));baseline=np.empty((n,4))
 qualified_x=array(gzip.decompress(read(root/case['qualified_x85'])),(n,85)) if 'qualified_x85' in case else None
 features=interfaces.public
 for i,(state,mask) in enumerate(zip(world['states'],world['masks'])):
  pub=np.asarray(features(world['public'],state),dtype=np.float64);need(pub.shape==(43,),'public43')
  if qualified_x is not None:
   need(words(np.r_[pub,fwd[i,8:41],fwd[i,41:50]])==words(qualified_x[i]),'qualified64 public/mass/bank X85 bytes')
   counts['qualified_X85_words_checked']=counts.get('qualified_X85_words_checked',0)+85
  counts['original_head_reconstructions_started']=counts.get('original_head_reconstructions_started',0)+1
  h,old=interfaces.baseline(network,pub,fwd[i,8:41],fwd[i,41:50])
  counts['original_head_reconstructions_completed']=counts.get('original_head_reconstructions_completed',0)+1
  need(h.shape==(48,) and old.shape==(4,) and np.isfinite(h).all(),'original head axes and finite hidden')
  actual=words(old);expected=words(fwd[i,[1,2,3,7]])
  if actual!=expected:
   counts['first_original_out4_identity_failure']=dict(case=case['output_name'],row=i,actual_word_hex=actual.hex(),expected_word_hex=expected.hex())
  need(actual==expected,'old original-AST 48-dot-plus-bias word identity')
  need(words(out8(old,interfaces))==words(fwd[i,:8]),'old original full Q6/belief/logit word identity')
  hidden[i]=h;baseline[i]=old
 counts['hidden_rows']=counts.get('hidden_rows',0)+n
 counts['baseline_out4_words']=counts.get('baseline_out4_words',0)+4*n
 counts['baseline_out8_words']=counts.get('baseline_out8_words',0)+8*n
 counts['hidden_reconstruction_cpu_seconds']=counts.get('hidden_reconstruction_cpu_seconds',0.)+time.process_time()-start
 return world,fwd,hidden,baseline
def teacher(root,case,world):
 own=json_read(root/case['teacher_graph']);opt=json_read(root/case['teacher_optimal']);n=case['states']
 need(opt['raw_graph_sha256']==pin(jb(own))['sha256'],'C raw graph binding')
 need(len(opt['q'])==len(own['posterior'])==n,'teacher axes')
 target=np.zeros((n,4));valid=np.zeros((n,4),dtype=bool)
 for i,mask in enumerate(world['masks']):
  for j in range(3):
   if mask[j+1]:
    need(opt['q'][i][j+1] is not None,'legal teacher Q');target[i,j]=float(F(opt['q'][i][j+1]));valid[i,j]=True
   else:need(opt['q'][i][j+1] is None,'illegal teacher Q must be null')
  p=float(own['posterior'][i]);need(math.isfinite(p) and 0<=p<=1,'own posterior')
  clipped=min(1-2**-24,max(2**-24,p));target[i,3]=math.log(clipped)-math.log1p(-clipped);valid[i,3]=True
 need(np.isfinite(target).all(),'finite teacher target')
 return target,valid
def rho_squared(theta):
 return sum((F(float(v))**2 for v in theta[:3].flat),F(0))/4
def objective(delta,A,g,const):
 return float(const+0.5*np.einsum('hi,hij,hj->',delta,A,delta,optimize=False)-np.sum(g*delta))
def seal_theta(theta0,delta,rho2,active=None):
 candidate=theta0+delta;history=[]
 for attempt in range(5):
  if active is not None:candidate[~np.asarray(active,dtype=bool)]=theta0[~np.asarray(active,dtype=bool)]
  b=words(candidate);actual=np.frombuffer(b,dtype='<f8').reshape(4,49).copy()
  sq=sum(((F(float(a))-F(float(b)))**2 for a,b in zip(actual.flat,theta0.flat)),F(0))
  history.append(dict(attempt=attempt,norm_squared_exact=str(sq),feasible=sq<=rho2))
  if sq<=rho2:return actual,b,history
  need(attempt<4,'serialized norm still outside after four fixed shrinkages')
  delta=delta*(1-2**-40);candidate=theta0+delta
 raise AssertionError('unreachable')

