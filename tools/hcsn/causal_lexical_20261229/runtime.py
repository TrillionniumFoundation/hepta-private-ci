"""Native or checked NumPy Q48 posterior. No deployment, training loop or user file writes."""
from vocabulary import *
import ctypes as ct
import struct
import math
from collections import Counter,defaultdict

PIN='c5927544fb2595b8238aca65bbfc57df51eae35e0d6b67d00fcb06df4f6151f0'
GAIN=(256,64,8,4,2)
LIMIT=4096


class Kernel:
    def __init__(self):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        source=(THIS/'interpolate.hepta').read_bytes()
        check(sha(source)==PIN,'native source')
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'interp.so'
            r=build_core(assemble_program(source),path,kind='shared',backend='native',
                         foreign_buffer_exports=(('interpolate',4112),))
            check(r['ok'] and sha(path.read_bytes())==r['artifact_sha256'],'compiled library')
            self.library=ct.CDLL(str(path))
            self.identity={k:r[k] for k in ('core_sha256','artifact_sha256','implementation_sha256')}
        self.call=self.library.interpolate
        self.call.argtypes=(ct.c_void_p,ct.c_uint64)*2
        self.call.restype=ct.c_uint64
        self.calls=0

    def raw(self,b,n=2048):
        buf=ct.create_string_buffer(b'?'*n,n)
        rc=self.call(b,len(b),buf,n)
        return rc,buf.raw

    def __call__(self,u,c,g):
        code,b=self.raw(struct.pack('<QQ',g,int(c[-1]))+u.tobytes()+c.tobytes())
        check(code==0,'interpolation')
        self.calls+=1
        return np.frombuffer(b,'<u8')


def cumulate(hist):
    v=np.zeros(256,dtype='<u8')
    for j,n in hist.items():
        check(type(j) is int and type(n) is int and 0<=j<256 and 1<=n<=LIMIT,'histogram')
        v[j]=n
    c=v.cumsum(dtype='<u8')
    check(c[-1]<=LIMIT,'count budget')
    return c


def update(u,count,g,engine=None):
    check(isinstance(u,np.ndarray) and u.shape==(256,) and u.dtype==np.dtype('<u8')
          and u[0]>0 and (u[1:]>u[:-1]).all() and u[-1]==Q and
          type(g) is int and 1<=g<=256,'prior or gain')
    c=cumulate(count)
    total=int(c[-1])
    ref=RANK+((u-RANK)*g+c*FREE)//(g+total)
    if engine is None:return ref
    result=engine(u,c,g)
    check(np.array_equal(result,ref),'HIA drift')
    return result


class Head:
    """One unit per observed successor on each of at most five orthogonal keys."""
    def __init__(self):
        self.v=defaultdict(Counter)
        self.steps=0

    def learned(self,ctx,y):
        check(self.steps<LIMIT and type(ctx) is bytes and len(ctx)>0 and type(y) is int and 0<=y<256,'transition')
        for k in range(1,min(len(ctx),5)+1):
            self.v[ctx[-k:]][y]+=1
        self.steps+=1

    def pack(self):
        # A private, compact, separately editable weight matrix in coordinate format.
        b=bytearray(struct.pack('<8sII',b'HCSNLEX1',self.steps,len(self.v)))
        for key,row in sorted(self.v.items()):
            b.extend(struct.pack('<BH',len(key),len(row))+key)
            for y,n in sorted(row.items()):b.extend(struct.pack('<BH',y,n))
        return bytes(b)

    @classmethod
    def unpack(cls,b,expected):
        check(16<=len(b)<=16+55*LIMIT and sha(b)==expected,'external field id')
        tag,steps,num=struct.unpack_from('<8sII',b)
        check(tag==b'HCSNLEX1' and steps<=LIMIT and num<=5*steps,'shape')
        p=16
        inst=cls()
        counts=[0]*5
        for _ in range(num):
            check(p+3<=len(b),'row')
            k,m=struct.unpack_from('<BH',b,p)
            p+=3
            check(1<=k<=5 and 1<=m<=256 and p+k+3*m<=len(b),'address')
            key=b[p:p+k]
            p+=k
            check(key not in inst.v,'repeated key')
            for _ in range(m):
                y,n=struct.unpack_from('<BH',b,p)
                p+=3
                check(0<n<=steps and y not in inst.v[key],'duplicate coefficient')
                inst.v[key][y]=n
                counts[k-1]+=n
        # Each occurrence on a longer context also contributes the same successor
        # to its unique immediate suffix. Sum siblings, not just one edge.
        children=defaultdict(int)
        for key,row in inst.v.items():
            if len(key)<2:continue
            for value,n in row.items():
                suffix=key[1:]
                children[suffix,value]+=n
                check(suffix in inst.v and children[suffix,value]<=inst.v[suffix][value],
                      'inconsistent suffix counts')
        inst.steps=steps
        check(p==len(b) and counts[0]==steps and all(a>=b for a,b in zip(counts,counts[1:]))
              and inst.pack()==b,'sparse weights')
        return inst

    def emit(self,prior,ctx,op):
        row=prior
        for k in range(1,min(len(ctx),5)+1):
            c=self.v.get(ctx[-k:])
            if c:row=update(row,c,GAIN[k-1],op)
        return row

    def support(self,raw):
        check(isinstance(raw,bytes) and 1<=len(raw)<=LIMIT+1-self.steps,'support')
        for j in range(1,len(raw)):self.learned(raw[max(0,j-5):j],raw[j])


