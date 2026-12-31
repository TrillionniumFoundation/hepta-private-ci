"""Independent four-page native approval/retention audit. Post-seal, never changes selection."""
from pathlib import Path
from hashlib import sha256
import ctypes as ct
import json,sys,tempfile,struct
sys.path.insert(0,str(Path(__file__).resolve().parent))
import adopt as a


class Wide:
    def __init__(self,work,out,k):
        # The verified compiler and its 75 dependencies were already loaded by Native in this process.
        from hepta import hia_agent_assembly as assembly
        import probe
        _,native=probe.prepare((work/'deps').resolve())
        src=(a.D/'four.hepta').read_bytes()
        core=assembly.assemble_program(src.decode())
        obj=native.emit_program_machine(core,foreign_buffer_exports=(('predict',1<<20),))
        target=out/'four.so'
        native.compile_program_machine(obj,program=core,output=target,linker='ld')
        self.identity=dict(source=a.sha(src),core=core.sha256,object_bytes=len(obj.object_bytes),
                           object=a.sha(obj.object_bytes),elf=a.sha(target.read_bytes()))
        self.lib=ct.CDLL(str(target.resolve()))
        self.lib.predict.argtypes=[ct.c_void_p,ct.c_size_t]*6
        self.lib.predict.restype=ct.c_uint64
        self.program=k.program

    def frame(self,model):
        raw=model.compiled
        n=(len(raw)-4)//14
        assert raw[:4]==b'COL1' and len(raw)==14*n+4 and 1<=n<=288000
        z=raw[4:].ljust(4032000,b'\0')
        b=1008000
        return (self.program+b'KN81'+z[:b],z[b:2*b],z[2*b:3*b],z[3*b:]+struct.pack('<Q',n))

    def predict(self,head,n,x):
        return a.na.Native.predict(self,head,n,x)

    def call(self,*args):
        return a.na.Native.call(self,*args)


def exact_winner(zero,model,hist,n):
    # All columns have a common denominator. The final uniform mixture preserves their order.
    nums=zero.copy()
    den=10*model.kn.N+256
    assert sum(nums)==den
    for j,(keys,start,length,div,col,val) in enumerate(model.kn.rows,1):
        if n<j:
            break
        key=hist&((1<<(8*j))-1)
        i=keys.searchsorted(a.np.uint64(key))
        if i>=len(keys) or int(keys[i])!=key:
            continue
        support=int(length[i])
        first=int(start[i])
        total=int(div[i])-support
        nums=[3*support*v for v in nums]
        for ix in range(first,first+support):
            nums[int(col[ix])]+=(4*int(val[ix])-3)*den
        den*=4*total
    assert sum(nums)==den
    best=max(nums)
    return nums.index(best),nums.count(best)


def chunks(n):
    i=0
    while i<len(n):
        assert n[i]==1
        j=min(i+448,len(n))
        while j<len(n) and n[j]!=1:
            j-=1
        assert j>i
        yield slice(i,j)
        i=j


def evaluate(w,model,data,expected,previous=None):
    import numpy as np
    head=w.frame(model)
    stats=a.Audit()
    packed=a.sp.restore(model.compiled,a.sha(model.compiled))[0]
    zero=[1]*256
    for col,freq in zip(packed['column'],packed['value']):
        zero[int(col)]+=10*int(freq)
    count=ties=multi=wrong=direct_wrong=0
    h=sha256()
    x,y,n,keys=data
    for s in chunks(n):
        buf=w.predict(head,n[s],x[s])
        assert np.array_equal(buf[:,258],keys[:,s][np.minimum(8,n[s])-1,np.arange(len(n[s]))])
        p=model.kn.conditional(keys[:,s],n[s])[0]
        stats.add(buf,p,y[s])
        real=(1-1e-6)*p+1e-6/256
        h.update(real.astype('<f8').tobytes())
        leaders=np.partition(buf[:,:256],-2,axis=1)[:,-2:]
        for i in np.flatnonzero(leaders[:,1]-leaders[:,0]<=4):
            best,multiplicity=exact_winner(zero,model,int(buf[i,258]),int(n[s][i]))
            count+=1
            ties+=int(multiplicity>1)
            multi=max(multi,multiplicity)
            wrong+=int(best!=int(buf[i,256]))
            direct_wrong+=int(best!=int(real[i].argmax()))
    report=stats.finish()
    assert count==report['uncertain'] and h.hexdigest()==expected['distribution']
    if previous is not None:
        assert report==previous
    return dict(**report,exact_ties=ties,largest_tie=multi,narrow_hia_error=wrong,narrow_f64_error=direct_wrong)


