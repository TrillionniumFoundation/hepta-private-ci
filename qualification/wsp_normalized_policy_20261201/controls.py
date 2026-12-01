"""Independent exact Bayes controls and input/FP rejection controls."""
from fractions import Fraction as F
from pathlib import Path
import copy,io,json,os,resource,subprocess,sys,time
from replay import Reader,choose,pack_world,sha,uints,words,write
ARMS=['KEEP','GAIN','REGRESS']
def toy(diagonal,fee):
 def state(tick,observation=None):
  h=[] if observation is None else [dict(source_tick=0,observation_tick=1,observation=observation,reliability=1.)]
  return dict(tick=tick,charges=0. if tick==0 else fee,history=h)
 states=[state(0),state(1,0),state(1,1),state(1)]
 mask=[True,False,True,False,True,True];stopmask=[True,False,False,False,True,True]
 g=dict(states=states,initial=0,public=dict(failure_probability=.25),masks=[mask,stopmask,stopmask,stopmask],
  posterior=[.5,1.-diagonal,diagonal,.5],
  edges=[[[],[[.25,3,fee],[.375,1,fee],[.375,2,fee]],[]]]+[[[],[],[]] for _ in range(3)])
 def onehot(a):return [float(j==a) for j in range(6)]
 scores=dict(KEEP=[onehot(0) for _ in states],
  GAIN=[onehot(2),onehot(4),onehot(5),onehot(0)],
  REGRESS=[onehot(2),onehot(5),onehot(4),onehot(0)])
 return g,scores
def encode(g,scores,diagonal):
 b=bytearray(b'HNDPv001'+uints(1))
 for i in range(33):b+=words([float(i==j) for j in range(33)])
 b+=words([diagonal,1.-diagonal,1.-diagonal,diagonal])
 return bytes(b+uints(1,len(ARMS))+pack_world(g,scores,ARMS))
def check_output(g,scores,diagonal,fee,raw,expected_gain_accept):
 r=Reader(io.BytesIO(raw));assert r.take(8)==b'HNDOv001' and r.word()==1 and r.word()==3
 for _ in range(4):r.number()
 n,root=r.word(),r.word();assert n==4 and root==0
 checks=0
 def contains(interval,value):
  nonlocal checks
  assert F(interval[0])<=value<=F(interval[1]),(interval,str(value));checks+=1
 for i in range(n):
  contains(r.band(),F(g['posterior'][i]))
  for row in g['edges'][i]:
   assert r.word()==len(row)
   for p,nxt,charge in row:contains(r.band(),F(p))
 for _ in range(n):contains(r.band(),F(0))
 gain=2*F(diagonal)-1;cost=F(fee)
 truth=dict(KEEP=[F(0)]*4,GAIN=[F(3,4)*gain-cost,gain,gain,F(0)],
  REGRESS=[-F(3,4)*gain-cost,-gain,-gain,F(0)])
 rows=[]
 for arm in ARMS:
  joint=[];advantages=[]
  for i in range(n):
   assert r.take(1)[0]==choose(scores[arm][i],g['masks'][i])
   candidate,advantage,independent,coupled,combined=[r.band() for _ in range(5)]
   a=(-cost if i==0 else truth[arm][i]) if arm!='KEEP' else F(0)
   contains(advantage,a)
   for interval in [candidate,independent,coupled,combined]:contains(interval,truth[arm][i])
   joint.append(combined);advantages.append(advantage)
  accepted=all(lo>=0 for lo,hi in joint)
  assert not accepted or all(v>=0 for v in truth[arm])
  if arm=='KEEP':assert accepted and all(x==(0.,0.) for x in joint)
  if arm=='GAIN':
   assert accepted==expected_gain_accept
   if fee>0:assert advantages[0][1]<0 and joint[0][0]>0
  if arm=='REGRESS':assert not accepted
  rows.append(dict(arm=arm,accepted=accepted,exact_root=str(truth[arm][0]),root_interval=joint[0],root_one_step_advantage=advantages[0]))
 assert r.stream.read(1)==b''
 return dict(zero_tolerance_enclosures=checks,rows=rows)
