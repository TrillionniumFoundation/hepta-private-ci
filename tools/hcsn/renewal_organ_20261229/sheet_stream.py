"""Generate one complete F32 tensor at a time with the pinned compiler.
NumPy CPU full-width rollouts. Never opens labels or fits parameters."""
from pathlib import Path
import sys,os,hashlib,json,math,base64,time
os.environ.update(OPENBLAS_NUM_THREADS="2",MKL_NUM_THREADS="2",OMP_NUM_THREADS="2",CUDA_VISIBLE_DEVICES="")
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import core_small as cs
import lexical_projection as lex
from core_small import np,check,digest,SIZES,SPECS
from lexical_projection import syn
PINS={"tools/hcsn/direct_stem_20261227/__init__.py":["87d6df3f039729fe9c9b2d084dc59dcebd078e00","ca75a155f355a7ec3ac6484fc2621089d977007d71f94a23adba49c063a48eeb",67],"tools/hcsn/direct_stem_20261227/upstream/__init__.py":["5780ec29fad9e360e58f77d0ee711e837ab422af","b52478f9ea218c2334c2a1ecd29cd6fcb87e18d2888985fc7dcce9f3b01f5bc0",68],"tools/hcsn/foundation_20261227/artifacts.py":["e654088f3b7709cf71b32df1aafd714835a860b4","9cbe03abfb79acf7a00991c7f9b1f867bd08253b2aa647bd81bb50b2fd44b57f",18253],"tools/hcsn/direct_stem_20261227/upstream/config.py":["2d8cece354840fc1aa952d3d54ea67e97fe9d892","82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e",4854],"tools/hcsn/direct_stem_20261227/program.py":["dea5f6e00ac187ce3538e9e5f9c7c45d171fc950","5de6d87a9d38700edb65766c1f2129bbd8a47b405b276b5b78191dea9f67f081",11578],"tools/hcsn/direct_stem_20261227/consumer.py":["36e96c4569ed2d9af192a8dbe3b447522b91407c","efc72687fc34c1c50cfe38764ce54678c94c586b9e816509a43cbc8fba843faf",11225],"tools/hcsn/direct_stem_20261227/upstream/model.py":["36f6c71d0b01cfab16bb28f2d6e22041587444cd","3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3",13012],"tools/hcsn/direct_stem_20261227/source_profiles.py":["78ed062dd3ebb4cedc8b94f082f1ad0dbca5e04f","5b43bbe8785e649ae18f1d6cd159436fcb3c3e4af18d574c8d439d58055c53ff",4831]}
LOCK={"initial_weights.json":"254bc97c682e9fbe025bf4385ded9bceec8a20bbf150efdaad5d443ec4309fa8","bounded/g1_weights.json":"c96728e61e70e809c908db6629a6d5701c63f31e00797eb0a144a6115cac131b","bounded/g2_weights.json":"a98728aec530776d24d7ca4946a4f4a2a360bf5dfb704fad1db86dc5189608be","bounded/g3_weights.json":"b3563da8bca6f4880837382acda46f07e618b1b463d410833fdcd76d439bcb2d","bounded/g4_weights.json":"3a1f51593eed91489a3d577526693e34a44e2027ae6b552b5c8545a0f4b0b610","bounded/g5_weights.json":"f32e836c0edb28871df45addfe7c16f338e627d52630a609659a2e8b1f1acee8","bounded/g6_weights.json":"cc7c07ee7ac3f15797204011edfb7b73906341527b15dff197ea129d94f14baf","strict/g1_weights.json":"a971bed8f929714f367853509009d0eaf2ac25b4315f9731e2a454c4692fe5a9"}
LOCK["typed1_typed_weights.json"]="256eb57915b3d3c85ba51d61adf32b5c372ed8c9e5991aa6969053b775995d5d"
PARENT={"0.1B":"78369c5081f234a567cc92b0278d08b66e785457ca01e64e6a7e95bb360916f7","0.5B":"57c0c1bd9359061151ad0929553d7c4305a91b3b799fb5e6630f102a36f8e159","1B":"676f23d789ff2b13b3a931da5ffeca6ff59f2160d1399c75f28ee7a3f0711782"}
T,L,H=195,368,409
def checked(p,h=None):
    b=p.read_bytes()
    if h:check(digest(b)==h,p.name)
    return json.loads(b)
