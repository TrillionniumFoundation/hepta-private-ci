"""Pure HIA v9 exact minimization over a sorted Cartesian frontier."""
from pathlib import Path
from hashlib import sha256
from struct import pack,unpack
import sys,ctypes as C,json,tempfile,subprocess
from contextlib import contextmanager
HOME=Path(__file__).resolve().parent
def source():
    lines=['hia-asm.v2 hepta.hia.program.v9 q8landing']
    def put(s):lines.append('  '+s)
    names=['a','out','ex','ez','ob','end']
    params='a:readbuf,out:mutbuf,ex:usize,ez:usize,ob:usize,end:usize'
    common=['qx','qy','qz','best','rx','ry','rz','iy']
    base=names+common
    yloop=base+['y','dy','ix']
    xloop=yloop+['x','dxy','iz']
    zloop=xloop+['z','cost','ib']
    groups=dict(ny=base,py=base,nx=yloop,px=yloop,nz=xloop,pz=xloop,
                nb=zloop,pb=zloop,win=zloop,done=base)
    def edge(k,**kw):
        return k+'('+','.join(kw.get(name,name)for name in groups[k])+')'
    def block(k):
        prep=','.join(name+(':usize' if name in ('iy','ix','iz','ib')else ':i64')
                      for name in groups[k][len(names):])
        lines.append('block '+k+'('+params+','+prep+')')
    def const(name,x,typ='usize'):put(f'{name}:{typ} = const {x}')
    def get(name,offset):
        put(f'h{name}:u64 = buffer.load.u64.le(a,{offset})')
        put(f'{name}:i64 = int.cast(h{name}) {{"mode":"wrap"}}')
    def test(name,op,l,r):put(f'{name}:bool = compare.{op}({l},{r})')
    def inc(name,start,delta):
        const('stride'+name,delta)
        put(f'{name}:usize = int.add.checked({start},stride{name})')
    def branch(test,yes,no):put('branch '+test+' '+yes+' '+no)
    lines.append('fn land('+params+') -> (u32) effects(read,write,trap) entry(entry)')
    lines.append('block entry(*)')
    for j,v in enumerate('xyz'):
        const('pos'+v,j*8)
        get('q'+v,'pos'+v)
    const('best',1<<40,'i64');const('iy',24)
    put('jump '+edge('ny',rx='qx',ry='qy',rz='qz'))
    outer=dict(y='done',x='ny',z='nx')
    begin=dict(y='ex',x='ez',z='ob')
    for v in 'yxz':
        loop='n'+v
        parent=outer[v]
        block(loop)
        test('more','lt','i'+v,begin[v])
        branch('more',edge('p'+v),edge(parent))
        block('p'+v)
        get(v,'i'+v);inc('nextp','i'+v,8)
        put(f'step:i64 = int.sub.checked({v},q{v})')
        put('sq:i64 = int.mul.checked(step,step)')
        if v=='y':
            child=edge('nx',iy='nextp',dy='sq',ix='ex');lb='sq'
        elif v=='x':
            put('dxy:i64 = int.add.checked(dy,sq)')
            child=edge('nz',ix='nextp',iz='ez');lb='dxy'
        else:
            put('cost:i64 = int.add.checked(dxy,sq)')
            child=edge('nb',iz='nextp',ib='ob');lb='cost'
        test('better','lt',lb,'best')
        branch('better',child,edge(parent))
    block('nb')
    test('more','lt','ib','end')
    branch('more',edge('pb'),edge('win'))
    block('pb')
    for j,v in enumerate('xyz'):
        inc(v+'l','ib',16*j)
        inc(v+'r','ib',16*j+8)
        get('lo'+v,v+'l');get('hi'+v,v+'r')
        test('a'+v,'le','lo'+v,v);test('b'+v,'le',v,'hi'+v)
        put(f'in{v}:bool = bool.and(a{v},b{v})')
    put('xy:bool = bool.and(inx,iny)')
    put('hit:bool = bool.and(xy,inz)')
    inc('nextbox','ib',48)
    branch('hit',edge('nz'),edge('nb',ib='nextbox'))
    block('win')
    put('jump '+edge('nx',best='cost',rx='x',ry='y',rz='z'))
    block('done')
    for j,v in enumerate(['best','rx','ry','rz']):
        const('dest'+v,j*8)
        put(f'port{v}:u64 = int.cast({v}) {{"mode":"wrap"}}')
        put(f'_ = buffer.store.u64.le(out,dest{v},port{v})')
    const('ok',0,'u32');put('ret(ok)')
    lines.append('end')
    # Core identifiers have function scope. Rename block-local parameters and temporaries.
    import re
    result=[];tag='';localset=set()
    for l in lines:
        if l.startswith('block ')and l!='block entry(*)':
            tag=l.split()[1].split('(')[0]+'_'
            localset=set()
        if tag and l!='end':
            localset.update(re.findall(r'\b(\w+):',l))
            l=re.sub(r'\b\w+\b',lambda m:tag+m.group()if m.group()in localset else m.group(),l)
        result.append(l)
    return '\n'.join(result)+'\n'
@contextmanager
def native(deps):
    sys.path.insert(0,str(Path(deps).resolve()))
    from hepta import hia_agent_assembly as asm,hia_program_native as hia
    code=source()
    assert code.encode('ascii')==(HOME/'landing.hepta').read_bytes()
    obj=asm.assemble_program(code)
    blob=hia.emit_program_machine(obj,foreign_buffer_exports=(('land',1<<20),))
    with tempfile.TemporaryDirectory(dir=HOME)as tmp:
        a,b=[Path(tmp)/(k+'.so')for k in ('a','b')]
        for t in a,b:hia.compile_program_machine(blob,program=obj,output=t,linker='ld')
        assert a.read_bytes()==b.read_bytes()
        info=dict(source=sha256(code.encode()).hexdigest(),core=obj.sha256,machine=blob.sha256,
            compiler=blob.implementation_sha256,elf=sha256(a.read_bytes()).hexdigest(),
            linker=subprocess.check_output(['ld','--version'],text=True).splitlines()[0])
        fn=C.CDLL(str(a)).land
        fn.argtypes=[C.c_void_p,C.c_size_t]*2+[C.c_size_t]*4
        fn.restype=C.c_uint64
        def engine(p,axes,boxes):
            X,Y,Z=axes
            if not len(p)==3 or not all(axes) or not all(len(x)==6 for x in boxes):
                raise ValueError('shape')
            sy=24;ex=sy+8*len(Y);ez=ex+8*len(X);ob=ez+8*len(Z);end=ob+48*len(boxes)
            v=(*p,*Y,*X,*Z,*(w for b in boxes for w in b))
            if end>1<<20 or any(type(k)is not int or not -4096<=k<=4096 for k in v):
                raise ValueError('domain')
            raw=pack('<'+'q'*len(v),*v)
            if len(raw)!=end:raise ValueError('packing')
            x=C.create_string_buffer(raw,end)
            y=C.create_string_buffer(32)
            if fn(x,end,y,32,ex,ez,ob,end):raise ArithmeticError('ABI error')
            cost,i,j,k=unpack('<4q',y.raw)
            return None if cost==1<<40 else (cost,(i,j,k))
        yield info,engine
if __name__=='__main__':
    with native(sys.argv[1])as (info,run):
        print(json.dumps(info,sort_keys=True))
        print(run((1,1,1),((1,0,2),)*3,((1,1,1,1,1,1),)))

