"""Independent first-passage paths with nested stopping times for different resets."""
import json,struct,math,ctypes as ct,numpy as np
from clock_draw import save,sha
from hcsn.leased_stem_20261230 import hia_kernel as kernel
def need(ok,name):
    if not ok:raise ValueError(name)
def bits(t):
    return struct.unpack('<Q',struct.pack('<d',t))[0]
def gate(d,hia,rows):
    asm,native,_=kernel._compiler(hia)
    code=d/'tail_gate.hepta'
    doc=asm.assemble_program(code.read_text(),source_name=code.name)
    dst=d/'tail.so'
    report=native.build_program_machine(doc.as_dict(),dst)
    need(report['ok'] and sha(dst.read_bytes())==report['artifact_sha256'],'compiled')
    f=ct.CDLL(str(dst.resolve())).tail_reset
    f.argtypes=[ct.c_uint64]*3;f.restype=ct.c_uint64
    rng=np.random.default_rng(619720223465)
    t=[0.,np.nextafter(0.,1.),np.nextafter(3.,0.),3.,np.nextafter(3.,4.),4.5,np.finfo(float).max]
    t+=rng.uniform(0,6,1024).tolist()
    calls=0
    bank=[]
    for row in rows:
        packet=bytes.fromhex(row['head'])
        name,C,a,b=struct.unpack('<4sddf',packet)
        need(name==b'WR01'and C==3. and a==.85 and row['reset']==b and .5<=b<=1.25,'packet')
        for time in t:
            for u in (b,0.):
                v=f(bits(time),bits(a),bits(u))
                need(v==bits(b if time>C and u else a),'native')
                calls+=1
        bank.append(packet)
    return dict(native_calls=calls,packets=sha(b''.join(bank)),source=sha(code.read_bytes()),
        native={k:report[k]for k in ('artifact_sha256','target','machine_text_bytes','machine_text_sha256','implementation_sha256')})
def paths(row,i,n=262144):
    # A defective first passage has a finite Wald law with probability exp(-2*mu*d/s**2).
    rng=np.random.default_rng([61029088,i])
    x,a,m,s,h,T=row['context']
    b=row['reset']
    cutoff=3.;upper=4.5
    def sample(d,n):
        hit=rng.random(n)<math.exp(-2*m*d/(s*s))
        ret=np.full(n,np.inf)
        ret[hit]=rng.wald(d/m,(d/s)**2,int(hit.sum()))
        return ret
    t=sample(x,n)
    counts=np.zeros(n,dtype=np.int16)
    # First post-cut event still has parent distance. Times exactly at cutoff use parent.
    while True:
        ids=np.flatnonzero(t<=cutoff)
        if not len(ids):break
        counts[ids]+=1
        t[ids]+=h+sample(a,len(ids))
    after=np.flatnonzero(np.isfinite(t))
    issued=np.flatnonzero(t<=upper)
    # Draw two lifetime tails from a common survival uniform.
    E=rng.exponential(size=len(after))
    def life(z):
        y=counts.copy()
        y[after]+=1+np.floor(E*(s*s)/(2*m*z)).astype('i2')
        return y
    parent=life(a);child=life(b)
    # Independent of the lifetime sampler, simulate the distribution at upper.
    # For a longer restart distance add the first passage over the extra distance.
    lo=t[issued].copy();hi=lo.copy()
    diff=np.zeros(len(lo),dtype='i2')
    for _ in range(8):
        idx=np.flatnonzero(lo<=upper)
        if not len(idx):break
        common=h+sample(min(a,b),len(idx))
        lo[idx]+=common
        hi[idx]+=common+sample(abs(b-a),len(idx))
        need(np.all(lo[idx]<=hi[idx]),'nested')
        diff[idx]+=(lo[idx]<=upper).astype('i2')-(hi[idx]<=upper).astype('i2')
    need(not np.any(lo<=upper),'support')
    sign=1 if b<a else -1
    need(np.all((child-parent)*sign>=0),'monotone')
    delta=np.zeros(n,dtype='i2');delta[issued]=diff*sign
    def check(z,center):
        err=float(z.mean()-center);se=float(z.std(ddof=1)/np.sqrt(n))
        return [float(z.mean()),float(center),se,err/se]
    ratio=row['request']/100
    results=dict(index=i,n=n,finite=check(delta,row['delta']),life=check(child-ratio*parent,0.),
        at_cut=check(counts,row['count_at_cut']),ever_after=check(np.isfinite(t),row['expected_first_after']),
        changed_at_final=int(np.count_nonzero(diff)),changed_life=int(np.count_nonzero(child-parent)))
    print(i,results['finite'][3],results['life'][3],flush=True)
    return results
def run(d,hia,source):
    raw=source.read_bytes()
    need(sha(raw)=='460fa3946be624dd3bef115765b1ff503fb6ac37ac1c3a583e64ade3c1bbb110','panel')
    rows=json.loads(raw)['rows']
    out=gate(d,hia,rows)
    out.update(source_record=sha(raw),sim=[paths(row,i)for i,row in enumerate(rows)if row['static']=='no-proposal'])
    save(d,'tail_paths.json',out)
