"""Two-parameter Q24 direct edit, independent solver, and optional pinned HIA v9 replay."""
from pathlib import Path
import sys,tempfile,hashlib,ctypes,struct,argparse,itertools,random,json
Q=1<<24
LIMIT=16*Q
def check(ok):
    if not ok:raise ValueError('bounds, compiler, or arithmetic')
def digest(data):return hashlib.sha256(data).hexdigest()
def build(deps,src,work):
    sys.path.insert(0,str(deps.resolve()))
    from hepta import hia_agent_assembly as assembler
    from hepta import hia_program_native as compiler
    check(digest(src.read_bytes())=='76ec0b6e9491608fb89836a6dc36d42e1366bc504b66a76036d7eef6a40a9698')
    program=assembler.assemble_program(src.read_text('ascii'))
    machine=compiler.emit_program_machine(program,foreign_buffer_exports=(('project_pair',1<<20),))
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

EXPECTED={"core":"98f3ceb8d4b8450a3a62bb0240cc29d419b71006eb34d11e6c571ed0826dff33","object":"a3476c3fa07b7831c4ef5df582fac0a992ab57cc391a8c344cc2fa059e8a45f5","compiler":"9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991","elf":"08862b4dea3f0e3c1d3cdd7db15af934286d74621a4f655d163c525f0b5f0400","bytes":13720,"rebuilt_twice":True}

