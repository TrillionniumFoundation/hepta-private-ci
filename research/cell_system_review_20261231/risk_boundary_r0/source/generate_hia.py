"""Spell bounded HIA source; no compiler, native execution or scientific data."""
from pathlib import Path
import hashlib
import json
from source_builder import Function

D5, Q, BASE, NMAX = 7372800, 1 << 24, 1 << 23, 16384
BIAS, NODES = 400000, 960
INPUT_BYTES, OUTPUT_BYTES, WORK_BYTES = 848, 144, 46144
IN_MAGIC = int.from_bytes(b'HD5RBR00','little')
OUT_MAGIC = int.from_bytes(b'HD5RBOUT','little')
HALF, ONE, FRAC = 0x3fe0000000000000, 0x3ff0000000000000, (1 << 52)-1
# 3840*(1+2^-38)/2^12 has an exact binary64 encoding.
THRESHOLD_MANTISSA = (1022 << 52) | ((15 << 49) + (15 << 11) - (1 << 52))

class G(Function):
    def either(self,*values):
        result=values[0]
        for value in values[1:]: result=self.calc('bool.or',result,value,typ='bool')
        return result
    def guard_to(self,condition,fail):
        saved=dict(self.env);label='guard_'+str(self.counter)
        self.branch(condition,label,list(saved.values()),fail)
        return self.block(label,[(k,self.types[v]) for k,v in saved.items()])
    def node_at(self,node,field=0):
        i=self.cast(self.sub(node,self.c(1)),'usize')
        index=self.add(self.mul(i,self.c(6,'usize'),'usize'),self.c(8+field,'usize'),'usize')
        return self.mul(index,self.c(8,'usize'),'usize')
    def zero_bad(self,typ='u64'):
        self.block('bad',[]);self.ret(self.c(False,'bool') if typ=='bool' else self.c(0,typ))

def exact_u64():
    f=G('sg_exact_u64',[('n','u64')],['u64']);e=f.env
    e=f.guard(f.both(f.cmp('gt',e['n'],f.c(0)),f.cmp('lt',e['n'],f.c(1<<47))))
    f.jump('loop',[e['n'],e['n'],f.c(0)])
    e=f.block('loop',[('n','u64'),('v','u64'),('k','u64')])
    f.branch(f.cmp('ge',e['v'],f.c(2)),'shift',list(e.values()),'pack',[e['n'],e['k']])
    e=f.block('shift',[('n','u64'),('v','u64'),('k','u64')])
    f.jump('loop',[e['n'],f.calc('int.shr.checked',e['v'],f.c(1)),f.add(e['k'],f.c(1))])
    e=f.block('pack',[('n','u64'),('k','u64')])
    mantissa=f.calc('int.shl.checked',e['n'],f.sub(f.c(52),e['k']))
    exponent=f.calc('int.shl.checked',f.add(e['k'],f.c(1023)),f.c(52))
    f.ret(f.calc('bit.or',exponent,f.calc('bit.and',mantissa,f.c(FRAC))))
    f.zero_bad();return f

