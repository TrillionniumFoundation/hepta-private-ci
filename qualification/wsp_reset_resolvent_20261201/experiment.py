"""Frozen synthetic/source-kernel qualification; no training or market samples."""
from pathlib import Path
from fractions import Fraction as F
import copy
import hashlib
import json
import math
import os
import resource
import signal
import struct
import subprocess
import sys
import time

HERE=Path(__file__).parent

def sha(b): return hashlib.sha256(b).hexdigest()
def write(path,x): path.write_text(json.dumps(x,indent=2,allow_nan=False)+'\n')
def flat(a): return [v for row in a for v in row]
def generic(m,r,w=None,shift=None):
    n=len(r)
    return dict(m=flat(m),r=r,w=w or [1.]*n,shift=shift or [0.]*n)
def physical(p,kind=1): return dict(p=list(p),w=[1.]*10,shift=[0.]*10)

def cases():
    out=[]
    def add(name,kind,old,new):out.append(dict(name=name,kind=kind,n=len(old['w']),old=old,new=new))
    m=[[2.3,-2.],[-3.,3.3]]
    s=generic(m,[1.,-.2]);add('source_two_state_resolvent_identity',0,s,copy.deepcopy(s))
    m=[[1.,-.5],[-.25,1.]]
    add('negative_advantage_positive_global_delta',0,generic(m,[0.,0.]),generic(m,[-.25,1.]))
    add('local_reward_increase_global_value_loss',0,generic([[1.,-.9],[-.1,1.]],[1.,0.]),generic([[1.,-.1],[-.1,1.]],[1.05,0.]))
    add('bad_numeric_approximation_cannot_create_gain',0,generic(m,[1.,1.]),generic(m,[.9,.9],shift=[100.,100.]))
    m=[[1.,-2.],[-.1,1.]]
    add('positive_potential_nonuniform_weights',0,generic(m,[0.,0.],[3.,1.]),generic(m,[.1,.1],[3.,1.]))
    m=[[1.+1e-10,-1.],[-2.,2.+1e-10]]
    add('slow_discounted_reset',0,generic(m,[0.,0.]),generic(m,[0.,1e-6]))
    for mu in [-.6,0.,.6]:
        p=[mu,-.5,.15,.5]
        for name,new in [('identity',p),('cost_down',[mu,-.5,.10,.5]),('cost_up',[mu,-.5,.20,.5]),
                         ('drift_up',[mu+.1,-.5,.15,.5]),('reset_right',[mu,-.5,.15,.54])]:
            add(f'fixed_boundary_mu_{mu}_{name}',1,physical(p),physical(new))
    for drive in [-.5,0.,.5]:
        s=physical([drive,0.,.5],2)
        add(f'source_qvi_drive_{drive}_identity',2,s,copy.deepcopy(s))
    return out

def pack(cases):
    b=bytearray(b'HRDPv001'+struct.pack('<I',len(cases)))
    for c in cases:
        b+=struct.pack('<II',c['kind'],c['n'])
        for name in ['old','new']:
            s=c[name];xs=(s['m']+s['r']) if c['kind']==0 else s['p']
            xs=xs+s['w']+s['shift'];b+=struct.pack('<'+'d'*len(xs),*xs)
    return bytes(b)

def exact_solve(matrix,r):
    n=len(r);a=[[F(matrix[i*n+j]) for j in range(n)]+[F(r[i])] for i in range(n)]
    for k in range(n):
        pivot=next(i for i in range(k,n) if a[i][k]);a[k],a[pivot]=a[pivot],a[k]
        div=a[k][k];a[k]=[v/div for v in a[k]]
        for i in range(n):
            if i!=k and a[i][k]:
                factor=a[i][k];a[i]=[v-factor*u for v,u in zip(a[i],a[k])]
    return [row[-1] for row in a]

