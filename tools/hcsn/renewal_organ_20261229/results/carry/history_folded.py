"""Shared PRED rows and pointwise write gate. Inputs here are synthetic integer probes."""
from pathlib import Path
import hashlib,struct,base64,zlib,sys,json,argparse,ctypes,tempfile,itertools,random
from collections import Counter
Q=1<<24
def digest(b):return hashlib.sha256(b).hexdigest()
def check(x):
    if not x:raise ValueError('invalid payload, native binary, arithmetic or dimensions')
def source_bank(p):
    check(p.is_file()and not p.is_symlink()and p.stat().st_size<240000)
    src=base64.b64decode(p.read_text().strip(),validate=True)
    z=zlib.decompressobj(31);body=z.decompress(src,118549)
    check(z.eof and not z.unused_data and not z.unconsumed_tail and len(body)==118548)
    check(digest(body)=='fabc9492a69e8e793714c05882d50d7d51bbcf4039f6f2f7606d070f75be7450'and body[:8]==b'HCSNTR01')
    pos=8
    for d in (1024,2048,2560):
        biases=[Q//2]
        old=None
        for j in range(5):
            width,s,b,g=struct.unpack_from('<4I',body,pos);pos+=16
            check(d==width and j==s and 0<b<Q and g==(d+19)//20)
            c=struct.unpack_from('<'+str(d)+'i',body,pos);pos+=4*d
            packed=struct.unpack_from('<'+str(g)+'I',body,pos);pos+=4*g
            rho=tuple(packed[i//20]//(3**(i%20))%3-1 for i in range(d))
            check(old is None or old==(c,rho));old=c,rho
            biases.append(b)
        yield d,biases,c,rho
    check(pos==len(body))
def fold(p):
    compact=bytearray(b'HCSNTR02');original={}
    for d,biases,c,rho in source_bank(p):
        check(max(map(abs,c))<=65536)
        word=[3*(65536+a)+b+1 for a,b in zip(c,rho)]
        check(all(0<=v<2**19 for v in word))
        original[d]=(biases,c,tuple(2*a+b for a,b in zip(c,rho)))
        word.extend([3*65536+1]*((-len(word))%3))
        compact.extend(struct.pack('<8I',d,len(word)//3,*biases))
        for h in range(0,len(word),3):
            compact.extend(struct.pack('<Q',word[h]+(word[h+1]<<19)+(word[h+2]<<38)))
    check(len(compact)==15136)
    return bytes(compact),original
def parse(bank):
    check(bank[:8]==b'HCSNTR02');pos=8
    for d in (1024,2048,2560):
        width,g,*biases=struct.unpack_from('<8I',bank,pos);pos+=32
        check(d==width and g==(d+2)//3 and all(0<=x<=Q for x in biases))
        packs=struct.unpack_from('<'+str(g)+'Q',bank,pos);pos+=8*g
        check(max(packs)<2**57)
        terms=[((w>>(19*i))&524287)for w in packs for i in range(3)]
        coeff=tuple(x//3-65536 for x in terms)
        prev=tuple(2*a+x%3-1 for a,x in zip(coeff,terms))
        check(max(map(abs,coeff))<=65536 and not any(coeff[d:]) and not any(prev[d:]))
        yield d,biases,packs,coeff[:d],prev[:d]
    check(pos==len(bank))
def reference(k,bias,x,c,p):
    old=Q//2+sum(u*v for u,v in zip(x,p))//Q
    if not k:return old,12*old
    return bias+sum(u*v for u,v in zip(x,c))//Q,6*old+k*Q
def oracle(old,candidate,rows):
    strict=[]
    for axis in (0,1):
        scale=Q if axis==0 else 12*Q
        change=0
        for y,a,b in rows:
            diff=(min(scale,max(0,a[axis]))-y*scale)**2-(min(scale,max(0,b[axis]))-y*scale)**2
            if diff<0:return old+(0,)
            change+=diff
        strict.append(change>0)
    return candidate+(1,)if all(strict)else old+(0,)
def kernels(so):
    check(digest(so.read_bytes())==EXPECTED['elf'])
    lib=ctypes.CDLL(str(so.resolve()))
    read,commit=lib.folded_head,lib.admissible
    for fn in (read,commit):
        fn.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]
        fn.restype=ctypes.c_uint64
    def dispatch(fn,data,n):
        b=struct.pack('<'+str(len(data))+'q',*data)
        check(0<len(b)<=1<<20)
        ib=ctypes.create_string_buffer(b);ob=ctypes.create_string_buffer(8*n)
        check(fn(ib,len(b),ob,len(ob))==0 and ib.raw[:-1]==b)
        return struct.unpack('<'+str(n)+'q',ob.raw)
    def readout(k,bias,x,packs):
        check(0<=k<=5 and 0<=bias<=Q and len(x)in (1024,2048,2560)and max(map(abs,x))<=8*Q)
        check(len(packs)==(len(x)+2)//3)
        padded=x+[0,0]
        data=[len(packs),bias,k]
        for j,w in enumerate(packs):data.extend([w,*padded[j*3:j*3+3]])
        return dispatch(read,data,2)
    def update(old,candidate,rows):
        check(0<=old[0]<=5 and 0<=candidate[0]<=5 and 0<=old[1]<=Q and 0<=candidate[1]<=Q)
        check(0<len(rows)<=2048)
        buf=[*old,*candidate]
        for y,a,b in rows:
            check(y in (0,1));buf.extend([y,a[0],b[0],a[1],b[1]])
        return dispatch(commit,buf,3)
    return readout,update

def build(deps,src,work):
    sys.path.insert(0,str(deps.resolve()))
    from hepta import hia_agent_assembly as assembler
    from hepta import hia_program_native as compiler
    check(digest(src.read_bytes())=='cbd5dc3140709cc357cdad5796afb9e94d4ecb894cf89d29cd4547eb3fdfe0d6')
    program=assembler.assemble_program(src.read_text('ascii'))
    machine=compiler.emit_program_machine(program,foreign_buffer_exports=(('folded_head',1<<20),('admissible',1<<20),))
    check(machine.implementation_sha256=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991')
    files=[]
    for name in ('one.so','two.so'):
        out=work/name
        compiler.compile_program_machine(machine,program=program,output=out,linker='ld')
        files.append(out)
    check(files[0].read_bytes()==files[1].read_bytes())
    info=dict(core=program.sha256,object=machine.sha256,compiler=machine.implementation_sha256,
              elf=digest(files[0].read_bytes()),bytes=files[0].stat().st_size,rebuilt_twice=True)
    return info,files[0]

EXPECTED={"core": "355ba992c25e55708ad7818a83b9e57798a276f429d10fbf23a967ab9ec1a902", "object": "63d83740c5f8558e5cc62b0db8c8dac7b4529787a8e7bdcef001da0fdac729b5", "compiler": "9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991", "elf": "35b6a6cd0853ab0e0f8ea8b89318b6c6dc5b6676f1d0d5c325ad353b391ea1b3", "bytes": 21984, "rebuilt_twice": True}

def run(source,native=None):
    bank,expected=fold(source)
    executions=0;decisions=0;passed=Counter();changes=[];exposure=Counter()
    h=hashlib.sha256()
    for d,biases,packs,c,p in parse(bank):
        check(expected[d]==(biases,c,p))
        def score(k,row):
            nonlocal executions
            v=reference(k,biases[k],row,c,p)
            if native:check(v==native[0](k,biases[k],row,packs))
            h.update(struct.pack('<2q',*v));executions+=1
            return v
        def decision(i,j,rows):
            nonlocal decisions
            a=(i,biases[i]);b=(j,biases[j])
            v=oracle(a,b,rows)
            if native:
                z=native[1](a,b,rows)
                check(v==z)
                v=z
            h.update(struct.pack('<3q',*v));decisions+=1
            return v
        zero=[0]*d;neg=[-1]+[0]*(d-1);pos=[1]+[0]*(d-1)
        high=[8*Q*((v>0)-(v<0))for v in c];low=[-v for v in high]
        probes=dict(tie=[neg]*4,interior=[zero,neg,pos,[(-1)**j for j in range(d)]],
                    edge=[neg,zero,high,low],saturated=[high,low,high,low])
        for name,inputs in probes.items():
            values=[[score(k,row)for row in inputs]for k in range(6)]
            for i,j in itertools.product(range(6),repeat=2):
                for labels in itertools.product((0,1),repeat=4):
                    v=decision(i,j,list(zip(labels,values[i],values[j])))
                    exposure[name]+=1;passed[name]+=v[2]
            if name=='tie':
                check(values[0][0][0]==values[3][0][0] and values[0][0][1]<values[3][0][1])
                check(decision(0,3,[(1,values[0][0],values[3][0])]*4)==(0,Q//2,0))
        rng=random.Random(8301+d)
        for _ in range(60):
            x=[rng.randint(-8*Q,8*Q)for _ in range(d)]
            for k in range(6):score(k,x)
        # Stateful edits of the two live integer fields. The 4 validation labels are explicit fixtures.
        active=struct.pack('<2q',0,biases[0]);path=[0]
        for prefix in ((1,0,1,0),(1,1,1,0),(0,0,0,0),(1,1,1,1),(1,0,1,0)):
            old,stored_bias=struct.unpack('<2q',active);check(stored_bias==biases[old])
            proposal=sum(prefix)+1
            rows=[(1,score(old,neg),score(proposal,neg))for _ in range(4)]
            idx,word,take=decision(old,proposal,rows)
            after=struct.pack('<2q',idx,word)
            check((after!=active)==bool(take))
            active=after;path.append(idx)
        check(path==[0,0,4,4,5,5])
        a=score(0,neg);b=score(5,neg)
        check(a[0]<b[0] and a[1]<b[1])
        # An opposite requirement on the same state becomes worse.
        changes.append(dict(width=d,selectors=path,opposite_target_brier_increase=(b[0]**2-a[0]**2)/Q**2))
    return dict(score_calls=executions,decision_calls=decisions,matrix_cases=dict(exposure),passed=dict(passed),
          stateful=changes,trace_sha256=h.hexdigest(),before_bytes=118548,after_bytes=len(bank),bank_sha256=digest(bank)),bank

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--compiler',type=Path);p.add_argument('--source',type=Path,default=Path(__file__).with_name('folded.hepta'))
    p.add_argument('--bank',type=Path,default=Path(__file__).with_name('carry_bank.bin.gz.b64'))
    p.add_argument('--write-bank',type=Path)
    a=p.parse_args()
    if a.compiler:
        with tempfile.TemporaryDirectory(prefix='folded_',dir=a.source.parent)as work:
            info,so=build(a.compiler,a.source,Path(work));check(info==EXPECTED)
            out,bank=run(a.bank,kernels(so));out['build']=info
    else:out,bank=run(a.bank)
    if a.write_bank:
        with a.write_bank.open('xb')as w:w.write(bank)
    print(json.dumps(out,sort_keys=True,indent=1))
if __name__=='__main__':main()