def generate(src,size):
    for n,(oid,h,length)in PINS.items():
        b=(src/n).read_bytes()
        check(digest(b)==h and len(b)==length,n)
    sys.path.insert(0,str(src.resolve()))
    from tools.hcsn.direct_stem_20261227 import program
    check(Path(program.__file__).resolve().is_relative_to(src.resolve()),'program')
    return program.DirectProgram(size)
def coeff(s,d):
    v=s['readout'][str(d)]
    a=base64.b64decode(v['f32'],validate=True)
    check(digest(a)==v['sha'] and len(a)==41*4,'projection')
    return np.frombuffer(a,dtype='<f4').copy()
def plans(size):
    w,d=SPECS[size];base=HERE/'weights';sub=HERE/'results'
    stream=syn.rows(w,d)
    initial=lex.load(HERE/'lexical_head.json',size)
    span=checked(base/'process_span.json','d4e1d77627732b813e1f8bf7170feaf358252a8d661f9d1fa1f26221aaecb43e')
    channels=[checked(base/('process_'+x+'.json'))for x in ('readout','online','selector','live','loc')]
    ports=checked(sub/'openpi/openpi_ports.json','96f2b4cd874feabc637dba9a5949b63369281fc7f5b64e75d4dd258ffc0884ea')
    extra=[ports[k]['assignment']for k in ['subject','place','link','commit','emit','one','two']]
    old=[initial]+[coeff(v,d)for v in channels]+[None,None]+[coeff(v,d)for v in extra]
    new=[];names=[];identities=[];rows=[v['coefficients']for v in channels+extra];memo={};refs={}
    for file,pin in LOCK.items():
        tab=checked(sub/'sqa'/file,pin)
        keep=[]
        for k,x in tab['weights'].items():
            key=(k,tuple(x))
            a=np.array(tab['fields'][str(d)][k],dtype='<f4')
            check(len(a)==41 and np.isfinite(a).all(),'field')
            if key not in memo:
                memo[key]=len(new)
                rows.append(x);new.append(a);names.append(k)
                identities.append(tab['report'][str(d)]['fields'][k]['identity'])
            idx=memo[key];check(new[idx].tobytes()==a.tobytes(),'unstable')
            keep.append(T+len(old)+idx)
        refs[file]=keep
    check(len(old)==15 and len(new)==22,'count')
    return stream,span,old,new,np.array(rows,dtype='i8'),identities,refs
def record(f,k,x):
    key=hashlib.sha256(memoryview(x).cast('B')).digest()
    f.update(k.encode()+key)
    return key
def place(k,x,stream,span,old,w):
    if not k.startswith('blocks.'):return
    _,idx,site,what=k.split('.')
    weight=what=='weight'
    if idx=='0' and site in ('drive','gate','time'):
        data=stream[site+'.'+what]
        x[L:H]=data
        x[H]=0
        if site=='gate':x[H]=x[L]
        if site=='drive':
            if weight:
                u,v,w0,j,h=span['width'][str(w)]
                x[L:H,15:18]=[u,v,w0]
                x[H,19:21]=[j,h]
            else:x[H]=-32
    if site=='out':
        x[T:T+15]=0
        if idx=='0' and weight:
            for j,r in enumerate(old):
                if r is not None:x[T+j,L:H]=r
            x[T+6:T+8,H]=[1.,-1.]
            ref=float(syn.pulses()[4])
            x[T+6,H-1]=6*(.375-span['high'])/ref
            x[T+7,H-1]=6*(span['low']-.375)/ref
def tensor(pg,s):
    x=np.empty(s.numel,dtype='<f4')
    step=524288
    for j in range(0,s.numel,step):
        a=x[j:j+step]
        a[:]=pg.fill(s,j,len(a))
    return x.reshape(s.shape)
