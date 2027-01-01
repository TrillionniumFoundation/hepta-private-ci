"""Construct the fixed D5 Q16 action HIA graph; no compiler or native calls."""
from pathlib import Path
import hashlib,json,re,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from source_builder import Function
D,Q,K=7372800,1<<24,1<<16
IN_MAGIC=int.from_bytes(b'HD5ACR00','little')
OUT_MAGIC=int.from_bytes(b'HD5ACOUT','little')
INPUT_BYTES,OUTPUT_BYTES,WORK_BYTES=576,128,64

def either(f,*conditions):
    result=conditions[0]
    for c in conditions[1:]:result=f.calc('bool.or',result,c,typ='bool')
    return result

def validate():
    f=Function('act_validate',[('src','readbuf')],['bool']);e=f.env
    e=f.guard(f.cmp('eq',f.op('buffer.len',(e['src'],),'usize'),f.c(INPUT_BYTES,'usize')))
    a=f.load(e['src'],32);t=f.load(e['src'],40);h=f.load(e['src'],48)
    f.env.update(a=a,t=t,h=h)
    ok=[f.cmp('eq',f.load(e['src'],8*i),f.c(v)) for i,v in enumerate((IN_MAGIC,1,D,Q))]
    ok += [f.cmp('eq',f.load(e['src'],56),f.c(32)),f.cmp('ge',a,f.c(Q//4)),
           f.cmp('le',a,f.c(3*Q//4)),f.cmp('le',t,f.c(4))]
    e=f.guard(f.both(*ok))
    e=f.guard(f.cmp('lt',e['h'],f.calc('int.shl.checked',f.c(1),e['t'])))
    p=[('src','readbuf'),('i','usize'),('su','u64'),('sv','u64'),('different','bool')]
    f.jump('loop',[e['src'],f.c(0,'usize'),f.c(0),f.c(0),f.c(False,'bool')])
    e=f.block('loop',p)
    f.branch(f.cmp('lt',e['i'],f.c(32,'usize')),'row',list(e.values()),'done',list(e.values()))
    e=f.block('row',p)
    at=f.add(f.c(64,'usize'),f.mul(e['i'],f.c(16,'usize'),'usize'),'usize')
    u=f.load(e['src'],at);v=f.load(e['src'],f.add(at,f.c(8,'usize'),'usize'))
    f.env.update(u=u,v=v)
    e=f.guard(f.both(f.cmp('ge',u,f.c(1)),f.cmp('le',u,f.c(D)),
                    f.cmp('ge',v,f.c(1)),f.cmp('le',v,f.c(D))))
    f.jump('loop',[e['src'],f.add(e['i'],f.c(1,'usize'),'usize'),f.add(e['su'],e['u']),
                   f.add(e['sv'],e['v']),either(f,e['different'],f.cmp('ne',e['u'],e['v']))])
    e=f.block('done',p)
    f.ret(f.both(f.cmp('eq',e['su'],f.c(D)),f.cmp('eq',e['sv'],f.c(D)),e['different']))
    f.block('bad',[]);f.ret(f.c(False,'bool'));return f

def entry():
    p=[('src','readbuf'),('out','mutbuf'),('work','mutbuf')]
    f=Function('f0',p,['u32']);e=f.env
    e=f.guard(f.both(*[f.cmp('eq',f.op('buffer.len',(e[n],),'usize'),f.c(z,'usize'))
        for n,z in [('src',INPUT_BYTES),('out',OUTPUT_BYTES),('work',WORK_BYTES)]]))
    e=f.guard(f.call('act_validate',(e['src'],),typ='bool'))
    a=f.load(e['src'],32);t=f.load(e['src'],40);h=f.load(e['src'],48)
    lp=p+[('a','u64'),('t','u64'),('h','u64'),('i','usize'),('total','u64'),('plus','u64'),('matched','u64')]
    f.jump('loop',[e['src'],e['out'],e['work'],a,t,h,f.c(0,'usize'),f.c(0),f.c(0),f.c(0)])
    e=f.block('loop',lp)
    f.branch(f.cmp('lt',e['i'],f.c(32,'usize')),'row',list(e.values()),'round',list(e.values()))
    e=f.block('row',lp)
    index=f.cast(e['i'],'u64')
    prefix=f.calc('int.shr.checked',index,f.sub(f.c(5),e['t']))
    f.branch(f.cmp('eq',prefix,e['h']),'take',list(e.values()),'advance',list(e.values()))
    e=f.block('take',lp)
    at=f.add(f.c(64,'usize'),f.mul(e['i'],f.c(16,'usize'),'usize'),'usize')
    u=f.load(e['src'],at);v=f.load(e['src'],f.add(at,f.c(8,'usize'),'usize'))
    mass=f.add(f.mul(f.sub(f.c(Q),e['a']),u),f.mul(e['a'],v))
    bit=f.calc('bit.and',f.calc('int.shr.checked',f.cast(e['i'],'u64'),f.sub(f.c(4),e['t'])),f.c(1))
    positive=f.choose(f.cmp('ne',bit,f.c(0)),mass,f.c(0))
    f.jump('advance',[e[k] for k,_ in lp[:-3]]+[f.add(e['total'],mass),f.add(e['plus'],positive),f.add(e['matched'],f.c(1))])
    e=f.block('advance',lp)
    f.jump('loop',[e[k] for k,_ in lp[:6]]+[f.add(e['i'],f.c(1,'usize'),'usize'),e['total'],e['plus'],e['matched']])
    e=f.block('round',lp)
    twice=f.mul(e['plus'],f.c(2));greater=f.cmp('gt',twice,e['total']);equal=f.cmp('eq',twice,e['total'])
    high=f.choose(greater,twice,e['total']);low=f.choose(greater,e['total'],twice)
    absolute=f.sub(high,low);sign=f.choose(equal,f.c(0),f.choose(greater,f.c(1),f.c(2)))
    numerator=f.mul(absolute,f.c(K));quotient=f.calc('int.div.checked',numerator,e['total'])
    remainder=f.sub(numerator,f.mul(quotient,e['total']));double=f.mul(remainder,f.c(2))
    up=either(f,f.cmp('gt',double,e['total']),f.both(f.cmp('eq',double,e['total']),
              f.cmp('ne',f.calc('bit.and',quotient,f.c(1)),f.c(0))))
    upword=f.choose(up,f.c(1),f.c(0));magnitude=f.add(quotient,upword)
    extras=[('absolute','u64'),('sign','u64'),('numerator','u64'),('quotient','u64'),
            ('remainder','u64'),('double','u64'),('up','u64'),('magnitude','u64')]
    f.branch(f.cmp('lt',magnitude,f.c(K)),'publish',list(e.values())+
             [absolute,sign,numerator,quotient,remainder,double,upword,magnitude],'unit_bad',[])
    e=f.block('publish',lp+extras)
    sign=f.choose(f.cmp('eq',e['magnitude'],f.c(0)),f.c(0),e['sign'])
    values=[f.c(OUT_MAGIC),f.c(1),f.c(Q),f.c(K),e['a'],e['t'],e['h'],e['total'],e['plus'],
            sign,e['magnitude'],e['absolute'],e['quotient'],e['remainder'],e['up'],f.c(0)]
    for i,v in enumerate(values):f.store(e['out'],8*i,v)
    values=[f.c(D),f.c(D),e['matched'],e['numerator'],e['double'],e['sign'],f.c(0),f.c(0)]
    for i,v in enumerate(values):f.store(e['work'],8*i,v)
    f.ret(f.c(OUTPUT_BYTES,'u32'))
    f.block('bad',[]);f.ret(f.c(0xffffffff,'u32'))
    f.block('unit_bad',[]);f.ret(f.c(0xfffffffe,'u32'));return f

if __name__=='__main__':
    root=Path(__file__).resolve().parent;functions=[entry(),validate()]
    text='hia-asm.v1 hepta.hia.program.v9 hazard_q16_action_r0\n'+''.join(f.finish() for f in functions)
    raw=text.encode()
    result={'schema':'hepta.hazard-q16-action.source-construction.r0','status':'constructed_not_assembled_or_executed',
            'source':{'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()},
            'functions':[f.name for f in functions],'blocks':sum(len(f.blocks) for f in functions),
            'operations_including_terminators':sum(len(b['ops'])+1 for f in functions for b in f.blocks),
            'authored_graphs':[{'name':f.name,'blocks':f.blocks} for f in functions],
            'input_bytes':INPUT_BYTES,'output_bytes':OUTPUT_BYTES,'work_bytes':WORK_BYTES,
            'compiler_calls':0,'native_calls':0,'scientific_samples':0}
    for name,data in [('hazard_q16_action.hepta',raw),('SOURCE_CONSTRUCTION_R0.json',(json.dumps(result,indent=2,sort_keys=True)+'\n').encode())]:
        with (root/name).open('xb') as out:out.write(data)
    print(json.dumps({k:v for k,v in result.items() if k!='authored_graphs'},sort_keys=True))
