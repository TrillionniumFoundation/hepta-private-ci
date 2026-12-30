"""Full-width verified NumPy port of the stable sequential HCSN. No Torch, autograd or device."""
from pathlib import Path
import sys,math,time,os,hashlib,base64,json
os.environ['CUDA_VISIBLE_DEVICES']=''
os.environ['OPENBLAS_NUM_THREADS']=os.environ.get('HCSN_THREADS','2')
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[1])]
import numpy as np
import world_coords as wc
import core_small as c
import lexical_projection as lex
from mq_synapse import rows,seq,pulses,BEGIN as L,END as H,TARGET as T
from core_small import digest,check
F=np.float32
def snapshot(x):
    return digest(np.ascontiguousarray(x).tobytes())
def sigmoid(x):
    with np.errstate(over='ignore',under='ignore'):return 1/(1+np.exp(-x))
def advance(b,r,pre,clock):
    dt=F(.05)+F(.95)*sigmoid(clock)
    x=F(.825)-pre
    y=x.clip(min=0)
    z=np.exp(-y);zz=z*z;gap=-np.expm1(-y)
    call=(gap*gap*(c.CALL_A*(2+z)+c.CALL_U*(3+2*z+zz))+c.CALL_W*(y*zz*zz-gap)).clip(0,1)
    put=((1+3*y)*np.exp(-3*y)).clip(0,1)
    hit=np.where(x>=0,(.625+.5*y)*zz,1-.375*np.exp(2*x.clip(max=0))).clip(0,1)
    lam=.5+hit;eq=.5/lam
    steady=(3*call+9*put+4*eq*hit)/16
    db=np.exp(-.75*dt);da=np.exp(-lam*dt);gap=(lam-.75)*dt
    near=abs(gap)<1.e-4
    tail=np.where(gap>=0,db,da)*(-np.expm1(-abs(gap))/np.where(near,1,abs(gap)))
    integral=dt*np.where(near,db*(1+gap*(-.5+gap*(1/6-gap/24))),tail)
    gain=.75*.25*hit*integral
    rb=-np.expm1(-.75*dt)*steady-gain*eq
    ra=-np.expm1(-lam*dt)*eq
    return db*b+gain*r+rb,da*r+ra
def seal(p):
    h=hashlib.sha256()
    for k,v in p.items():h.update(k.encode()+hashlib.sha256(memoryview(v).cast('B')).digest())
    return h.hexdigest()
def retrieve(src,folder,release,scale):
    sys.path.insert(0,str(src.resolve()))
    from tools.hcsn.foundation_20261227.artifacts import CheckpointReader
    from tools.hcsn.direct_stem_20261227 import program
    check(Path(program.__file__).resolve().is_relative_to(src.resolve()),'compiler directory')
    pin=json.loads((HERE/'dense_sources.json').read_bytes())
    for n,(oid,h,count)in pin.items():
        b=(src/n).read_bytes()
        check(len(b)==count and digest(b)==h and hashlib.sha1(b'blob %d\0'%count+b).hexdigest()==oid,'source')
    info,group=c.unpack(release/'weights'/('stem_patch_'+c.SIZES[scale]+'.json'),scale)
    check(program.compiler_source_hash()==info['compiler'],'compiler')
    check(digest((folder/'manifest.json').read_bytes())==info['manifest'],'manifest')
    p={}
    with CheckpointReader(folder)as loader:
        m=loader.manifest
        config=m['metadata']['config']
        check(program.config_for(scale).width==config['width']and (config['width'],config['layers'])==c.SPECS[scale],'dimensions')
        check(config['dt_min']==.05 and config['dt_max']==1 and config['residual_scale']is None and
              config['rms_eps']==1e-6 and config['initial_ready']==config['initial_boundary']==.5 and
              config['scan_mode']=='sequential' and config['bias'],'domain')
        for k,v in loader.tensors.items():
            a=loader.read_slice(k,0,v['numel']).reshape(v['shape'])
            check(snapshot(a)==v['payload_sha256'] and a.dtype==np.dtype('<f4')and np.isfinite(a).all(),'payload')
            p[k]=a
    check(seal(p)==info['assigned'],'official identity')
    return p,info,group,m['counts']
class Edits:
    def __init__(self,p):
        self.p=p;self.history=[];self.changed={}
    def save(self,key):
        self.history.append([key,[],seal(self.p)])
    def put(self,k,sl,value):
        target=self.p[k][sl];saved=target.copy()
        target[...]=value
        name,entries,_=self.history[-1]
        self.changed[name]=self.changed.get(name,0)+int(np.count_nonzero(saved!=target))
        entries.append((target,saved))
    def undo(self):
        name,entries,old=self.history.pop()
        for target,saved in reversed(entries):target[...]=saved
        check(old==seal(self.p),'inverse '+name)
        return old