def run(binary,out):
 out.mkdir(exist_ok=False);before=resource.getrusage(resource.RUSAGE_CHILDREN);wall=time.monotonic();scientific=[]
 for name,diagonal,fee,expected in [('negative_advantage_compensated',.75,.1,True),('true_tiny_positive_remains_unresolved',.5+2.**-48,0.,False)]:
  g,scores=toy(diagonal,fee);data=encode(g,scores,diagonal)
  ip,op=out/(name+'.input'),out/(name+'.output');ip.write_bytes(data)
  p=subprocess.run([str(binary),str(ip),str(op)],capture_output=True,timeout=10)
  (out/(name+'.stdout')).write_bytes(p.stdout);(out/(name+'.stderr')).write_bytes(p.stderr)
  assert p.returncode==0,p.stderr
  scientific.append(dict(name=name,input_sha256=sha(data),output_sha256=sha(op.read_bytes()),
   **check_output(g,scores,diagonal,fee,op.read_bytes(),expected)))
 write(out/'EXACT_SMALL_CONTROLS.json',scientific)
 g,scores=toy(.75,.1);valid=encode(g,scores,.75)
 bad=[('truncated',valid[:-1]),('trailing',valid+b'x'),('magic',b'BADMAGIC'+valid[8:])]
 for name,value in [('nonfinite_transition',float('nan')),('negative_transition',-1.),('nonstochastic_transition',2.)]:
  b=bytearray(valid);b[12:20]=words([value]);bad.append((name,bytes(b)))
 c_offset=12+33*33*8
 b=bytearray(valid);b[c_offset:c_offset+8]=words([0.]);bad.append(('decoder_outside_error_theorem',bytes(b)))
 failure_offset=c_offset+4*8+8+8
 b=bytearray(valid);b[failure_offset:failure_offset+8]=words([1.1]);bad.append(('invalid_failure_probability',bytes(b)))
 x=copy.deepcopy(g);x['edges'][0][1]=x['edges'][0][1][1:];bad.append(('missing_positive_failure_support',encode(x,scores,.75)))
 x=copy.deepcopy(g);x['edges'][0][1][2][1]=1;bad.append(('duplicate_success_symbol_support',encode(x,scores,.75)))
 node_offset=c_offset+4*8+8+16
 b=bytearray(valid);b[node_offset+8:node_offset+12]=uints(4);bad.append(('observation_count_budget',bytes(b)))
 controls=[]
 for name,data in bad:
  ip,op=out/(name+'.input'),out/(name+'.output');ip.write_bytes(data)
  p=subprocess.run([str(binary),str(ip),str(op)],capture_output=True,timeout=10)
  (out/(name+'.stdout')).write_bytes(p.stdout);(out/(name+'.stderr')).write_bytes(p.stderr)
  assert p.returncode==2 and not op.exists(),(name,p.returncode,p.stderr)
  controls.append(dict(name=name,returncode=p.returncode,output_created=False,stderr=p.stderr.decode()))
 ip=out/'valid.input';ip.write_bytes(valid);existing=out/'EXISTING.output';existing.write_bytes(b'preserved')
 p=subprocess.run([str(binary),str(ip),str(existing)],capture_output=True,timeout=10)
 assert p.returncode==2 and existing.read_bytes()==b'preserved'
 controls.append(dict(name='existing_output_preserved',returncode=p.returncode))
 c=out/'force_fp.c';c.write_text('#include <xmmintrin.h>\n#include <fenv.h>\n__attribute__((constructor)) static void mode(void){\n#ifdef MXMODE\n_mm_setcsr(_mm_getcsr() | MXMODE);\n#else\nfesetround(ROUND_MODE);\n#endif\n}\n')
 for name,define in [('FTZ','MXMODE=32768'),('DAZ','MXMODE=64'),('FTZ_DAZ','MXMODE=32832'),('ROUND_UP','ROUND_MODE=FE_UPWARD'),('ROUND_DOWN','ROUND_MODE=FE_DOWNWARD'),('ROUND_ZERO','ROUND_MODE=FE_TOWARDZERO')]:
  library,op=out/(name+'.so'),out/(name+'.output')
  build=subprocess.run(['cc','-shared','-fPIC','-O2','-D'+define,str(c),'-lm','-o',str(library)],capture_output=True,timeout=20)
  assert build.returncode==0,build.stderr
  env=dict(os.environ);env['LD_PRELOAD']=str(library)
  p=subprocess.run([str(binary),str(ip),str(op)],env=env,capture_output=True,timeout=10)
  (out/(name+'.stderr')).write_bytes(p.stderr)
  assert p.returncode==2 and not op.exists(),(name,p.returncode,p.stderr)
  assert b'gradual underflow' in p.stderr or b'nearest-even' in p.stderr
  controls.append(dict(name=name,returncode=p.returncode,output_created=False,stderr=p.stderr.decode(),library_sha256=sha(library.read_bytes())))
 after=resource.getrusage(resource.RUSAGE_CHILDREN)
 result=dict(schema='hepta.normalized-policy-controls.v1',synthetic_laws=2,new_empirical_worlds=0,new_network_forwards=0,
  new_training_steps=0,false_accepts=0,scientific=scientific,controls=controls,
  child_cpu_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,wall_seconds=time.monotonic()-wall)
 write(out/'RESULT.json',result);print(json.dumps({k:v for k,v in result.items() if k not in ['scientific','controls']},indent=2))
if __name__=='__main__':run(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
