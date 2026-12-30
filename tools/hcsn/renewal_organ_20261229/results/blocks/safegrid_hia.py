"""HIA v9 arithmetic gate. Native output holds (safegrid, safeplane) for one pair."""
from pathlib import Path
from contextlib import contextmanager
from hashlib import sha256
import ctypes as C,json,subprocess,tempfile,struct,sys
HOME=Path(__file__).resolve().parent
sys.path.insert(0,str(HOME))
import safegrid as sg
def source():
    lines=['hia-asm.v2 hepta.hia.program.v9 gridkeep']
    def emit(s):lines.append('  '+s)
    def const(v,n,kind='i64'):emit(f'{v}:{kind} = const {n}')
    def op(v,fn,*arg,kind='i64'):
        emit(f'{v}:{kind} = {fn}('+','.join(arg)+')')
    def num(v,fn,a,b):op(v,'int.'+fn+'.checked',a,b)
    def sel(v,c,a,b,kind='i64'):op(v,'select',c,a,b,kind=kind)
    def cmp(v,test,a,b):op(v,'compare.'+test,a,b,kind='bool')
    def conj(v,a,b,fn='and'):op(v,'bool.'+fn,a,b,kind='bool')
    def pos(v,arg):
        cmp(v+'pos','ge',arg,'zero')
        num(v+'neg','sub','zero',arg)
        sel(v,v+'pos',arg,v+'neg')
    common=['ox','oy','oz','nx','ny','nz']
    lines+=['fn tests('+','.join(a+':i64'for a in common)+') -> (bool,bool) effects(trap) entry(calc)',
            'block calc(*)']
    for key,value in [('zero',0),('neg',-sg.STEP),('cap',sg.STEP),('epsilon',sg.E),
                    ('lo',sg.R2-sg.H),('hi',sg.R2+sg.H),('ring',sg.R2+sg.M),('amount',sg.M-sg.H),
                    ('width',2*sg.E),('twice',2*sg.H)]:
        const(key,value)
    # Clipping each difference outside the expanded sphere cannot change a hit test.
    for x in common:
        cmp('below'+x,'lt',x,'neg');cmp('above'+x,'gt',x,'cap')
        sel('v'+x,'below'+x,'neg',x)
        sel('d'+x,'above'+x,'cap','v'+x)
        pos('a'+x,'d'+x)
        num('sq'+x,'mul','d'+x,'d'+x)
        if x[0]=='o':
            num('minus'+x,'sub','a'+x,'epsilon')
            cmp('positive'+x,'gt','minus'+x,'zero')
            sel('p'+x,'positive'+x,'minus'+x,'zero')
        else:num('p'+x,'add','a'+x,'epsilon')
        num('rr'+x,'mul','p'+x,'p'+x)
    for j in ('o','n'):
        num('hor'+j,'add','rr'+j+'x','rr'+j+'z')
        num('wide'+j,'add','hor'+j,'rr'+j+'y')
        num('flat'+j,'add','hor'+j,'sq'+j+'y')
        num('xz'+j,'add','sq'+j+'x','sq'+j+'z')
        num('ctr'+j,'add','xz'+j,'sq'+j+'y')
        cmp('amb'+j,'eq','ctr'+j,'ring')
    for j in ('wide','flat'):
        cmp(j+'outside','gt',j+'o','hi')
        cmp(j+'inside','le',j+'n','lo')
        conj(j+'passes',j+'outside',j+'inside','or')
    conj('both','ambo','ambn')
    for a in 'xz':num('dif'+a,'sub','dn'+a,'do'+a)
    for a in 'xz':
        num('opp'+a,'sub','zero','dif'+a)
        sel('u'+a,'ao'+a+'pos','dif'+a,'opp'+a)
        cmp('nn'+a,'ge','u'+a,'zero')
        cmp('nz'+a,'gt','ao'+a,'zero')
        for b in 'xz':
            suffix=a+b
            num('m'+suffix,'mul','ao'+a,'dif'+b)
            num('u'+suffix,'mul','u'+a,'do'+b)
            num('r'+suffix,'sub','m'+suffix,'u'+suffix)
            pos('abs'+suffix,'r'+suffix)
        num('herm'+a,'add','abs'+a+'x','abs'+a+'z')
        num('pen'+a,'mul','width','herm'+a)
        num('side'+a,'mul','amount','u'+a)
        num('net'+a,'sub','side'+a,'pen'+a)
        num('cost'+a,'mul','twice','ao'+a)
        cmp('yes'+a,'gt','net'+a,'cost'+a)
        conj('enabled'+a,'nn'+a,'nz'+a)
        conj('pass'+a,'enabled'+a,'yes'+a)
    conj('witness','passx','passz','or')
    conj('dual','both','witness')
    conj('flatok','flatpasses','dual','or')
    emit('ret(widepasses,flatok)')
    lines+=['end','fn safeguard(a:readbuf,b:mutbuf) -> (u32) effects(read,write,trap) entry(inlet)','block inlet(*)']
    for i,x in enumerate(['oi','ox','oy','oz','ni','nx','ny','nz']):
        const('index'+x,8*i,'usize')
        op('fetch'+x,'buffer.load.u64.le','a','index'+x,kind='u64')
        emit(x+':i64 = int.cast(fetch'+x+') {"mode":"wrap"}')
    for k,n in [('zero',0),('one',1),('minq',-4096),('maxq',4096),('three',3),
                ('out',128),('shift',96),('step',sg.STEP),('q',sg.Q),('height',sg.Y)]:const(k,n)
    cmp('same','eq','oi','ni')
    cmp('valid','ge','oi','zero');conj('good','same','valid')
    ok='good'
    for x in common:
        cmp('oklo'+x,'ge',x,'minq')
        cmp('okhi'+x,'le',x,'maxq')
        conj('dom'+x,'oklo'+x,'okhi'+x)
        conj('all'+x,ok,'dom'+x)
        ok='all'+x
        sel('c'+x,'dom'+x,x,'zero')
        num('raw'+x,'mul','c'+x,'q')
    same=None
    for x in 'xyz':
        cmp('equal'+x,'eq','o'+x,'n'+x)
        if same is None:same='equal'+x
        else:
            conj('match'+x,'equal'+x,same)
            same='match'+x
    for x in 'xz':
        num('translated'+x,'add','co'+x,'maxq')
        num('scaled'+x,'mul','translated'+x,'three')
        num('dated'+x,'div','scaled'+x,'out')
        num('base'+x,'sub','dated'+x,'shift')
        num('c0'+x,'mul','base'+x,'step')
        num('c1'+x,'add','c0'+x,'step')
        for cmd in 'on':
            for j in '01':num('d'+cmd+x+j,'sub','raw'+cmd+x,'c'+j+x)
    for cmd in 'on':num('d'+cmd+'y','sub','raw'+cmd+'y','height')
    old=None
    for i in '01':
        for j in '01':
            k=i+j
            args=','.join('d'+v+a+({'x':i,'y':'','z':j}[a])for v in 'on'for a in 'xyz')
            emit('r'+k+':bool,f'+k+':bool = call tests('+args+')')
            if old:
                for prefix in 'rf':conj('result'+prefix+k,'result'+prefix+old if old!='00'else prefix+old,prefix+k)
            old=k
    const('negate',0,'u64');const('affirm',1,'u64')
    for j,v in enumerate('rf'):
        conj('accept'+v,'result'+v+'11',same,'or')
        conj('guard'+v,'accept'+v,ok)
        sel('port'+v,'guard'+v,'affirm','negate','u64')
        const('idx'+v,j*8,'usize')
        emit('_ = buffer.store.u64.le(b,idx'+v+',port'+v+')')
    const('goodstatus',0,'u32')
    emit('ret(goodstatus)')
    lines.append('end')
    return '\n'.join(lines)+'\n'
