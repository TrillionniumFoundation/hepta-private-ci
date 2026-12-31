"""Lower the time classifier, mirror clock and interval DP into HIA. Recheck the sealed streams."""
from slot_canonical import *
from hcsn.leased_stem_20261230 import hia_kernel as kernel
from pathlib import Path
import ctypes as ct,struct
SEAL='675a8c566e23841d80b7d8634eda8796109298354db2cca86d538d437fdfb667'
BODIES={'sensed':3,'rested':2,'signal':4,'prefer':3,'intent':4,'legacy':4}
def bits(x):
    return struct.unpack('<Q',struct.pack('<d',x))[0]
def real(x):
    return struct.unpack('<d',struct.pack('<Q',x))[0]
def line(name,dtype,s):
    return '  '+name+':'+dtype+' = '+s
class Body:
    def __init__(self,name,n):
        args=','.join('v%d:u64'%i for i in range(n))
        self.lines=['fn '+name+'('+args+') -> (u64) effects(read,write,trap) entry(b0)','block b0('+args+')']
        self.i=n
        self.consts={}
    def val(self,op,kind='u64'):
        name='v%d'%self.i
        self.i+=1
        self.lines.append(line(name,kind,op))
        return name
    def num(self,n):
        n=int(n)
        if n not in self.consts:self.consts[n]=self.val('const() {"value":%d}'%n)
        return self.consts[n]
    def call(self,name,*args):
        return self.val('call('+','.join(args)+') {"function":"'+name+'"}')
    def mul(self,x,y):return self.call('mul64',x,y)
    def add(self,x,y):return self.call('add64',x,y)
    def finite(self,x):return self.call('finite64',x)
    def body(self,out):return '\n'.join(self.lines+['  ret('+out+')','end'])+'\n'