def run(work):
    pins={'SEALED':'afe1e14a4dc78930cc2c5c60b942c4bd6ba8389489ba277c3fdda5ca4a4925ee',
          'RESULTS':'42455b07479737a8c67c8540c91b7dfc5b82f84be1c9911ac3a4542d56ac1abb'}
    data={}
    for key,value in pins.items():
        buf=(a.D/(key+'.json')).read_bytes()
        assert a.sha(buf)==value
        data[key]=json.loads(buf)
    seal=data['SEALED']
    ref=a.setup(work)
    code,identity=a.v.measure(work,ref)
    assert identity==seal['projection']
    clock=a.radix.Clock(code)
    reports={}
    scores=[]
    with tempfile.TemporaryDirectory(dir=a.D) as target:
        k=a.na.Native(work,Path(target),code)
        assert k.identity==seal['program']
        w=Wide(work,Path(target),k)
        patches,_=a.cached_deltas(k,clock,work,seal)
        old=[a.chapter(work,clock,ref,split) for split in ('validation','test')]
        books={name:[a.batch(clock,a.select(work,name,part))[0] for part in ('approve','blind')] for name in a.NAMES}
        for seed,entry in seal['models'].items():
            root=a.parent(work,seed,ref)
            original=a.Model(root,clock)
            general=a.Model(a.pooled(k,root,patches),clock)
            assert general.identity==entry['pooled']
            out=data['RESULTS']['models'][seed]
            detail={}
            gaps=[]
            for name in a.NAMES:
                pilot=entry['books'][name]
                held=out['books'][name]
                child=a.Model(k.combine(root,patches[name],59392),clock)
                assert child.identity==pilot['image']
                record={}
                for i,tag in enumerate(('approve','blind')):
                    before=pilot['prior']['kn8'] if i==0 else held['scores']['frozen_kn8']
                    after=pilot['candidate']['kn8'] if i==0 else held['scores']['local_force']
                    pooled=pilot['pooled'] if i==0 else held['scores']['pooled_force']
                    check_old=pilot['prior']['native'] if i==0 else held['native']['before']
                    check_new=pilot['candidate']['native'] if i==0 else held['native']['after']
                    t=books[name][i]
                    record[tag]=dict(before=evaluate(w,original,t,before,check_old),
                                     after=evaluate(w,child,t,after,check_new),
                                     pooled=evaluate(w,general,t,pooled))
                    scores.extend(record[tag].values())
                gate=record['approve']
                local=a.local(a.difference(gate['after'],gate['before']))
                record['gate_unchanged']=local==pilot['approved']
                gaps.append(a.difference(gate['pooled'],gate['before']))
                detail[name]=record
            retention={}
            for i,tag in enumerate(('validation','test')):
                baseline=entry['validation']['before'] if i==0 else out['retention']['frozen']
                pooled=entry['validation']['after'] if i==0 else out['retention']['pooled_force']
                retention[tag]=dict(before=evaluate(w,original,old[i],baseline),
                                    pooled=evaluate(w,general,old[i],pooled))
                scores.extend(retention[tag].values())
            prev=retention['validation']
            policy=a.global_decision(gaps,a.difference(prev['pooled'],prev['before']))
            reports[seed]=dict(books=detail,retention=retention,pooled_gate=policy,
                               global_unchanged=policy==entry['policy'])
            print('four pages',seed,file=sys.stderr,flush=True)
    summary={key:sum(v[key] for v in scores) for key in ('count','differences','uncertain','exact_ties',
        'narrow_hia_error','narrow_f64_error')}
    for key in ('max_abs','max_norm_error','largest_tie'):
        summary[key]=max(v[key] for v in scores)
    summary['gates_unchanged']=all(m['global_unchanged'] and all(v['gate_unchanged'] for v in m['books'].values())
                                   for m in reports.values())
    return dict(replay=pins,program=w.identity,summary=summary,models=reports)


if __name__=='__main__':
    sys.stdout.buffer.write(a.blob(run(Path(sys.argv[1]).resolve())))