def power_node():
    f=G('sg_power',[('work','mutbuf'),('leaf','u64'),('n','u64'),('row','u64')],['u64']);e=f.env
    e=f.guard(f.cmp('eq',f.op('buffer.len',(e['work'],),'usize'),f.c(WORK_BYTES,'usize')))
    e=f.guard(f.both(f.cmp('ge',e['leaf'],f.c(1)),f.cmp('le',e['leaf'],f.load(e['work'],0)),
                    f.cmp('ge',e['n'],f.c(1)),f.cmp('le',e['n'],f.c(NMAX)),f.cmp('lt',e['row'],f.c(32))))
    p=[('work','mutbuf'),('base','u64'),('acc','u64'),('k','u64'),('row','u64')]
    f.jump('loop',[e['work'],e['leaf'],f.c(0),e['n'],e['row']])
    e=f.block('loop',p)
    f.branch(f.cmp('gt',e['k'],f.c(0)),'bit',list(e.values()),'result',[e['acc']])
    e=f.block('bit',p)
    f.branch(f.cmp('ne',f.calc('bit.and',e['k'],f.c(1)),f.c(0)),'take',list(e.values()),'finish_bit',list(e.values()))
    e=f.block('take',p)
    f.branch(f.cmp('eq',e['acc'],f.c(0)),'first',list(e.values()),'combine',list(e.values()))
    e=f.block('first',p)
    f.jump('finish_bit',[e['work'],e['base'],e['base'],e['k'],e['row']])
    e=f.block('combine',p)
    value=f.call('sg_multiply',(e['work'],e['acc'],e['base'],e['row']))
    f.env.update(value=value);e=f.guard(f.cmp('ne',value,f.c(0)))
    f.jump('finish_bit',[e['work'],e['base'],e['value'],e['k'],e['row']])
    e=f.block('finish_bit',p)
    remaining=f.calc('int.shr.checked',e['k'],f.c(1))
    f.branch(f.cmp('gt',remaining,f.c(0)),'square',[e['work'],e['base'],e['acc'],remaining,e['row']],
             'result',[e['acc']])
    e=f.block('square',p)
    value=f.call('sg_multiply',(e['work'],e['base'],e['base'],e['row']))
    f.env.update(value=value);e=f.guard(f.cmp('ne',value,f.c(0)))
    f.jump('loop',[e['work'],e['value'],e['acc'],e['k'],e['row']])
    e=f.block('result',[('acc','u64')]);f.ret(e['acc'])
    f.zero_bad();return f