def mass(u):
    return np.diff(u.astype('i8'),prepend=0)


def score(f,table,prior,raw,op=None):
    check(2<=len(raw)<=LIMIT+1-prior.steps,'query')
    keys=f.encode(raw[:-1])
    nll=old=0.
    hits=base_hits=0
    for j,i in enumerate(keys,1):
        ctx=raw[max(0,j-5):j]
        base=table[i]
        u=prior.emit(base,ctx,op)
        a=mass(u)
        p=mass(base)
        y=raw[j]
        hits+=int(np.argmax(a)==y)
        base_hits+=int(np.argmax(p)==y)
        nll-=math.log(int(a[y])/Q)
        old-=math.log(int(p[y])/Q)
        prior.learned(ctx,y)
    return dict(targets=len(keys),edited_nll=nll/len(keys),frozen_nll=old/len(keys),
                top1=hits,frozen_top1=base_hits)


def generate(f,table,head,prompt,steps,seed,op=None):
    check(1<=len(prompt)<=2048 and 1<=steps<=256 and len(prompt)-1+steps+head.steps<=LIMIT,'prompt')
    head.support(prompt)
    rng=np.random.default_rng(seed)
    seq=prompt
    for _ in range(steps):
        key=f.encode(seq)[-1]
        cdf=head.emit(table[key],seq[-5:],op)
        x=int(rng.integers(Q))
        choice=int(np.searchsorted(cdf,np.uint64(x),side='right'))
        head.learned(seq[-5:],choice)
        seq+=bytes([choice])
    output=seq[len(prompt):]
    return dict(sample_hex=output.hex(),valid_utf8=output.decode(errors='replace').encode()==output,
                text=output.decode(errors='replace'))


def main():
    p=argparse.ArgumentParser()
    p.add_argument('tables',type=Path)
    p.add_argument('size',choices=SIZES)
    p.add_argument('--support',type=Path)
    group=p.add_mutually_exclusive_group()
    group.add_argument('--query',type=Path)
    group.add_argument('--prompt',default='The sun rose above ')
    p.add_argument('--steps',type=int,default=64)
    p.add_argument('--seed',type=int,default=291229)
    p.add_argument('--hia',action='store_true')
    a=p.parse_args()
    f,t=load_table(a.tables,a.size)
    op=Kernel() if a.hia else None
    h=Head()
    if a.support:
        with a.support.open('rb') as r:h.support(r.read(LIMIT+2))
    if a.query:
        with a.query.open('rb') as r:result=score(f,t,h,r.read(LIMIT+2),op)
    else:result=generate(f,t,h,a.prompt.encode(),a.steps,a.seed,op)
    result.update(size=a.size,weight_bytes=len(h.pack()),external_actions=0,
                  hia_calls=op.calls if op else 0,authority='DENY_ALL')
    print(json.dumps(result,indent=2,ensure_ascii=False))


if __name__=='__main__':main()
