"""Shared frozen-head primitives; original full Actor is never invoked."""
from pathlib import Path
from fractions import Fraction as F
import ctypes,gzip,hashlib,json,math,os,platform,sys,sysconfig,time
import numpy as np
import numpy.linalg
import numpy.linalg._umath_linalg
import allowed_context
from io_contract import install_scope
from event_io import Writer,need,read,json_read,jb,pin,scalar
ARMS=('direct_q147','direct_belief49','direct_joint196','pgd20','pgd100','pgd500','pgd2000')
THREAD_KEYS=('BLIS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS')
DATA_CAP=536870912-16777216  # reserve 16 MiB for controller logs and failure records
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
def out8(out4):
 need(np.isfinite(out4).all(),'finite raw four-head outputs')
 p=float(1/(1+np.exp(-np.clip(out4[3],-700,700))))
 return np.array([0.,float(out4[0]),float(out4[1]),float(out4[2]),1-2*p,2*p-1,p,float(out4[3])],dtype=np.float64)
def numerical_profile(root):
 expected=json_read(root/'inputs/EXPECTED_NUMPY_PROFILE.json')
 need(sys.byteorder==expected['byteorder'] and sys.version==expected['python'] and np.__version__==expected['numpy'],'frozen numerical producer')
 need(platform.machine()==expected['machine'],'frozen machine architecture')
 need(ctypes.CDLL(None).fegetround()==0,'FE_TONEAREST')
 need(float.fromhex('0x1p-1022')*.5==float.fromhex('0x0.8p-1022'),'gradual underflow')
 env={k:os.environ.get(k) for k in THREAD_KEYS};need(env==expected['thread_environment'],'single-thread environment')
 loaded={}
 protocol=json_read(root/'PROTOCOL.json')
 extra=protocol['additional_numeric_files']
 need(str(Path(np.linalg._umath_linalg.__file__).resolve()) in extra,'explicit eigh extension identity')
 for path,identity in (expected['loaded_files']|extra).items():
  b=Path(path).read_bytes();need(pin(b)==identity,'numeric runtime file '+path);loaded[path]=identity
 return dict(python=sys.version,numpy=np.__version__,byteorder=sys.byteorder,thread_environment=env,loaded_files=loaded,FE_TONEAREST=True,prior_profile_sha256=pin(read(root/'inputs/EXPECTED_NUMPY_PROFILE.json'))['sha256'])
def scoped_opens(root,manifest,phase,out,extra_reads=()):
 permitted={str((root/p).resolve()) for p in manifest[phase+'_inputs']}
 permitted.update(str(Path(p).resolve()) for p in extra_reads)
 protocol=json_read(root/'PROTOCOL.json')
 for name,identity in protocol['source_files'].items():
  read(root/name,identity);permitted.add(str((root/name).resolve()))
 permitted.add(str((root/'PROTOCOL.json').resolve()))
 deps=tuple(manifest['dependency_read_directories'])
 need(deps==(str(Path(sysconfig.get_path('stdlib')).resolve()),str(Path(np.__file__).resolve().parent)),'declared Python/NumPy roots')
 return install_scope(permitted,out.root,deps)
def load_network(root):
 model=json_read(root/'inputs/e6.json.gz')
 need(model['schema']=='joint-policy-v1' and model['public_dimensions']==43 and model['head_dimensions']==[85,48,4],'original E6 architecture')
 n={k:np.asarray(v,dtype=np.float64) for k,v in model['network'].items()}
 need(n['w1'].shape==(48,85) and n['b1'].shape==(48,) and n['w2'].shape==(4,48) and n['b2'].shape==(4,),'fixed head shapes')
 return model,n,allowed_context.load_allowed(root/'pinned')
def reconstruct(root,case,network,interfaces,counts):
 start=time.process_time();world=json_read(root/case['world']);n=case['states']
 need(set(world)=={'public','states','masks','root'} and world['root']==0 and len(world['states'])==len(world['masks'])==n,'allowed world contract')
 need(all(len(row)==6 and any(row) for row in world['masks']),'six-action legal masks')
 fwd=array(gzip.decompress(read(root/case['forward50'])),(n,50));hidden=np.empty((n,48));baseline=np.empty((n,4))
 features=interfaces.ctx.deploy['public_features'];mm=interfaces.ctx.checked_mm
 for i,(state,mask) in enumerate(zip(world['states'],world['masks'])):
  pub=np.asarray(features(world['public'],state),dtype=np.float64);need(pub.shape==(43,),'public43')
  x=np.r_[pub,fwd[i,8:41],fwd[i,41:50]];need(x.shape==(85,),'X85')
  h=np.tanh(mm(network['w1'],x)+network['b1'])
  old=mm(network['w2'],h)+network['b2']
  need(words(old)==words(fwd[i,[1,2,3,7]]),'old four-head 48-sum-plus-bias word identity')
  need(words(out8(old))==words(fwd[i,:8]),'old full Q6/belief/logit word identity')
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

