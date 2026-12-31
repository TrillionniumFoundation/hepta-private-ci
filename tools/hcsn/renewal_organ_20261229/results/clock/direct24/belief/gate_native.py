"""Direct HIA realization of the dual gate. Eliminate division by positive cross multiplication."""
from r2_hia import Body,bits,program,kernel,ct,Path,np,need,sha
from gate_readout import checked,THRESHOLDS
from r2_assign import open_fields
import subprocess

def mass(name,p,h,positive):
    b=Body(name,3)
    a,c=b.finite('v1'),b.finite('v2')
    prob=lambda v:b.num(bits(v))
    selected=b.val('compare.eq(v0,'+b.num(1)+')','bool')
    # Match both the observation complement and the complement of that result.
    u,v=(p,1-p)if positive else (1-p,1-(1-p))
    y=b.val('select('+selected+','+prob(u)+','+prob(v)+')')
    if not positive:a,c=c,a
    out=b.mul(y,b.add(b.mul(prob(1-h),a),b.mul(prob(h),c)))
    return b.body(b.finite(out))

def total():
    b=Body('normalizer',4)
    x,y,z,t=[b.finite('v'+str(i))for i in range(4)]
    return b.body(b.finite(b.add(b.add(x,y),b.add(z,t))))

def combined(w):
    b=Body('scaled',4)
    base,z,a,c=[b.finite('v'+str(i))for i in range(4)]
    adjust=b.add(b.mul(b.num(bits(w[24])),a),b.mul(b.num(bits(w[25])),c))
    return b.body(b.finite(b.add(b.mul(base,z),adjust)))

def gate():
    high,floor,gain,guard=THRESHOLDS
    b=Body('admit',4)
    old,q,a,z=[b.finite('v'+str(i))for i in range(4)]
    # a is D0. total mass D0+D1 is tested by a separate HIA function.
    ab=lambda s:b.val('bit.and('+s+','+b.num((1<<63)-1)+')')
    gt=lambda s,v:b.val('compare.gt('+s+','+v+')','bool')
    cut=b.add(b.mul(z,b.num(bits(floor))),b.mul(b.num(bits(gain)),ab(q)))
    u=gt(ab(a),b.finite(cut));v=gt(ab(old),b.num(bits(guard)))
    cond=b.val('bool.and('+u+','+v+')','bool')
    s=b.body(b.val('select('+cond+','+b.num(1)+','+b.num(0)+')'))
    b=Body('choose',4)
    route,d,z,first='v0',b.finite('v1'),b.finite('v2'),'v3'
    upper=gt(ab(d),b.finite(b.mul(z,b.num(bits(high)))))
    taken=b.val('compare.eq('+route+','+b.num(1)+')','bool')
    use=b.val('bool.or('+upper+','+taken+')','bool')
    return s+b.body(b.val('select('+use+','+first+','+b.num(0)+')'))

def source(parent,path):
    chosen=checked(path)['runs']['hcsn'][1]['witness']
    w=np.array(chosen['field'],'<f4')
    need(sha(w.tobytes())==chosen['weight_sha256'],'F32')
    base=program(dict(prior24=open_fields(parent)['prior_hcsn'],partial24=w[:,:24]))
    names=['inc0','dec0','inc1','dec1','normalizer','scaled','admit','choose','total_d','mux']
    base=base.replace('partial24)','partial24,'+','.join(names)+')').replace('hepta_terminal_24','hepta_belief_gate')
    for j,(p,h)in enumerate([(.6,0.),(.75,.1)]):
        base+=mass('inc'+str(j),p,h,True)+mass('dec'+str(j),p,h,False)
    base+=total()+combined(w[1].astype(float)-w[0].astype(float))+gate()
    b=Body('total_d',2)
    base+=b.body(b.finite(b.add(b.finite('v0'),b.finite('v1'))))
    b=Body('mux',3)
    cond=b.val('compare.eq(v0,'+b.num(1)+')','bool')
    return base+b.body(b.val('select('+cond+',v1,v2)'))

def build(hepta,parent,path,d):
    text=source(parent,path)
    asm,native,_=kernel._compiler(hepta)
    src=d/'gate.hepta'
    src.open('xb').write(text.encode('ascii'))
    print(src.name,sha(src.read_bytes()),flush=True)
    model=asm.assemble_program(text,source_name='gate.hepta')
    dest=d/'gate.so'
    built=native.build_program_machine(model.as_dict(),dest)
    need(built['ok']and built['artifact_sha256']==sha(dest.read_bytes()),'compiled')
    driver=d/'gate_driver.so'
    subprocess.run(['/usr/bin/cc','-O3','-std=c11','-shared','-fPIC',str(d/'gate_driver.c'),'-o',str(driver)],check=True)
    backend=ct.CDLL(str(dest.resolve()))
    harness=ct.CDLL(str(driver.resolve()))
    names=['lane_b','lane_a','delta','positive','prior24','partial24',
           'inc0','dec0','inc1','dec1','normalizer','scaled','admit','choose','total_d','mux']
    funcs=[getattr(backend,k)for k in names]
    fn=harness.run_lanes
    ptr=ct.c_void_p
    fn.argtypes=[ptr,ct.c_size_t,ct.c_size_t,ptr,ptr]+[ptr]*len(funcs)
    fn.restype=ct.c_int
    def execute(x):
        n,t=x.shape
        need(x.dtype==np.dtype('i1')and x.flags.c_contiguous,'contiguous binary')
        scores=np.empty((n,2,3),'<u8')
        actions=np.empty((n,2,3),'u1')
        need(fn(x.ctypes.data,n,t,scores.ctypes.data,actions.ctypes.data,*funcs)==0,'HIA')
        f=scores.view('<f8')
        need(np.isfinite(f).all()and (f[:,:,2]>0).all(),'normalizer')
        need(np.array_equal(actions[:,:,0],f[:,:,0]>0)and np.array_equal(actions[:,:,1],f[:,:,1]>0),'decisions')
        return scores,actions
    keys=['implementation_sha256','artifact_bytes','artifact_sha256','machine_text_bytes','machine_text_sha256','target']
    return execute,{k:built[k]for k in keys}
