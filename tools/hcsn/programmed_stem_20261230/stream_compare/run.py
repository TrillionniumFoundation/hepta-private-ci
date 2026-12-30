"""Rebuild and measure all serial kernels. Uses only synthetic, deterministic inputs."""
from pathlib import Path
import sys,hashlib,subprocess,json,tempfile
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
PINS = {'stem.py':'ceffc3bd724bc4c1ce120678b502d27782057e9fb0c225aae18881809f55da25',
        'hia_theta.py':'f67fe08b53e875d30ea919b33634603a19daf5479293f7d3fd4b9ec586daa1e7'}


def need(ok,label):
    if not ok:
        raise ValueError(label)


def sha(buf):
    return hashlib.sha256(buf).hexdigest()


for path,pin in PINS.items():
    need(sha((HERE.parent/path).read_bytes())==pin,path)
import stem

SIZES=(128,512,2048,8192)
R=3
PASSES=3
W=128
D=16
SEED=8192314
METHODS=('front','mode','collapsed','full','window','fir','kv','kv_window','linear',
         'hcsn','address','slot','hcsn_fast','exact_scan')
OPTIONS=['-std=c11','-Wall','-Wextra','-Werror','-ffp-contract=off','-O3',
         '-march=native','-fstack-usage']


def data(n):
    rng=np.random.default_rng(SEED)
    t=np.arange(max(SIZES))
    x=.45*np.sin(t/91.)+.35*(2*((t//353)%2)-1)+rng.uniform(-.2,.2,len(t))
    ids=rng.permutation(65536)[:len(t)]
    v=2*rng.integers(2,size=len(t))-1
    q=rng.permutation(n)
    tokens=np.column_stack([x[:n],ids[:n],v[:n],ids[q]]).astype('<f8')
    return tokens,q


def reference(t,g):
    """Independent Python stem.advance and extended precision geometric sums."""
    b,a=np.array([.375]),np.ones(1)
    key=2*((t[:,1].astype('i8')[:,None]>>np.arange(D))&1)-1
    drive=.6*key*t[:,2,None]
    u,v=np.full((2,D),.375),np.ones((2,D))
    z=np.zeros(D)
    fronts=[]
    for x,row in zip(t[:,0],drive,strict=True):
        b,a=stem.advance(x,b,a,2.)
        fronts.append(float(b[0]))
        u,v=stem.advance(np.stack([row,-row]),u,v,2.)
        z=z*(1-g)+g*(u[0]-u[1])
    kernel=np.longdouble(g)*np.longdouble(1-g)**np.arange(len(t))
    exact=np.convolve(np.array(fronts,dtype=np.longdouble),kernel)[:len(t)]
    limited=np.convolve(np.array(fronts,dtype=np.longdouble),kernel[:W])[:len(t)]
    return np.array(fronts),exact,limited,key@z


def evaluate(t,q,ref,outputs):
    n=len(q)
    b,z,limited,hcsn=ref
    report={}
    for k in METHODS[:6]:
        y=outputs[k][0]
        want=b if k=='front' else limited if k=='window' else z
        residual=float(np.max(abs(y-want)))
        need(residual<1.e-11,k)
        report[k]=dict(vs_rule_max=residual,vs_target_max=float(np.max(abs(y-z))),
            vs_target_mae=float(np.mean(abs(y-z))),last=float(y[-1]))
    need(np.array_equal(outputs['mode'][0],outputs['collapsed'][0]),'algebraic identity')
    target=t[q,2]
    recent=q>=n-W
    for k in METHODS[6:]:
        y,hit=outputs[k]
        ok=y*target>0
        stat=dict(correct=int(ok.sum()),ties=int((y==0).sum()),n=n,
           recent=int(ok[recent].sum()),recent_n=int(recent.sum()),
           older=int(ok[~recent].sum()),older_n=int((~recent).sum()))
        if k in ('kv','kv_window'):
            expected=recent if k=='kv_window' else np.ones(n,dtype=bool)
            need(np.array_equal(hit,expected) and ok[expected].all(), 'KV sign and support')
            stat.update(gated_accept=int(hit.sum()),gated_correct=int(ok[expected].sum()),
                        max_hit_value_error=float(np.max(abs(y[expected]-target[expected]))))
        if k in ('address','slot','exact_scan'):
            need(np.array_equal(y,target),'exact signs')
        if k in ('hcsn','hcsn_fast'):
            diff=float(np.max(abs(y-hcsn[q])))
            need(diff<1.e-11,'compiled HCSN')
            stat.update(ref_max=diff)
        if k=='linear':
            key=2*((t[:,1].astype('i8')[:,None]>>np.arange(D))&1)-1
            expected=key[q]@(key.T@t[:,2])
            need(np.array_equal(y,expected),'linear reference')
        report[k]=stat
    return report


def invoke(binary,folder,k,t,gain):
    n=len(t)
    out=folder/'output.bin'
    a=subprocess.run([binary,str(METHODS.index(k)),str(n),str(R),repr(float(gain)),out],
         input=t.tobytes(),capture_output=True,check=True)
    lines=a.stdout.decode().splitlines()
    count,buf,aux,filter_bytes,setup=map(int,lines[0].split()[1:])
    peak=int(lines[-1].split()[1])
    trials=[list(map(int,r.split()[1:])) for r in lines[1:-1]]
    need(len(trials)==R and count==n*(1 if k in METHODS[:6] else 2),'trial count')
    payload=out.read_bytes()
    need(len(payload)==n*12,'output size')
    y=np.frombuffer(payload,dtype='<f8',count=n)
    hit=np.frombuffer(payload,dtype='<i4',offset=n*8)
    need(np.isfinite(y).all(),'finite scores')
    state=buf+(16 if k=='front' else filter_bytes if k in METHODS[:6] else 0)
    # Cache cursors are external serial loop positions shared by all implementations.
    extra=96 if k=='hcsn_fast' else 0
    meta=dict(steps=count,persistent_bytes=state,
              additional_constant_bytes=aux+extra,cache_arena=buf,
              process_peak_KiB=peak,setup_ns=setup,raw=trials)
    return y,hit,meta


def interval(a):
    return [round(float(f(a)),3) for f in (np.min,np.median,np.max)]


def timings(records):
    out={}
    for k,rows in records.items():
        a=np.array([t for r in rows for t in r['raw']],dtype='f8')
        total=a[:,1]+a[:,2]
        s=rows[0]
        count=s['steps']
        out[k]=dict(persistent_bytes=s['persistent_bytes'],
            additional_constant_bytes=s['additional_constant_bytes'],
            peak_KiB=interval([r['process_peak_KiB'] for r in rows]),
            setup_ns=interval([r['setup_ns'] for r in rows]),reset_ns=interval(a[:,0]),
            total_ms=interval(total/1.e6),mean_ns_per_event=interval(total/count),
            isolated_ns=interval(a[:,3]/a[:,4]),first_phase_ms=interval(a[:,1]/1.e6),
            second_phase_ms=interval(a[:,2]/1.e6))
    return out


def bench(folder):
    need(sys.byteorder=='little','binary representation')
    src=HERE/'stream.c'
    binary=folder/'stream'
    subprocess.run(['cc',*OPTIONS,str(src),'-lm','-o',str(binary)],check=True)
    version=subprocess.check_output(['cc','--version']).decode().splitlines()[0]
    stack={}
    for p in folder.glob('*.su'):
        for line in p.read_text().splitlines():
            name,num,tag=line.split('\t')
            stack[name.split(':')[-1]]=[int(num),tag]
    rate=stem.ThetaMemory(backend='f64').rates[6]
    gain=-np.expm1(-2.*rate)
    raw={}
    report=dict(source=sha(src.read_bytes()),pins=PINS,seed=SEED,rate=float(rate),
        gain=float(gain),window=W,bit_width=D,compiler=version,options=OPTIONS,stack=stack,
        numpy=np.__version__,repeats=R,passes=PASSES,lengths={})
    order_rng=np.random.default_rng(SEED+3)
    for n in SIZES:
        t,q=data(n)
        ref=reference(t,gain)
        outputs={}
        logs={k:[] for k in METHODS}
        schedule=[]
        for _ in range(PASSES):
            order=order_rng.permutation(METHODS).tolist()
            schedule.append(order)
            for k in order:
                y,hit,meta=invoke(binary,folder,k,t,gain)
                if k in outputs:
                    need(np.array_equal(y,outputs[k][0]) and np.array_equal(hit,outputs[k][1]),
                         'deterministic repetitions')
                outputs[k]=y,hit
                logs[k].append(meta)
        e=evaluate(t,q,ref,outputs)
        report['lengths'][n]=dict(source=sha(t.tobytes()),accuracy=e,times=timings(logs))
        raw[n]=dict(schedule=schedule,trials=logs)
        print(n,e['hcsn']['correct'],e['kv']['correct'],
              report['lengths'][n]['times']['kv']['total_ms'],flush=True)
    return report,raw


if __name__=='__main__':
    target=Path(sys.argv[1])
    with tempfile.TemporaryDirectory(dir=HERE) as folder:
        result,records=bench(Path(folder))
    for name,doc in [('RESULTS.json',result),('TIMES.json',records)]:
        with (target/name).open('x') as f:
            f.write(json.dumps(doc,sort_keys=True,separators=(',',':'))+'\n')
