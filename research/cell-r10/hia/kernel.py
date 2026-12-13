"""Seven small unsigned-domain, signed-carrier HIA v8 functions. Reject invalid inputs with -1."""
from pathlib import Path
import sys,json,ctypes as ct,gzip,hashlib,tempfile,random,collections,itertools
root=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
kernels={}
def port(k,spec,checked,emit,ref):
    args=','.join(v+':i64' for v in spec)
    src=['hia-asm.v1 hepta.hia.program.v8 hepta_cell_'+k,'exports('+k+')','fn '+k+'('+args+') -> (i64) effects('+('trap' if checked else '')+') entry(entry)','block entry('+args+')']
    n=itertools.count()
    def put(line,t='i64'):
        name='u'+str(next(n));src.append('  '+name+':'+t+' = '+line);return name
    def val(x):return x if isinstance(x,str) else put('const() {"value":'+str(x)+'}')
    def op(fn,*x):return put(fn+'('+','.join(map(val,x))+')','bool' if fn.startswith(('compare','bool')) else 'i64')
    def cmp(s,a,b):return op('compare.'+s,a,b)
    def land(a,b):return op('bool.and',a,b)
    def sel(c,a,b):return op('select',c,a,b)
    def ar(fn,a,b):return op('int.'+fn+'.'+('checked' if fn=='div' else 'wrap'),a,b)
    checks=[land(cmp('ge',z,a),cmp('le',z,b)) for z,(a,b) in spec.items()]
    ok=checks[0]
    for v in checks[1:]:ok=land(ok,v)
    clean=[sel(ok,z,0)for z in spec]
    out=emit(cmp,sel,ar,land,*clean)
    final=sel(ok,out,-1);src.extend(['  ret('+final+')','end',''])
    source='\n'.join(src).encode()
    def expected(*s):
        if not all(a<=v<=b for v,(a,b) in zip(s,spec.values())):return -1
        return int(ref(*s))
    kernels[k]=(spec,source,expected)
def inputs(t):
    src=root/'input'
    mapping=(src/'upstream.json').read_bytes()
    assert sha(mapping)=='76047893e34e1f7fb1f1240d6fefee2b9d1b23d6410da4a6e0c5f2ea828ec529'
    assert sha((src/'hia_sources.zip').read_bytes())=='3f5d78a3210af662ee8bb63bea6c6305aab8f6fd5e7831deee024f126ab017cb'
    obj=json.loads(mapping)
    with zipfile.ZipFile(src/'hia_sources.zip') as z:
        for rel,digest in obj.items():
            b=z.read(rel)
            assert hashlib.sha1(b'blob '+str(len(b)).encode()+bytes(1)+b).hexdigest()==digest
            loc=t/rel
            assert loc.resolve().is_relative_to(t)
            loc.parent.mkdir(exist_ok=True,parents=True)
            loc.write_bytes(b)
    return len(obj)
import zipfile,datetime,math,csv,statistics,decimal
U=2**32;V=U//50;bit=(0,1);q=(0,2*U);count=(0,4096)
port('perc',dict(gap=(0,1000000)),False,
    lambda c,s,a,l,g:s(c('le',g,100000),1,0),lambda g:g<=100000)
port('mem',dict(st=bit,ready=bit,n=count,m=count),False,
    lambda c,s,a,l,i,r,n,m:s(c('eq',r,1),s(c('eq',i,1),m,n),-1),
    lambda i,r,n,m:[n,m][i] if r else -1)
port('pred',dict(fast=q,slow=q),False,
    lambda c,s,a,l,f,v:a('sub',a('add',2*U,v),f),lambda f,v:2*U+v-f)
port('ctrl',dict(margin=(0,4*U),n=count),False,
    lambda c,s,a,l,v,n:s(c('gt',a('mul',v,n),a('mul',2*U,n)),1,0),
    lambda v,n:v*n>2*U*n)
port('verify',dict(ask=bit,margin=(0,4*U),n=count,available=bit),False,
    lambda c,s,a,l,y,v,n,r:s(l(c('eq',y,1),c('eq',r,1)),s(c('gt',a('mul',v,n),a('mul',2*U,a('add',n,1))),1,0),0),
    lambda y,v,n,r:y and r and n*v>2*U*(n+1))