def reference(a,b,r,m,s,k):
    if abs(r)>2*m:return (a,b,0)
    if k:
        if (2*r-s)%3:return (a,b,2)
        x=(2*r-s)//3;y=(2*s-r)//3
        return (x,y,1)if abs(x)+abs(y)<=m else (a,b,2)
    lo=-m;hi=m
    for u,v in itertools.product((-1,1),repeat=2):
        p=u-2*v;t=m-v*r
        if p>0:hi=min(hi,t//p)
        else:lo=max(lo,-((-t)//p))
    check(lo<=hi)
    floor=(a+2*(r-b))//5
    x=min({lo,hi}|{j for j in [floor,floor+1]if lo<=j<=hi},key=lambda x:(x-a)**2+(r-2*x-b)**2)
    return (x,r-2*x,1)

def execute_native(so):
    check(digest(so.read_bytes())==EXPECTED['elf'])
    lib=ctypes.CDLL(str(so.resolve()));f=lib.project_pair
    f.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64];f.restype=ctypes.c_uint64
    def batch(rows):
        check(1<=len(rows)<=4096)
        for a,b,r,m,s,k in rows:
            check(max(map(abs,(a,b,r,s)))<=LIMIT and 0<=m<=LIMIT and k in (0,1))
        buf=b''.join(struct.pack('<6q',*r)for r in rows)
        inp=ctypes.create_string_buffer(buf);out=ctypes.create_string_buffer(24*len(rows))
        check(f(inp,len(buf),out,len(out))==0 and inp.raw[:-1]==buf)
        return list(struct.iter_unpack('<3q',out.raw))
    return batch

def brute(r,m,s,k):
    return [(x,y)for x,y in itertools.product(range(-m,m+1),repeat=2)
            if abs(x)+abs(y)<=m and 2*x+y==r and (not k or x+2*y==s)]

def run(batch):
    rows=[];counts=[0]*3;h=hashlib.sha256()
    def flush():
        if not rows:return
        got=batch(rows)
        check(len(rows)==len(got))
        for case,ans in zip(rows,got):
            check(ans==reference(*case));a,b,r,m,s,k=case;x,y,z=ans
            if z==1:check(2*x+y==r and abs(x)+abs(y)<=m and (not k or x+2*y==s))
            else:check((x,y)==(a,b))
            counts[z]+=1;h.update(struct.pack('<9q',*case,*ans))
        rows.clear()
    def append(case):
        rows.append(case)
        if len(rows)==4096:flush()
    small=0
    for m in range(9):
        for r in range(-19,20):
            valid=brute(r,m,0,0)
            for a,b in itertools.product(range(-4,5),repeat=2):
                case=(a,b,r,m,0,0)
                x,y,z=reference(*case)
                if valid:check(z==1 and (x,y)==min(valid,key=lambda p:(p[0]-a)**2+(p[1]-b)**2))
                else:check(z==0)
                append(case);small+=1
            for s in range(-19,20):
                case=(2,-1,r,m,s,1)
                x,y,z=reference(*case);joint=[p for p in valid if p[0]+2*p[1]==s]
                check((x,y,z)==((*joint[0],1)if joint else (2,-1,2 if valid else 0)))
                append(case);small+=1
    edge=0
    values=[-LIMIT,-LIMIT+1,-1,0,1,LIMIT-1,LIMIT]
    for a,b,r,s,m,k in itertools.product(values,values,values,values,[0,1,LIMIT-1,LIMIT],(0,1)):
        append((a,b,r,m,s,k));edge+=1
    # Reproducible random arithmetic checks; no fitting or labels.
    rng=random.Random(20261229)
    for _ in range(65536):
        a,b,r,s=[rng.randint(-LIMIT,LIMIT)for j in range(4)]
        append((a,b,r,rng.randint(0,LIMIT),s,rng.randrange(2)))
    flush()
    def one(a,b,r,m,s=0,k=0):
        case=(a,b,r,m,s,k);v=batch([case])[0]
        check(v==reference(*case))
        return v
    budget_example=one(5033165,-1677722,10066330,6878658)
    check(budget_example==(5648329,-1230328,1))
    t=Q//16;r=5*t;s=-r
    a,b,z=one(0,0,r,Q)
    j,i,_=one(b,a,s,Q)
    x,y,z=one(a,b,r,Q,s,1)
    check(z==1 and (x,y)==(r,-r)and 2*i+j!=r and i+2*j==s)
    residue=one(x,y,r,Q,s+1,1);short=one(a,b,r,10*t-1,s,1)
    check(residue==(x,y,2)and short==(a,b,2))
    parent=struct.pack('<2q',a,b)
    child=bytes(parent);edits=rollbacks=0
    for _ in range(64):
        aa,bb=struct.unpack('<2q',child)
        xx,yy,z=one(aa,bb,r,Q,s,1)
        check(z==1 and 2*xx+yy==r and xx+2*yy==s)
        child=struct.pack('<2q',xx,yy);edits+=1
        check(one(xx,yy,r,Q,s+1,1)==(xx,yy,2))
        # Explicit inverse receipt: s for the first weight pair.
        rx,ry,z=one(xx,yy,r,Q,a+2*b,1)
        child=struct.pack('<2q',rx,ry)
        check(z==1 and child==parent);rollbacks+=1
    return dict(bounded_inputs=sum(counts),small_exhaustion=small,boundary_inputs=edge,seeded_inputs=65536,
                impossible_primary=counts[0],accepted=counts[1],impossible_joint=counts[2],pairs_sha256=h.hexdigest(),
                budget_example=budget_example,replay=dict(original=[a,b],unprotected=[i,j],
                old_residual_unprotected=2*i+j-r,joint=[x,y],exact_edits=edits,exact_restores=rollbacks,
                refused_congruence=residue,refused_budget=short))

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--compiler',type=Path);p.add_argument('--source',type=Path,default=Path(__file__).with_name('project_pair.hepta'))
    args=p.parse_args();base=run(lambda rows:[reference(*r)for r in rows])
    if args.compiler:
        with tempfile.TemporaryDirectory(prefix='pair_edit_',dir=args.source.parent)as work:
            info,so=build(args.compiler,args.source,Path(work));check(info==EXPECTED)
            out=run(execute_native(so));check(base==out);base['build']=info
    print(json.dumps(base,sort_keys=True,indent=1))
if __name__=='__main__':main()
