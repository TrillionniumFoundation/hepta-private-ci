"""Integer-only binary64 probability to Q16; source construction only."""
from pathlib import Path
import hashlib,json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent/'reference_sources'))
from source_builder import Function
Q,K=1<<24,1<<16
INPUT_BYTES,OUTPUT_BYTES,WORK_BYTES=80,128,64
IN_MAGIC=int.from_bytes(b'HGPQ16I0','little')
OUT_MAGIC=int.from_bytes(b'HGPQ16O0','little')
ONE_BITS,HALF_BITS=0x3ff0000000000000,0x3fe0000000000000

def either(f,a,b):return f.calc('bool.or',a,b,typ='bool')

def validate():
    f=Function('q16_validate',[('src','readbuf')],['bool'],effects=('read','trap'));e=f.env
    e=f.guard(f.cmp('eq',f.op('buffer.len',(e['src'],),'usize'),f.c(INPUT_BYTES,'usize')))
    word,depth,prefix,bits=[f.load(e['src'],i) for i in (32,40,48,56)]
    checks=[f.cmp('eq',f.load(e['src'],8*i),f.c(v)) for i,v in enumerate((IN_MAGIC,1,Q,K))]
    checks += [f.cmp('eq',f.load(e['src'],i),f.c(0)) for i in (64,72)]
    checks += [f.cmp('ge',word,f.c(Q//4)),f.cmp('le',word,f.c(3*Q//4)),
               f.cmp('le',depth,f.c(4)),f.cmp('le',bits,f.c(ONE_BITS))]
    f.env.update(depth=depth,prefix=prefix);e=f.guard(f.both(*checks))
    f.ret(f.cmp('lt',e['prefix'],f.calc('int.shl.checked',f.c(1),e['depth'])))
    f.block('bad',[]);f.ret(f.c(False,'bool'));return f

def entry():
    base=[('src','readbuf'),('out','mutbuf'),('work','mutbuf')]
    f=Function('f0',base,['u32']);e=f.env
    e=f.guard(f.both(*[f.cmp('eq',f.op('buffer.len',(e[n],),'usize'),f.c(z,'usize'))
        for n,z in [('src',80),('out',128),('work',64)]]))
    e=f.guard(f.call('q16_validate',(e['src'],),typ='bool'))
    word,depth,prefix,bits=[f.load(e['src'],i) for i in (32,40,48,56)]
    exponent=f.calc('int.shr.checked',bits,f.c(52))
    rp=base+[(n,'u64') for n in ('word','depth','prefix','bits','exponent')]
    f.branch(f.cmp('gt',exponent,f.c(1004)),'round',
        [e['src'],e['out'],e['work'],word,depth,prefix,bits,exponent],'unit_bad')
    e=f.block('round',rp)
    mantissa=f.add(f.calc('bit.and',e['bits'],f.c((1<<52)-1)),f.c(1<<52))
    shift=f.sub(f.c(1058),e['exponent'])
    quotient=f.calc('int.shr.checked',mantissa,shift)
    remainder=f.sub(mantissa,f.calc('int.shl.checked',quotient,shift))
    halfway=f.calc('int.shl.checked',f.c(1),f.sub(shift,f.c(1)))
    odd=f.cmp('ne',f.calc('bit.and',quotient,f.c(1)),f.c(0))
    up=f.choose(either(f,f.cmp('gt',remainder,halfway),f.both(f.cmp('eq',remainder,halfway),odd)),f.c(1),f.c(0))
    rounded=f.add(quotient,up)
    extra=[(n,'u64') for n in ('mantissa','shift','quotient','remainder','halfway','up','rounded')]
    f.branch(f.both(f.cmp('gt',rounded,f.c(0)),f.cmp('lt',rounded,f.c(2*K))),
        'publish',list(e.values())+[mantissa,shift,quotient,remainder,halfway,up,rounded],'unit_bad')
    e=f.block('publish',rp+extra)
    greater=f.cmp('gt',e['rounded'],f.c(K));equal=f.cmp('eq',e['rounded'],f.c(K))
    magnitude=f.sub(f.choose(greater,e['rounded'],f.c(K)),f.choose(greater,f.c(K),e['rounded']))
    sign=f.choose(equal,f.c(0),f.choose(greater,f.c(1),f.c(2)))
    exact_sign=f.choose(f.cmp('eq',e['bits'],f.c(HALF_BITS)),f.c(0),
        f.choose(f.cmp('gt',e['bits'],f.c(HALF_BITS)),f.c(1),f.c(2)))
    output=[f.c(OUT_MAGIC),f.c(1),f.c(Q),f.c(K),e['word'],e['depth'],e['prefix'],e['bits'],
        sign,magnitude,e['mantissa'],e['shift'],e['quotient'],e['remainder'],e['up'],f.c(0)]
    work=[e['exponent'],e['rounded'],e['halfway'],exact_sign,f.c(0),f.c(0),f.c(0),f.c(0)]
    for i,v in enumerate(output):f.store(e['out'],8*i,v)
    for i,v in enumerate(work):f.store(e['work'],8*i,v)
    f.ret(f.c(OUTPUT_BYTES,'u32'))
    f.block('bad',[]);f.ret(f.c(0xffffffff,'u32'))
    f.block('unit_bad',[]);f.ret(f.c(0xfffffffe,'u32'));return f

def graph_path_bound(functions):
    """Source operations plus terminators; no official runtime tick claim."""
    by_name={f.name:f for f in functions};memo={}
    def fn(name):
        if name in memo:return memo[name]
        labels={b['name']:b for b in by_name[name].blocks};active=set()
        def visit(label):
            if label in active:raise ValueError('cycle outside this acyclic profile')
            active.add(label);b=labels[label]
            own=len(b['ops'])+1+sum(fn(o['attrs']['function']) for o in b['ops'] if o['op']=='call')
            tails=[visit(t) for t,_ in b['term']['edges'] if t]
            active.remove(label);return own+max(tails,default=0)
        memo[name]=visit('entry');return memo[name]
    return {name:fn(name) for name in by_name}

if __name__=='__main__':
    root=Path(__file__).resolve().parent;functions=[entry(),validate()]
    raw=('hia-asm.v1 hepta.hia.program.v9 gaussian_probability_q16_r0\n'+''.join(f.finish() for f in functions)).encode()
    report={'schema':'hepta.gaussian-probability-q16.source-construction.r0','status':'source_constructed_only',
        'source':{'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()},
        'functions':[f.name for f in functions],'blocks':sum(len(f.blocks) for f in functions),
        'operations_including_terminators':sum(len(b['ops'])+1 for f in functions for b in f.blocks),
        'acyclic_graph_path_upper_bound':graph_path_bound(functions),'official_runtime_tick_claim':False,
        'authored_graphs':[{'name':f.name,'blocks':f.blocks} for f in functions],
        'official_parse':0,'compile':0,'VM':0,'native':0,'scientific_samples':0}
    for name,data in [('gaussian_probability_q16.hepta',raw),
                      ('SOURCE_CONSTRUCTION_R0.json',(json.dumps(report,indent=2,sort_keys=True)+'\n').encode())]:
        with (root/name).open('xb') as stream:stream.write(data)
    print(json.dumps({k:v for k,v in report.items() if k!='authored_graphs'},sort_keys=True))