def forward(p,scale,x,prior=None,reset=False):
    width,layers=c.SPECS[scale]
    n,l,m=x.shape
    check(x.dtype==np.float32 and m==32 and n*l>0,'features')
    def linear(k,u):
        return (u.reshape(-1,u.shape[-1])@p[k+'.weight'].T+p[k+'.bias']).reshape(n,l,-1)
    h=linear('input_projection',x)
    carry=[];rs=F(layers**-.5)
    for i in range(layers):
        k=f'blocks.{i}.'
        v=h*(1/np.sqrt((h*h).mean(-1,keepdims=True)+F(1e-6)))
        drive=linear(k+'drive',v);clock=linear(k+'time',v)
        gate=sigmoid(linear(k+'gate',v))
        b,r=(np.full((n,width),.5,'f4'),)*2 if prior is None else prior[i]
        for j in range(l):
            if reset:b=r=np.full((n,width),.5,'f4')
            b,r=advance(b,r,drive[:,j],clock[:,j])
            gate[:,j]*=6*(b-.375)
        carry.append((b,r))
        h+=rs*linear(k+'out',gate)
        check(h.dtype==np.float32 and np.isfinite(h).all()and np.isfinite(r).all(),'finite')
    heads={u.split('.')[1]:linear(u[:-7],h)for u in p if u.startswith('heads.')and u.endswith('.weight')}
    check(len(heads)==7 and all(np.isfinite(z).all()for z in heads.values()),'heads')
    return h,heads,carry
def decode(a,d):
    m=a['readout'][str(d)]
    x=base64.b64decode(m['f32'],validate=True)
    check(digest(x)==m['sha'] and len(x)==164,'port')
    return np.frombuffer(x,dtype='<f4')
def setup(p,ed,release,scale,info,group):
    w,d=c.SPECS[scale]
    ed.save('split')
    for k,v in group['child'].items():
        check(v.shape==p[k][:len(v)].shape,'target')
        ed.put(k,slice(0,len(v)),v)
    check(ed.changed['split']==info['changed'],'split changes')
    check(not p['blocks.0.out.weight'][:T,L:H+1].any(),'shared drive')
    check(not p['input_projection.weight'][T:].any()and not p['input_projection.bias'].any(),'input residual')
    ed.save('clock')
    bank=rows(w,d)
    for n,v in bank.items():
        if n!='output':ed.put('blocks.0.'+n,slice(L,H),v)
    span=json.loads((release/'weights/process_span.json').read_bytes())
    u,v,j,b,k=span['width'][str(w)]
    ed.put('blocks.0.drive.weight',(slice(L,H),slice(15,18)),np.array([u,v,j],dtype='<f4'))
    for n in ['drive','time','gate']:
        for param in ('bias','weight'):
            name='blocks.0.'+n+'.'+param
            ed.put(name,slice(H,H+1),p[name][L:L+1]if n=='gate'else 0)
    ed.put('blocks.0.drive.weight',(H,slice(19,21)),[b,k])
    ed.put('blocks.0.drive.bias',slice(H,H+1),-32)
    old=[json.loads((release/('weights/process_'+k+'.json')).read_bytes())for k in ('readout','online','selector','live','loc')]
    prior=json.loads((release/'results/openpi/openpi_ports.json').read_bytes())
    openpi=[prior[k]['assignment']for k in ('subject','place','link','commit','emit','one','two')]
    A=np.zeros((15,w),dtype='<f4')
    A[0,L:H]=lex.load(release/'lexical_head.json',scale)
    for i,item in enumerate(old):A[i+1,L:H]=decode(item,d)
    A[6:8,H]=[1,-1]
    A[6:8,H-1]=[6*(.375-span['high'])/float(pulses()[4]),6*(span['low']-.375)/float(pulses()[4])]
    for i,item in enumerate(openpi):A[i+8,L:H]=decode(item,d)
    def write(matrix,start):
        for i in range(d):
            sl=slice(start,start+len(matrix))
            ed.put(f'blocks.{i}.out.weight',sl,matrix if i==0 else 0)
            ed.put(f'blocks.{i}.out.bias',sl,0)
    write(A,T)
    x=json.loads((HERE/'role_direct.json').read_bytes())
    y=json.loads((HERE/'bind_head.json').read_bytes())
    fields=[*x.values(),*y.values()]
    B=np.zeros((9+len(fields),w),dtype='<f4')
    B[:9,L:H]=wc.recover(HERE/'world_coords.json',scale)
    for i,item in enumerate(fields):B[9+i,L:H]=decode(item,d)
    def add():
        ed.save('geometry')
        write(B,T+len(A))
    return add,old+openpi,fields,sorted(x)+sorted(y)
def first_words(train):
    from world_data import group_rows,TYPES
    from world_bind import infer
    from world_roles import read
    g=read(HERE/'role_direct.json')
    words=[];ops=[];acts=[]
    for kind in TYPES:
        for s in group_rows(train,kind,'train'):
            row=s['steps'][0]['rows'][0]
            i,op,z=infer(row,g)
            words.extend(z);ops.append(op);acts.append(i)
    return np.asarray(words,'i8')%1024,ops,acts
def lexical_expect(idx,arms,fields):
    phi=(idx[:,None]>>np.arange(12))&1
    return np.stack([idx]+[phi@np.array(v['coefficients'])for v in arms+fields],axis=1)