def execute(src,size,runner=None):
    t0=time.monotonic()
    pg=generate(src,size)
    meta,pack=cs.unpack(HERE/'weights'/('stem_patch_'+SIZES[size]+'.json'),size)
    w,d=SPECS[size]
    check((pg.config.width,pg.config.layers)==(w,d) and pg.compiler_hash==meta['compiler'],'config')
    stream,span,old,new,rows,identities,refs=plans(size)
    roll={'base':hashlib.sha256(),'split':hashlib.sha256(),'parent':hashlib.sha256(),'active':hashlib.sha256(),'undo':hashlib.sha256()}
    changes=np.zeros(len(new),dtype='i8')
    n=0;split_changed=0;edits=0
    use=slice(T+len(old),T+len(old)+len(new))
    groups={};tags=[]
    for s in pg.specs:
        k=s.name;x=tensor(pg,s)
        check(x.flags.c_contiguous and np.isfinite(x).all(),'f32')
        n+=x.size
        a=record(roll['base'],k,x)
        if k in pack['child']:
            q=pack['child'][k]
            split_changed+=int((q!=x[:len(q)]).sum())
            x[:len(q)]=q
        c=record(roll['split'],k,x)
        place(k,x,stream,span,old,w)
        b=record(roll['parent'],k,x)
        if '.out.'in k:
            prev=x[use].copy()
            if runner is not None:runner.back[k.split('.')[-1]]=prev
            x[use]=0
            if k=='blocks.0.out.weight':x[use,L:H]=np.stack(new)
            changes+=np.count_nonzero((prev!=x[use]).reshape(len(new),-1),axis=1)
            active=record(roll['active'],k,x)
            fres=x[use].copy();x[use]=prev
            u=record(roll['undo'],k,x);check(u==b,'undo')
            x[use]=fres
            edits+=1
        else:
            active=record(roll['active'],k,x)
            record(roll['undo'],k,x)
        tags.append([k,a.hex(),c.hex(),b.hex(),active.hex()])
        if runner is None:continue
        if k.startswith('input_projection.'):
            groups[k]=x
            if k.endswith('.bias'):
                runner.inputs(groups,rows,identities)
                groups={}
        elif k.startswith('blocks.'):
            j=int(k.split('.')[1])
            groups[k.split('.',2)[2]]=x
            if len(groups)==8:
                runner.layer(j,groups,use)
                runner.back={}
                groups={}
        else:groups[k]=x
    fp={k:q.hexdigest()for k,q in roll.items()}
    result=dict(size=size,tensors=len(pg.specs),params=n,fingerprints=fp,changed=changes.tolist(),
      split_changed=split_changed,out_edits=edits,refs=refs,identity=digest(json.dumps(tags,separators=(',',':')).encode()),
      numpy=np.__version__,compiler=meta['compiler'],gpu=False)
    print('identity',size,fp,flush=True,file=sys.stderr)
    check(split_changed==meta['changed'] and fp['base']==meta['assigned'],'base')
    check(fp['parent']==fp['undo']==PARENT[size],'parent')
    check(edits==2*d and fp['active']!=fp['parent'],'write')
    if runner is not None:result['forward']=runner.finish(groups)
    result['elapsed']=time.monotonic()-t0
    return result
def sigmoid(a):
    with np.errstate(over='ignore'):
        return np.float32(1)/(np.float32(1)+np.exp(-a))
def block(x,w,d,erase=False):
    # No mask pruning, no state reused across distinct examples.
    n,t,h=x.shape
    h0=x.reshape(n*t,h)
    u=h0*(1/np.sqrt((h0*h0).mean(axis=1,keepdims=True)+np.float32(1e-6)))
    def lin(name,a):
        return a@w[name+'.weight'].T+w[name+'.bias']
    drive=lin('drive',u);tm=lin('time',u);gate=sigmoid(lin('gate',u))
    dt=np.float32(.05)+np.float32(.95)*sigmoid(tm)
    z=np.float32(.825)-drive
    y=z.clip(min=0)
    f=np.exp(-y);ff=f*f;gap=-np.expm1(-y)
    call=(gap*gap*(cs.CALL_A*(2+f)+cs.CALL_U*(3+2*f+ff))+cs.CALL_W*(y*ff*ff-gap)).clip(0,1)
    put=((1+3*y)*np.exp(-3*y)).clip(0,1)
    hit=np.where(z>=0,(.625+.5*y)*ff,1-.375*np.exp(2*z.clip(max=0))).clip(0,1)
    lam=.5+hit
    eq=.5/lam
    steady=(3*call+9*put+4*eq*hit)/16
    db=np.exp(-.75*dt);da=np.exp(-lam*dt)
    gap=(lam-.75)*dt
    small=np.abs(gap)<1e-4
    tail=np.where(gap>=0,db,da)*(-np.expm1(-np.abs(gap))/np.where(small,1,np.abs(gap)))
    inte=dt*np.where(small,db*(1+gap*(-.5+gap*(1/6-gap/24))),tail)
    g=.75*.25*hit*inte
    rb=-np.expm1(-.75*dt)*steady-g*eq
    ra=-np.expm1(-lam*dt)*eq
    b=r=np.full((n,h),.5,dtype='<f4')
    vals=np.empty_like(x)
    for j in range(t):
        if erase and j==2:b=r=np.full((n,h),.5,dtype='<f4')
        b,r=db[j::t]*b+g[j::t]*r+rb[j::t],da[j::t]*r+ra[j::t]
        vals[:,j]=b
    delta=lin('out',6*(vals.reshape(n*t,h)-.375)*gate)
    check(delta.dtype==np.dtype('float32') and np.isfinite(delta).all(),'block')
    return x+np.float32(d**-.5)*delta.reshape(n,t,h)