def coefficients(p):
    mu,boundary,cost,absolute=p;h=2./6.;sigma=.55;rho=.3
    centers=[(i*h+(i+1)*h)/2 for i in range(6)]
    diffusion=sigma*sigma/(2*h*h)
    left=[max(-mu,0.)/h+diffusion]*6;right=[max(mu,0.)/h+diffusion]*6
    left[0]+=diffusion;right[5]+=diffusion
    g=[0.]*100
    for i in range(6):
        g[i*10+i]=-left[i]-right[i]
        if i:g[i*10+i-1]=left[i]
        if i<5:g[i*10+i+1]=right[i]
    g[55]+=right[5];g[6]=left[0]
    for i in range(6,9):g[i*10+i]=-15.
    g[67]=15.;g[78]=15.
    for j in range(6):g[80+j]=15.*min(1.,max(0.,1.-abs(absolute-boundary-centers[j])/h))
    reward=[0.]*10
    for i in range(6):reward[i]=.8*(boundary+centers[i])-.25
    reward[0]-=cost*left[0]
    return [(.3 if k//10==k%10 else 0.)+(-1.)*g[k] for k in range(100)],reward

class Reader:
    def __init__(self,b):self.b=b;self.at=0
    def take(self,n):
        x=self.b[self.at:self.at+n];assert len(x)==n;self.at+=n;return x
    def word(self):return struct.unpack('<I',self.take(4))[0]
    def nums(self,n):return list(struct.unpack('<'+'d'*n,self.take(8*n)))
    def bands(self,n):
        x=self.nums(n*2);return list(zip(x[::2],x[1::2]))

def verify(cases,raw):
    r=Reader(raw);assert r.take(8)==b'HRDOv001' and r.word()==len(cases)
    cache={};rows=[];checks=0;coefficient_words=0
    def solve(m,r):
        key=tuple(m+r)
        if key not in cache:cache[key]=exact_solve(m,r)
        return cache[key]
    def contains(b,x):
        nonlocal checks
        assert math.isfinite(b[0]) and math.isfinite(b[1]) and F(b[0])<=x<=F(b[1]),(b,str(x))
        checks+=1
    for c in cases:
        n=r.word();assert n==c['n'];ni,apos=r.take(2);systems=[]
        for label in ['old','new']:
            p=r.nums(4);m=r.nums(n*n);reward=r.nums(n);w=r.nums(n);approx=r.nums(n)
            e=r.bands(n);v=r.bands(n);truth=solve(m,reward)
            expected=(c[label]['m'],c[label]['r']) if c['kind']==0 else coefficients(p)
            assert struct.pack('<'+'d'*(n*n+n),*(m+reward))==struct.pack('<'+'d'*(n*n+n),*(expected[0]+expected[1]))
            coefficient_words+=n*n+n
            if c['kind']==1:assert p==c[label]['p']
            for i in range(n):
                ew=sum((F(m[i*n+j])*F(w[j]) for j in range(n)),F(0));assert ew>0
                contains(e[i],ew);contains(v[i],truth[i])
            systems.append(dict(p=p,m=m,r=reward,w=w,approx=approx,e=e,v=v,truth=truth))
        old,new=systems;a=r.bands(n);direct=r.bands(n);coupled=r.bands(n);joint=r.bands(n)
        delta=[v-u for v,u in zip(new['truth'],old['truth'])]
        advantage=[F(new['r'][i])-F(old['r'][i])+sum(((F(old['m'][i*n+j])-F(new['m'][i*n+j]))*old['truth'][j] for j in range(n)),F(0)) for i in range(n)]
        for i in range(n):
            contains(a[i],advantage[i])
            for b in [direct[i],coupled[i],joint[i]]:contains(b,delta[i])
        assert bool(ni)==all(x[0]>=0 for x in joint)
        assert not ni or all(x>=0 for x in delta)
        assert not apos or all(x>=0 for x in advantage)
        if c['kind']:
            assert old['p'][1]==new['p'][1]
            assert delta[9]==0 and joint[9]==(0.,0.)
        rows.append(dict(name=c['name'],kind=c['kind'],states=n,native_noninferior=bool(ni),
                         exact_noninferior=all(x>=0 for x in delta),advantage_nonnegative_theorem=bool(apos),
                         negative_advantage_states=sum(x<0 for x in advantage),negative_delta_states=sum(x<0 for x in delta),
                         exact_delta=[str(x) for x in delta],delta=[float(x) for x in delta],
                         native_delta_bounds=joint,old_physical_parameters=old['p'],new_physical_parameters=new['p'],
                         maximum_value_error=max(abs(float(x-F(y))) for s in systems for x,y in zip(s['truth'],s['approx']))))
    assert r.at==len(raw)
    selected={x['name']:x for x in rows}
    assert selected['negative_advantage_positive_global_delta']['negative_advantage_states']>0
    assert selected['negative_advantage_positive_global_delta']['native_noninferior']
    assert not selected['local_reward_increase_global_value_loss']['native_noninferior']
    assert not selected['bad_numeric_approximation_cannot_create_gain']['native_noninferior']
    return dict(rows=rows,zero_tolerance_interval_checks=checks,coefficient_words_bitwise_verified=coefficient_words,
                distinct_exact_linear_solves=len(cache),false_accepts=0)

def run(binary,out,resume=None):
    def cpu_cap(signum,frame): raise TimeoutError('frozen verifier CPU budget exhausted')
    signal.signal(signal.SIGXCPU,cpu_cap)
    remaining=math.ceil(time.process_time()+120.)
    resource.setrlimit(resource.RLIMIT_CPU,(remaining,remaining+2))
    out.mkdir(exist_ok=False);source={p.name:sha(p.read_bytes()) for p in HERE.iterdir() if p.suffix in ['.py','.rs','.md','.json']}
    c=cases();write(out/'CASES.json',c);input_bytes=pack(c);(out/'INPUT.bin').write_bytes(input_bytes)
    write(out/'PRE_EXECUTION_SEAL.json',dict(sources=source,binary_sha256=sha(binary.read_bytes()),input_sha256=sha(input_bytes),cases=len(c),new_worlds=0,training_steps=0))
    if resume is None:
        before=resource.getrusage(resource.RUSAGE_CHILDREN);wall=time.monotonic()
        p=subprocess.run([str(binary),str(out/'INPUT.bin'),str(out/'OUTPUT.bin')],capture_output=True,timeout=30)
        elapsed=time.monotonic()-wall;after=resource.getrusage(resource.RUSAGE_CHILDREN)
        (out/'NATIVE.stdout').write_bytes(p.stdout);(out/'NATIVE.stderr').write_bytes(p.stderr)
        assert p.returncode==0,p.stderr
        native_cpu=(after.ru_utime+after.ru_stime)-(before.ru_utime+before.ru_stime)
    else:
        assert (resume/'INPUT.bin').read_bytes()==input_bytes
        old_seal=json.loads((resume/'PRE_EXECUTION_SEAL.json').read_text())
        assert old_seal['binary_sha256']==sha(binary.read_bytes())
        for name in ['OUTPUT.bin','NATIVE.stdout','NATIVE.stderr']:(out/name).write_bytes((resume/name).read_bytes())
        elapsed=None;native_cpu=None
        write(out/'SAME_BYTES_RECOVERY.json',dict(original_directory=str(resume),original_science_input_sha256=sha(input_bytes),
              original_science_output_sha256=sha((out/'OUTPUT.bin').read_bytes()),new_native_science_executions=0,
              old_time_counters_not_retained_before_control_assertion=True,all_new_control_processes_counted_separately=True))
    start=time.process_time();result=verify(c,(out/'OUTPUT.bin').read_bytes());cpu=time.process_time()-start
    bad=[]
    base=copy.deepcopy(c[0])
    for name,field,value in [('nonpositive_potential','w',[0.,1.]),('non_m_matrix','m',[1.,1.,-1.,2.]),('singular_reset_without_discount','m',[1.,-1.,-1.,1.])]:
        x=copy.deepcopy(base);x['old'][field]=value;bad.append((name,pack([x])))
    x=copy.deepcopy(c[4]);x['old']['w']=[1.,1.];bad.append(('insufficient_positive_potential',pack([x])))
    physical_case=next(x for x in c if x['kind']==1)
    x=copy.deepcopy(physical_case);x['new']['p'][1]+=.025;bad.append(('boundary_frame_without_transport',pack([x])))
    qvi_case=next(x for x in c if x['kind']==2 and x['old']['p'][0]==0.)
    x=copy.deepcopy(qvi_case);x['new']['p'][0]=.5;bad.append(('QVI_change_without_state_transport',pack([x])))
    x=copy.deepcopy(physical_case);x['old']['p'][3]=100.;bad.append(('invalid_reset_deposit',pack([x])))
    bad.extend([('truncated',input_bytes[:-1]),('trailing',input_bytes+b'x'),('magic',b'BADMAGIC'+input_bytes[8:])])
    x=copy.deepcopy(base);x['old']['r'][0]=float('nan');bad.append(('nonfinite',pack([x])))
    controls=[];control_before=resource.getrusage(resource.RUSAGE_CHILDREN);control_wall=time.monotonic()
    for name,data in bad:
        ip=out/(name+'.input');op=out/(name+'.output');ip.write_bytes(data)
        p=subprocess.run([str(binary),str(ip),str(op)],capture_output=True,timeout=10)
        assert p.returncode==2 and not op.exists(),(name,p.returncode)
        controls.append(dict(name=name,returncode=p.returncode,stderr=p.stderr.decode(),output_created=False,input_sha256=sha(data)))
    preserved=out/'EXISTING.output';preserved.write_bytes(b'existing output must survive')
    p=subprocess.run([str(binary),str(out/'INPUT.bin'),str(preserved)],capture_output=True,timeout=10)
    assert p.returncode==2 and preserved.read_bytes()==b'existing output must survive'
    controls.append(dict(name='existing_output_preserved',returncode=p.returncode,stderr=p.stderr.decode()))
    fp_source=out/'force_fp_mode.c'
    fp_source.write_text('#include <xmmintrin.h>\n__attribute__((constructor)) static void set_mode(void){_mm_setcsr(_mm_getcsr() | MODE);}\n')
    for name,mode in [('FTZ',0x8000),('DAZ',0x40),('FTZ_DAZ',0x8040)]:
        library=out/(name+'.so');output=out/(name+'.output')
        build=subprocess.run(['cc','-shared','-fPIC','-O2',f'-DMODE={mode}',str(fp_source),'-o',str(library)],capture_output=True,timeout=20)
        assert build.returncode==0,build.stderr
        env=dict(os.environ);env['LD_PRELOAD']=str(library)
        p=subprocess.run([str(binary),str(out/'INPUT.bin'),str(output)],env=env,capture_output=True,timeout=10)
        assert p.returncode==2 and b'gradual underflow required' in p.stderr and not output.exists(),(name,p.returncode,p.stderr)
        controls.append(dict(name=name,returncode=p.returncode,stderr=p.stderr.decode(),library_sha256=sha(library.read_bytes()),output_created=False))
    control_after=resource.getrusage(resource.RUSAGE_CHILDREN)
    result.update(schema='hepta.reset-resolvent-component-qualification.v1',scope='source-based fixed physical component; no closed-loop NDU or trained checkpoint claim',
                  cases=len(c),native_cpu_seconds=native_cpu,native_wall_seconds=elapsed,
                  control_cpu_seconds=(control_after.ru_utime+control_after.ru_stime)-(control_before.ru_utime+control_before.ru_stime),
                  control_wall_seconds=time.monotonic()-control_wall,
                  exact_verifier_cpu_seconds=cpu,controls=controls,input_sha256=sha(input_bytes),output_sha256=sha((out/'OUTPUT.bin').read_bytes()),
                  new_worlds=0,training_steps=0,model_promotions=0,physical_parameter_ablations_not_admitted_weight_edits=True)
    write(out/'RESULT.json',result)
    print(json.dumps({k:v for k,v in result.items() if k not in ['rows','controls']},indent=2))

if __name__=='__main__':run(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve(),Path(sys.argv[3]).resolve() if len(sys.argv)==4 else None)