def validation():
    f=G('sg_validate',[('src','readbuf')],['bool']);e=f.env
    e=f.guard(f.cmp('eq',f.op('buffer.len',(e['src'],),'usize'),f.c(INPUT_BYTES,'usize')))
    a=f.load(e['src'],32);c=f.load(e['src'],40);d=f.load(e['src'],48);n=f.load(e['src'],64)
    ok=[f.cmp('eq',f.load(e['src'],8*i),f.c(v)) for i,v in enumerate((IN_MAGIC,2,D5,Q))]
    ok += [f.cmp('eq',f.load(e['src'],56),f.c(32)),f.cmp('eq',f.load(e['src'],72),f.c(0)),
           f.cmp('ge',a,f.c(Q//4)),
           f.cmp('le',a,f.c(3*Q//4)),f.cmp('ge',n,f.c(1)),f.cmp('le',n,f.c(NMAX))]
    f.env.update(a=a,c=c,d=d,n=n);e=f.guard(f.both(*ok))
    summation=f.add(e['a'],f.c(BASE))
    rounded=f.choose(f.cmp('lt',e['a'],f.c(BASE)),f.add(summation,f.c(1)),summation)
    midpoint=f.calc('int.div.checked',rounded,f.c(2))
    e=f.guard(f.cmp('eq',e['c'],midpoint))
    lower=f.cmp('le',e['c'],f.c(BASE))
    high=f.choose(lower,f.c(BASE),e['c']);low=f.choose(lower,e['c'],f.c(BASE))
    delta=f.calc('int.div.checked',f.sub(high,low),f.c(4))
    boundary=f.choose(lower,f.add(e['c'],delta),f.sub(e['c'],delta))
    e=f.guard(f.cmp('eq',e['d'],boundary))
    f.jump('loop',[e['src'],e['n'],f.c(0,'usize'),f.c(0),f.c(0),f.c(0),f.c(False,'bool')])
    params=[('src','readbuf'),('n','u64'),('i','usize'),('su','u64'),('sv','u64'),('sn','u64'),('different','bool')]
    e=f.block('loop',params)
    f.branch(f.cmp('lt',e['i'],f.c(32,'usize')),'row',list(e.values()),'finish',list(e.values()))
    e=f.block('row',params)
    at=f.add(f.c(80,'usize'),f.mul(e['i'],f.c(24,'usize'),'usize'),'usize')
    u=f.load(e['src'],at);v=f.load(e['src'],f.add(at,f.c(8,'usize'),'usize'))
    count=f.load(e['src'],f.add(at,f.c(16,'usize'),'usize'))
    f.env.update(u=u,v=v,count=count)
    e=f.guard(f.both(f.cmp('ge',u,f.c(1)),f.cmp('le',u,f.c(D5)),
                    f.cmp('ge',v,f.c(1)),f.cmp('le',v,f.c(D5)),f.cmp('le',count,f.c(NMAX))))
    different=f.either(e['different'],f.cmp('ne',e['u'],e['v']))
    f.jump('loop',[e['src'],e['n'],f.add(e['i'],f.c(1,'usize'),'usize'),f.add(e['su'],e['u']),
                   f.add(e['sv'],e['v']),f.add(e['sn'],e['count']),different])
    e=f.block('finish',params)
    f.ret(f.both(f.cmp('eq',e['su'],f.c(D5)),f.cmp('eq',e['sv'],f.c(D5)),
                 f.cmp('eq',e['sn'],e['n']),e['different']))
    f.zero_bad('bool');return f

def clear_work():
    f=G('sg_clear',[('work','mutbuf')],[]);e=f.env
    f.jump('loop',[e['work'],f.c(0,'usize')])
    e=f.block('loop',[('work','mutbuf'),('i','usize')])
    f.branch(f.cmp('lt',e['i'],f.c(WORK_BYTES//8,'usize')),'word',list(e.values()),'done',[])
    e=f.block('word',[('work','mutbuf'),('i','usize')])
    f.store(e['work'],f.mul(e['i'],f.c(8,'usize'),'usize'),f.c(0))
    f.jump('loop',[e['work'],f.add(e['i'],f.c(1,'usize'),'usize')])
    f.block('done',[]);f.ret();return f

def append_node():
    params=[('work','mutbuf'),('kind','u64'),('row','u64'),('left','u64'),('right','u64'),('m','u64'),('e','u64')]
    f=G('sg_append',params,['u64']);e=f.env
    e=f.guard(f.cmp('eq',f.op('buffer.len',(e['work'],),'usize'),f.c(WORK_BYTES,'usize')))
    count=f.load(e['work'],0);divs=f.load(e['work'],8);muls=f.load(e['work'],16)
    f.env.update(count=count,divs=divs,muls=muls)
    e=f.guard(f.both(f.cmp('lt',count,f.c(NODES)),f.cmp('le',divs,f.c(32)),f.cmp('le',muls,f.c(927))))
    ratio=f.cmp('eq',e['kind'],f.c(1));product=f.cmp('eq',e['kind'],f.c(2))
    ratio_args=f.both(ratio,f.cmp('lt',e['row'],f.c(32)),f.cmp('eq',e['left'],f.c(0)),f.cmp('eq',e['right'],f.c(0)))
    product_args=f.both(product,f.cmp('le',e['row'],f.c(32)),f.cmp('ge',e['left'],f.c(1)),
                        f.cmp('ge',e['right'],f.c(1)),f.cmp('le',e['left'],e['count']),f.cmp('le',e['right'],e['count']))
    f.env.update(ratio=ratio)
    e=f.guard(f.both(f.either(ratio_args,product_args),f.cmp('eq',e['count'],f.add(e['divs'],e['muls'])),
                    f.cmp('ge',e['m'],f.c(HALF)),f.cmp('lt',e['m'],f.c(ONE)),f.cmp('le',e['e'],f.c(2*BIAS))))
    nd=f.add(e['divs'],f.choose(e['ratio'],f.c(1),f.c(0)))
    nm=f.add(e['muls'],f.choose(e['ratio'],f.c(0),f.c(1)))
    f.env.update(nd=nd,nm=nm)
    e=f.guard(f.both(f.cmp('le',nd,f.c(32)),f.cmp('le',nm,f.c(927))))
    node=f.add(e['count'],f.c(1))
    for i,key in enumerate(('kind','row','left','right','m','e')):
        f.store(e['work'],f.node_at(node,i),e[key])
    f.store(e['work'],0,node);f.store(e['work'],8,e['nd']);f.store(e['work'],16,e['nm'])
    f.ret(node);f.zero_bad();return f

def ratio_node():
    params=[('work','mutbuf'),('row','u64'),('u','u64'),('v','u64'),('a','u64'),('c','u64')]
    f=G('sg_ratio',params,['u64']);e=f.env
    na=f.add(f.mul(f.sub(f.c(Q),e['a']),e['u']),f.mul(e['a'],e['v']))
    nc=f.add(f.mul(f.sub(f.c(Q),e['c']),e['u']),f.mul(e['c'],e['v']))
    fa=f.call('sg_exact_u64',(na,));fc=f.call('sg_exact_u64',(nc,))
    bits=f.call('gp_div_normal',(fa,fc))
    f.env.update(bits=bits)
    e=f.guard(f.both(f.cmp('ge',bits,f.c(1<<52)),f.cmp('lt',bits,f.c(0x7ff0000000000000))))
    mantissa=f.calc('bit.or',f.calc('bit.and',e['bits'],f.c(FRAC)),f.c(HALF))
    exponent=f.add(f.calc('int.shr.checked',e['bits'],f.c(52)),f.c(BIAS-1022))
    f.ret(f.call('sg_append',(e['work'],f.c(1),e['row'],f.c(0),f.c(0),mantissa,exponent)))
    f.zero_bad();return f

def multiply_node():
    params=[('work','mutbuf'),('left','u64'),('right','u64'),('row','u64')]
    f=G('sg_multiply',params,['u64']);e=f.env
    e=f.guard(f.cmp('eq',f.op('buffer.len',(e['work'],),'usize'),f.c(WORK_BYTES,'usize')))
    count=f.load(e['work'],0)
    e=f.guard(f.both(f.cmp('le',count,f.c(NODES)),f.cmp('ge',e['left'],f.c(1)),
                    f.cmp('ge',e['right'],f.c(1)),f.cmp('le',e['left'],count),f.cmp('le',e['right'],count)))
    lm=f.load(e['work'],f.node_at(e['left'],4));rm=f.load(e['work'],f.node_at(e['right'],4))
    le=f.load(e['work'],f.node_at(e['left'],5));re=f.load(e['work'],f.node_at(e['right'],5))
    f.env.update(lm=lm,rm=rm,le=le,re=re)
    e=f.guard(f.both(f.cmp('ge',lm,f.c(HALF)),f.cmp('lt',lm,f.c(ONE)),
                    f.cmp('ge',rm,f.c(HALF)),f.cmp('lt',rm,f.c(ONE)),
                    f.cmp('le',le,f.c(2*BIAS)),f.cmp('le',re,f.c(2*BIAS))))
    bits=f.call('mul64',(e['lm'],e['rm']))
    f.env.update(bits=bits)
    e=f.guard(f.both(f.cmp('ge',bits,f.c(0x3fd0000000000000)),f.cmp('le',bits,f.c(ONE))))
    me=f.cast(f.calc('int.shr.checked',e['bits'],f.c(52)),'i64')
    value=f.sub(f.add(f.add(f.cast(e['le'],'i64'),f.cast(e['re'],'i64'),'i64'),me,'i64'),f.c(BIAS+1022,'i64'),'i64')
    f.env.update(value=value)
    e=f.guard(f.both(f.cmp('ge',value,f.c(0,'i64')),f.cmp('le',value,f.c(2*BIAS,'i64'))))
    mantissa=f.calc('bit.or',f.calc('bit.and',e['bits'],f.c(FRAC)),f.c(HALF))
    exponent=f.cast(e['value'],'u64')
    f.ret(f.call('sg_append',(e['work'],f.c(2),e['row'],e['left'],e['right'],mantissa,exponent)))
    f.zero_bad();return f

def publication():
    p=[('src','readbuf'),('out','mutbuf'),('work','mutbuf'),('index','u64')]
    f=G('sg_publish',p,['u32']);e=f.env
    count=f.load(e['work'],0);center=f.load(e['src'],40)
    no=f.both(f.cmp('eq',center,f.c(BASE)),f.cmp('eq',e['index'],f.c(0)),f.cmp('eq',count,f.c(0)),
              f.cmp('eq',f.load(e['work'],8),f.c(0)),f.cmp('eq',f.load(e['work'],16),f.c(0)))
    yes=f.both(f.cmp('ne',center,f.c(BASE)),f.cmp('ge',e['index'],f.c(1)),
               f.cmp('eq',e['index'],count),f.cmp('le',count,f.c(NODES)))
    e=f.guard(f.either(no,yes))
    f.branch(f.cmp('eq',e['index'],f.c(0)),'no_update',list(e.values()),'value',list(e.values()))
    e=f.block('no_update',p)
    f.jump('emit',[e['src'],e['out'],e['work'],e['index'],f.c(HALF),f.c(BIAS+1),f.c(False,'bool')])
    e=f.block('value',p)
    m=f.load(e['work'],f.node_at(e['index'],4));ex=f.load(e['work'],f.node_at(e['index'],5))
    f.env.update(m=m,ex=ex)
    e=f.guard(f.both(f.cmp('ge',m,f.c(HALF)),f.cmp('lt',m,f.c(ONE)),f.cmp('le',ex,f.c(2*BIAS))))
    f.jump('emit',[e['src'],e['out'],e['work'],e['index'],e['m'],e['ex'],f.c(True,'bool')])
    e=f.block('emit',p+[('m','u64'),('ex','u64'),('update','bool')])
    threshold=f.either(f.cmp('gt',e['ex'],f.c(BIAS+12)),
                       f.both(f.cmp('eq',e['ex'],f.c(BIAS+12)),f.cmp('ge',e['m'],f.c(THRESHOLD_MANTISSA))))
    accepted=f.choose(f.both(e['update'],threshold),f.c(1),f.c(0))
    no_update=f.choose(e['update'],f.c(0),f.c(1))
    n=f.load(e['src'],64);a=f.load(e['src'],32);c=f.load(e['src'],40);d=f.load(e['src'],48)
    divs=f.load(e['work'],8);muls=f.load(e['work'],16)
    f.store(e['work'],24,e['index']);f.store(e['work'],32,n);f.store(e['work'],40,no_update)
    values=[f.c(OUT_MAGIC),f.c(2),f.c(Q),n,a,c,d,accepted,no_update,e['m'],e['ex'],divs,muls,e['index'],f.c(3840),f.c(1<<38),f.c(0),f.c(0)]
    for i,value in enumerate(values):f.store(e['out'],8*i,value)
    f.ret(f.c(OUTPUT_BYTES,'u32'))
    f.block('bad',[]);f.ret(f.c(0xfffffffe,'u32'));return f

def entry():
    p=[('src','readbuf'),('out','mutbuf'),('work','mutbuf')]
    f=G('f0',p,['u32']);e=f.env
    valid=[f.cmp('eq',f.op('buffer.len',(e[name],),'usize'),f.c(size,'usize'))
           for name,size in (('src',INPUT_BYTES),('out',OUTPUT_BYTES),('work',WORK_BYTES))]
    e=f.guard(f.both(*valid));e=f.guard(f.call('sg_validate',(e['src'],),typ='bool'))
    f.op('call',(e['work'],),function='sg_clear')
    f.branch(f.cmp('eq',f.load(e['src'],40),f.c(BASE)),'no_update',list(e.values()),'start',list(e.values()))
    e=f.block('no_update',p)
    f.ret(f.call('sg_publish',(e['src'],e['out'],e['work'],f.c(0)),typ='u32'))
    e=f.block('start',p)
    lp=p+[('i','usize'),('acc','u64')]
    f.jump('loop',[e['src'],e['out'],e['work'],f.c(0,'usize'),f.c(0)])
    e=f.block('loop',lp)
    f.branch(f.cmp('lt',e['i'],f.c(32,'usize')),'row',list(e.values()),'finish',list(e.values()))
    e=f.block('row',lp)
    at=f.add(f.c(80,'usize'),f.mul(e['i'],f.c(24,'usize'),'usize'),'usize')
    u=f.load(e['src'],at);v=f.load(e['src'],f.add(at,f.c(8,'usize'),'usize'))
    count=f.load(e['src'],f.add(at,f.c(16,'usize'),'usize'))
    f.branch(f.cmp('eq',count,f.c(0)),'advance',list(e.values()),'term',list(e.values())+[u,v,count])
    e=f.block('term',lp+[('u','u64'),('v','u64'),('n','u64')])
    leaf=f.call('sg_ratio',(e['work'],f.cast(e['i'],'u64'),e['u'],e['v'],f.load(e['src'],32),f.load(e['src'],48)))
    f.env.update(leaf=leaf);e=f.guard_to(f.cmp('ne',leaf,f.c(0)),'arithmetic_bad')
    value=f.call('sg_power',(e['work'],e['leaf'],e['n'],f.cast(e['i'],'u64')))
    f.env.update(value=value);e=f.guard_to(f.cmp('ne',value,f.c(0)),'arithmetic_bad')
    common=[e[k] for k,_ in lp]
    f.branch(f.cmp('eq',e['acc'],f.c(0)),'advance',common[:-1]+[e['value']],'combine',common+[e['value']])
    e=f.block('combine',lp+[('value','u64')])
    value=f.call('sg_multiply',(e['work'],e['acc'],e['value'],f.c(32)))
    f.env.update(new_acc=value);e=f.guard_to(f.cmp('ne',value,f.c(0)),'arithmetic_bad')
    f.jump('advance',[e['src'],e['out'],e['work'],e['i'],e['new_acc']])
    e=f.block('advance',lp)
    f.jump('loop',[e['src'],e['out'],e['work'],f.add(e['i'],f.c(1,'usize'),'usize'),e['acc']])
    e=f.block('finish',lp)
    f.ret(f.call('sg_publish',(e['src'],e['out'],e['work'],e['acc']),typ='u32'))
    f.block('bad',[]);f.ret(f.c(0xffffffff,'u32'))
    f.block('arithmetic_bad',[]);f.ret(f.c(0xfffffffe,'u32'));return f

def materialize():
    import re
    root=Path(__file__).resolve().parent
    identity=json.loads((root/'REUSED_SOURCE_R0.json').read_text())
    fragment=(root/'arithmetic_source.hepta.fragment').read_text()
    pieces={m.group(1):m.group(0) for m in re.finditer(r'^fn ([^ (]+).*?^end\n',fragment,re.M|re.S)}
    if set(pieces)!={r['name'] for r in identity['functions']}:
        raise ValueError('reused arithmetic function inventory')
    for row in identity['functions']:
        raw=pieces[row['name']].encode()
        if len(raw)!=row['bytes'] or hashlib.sha256(raw).hexdigest()!=row['sha256']:
            raise ValueError('reused arithmetic changed')
    functions=[entry(),validation(),clear_work(),exact_u64(),append_node(),ratio_node(),
               multiply_node(),power_node(),publication()]
    text='hia-asm.v1 hepta.hia.program.v9 hazard_risk_boundary_r0\n'+''.join(f.finish() for f in functions)+fragment
    names=re.findall(r'^fn ([^ (]+)',text,re.M)
    calls=re.findall(r'"function":"([^"]+)"',text)
    if len(names)!=len(set(names)) or not set(calls)<=set(names):
        raise ValueError('closed function inventory')
    raw=text.encode()
    result={'schema':'hepta.hazard-risk-boundary.source-construction.r0','status':'constructed_not_assembled_or_executed',
            'source':{'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()},
            'functions':names,'blocks':len(re.findall(r'^block ',text,re.M)),
            'operations_including_terminators':sum(bool(re.match(r'^  (?:[^ ]+ = |jump |branch |ret\()',line)) for line in text.splitlines()),
            'authored_graphs':[{'name':f.name,'blocks':f.blocks} for f in functions],
            'reused_arithmetic':identity,'input_bytes':INPUT_BYTES,'output_bytes':OUTPUT_BYTES,'work_bytes':WORK_BYTES,
            'trace_capacity':NODES,'divisions_upper_bound':32,'multiplications_upper_bound':927,
            'threshold_mantissa_bits':THRESHOLD_MANTISSA,'threshold_biased_exponent':BIAS+12,
            'compiler_calls':0,'native_calls':0,'scientific_samples':0}
    with (root/'hazard_risk_boundary.hepta').open('xb') as f:f.write(raw)
    with (root/'SOURCE_CONSTRUCTION_R0.json').open('x') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('authored_graphs','reused_arithmetic')},sort_keys=True))

if __name__=='__main__':materialize()