@contextmanager
def native(deps):
    sys.path.insert(0,str(Path(deps).resolve()))
    from hepta import hia_agent_assembly as asm,hia_program_native as nat
    code=source()
    assert code.encode()==(HOME/'safegrid.hepta').read_bytes()
    program=asm.assemble_program(code)
    obj=nat.emit_program_machine(program,foreign_buffer_exports=(('safeguard',64),))
    with tempfile.TemporaryDirectory(dir=HOME)as folder:
        a,b=[Path(folder)/n for n in ('first.so','second.so')]
        for t in a,b:nat.compile_program_machine(obj,program=program,output=t,linker='ld')
        assert a.read_bytes()==b.read_bytes()
        pins=dict(source=sha256(code.encode()).hexdigest(),core=program.sha256,object=obj.sha256,
            compiler=obj.implementation_sha256,elf=sha256(a.read_bytes()).hexdigest(),
            linker=subprocess.check_output(['ld','--version'],text=True).splitlines()[0])
        f=C.CDLL(str(a)).safeguard
        f.argtypes=[C.c_void_p,C.c_size_t]*2;f.restype=C.c_uint64
        def run(old,new):
            p=sg.encode(old);q=sg.encode(new)
            if p is None or q is None:return False,False
            a=C.create_string_buffer(struct.pack('<8q',*p,*q),64)
            b=C.create_string_buffer(16)
            if f(a,64,b,16):raise ArithmeticError('HIA status')
            v,w=struct.unpack('<2Q',b.raw)
            if max(v,w)>1:raise ArithmeticError('not Boolean')
            return bool(v),bool(w)
        yield pins,run
if __name__=='__main__':
    with native(sys.argv[1])as(info,test):
        print(json.dumps(info,sort_keys=True))
        print(test([1,0,0,0],[1,0,.125,0]))

