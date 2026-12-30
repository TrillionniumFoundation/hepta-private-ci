"""One native streaming pass with the pinned Hepta event and geometry bank."""
import ctypes as C
from pathlib import Path
from hashlib import sha256
from struct import Struct
import json,subprocess,sys,tempfile
HERE=Path(__file__).resolve().parent
BANK_PIN='73c35fb6a7ac1b566820e04e4a52e4b57f55552d1cf7d90b02e147e51d07c949'
BASE_PIN='f6de2650c1841280dcc09427e785b3736d6f05f051db6dd3cb0ab828281166b0'
IN,OUT=Struct('<486q'),Struct('<306q')
INITIAL=((48,253),)*40
ZERO=((0,)*10,)*40
EDITS=(('write.0','write.1'),('openpi.emit','openpi.one'),('openpi.one','openpi.two'),
       ('process.readout','process.online'),('coord.7','coord.8'))
def sha(x):return sha256(x).hexdigest()
def check(ok,why):
    if not ok:raise ValueError(why)
def pinned(p,h):
    x=Path(p).read_bytes();check(sha(x)==h,'identity '+Path(p).name)
    return x.decode()
def tree(rows):
    seen={-1};links=[]
    while len(seen)<=len(rows):
        options=[]
        for i,w in enumerate(rows):
            if i in seen:continue
            for p in seen:
                d=tuple(x-(rows[p][j]if p>=0 else 0)for j,x in enumerate(w))
                options.append((sum(t!=0 for t in d),i,p,d))
        c,i,p,d=min(options);seen.add(i);links.append((i,p,d))
    return links
def rows(bank):
    b=json.loads(pinned(bank,BANK_PIN))
    check(len(b['scores'])==26 and len(b['coords'])==9 and b['selector_bias']==-5,'bank')
    names=list(b['scores'])+['coord.'+str(i)for i in range(9)]
    values=[list(r)+[b['selector_bias']if t=='process.selector'else 0]for t,r in b['scores'].items()]+b['coords']
    links=tree(values[:26])+[(i+26,p+26 if p>=0 else -1,d)for i,p,d in tree(values[26:])]
    check(len(links)==35 and all(max(map(abs,d))<=127 for i,p,d in links),'tree')
    return names,values,links