def lower(C,name):
    need(C.dtype==np.dtype('<i2') and C.shape==(512,60)and not C[217:].any(),'code')
    A=C.astype('i8')
    neg=np.maximum(-A,0).sum(0)
    shift=int(neg.max())
    cap=shift+int(np.maximum(A,0).sum(0).max())
    need(cap*64+59<2**63,'capacity')
    args='p:u64,q:u64,r:u64,s:u64'
    src=['fn '+name+'('+args+') -> (u64) effects(read,write,trap) entry(b0)','block b0('+args+')']
    literals={};flags={}
    def val(s,t='u64'):
        key='u'+str(len(src))
        src.append('  '+key+':'+t+' = '+s)
        return key
    def num(n):
        n=int(n)
        if n not in literals:literals[n]=val('const() {"value":%d}'%n)
        return literals[n]
    def flag(i):
        if i not in flags:
            word='pqrs'[i//55]
            z=val('bit.and('+word+','+num(1<<(i%55))+')')
            flags[i]=val('compare.gt('+z+','+num(0)+')','bool')
        return flags[i]
    best=None
    for j in range(60):
        acc=num((shift-int(neg[j]))*64+59-j)
        for i in np.flatnonzero(A[:,j]):
            v=int(A[i,j])*64
            inc=val('select('+flag(int(i))+','+num(max(0,v))+','+num(max(0,-v))+')')
            acc=val('int.add.checked('+acc+','+inc+')')
        if best is None:best=acc
        else:
            test=val('compare.gt('+acc+','+best+')','bool')
            best=val('select('+test+','+acc+','+best+')')
    src+=['  ret('+best+')','end']
    return '\n'.join(src)+'\n',shift,cap


def formulas():
    rows=CLOCKS['hcsn'][1]
    def lane(name,ready):
        b=Body(name,2 if ready else 3)
        which=b.val('int.sub.checked('+b.num(2)+',v0)')
        def coefficient(j):
            v=b.num(bits(rows[0][j]))
            for i in (1,2):
                chosen=b.val('compare.eq('+which+','+b.num(2-i)+')','bool')
                v=b.val('select('+chosen+','+b.num(bits(rows[i][j]))+','+v+')')
            return v
        if ready:y=b.call('renewal_ready64','v1',coefficient(3),coefficient(4))
        else:y=b.call('renewal_boundary64','v1','v2',coefficient(0),coefficient(1),coefficient(2))
        return b.body(y)
    s=lane('sensed',False)+lane('rested',True)
    b=Body('signal',4)
    neg=lambda x:b.val('bit.xor('+x+','+b.num(1<<63)+')')
    u=b.add('v0',neg('v2'))
    v=b.add('v3',neg('v1'))
    s+=b.body(b.finite(b.add(u,b.mul(b.num(bits(.5)),v))))
    b=Body('prefer',3)
    # v0 is the incumbent rank. v1 is the predecessor rank. v2 is the strictly positive edge.
    inc=b.val('int.mul.checked(v2,'+b.num(4096)+')')
    cost=b.val('int.sub.checked('+inc+','+b.num(1)+')')
    opt=b.val('int.add.checked(v1,'+cost+')')
    better=b.val('compare.gt('+opt+',v0)','bool')
    s+=b.body(b.val('select('+better+','+opt+',v0)'))
    return s
def build(d,hia,parent,child):
    raw=(Path(kernel.__file__).parent/'affine_step.hepta').read_bytes()
    need(sha(raw)=='f5bd27856831b3f09643ed2897585c1ba13e3f96a7589b8220411c8e249d945f','affine')
    src=raw.decode('ascii').splitlines()
    src[0]='hia-asm.v1 hepta.hia.program.v8 hepta_timebinding'
    src[1]='exports('+','.join(BODIES)+')'
    s='\n'.join(src)+'\n'+formulas()
    shifts={}
    for name,C in [('intent',child),('legacy',parent)]:
        part,lo,hi=lower(C,name)
        s+=part
        shifts[name]=[lo,hi]
    path=d/'slot.hepta'
    path.open('xb').write(s.encode('ascii'))
    pin=sha(path.read_bytes())
    print(path.name,pin,flush=True)
    asm,native,_=kernel._compiler(hia)
    prog=asm.assemble_program(s,source_name=path.name)
    dest=d/'slot.so'
    built=native.build_program_machine(prog.as_dict(),dest)
    need(built['ok']and built['artifact_sha256']==sha(dest.read_bytes()),'compile')
    out=ct.CDLL(str(dest.resolve()))
    for name,n in BODIES.items():
        fn=getattr(out,name)
        fn.argtypes=[ct.c_uint64]*n;fn.restype=ct.c_uint64
    return out,dict(program=pin,shifts=shifts,coefficients=CLOCKS['hcsn'][1],
        compiler={k:built[k]for k in ('core_sha256','target','artifact_sha256','machine_text_sha256',
            'implementation_sha256','artifact_bytes','machine_text_bytes')})
def clues(m,words):
    half=bits(.5)
    a=b=c=d=half
    norm=real(m.signal(m.sensed(2,a,b),m.rested(2,b),m.sensed(0,c,d),m.rested(0,d)))
    values=[0.]
    for w in words:
        i=2 if w in CUE else 0 if w in NO else 1
        a,b=m.sensed(i,a,b),m.rested(i,b)
        c,d=m.sensed(2-i,c,d),m.rested(2-i,d)
        values.append(real(m.signal(a,b,c,d))/norm)
    return values
def decode(m,text,stats):
    words,idx=split(text)
    count=len(words)
    need(count<4096,'rank')
    past=clues(m,words)
    end=clues(m,words[::-1])
    need(past==CLOCKS['hcsn'][0](words)and end==CLOCKS['hcsn'][0](words[::-1]),'trace')
    stats['tokens']+=count
    stats['max_tokens']=max(count,stats['max_tokens'])
    agenda=[[]for _ in idx]
    for left,right,kind,w in atoms(words):
        if kind==T and w==-3:
            w+=round(7*past[left]+3*end[count-right])
            if right<count and words[right]in ('days','day','minutes','hours','weeks','month'):w-=15
        if kind==D and w==13 and left>0 and words[left-1]in ('every','each','每'):w-=9
        if w>0:
            need(w<65536,'weight')
            agenda[right].append((left,kind,w))
    ranks=[0];links=[None]
    for right,bucket in enumerate(agenda[1:],1):
        key=ranks[-1];arc=(right-1,None)
        for left,kind,w in bucket:
            val=m.prefer(key,ranks[left],w)
            stats['edges']+=1
            if val>key:key=val;arc=(left,kind)
        ranks.append(key);links.append(arc)
    out=[]
    while count:
        left,kind=links[count]
        if kind:out.append([idx[left],idx[count],kind])
        count=left
    return out[::-1]
def classify(module,rec,bits_,key):
    packed=[0]*4
    for i in bits_:
        need(0<=i<217,'address')
        packed[int(i)//55]|=1<<(int(i)%55)
    val=getattr(module,key)(*packed)
    return 59-val%64,val//64-rec['shifts'][key][0]
def run(d,hia,banks,storage,patch,source_dir,pred):
    seal=pinned(pred/'slot_seal.json',SEAL)
    need(seal['source']==sha((source_dir/'slot_source.json').read_bytes()),'input')
    truth=pinned(pred/'terms.json',seal['terms'])['hcsn']
    H,W,C=original(banks,storage,patch,'1B')
    weight=storage/'intent_1B.npz'
    need(sha(weight.read_bytes())==DIGEST,'parent')
    with np.load(weight,allow_pickle=False)as z:parent=z['after']
    out,rec=build(d,hia,parent,C)
    lex=Extension()
    stats={'edges':0,'tokens':0,'max_tokens':0}
    indices=[]
    for r,s in enumerate([u for row in get(source_dir,'x')for u in row]):
        fields=decode(out,s,stats)
        need(fields==truth[r],'dp')
        ids=lex.active(s)
        ids+= [i+199 for i in extra(s,lex,set(ids),fields)]
        indices.append(ids)
    n=len(indices)
    need(n==23028,'rows')
    rng=np.random.default_rng(367105901)
    stress=np.vstack((np.zeros(217),np.ones(217),np.eye(217),1-np.eye(217),
        rng.integers(0,2,(8192,217),dtype='i4')))
    indices.extend([np.flatnonzero(z).tolist()for z in stress])
    X=np.zeros((len(indices),217),dtype='i4')
    for i,ids in enumerate(indices):X[i,ids]=1
    reports={}
    for key,name,weights in [('intent','both',C),('legacy','base',parent)]:
        v=np.array([classify(out,rec,ids,key) for ids in indices])
        ref=X@weights[:217].astype('i4')
        ix=sha(v[:n,0].astype('u1').tobytes())
        need(np.array_equal(ref.argmax(1),v[:,0]) and np.array_equal(ref.max(1),v[:,1]) and
             ix==seal['arms'][name],'cross check')
        reports[key]=dict(hash=ix,extra=sha(v[n:].astype('<i8').tobytes()))
    save(d,'slot_native.json',dict(seal=SEAL,n=n,stress=len(stress),stats=stats,
        reports=reports,**rec))