def output(h,w):
    a=[]
    for k in w:
        if k.endswith('.weight'):a.append(h@w[k].T+w[k[:-6]+'bias'])
    check(len(a)==7,'heads')
    y=np.stack(a)
    check(y.shape[-1]==4 and np.isfinite(y).all(),'outputs')
    return y
class Grid:
    def __init__(self,size,n):
        self.w,self.d=SPECS[size]
        self.n=n;self.back={}
        self.indices=np.arange(4096)if n==4096 else np.arange(64)*65
        self.nxt=0
    def inputs(self,w,rows,identities):
        x=syn.seq(lex.masks()[self.indices])
        self.hidden=x@w['input_projection.weight'].T+w['input_projection.bias']
        self.keep=np.arange(64)*65 if self.n==4096 else np.arange(64)
        self.before=self.hidden[self.keep].copy();self.blank=self.before.copy()
        self.rows=rows;self.ids=identities
        self.traces=[]
    def layer(self,j,w,use):
        check(j==self.nxt and len(w)==8,'order')
        self.nxt+=1
        for k in range(0,self.n,96):
            a=self.hidden[k:k+96]
            a[:]=block(a,w,self.d)
        self.blank=block(self.blank,w,self.d,True)
        saved={}
        for key,z in self.back.items():
            dest=w['out.'+key][use]
            saved[key]=dest.copy();dest[:]=z
        self.before=block(self.before,w,self.d)
        for key,z in saved.items():w['out.'+key][use]=z
        after=self.hidden[self.keep]
        self.traces.append([int(np.count_nonzero(after[:,:,:T+15]!=self.before[:,:,:T+15])),int(np.count_nonzero(after[:,:,use.stop:]!=self.before[:,:,use.stop:]))])
        if j%6==0:print('layer',j,self.traces[-1],file=sys.stderr,flush=True)
    def finish(self,w):
        check(self.nxt==self.d,'count')
        cols=list(range(T,T+6))+list(range(T+8,T+37))
        def read(x):return x[:,-1,:][:,cols]
        vals=read(self.hidden)
        pred=np.rint(vals).astype('<i2')
        ix=self.indices
        ideal=np.column_stack([ix,((ix[:,None]>>np.arange(12))&1)@self.rows.T])
        err=np.count_nonzero(pred!=ideal,axis=0)
        esc=np.count_nonzero(np.rint(read(self.blank))!=ideal[self.keep],axis=0)
        identities=[digest(json.dumps(a.tolist(),separators=(',',':')).encode())for a in pred.T[13:]]
        new=output(self.hidden[self.keep],w);old=output(self.before,w)
        eq=identities==self.ids if self.n==4096 else None
        return dict(grid=self.n,scalars=vals.size,errors=err.tolist(),peaks=np.abs(vals-ideal).max(axis=0).tolist(),
             compiled=identities,all_compiled=eq,erased=esc.tolist(),previous_layers=self.traces,
             full_hidden=[self.n,5,self.w],boundaries=T+15,prior_compared=int(self.before[:,:,:T+15].size),
             seven_probes=int(new.size),probe_changes=int((new!=old).sum()),probe_max=float(np.abs(new-old).max()))
if __name__=='__main__':
    src,size,n=sys.argv[1:]
    check(n in ('64','4096'),'count')
    z=execute(Path(src),size,Grid(size,int(n)))
    z['source']=digest(Path(__file__).read_bytes())
    print(json.dumps(z,sort_keys=True,indent=1),flush=True)
    f=z['forward']
    check(not any(f['errors'])and f['all_compiled']is not False,'address readout')