def source(base,bank,compensate=True):
    h=pinned(base,BASE_PIN).splitlines()
    names,rows0,links=rows(bank)
    L=[h[0]]
    def put(s):L.append('  '+s)
    def op(n,x,t='i64'):put(f'{n}:{t} = {x}');return n
    def constant(n,x,t='i64'):return op(n,'const '+str(x),t)
    def ar(n,m,a,b,t='i64'):return op(n,f'int.{m}.checked({a},{b})',t)
    def choose(n,t,x,y):return op(n,f'select({t},{x},{y})')
    def cmp(n,rel,x,y):return op(n,f'compare.{rel}({x},{y})','bool')
    def store(n,j,x):
        a=constant(n+'idx',8*j,'usize');r=ar(n+'off','add','origin',a,'usize')
        q=op(n+'bits','int.cast('+x+') {"mode":"wrap"}','u64')
        put(f'_ = buffer.store.u64.le(dst,{r},{q})')
    L+=['fn project(code:i64,flags:i64,dst:mutbuf,origin:usize) -> (u32) effects(write,trap) entry(begin)',
         'block begin(*)']
    for n,v in [('z',0),('one',1),('two',2),('sign',512),('radix',1024)]:constant(n,v)
    def split(n,x,scale):
        top=ar(n+'q','div',x,scale);a=ar(n+'m','mul',top,scale)
        bot=ar(n,'sub',x,a)
        return top,bot
    code='code';xs=[];coords=[]
    for j in range(4):
        t='field'+str(j)
        code,word=split(t,code,'radix')
        store(t+'raw',j,word)
        above=cmp(t+'neg','ge',word,'sign')
        coords.append(choose(t+'signed',above,ar(t+'sx','sub',word,'radix'),word))
        if j<=1:
            hi=word
            for q in range(6):
                hi,bit=split(t+'x'+str(q),hi,'two');xs.append(bit)
    xs.append('one')
    def linear(n,d):
        basis=xs if len(d)==13 else coords
        seq=[]
        for j,v in enumerate(d):
            if v:
                a=n+'k'+str(j);w=constant(a+'w',v)
                seq.append(ar(a,'mul',w,basis[j]))
        if not seq:return 'z'
        y=seq[0]
        for j,r in enumerate(seq[1:]):y=ar(n+'sum'+str(j),'add',y,r)
        return y
    change={};flags='flags'
    for j,(s,t)in enumerate(EDITS):
        i,k=names.index(s),names.index(t)
        nm='delta'+str(i)
        flags,bit=split(nm+'flag',flags,'two')
        d=[b-a for a,b in zip(rows0[i],rows0[k])]
        change[i]=ar(nm,'mul',bit,linear(nm,d))
    prev={-1:'z'};new={-1:'z'}
    for i,p,d in links:
        nm='row'+str(i)
        r=linear(nm,d)
        prev[i]=ar(nm+'old','add',prev[p],r)
        if compensate and p in change:r=ar(nm+'rebased','sub',r,change[p])
        if i in change:r=ar(nm+'applied','add',r,change[i])
        new[i]=ar(nm+'new','add',new[p],r)
        store(nm+'base',4+i,prev[i]);store(nm+'edit',39+i,new[i])
    constant('complete',0,'u32');put('ret(complete)');L.append('end')
    def args(prefix):return ','.join(prefix+t for t in ['place','Bsum','Asum','Psum'])
    def decl(prefix):return ','.join(a+':i64'for a in args(prefix).split(','))
    for line in h[1:]:
        if line.startswith('block done'):break
        if line.startswith('block ')and not line.startswith('block entry'):
            line=line[:-1]+','+decl(line.split(' ')[1][0])+')'
        for marker,suffix in [('wi,in0,out0,k0','eone,k0,k0,k0'),('inputword,bitone,sumzero',args('w')),
          ('lth,rest,factor,packed',args('u')),('nri,nro,lk,packed',args('u')),
          ('newidx,fri,fro,nextk',args('f'))]:
            line=line.replace(marker+')',marker+','+suffix+')')
        if line.strip().startswith('contrib:'):
            ar('uplace','mul','lplace','two')
            p=constant('cap3',207)
            for k,val in [(2,219),(1,227),(0,232)]:
                t=cmp('flag'+str(k),'eq','lk','t'+str(k)+'index')
                p=choose('cap'+str(k),t,constant('aval'+str(k),val),p)
            cmp('Aactive','lt','t4aclip',p)
            rate=ar('scaledA','mul','t4aclip',constant('gain4',4))
            cmp('Pactive','lt',ar('diffA','sub',rate,'a0'),constant('pairbound',707))
            for key,fire in [('B','on'),('A','Aactive'),('P','Pactive')]:
                s=choose('enable'+key,fire,'lplace','zero')
                ar('u'+key+'sum','add','l'+key+'sum',s)
        if 'done(success)'in line:line=line.replace('done(success)','done(fa,fo,fBsum,fAsum,fPsum)')
        L.append(line)
    L.append('block done(da:readbuf,do:mutbuf,dB:i64,dA:i64,dP:i64)')
    constant('flagoff',3880,'usize');op('codeflags','buffer.load.u64.le(da,flagoff)','u64')
    op('edits','int.cast(codeflags) {"mode":"wrap"}')
    for i,n in enumerate('BAP'):
        constant('head'+n,672+i*592,'usize')
        op('status'+n,'call project(d'+n+',edits,do,head'+n+')','u32')
    put('ret(statusP)');L.append('end')
    return '\n'.join(L)+'\n'
def build(deps,raw,dst):
    sys.path.insert(0,str(Path(deps).resolve()))
    from hepta import hia_agent_assembly as asm,hia_program_native as hia
    p=asm.assemble_program(raw)
    machine=hia.emit_program_machine(p,foreign_buffer_exports=(('streamframe',4096),))
    dst=Path(dst).resolve()
    with tempfile.TemporaryDirectory(dir=dst.parent)as t:
        names=[Path(t)/(n+'.so')for n in 'ab']
        for f in names:hia.compile_program_machine(machine,program=p,output=f,linker='ld')
        blob=names[0].read_bytes()
        check(blob==names[1].read_bytes(),'relink')
        with dst.open('xb')as g:g.write(blob)
    return dict(elf=sha(blob),source=sha(raw.encode()),compiler=machine.implementation_sha256,
       core=p.sha256,object=machine.sha256,linker=subprocess.check_output(['ld','--version'],text=True).splitlines()[0],
       bank=BANK_PIN,base=BASE_PIN,source_bytes=len(raw),elf_bytes=len(blob))