feat=(0,2**32)
port('act',dict(term=feat,phrase=feat,charval=feat,cosine=feat),True,
    lambda c,s,a,l,t,p,h,k:a('add',a('add',t,a('mul',2,p)),a('add',h,a('div',k,3))),
    lambda t,p,h,k:t+2*p+h+k//3)
port('learn',dict(doc=feat,truth=feat,buy=bit),False,
    lambda c,s,a,l,d,y,r:a('mul',V,a('sub',s(c('eq',d,y),51,1),r)),
    lambda d,y,r:V*(1+50*(d==y)-r))
def build(tmp,out):
    assert inputs(tmp)==65
    sys.path.insert(0,str(tmp))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import build_program_machine
    meta={}; funcs={};rng=random.Random(8886)
    for k,(spec,src,ref) in kernels.items():
        (out/(k+'.hepta')).write_bytes(src)
        artifact=tmp/(k+'.so')
        result=build_program_machine(assemble_program(src),artifact,linker='ld')
        assert result['exports']==[k] and result['claims']['direct_machine_code'] and not result['claims']['fallback_used']
        assert sha(artifact.read_bytes())==result['artifact_sha256']
        f=getattr(ct.CDLL(str(artifact)),k);f.argtypes=[ct.c_int64]*len(spec);f.restype=ct.c_int64
        for i in range(4096):
            xs=[rng.choice([lo,lo-1,hi+1,hi,-2**63,2**63-1]) if i%2==0 else rng.randint(lo,hi) for lo,hi in spec.values()]
            assert f(*xs)==ref(*xs),(k,xs,f(*xs),ref(*xs))
        meta[k]=dict(native=result['artifact_sha256'],samples=4096,src=sha(src))
        funcs[k]=f
    (out/'native.json').write_text(json.dumps(meta,indent=2))
    return funcs

def run_tool(f,flat):
    assert len(flat)==160 and all(0<=v<=2**32 for v in flat)
    best=-1
    for i in range(0,160,5):
        score=f['act'](*flat[i+1:i+5])
        assert score>=0
        if score>best:doc=flat[i];best=score
    return doc
def choose(f,i,counts,x,y,allow=1):
    n=f['mem'](i,1,*counts)
    margin=f['pred'](x+U,y+U)
    assert n>0 and margin>=0
    a=f['ctrl'](margin,n)
    return f['verify'](a,margin,n,allow)
def worker(f,dst):
    counts=[0,0];logs=[];calls=collections.Counter();start=0
    def track(k,v):
        def call(*args):
            calls[k]+=1
            return v(*args)
        return call
    f={k:track(k,v) for k,v in f.items()}
    for line in sys.stdin:
        action,*lst=line.split();u=list(map(int,lst))
        if action=='train':
            gap,truth,*facts=u
            st=f['perc'](gap);assert st in [0,1]
            counts[st]+=1
            other=run_tool(f,facts)
            result=[st,other,f['learn'](facts[0],truth,0)-V,f['learn'](other,truth,1)-V]
        elif action=='sense':
            assert counts==[48,48] and start==0
            st=f['perc'](*u);assert st in [0,1]
            result=[st];start=1
        elif action=='decide':
            assert start==1
            a=choose(f,st,counts,*u)
            result=[a];start=2 if a else 3
        elif action=='run':
            assert start==2
            result=[run_tool(f,u)];start=3
        elif action=='observe':
            assert start==3
            result=[f['learn'](*u,a)-V];start=0
        elif action=='end':
            assert start==0 and counts==[48,48] and len(logs)==96+24*3+12
            (dst/'session.json').write_text(json.dumps(dict(stats=calls,log=logs),indent=1))
            print(1,flush=True);return
        else: raise ValueError(action)
        logs.append([action,sha(line.encode()),result])
        print(' '.join(map(str,result)),flush=True)
    raise RuntimeError('unfinished')
if __name__=='__main__':
    dst=root/'built';dst.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as t:worker(build(Path(t),dst),dst)