def alive(p,scale,q):
    h,y,_=forward(p,scale,seq(q))
    return h[:,-1,T:T+36].copy(),np.concatenate(list(y.values()),axis=-1)[:,-1].copy()
def observe(p,scale,info,group):
    # Synthetic 184-channel nonzero audiovisual stream, no image/audio labels.
    k=np.arange(11*184).reshape(11,-1)
    z=.16*np.cos(k*.19)
    x=c.stream(z,info['calibration'])
    h,y,_=forward(p,scale,x)
    state=np.concatenate((h[:,8,:64],h[:,17,64:184],h[:,8,184:]),axis=1)
    scores=[]
    for arm in c.ARM:
        a=group['page_'+arm]
        check(not a['w'][:,195:].any(),'nonlocal side read')
        scores.append(state@a['w'].T+a['b'])
    return h[:,:,:T].copy(),np.stack(scores),np.concatenate(list(y.values()),axis=-1)
def compare(old,new):
    return dict(n=old.size,changed=int(np.count_nonzero(old!=new)),peak=float(np.max(abs(old-new))),old=snapshot(old),new=snapshot(new))
def exercise(src,folder,release,train,scale,limit):
    t=time.monotonic()
    p,info,group,counts=retrieve(src,folder/scale,release,scale)
    out=dict(size=scale,counts=counts,compiler=info['compiler'],manifest=info['manifest'],official=info['assigned'],
        program=digest(Path(__file__).read_bytes()),threads=os.environ['OPENBLAS_NUM_THREADS'],numpy=np.__version__)
    edits=Edits(p)
    add,old,fields,names=setup(p,edits,release,scale,info,group)
    out['fields']=names
    prior=observe(p,scale,info,group)
    keep=np.arange(64)*65
    probe=lex.masks()[keep]
    u0,heads0=alive(p,scale,probe)
    out['before']=seal(p)
    add()
    out['after']=seal(p)
    now=observe(p,scale,info,group)
    out['retained_stream']=[compare(a,b)for a,b in zip(prior,now,strict=True)]
    u1,heads1=alive(p,scale,probe)
    out['old_slots']=compare(u0[:,:15],u1[:,:15])
    out['coordinate_probes']=compare(heads0,heads1)
    check(not any(x['changed']for x in out['retained_stream'][:2])and not out['old_slots']['changed'],'old readout')
    x=seq(probe)
    carry=forward(p,scale,x[:,:2])[2]
    cut=forward(p,scale,x[:,2:],carry)[0][:,-1,T:T+36]
    reset=forward(p,scale,x,reset=True)[0][:,-1,T:T+36]
    out['carry']=compare(u1,cut)
    out['reset']=compare(np.rint(u1),np.rint(reset))
    check(np.array_equal(np.rint(u1),np.rint(cut)),'restore')
    t1=time.monotonic()
    result=[]
    for batch in range(0,limit,128):
        result.append(alive(p,scale,lex.masks()[batch:min(limit,batch+128)])[0])
    z=np.vstack(result)
    val=z[:,list(range(6))+list(range(8,15))+list(range(24,36))]
    goal=lexical_expect(np.arange(limit),old,fields)
    check(np.array_equal(np.rint(val),goal),'lexical')
    out['lexical']=dict(n=limit,ports=val.shape[1],prefix=snapshot(np.rint(val).astype('<i2')),
        max_abs=abs(val-goal).max(0).tolist(),mismatch=int(np.count_nonzero(np.rint(val)!=goal)))
    q,ops,acts=first_words(train)
    if limit<4096:q=q[:min(3*limit,len(q))];ops=ops[:len(q)//3];acts=acts[:len(ops)]
    actual=np.vstack([alive(p,scale,q[j:j+128])[0][:,15:24]for j in range(0,len(q),128)])
    check(np.array_equal(np.rint(actual),wc.truth(q)),'xyz')
    cmd=np.rint(actual)[np.arange(len(q)),np.repeat(ops,3)].reshape(-1,3)
    out['coordinates']=dict(n=len(acts),axis=len(q),scores=actual.size,max_abs=float(np.max(abs(actual-wc.truth(q)))),
        mismatches=int(np.count_nonzero(np.rint(actual)!=wc.truth(q))),op_counts=np.bincount(ops,minlength=9).tolist(),
        signature=snapshot(np.column_stack((acts,cmd)).astype('<i4')))
    check(seal(p)==out['after'],'read mutation')
    out['writes']=edits.changed;out['stages_s']=[t1-t,time.monotonic()-t1]
    out['undo']=[edits.undo()for _ in range(len(edits.history))]
    check(out['undo'][-1]==info['assigned']and out['undo'][0]==out['before'],'rollback')
    out['seconds']=time.monotonic()-t
    return out
if __name__=='__main__':
    src,folder,release,train=map(lambda v:Path(v).resolve(),sys.argv[1:5])
    print(json.dumps(exercise(src,folder,release,train,sys.argv[5],int(sys.argv[6])),sort_keys=True,indent=1))
