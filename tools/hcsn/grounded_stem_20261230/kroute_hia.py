"""One V9 scalar program. Inputs are a trusted address and all 29 received symbols."""
from hashlib import sha256
from pathlib import Path
import itertools
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import hia_draft as d
from meta_source import SourceSet,need

HERE=Path(__file__).resolve().parent
LIMIT=700


def graph():
    def node(label,inputs,b,ok,dest,args):
        return dict(id=label,params=list(map(d._typed,inputs)),ops=b.ops,term={
            'op':'branch','cond':ok,'then':dict(target=dest,args=args),
            'else':dict(target='bad',args=[])})
    names=['address']+['d'+str(i) for i in range(29)]
    b=d._Builder('e')
    yes=b.all(b.emit('compare.ge','address',b.k(1)),b.emit('compare.ge',b.k(1017),'address'),
              *[b.range_ok(n,10) for n in names[1:]])
    entry=node('entry',names,b,yes,'inspect',names)

    xs=['x'+str(i) for i in range(29)]
    b=d._Builder('s')
    k=b.k
    add=b.add
    mul=lambda x,y:b.emit('int.mul.checked',x,y)
    sub=lambda x,y:b.emit('int.sub.checked',x,y)
    mod=lambda x:b.emit('int.rem.checked',x,k(11))
    eq=b.eq
    z=k(0)
    # Four independent sums fit in radix 11**3 without carrying into the next lane.
    R=1331
    t=k(11*(1+R+R**2+R**3))
    for i,name in enumerate(xs[:24],1):
        y,x=divmod(i,11)
        factor=1+x*R+y*R**2+((x*x+y*y)%11)*R**3
        t=add(t,mul(name,k(factor)))
    for j,x in enumerate(xs[24:28]):
        t=sub(t,x if j==0 else mul(x,k(R**j)))
    moments=[mod(t)]
    for _ in range(3):
        t=b.emit('int.div.checked',t,k(R))
        moments.append(mod(t))
    a,u,v,w=moments
    e=mod(sub(add(add(xs[25],xs[26]),k(11)),xs[28]))
    square=mul(a,a)
    fourth=mul(square,square)
    inverse=mul(mul(fourth,fourth),a)
    col=mod(mul(u,inverse))
    row=mod(mul(v,inverse))
    j=add(col,mul(k(11),row))
    finite=b.all(eq(e,z),b.emit('compare.ge',k(24),j),
                 eq(mod(mul(w,a)),mod(add(mul(u,u),mul(v,v)))))
    az,uz,vz,wz,ez=[eq(x,z) for x in (a,u,v,w,e)]
    tail=b.all(uz,vz,b.either(wz,ez))
    axes=b.all(wz,b.either(uz,vz),eq(add(add(u,v),e),k(11)))
    good=b.either(b.all(az,b.either(tail,axes)),b.all(b.emit('bool.not',az),finite))
    end=b.mux(uz,b.mux(vz,b.mux(wz,b.mux(ez,z,k(29)),k(28)),k(27)),k(26))
    delta=b.mux(uz,b.mux(vz,b.mux(wz,e,w),v),u)
    special=eq(j,z)
    pos=b.mux(az,end,b.mux(special,k(25),j))
    correction=b.mux(az,delta,b.mux(special,a,sub(k(11),a)))
    inspect=node('inspect',['wanted',*xs],b,good,'read',['wanted',pos,correction,*xs[:24]])

    b=d._Builder('r')
    k=b.k
    z=k(0)
    one=k(1)
    add=b.add
    select=b.mux
    mul=lambda x,y:b.emit('int.mul.checked',x,y)
    sub=lambda x,y:b.emit('int.sub.checked',x,y)
    div=lambda x,y:b.emit('int.div.checked',x,y)
    mod=lambda x,y:b.emit('int.rem.checked',x,y)
    data=['p'+str(i) for i in range(24)]
    offset=add(k(2),select(b.emit('compare.ge',k(24),'pos'),'pos',z))
    group=div(offset,k(3))
    slot=mod(offset,k(3))
    factor=select(b.eq(slot,z),one,select(b.eq(slot,one),k(11),k(121)))
    values=[]
    hits=[]
    chosen=z
    for t in range(8):
        x,y,w=data[3*t:3*t+3]
        word=add(add(x,mul(y,k(11))),mul(w,k(121)))
        flag=b.eq(group,k(t+1))
        chosen=select(flag,word,chosen)
        hits.append(flag)
        values.append(word)
    digit=mod(div(chosen,factor),k(11))
    carry=b.emit('compare.ge',add(digit,'addend'),k(11))
    shift=mul(factor,select(carry,sub('addend',k(11)),'addend'))
    words=[select(flag,add(v,shift),v) for flag,v in zip(hits,values)]
    flags=[b.eq('expect',words[0])]
    for word in words[1:]:
        flags.append(b.either(b.range_ok(word,1017),b.eq(word,k(1023))))
    read=node('read',['expect','pos','addend',*data],b,b.all(*flags),
              'done',['pos','addend',*words[1:]])
    ys=['result'+str(i) for i in range(9)]
    done=dict(id='done',params=list(map(d._typed,ys)),ops=[],term=dict(op='ret',values=ys))
    bad=dict(id='bad',params=[],ops=[],term=dict(op='trap',code='bounds'))
    fn=dict(name='repair',params=list(map(d._typed,names)),returns=['i64']*9,
            effects=['trap'],entry='entry',blocks=[entry,inspect,read,done,bad])
    return dict(schema='hepta.hia.program.v9',module='kroute',exports=['repair'],functions=[fn])


def wire(address,edges):
    symbols=[(v//p)%11 for v in [address,*edges] for p in (1,11,121)]
    a=b=c=q=0
    for i,s in enumerate(symbols,1):
        y,x=divmod(i,11)
        a+=s
        b+=s*x
        c+=s*y
        q+=s*(x*x+y*y)
    return [*symbols,a%11,b%11,c%11,q%11,(b+c)%11]


def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(',',':')).encode('ascii')


def records(full):
    address=541
    edges=[0,11,121,1017,1023,22,540]
    base=wire(address,edges)
    yield 'clean',[address,*base],[0,0,*edges]
    for i in range(29):
        for a in range(1,11):
            w=base.copy()
            w[i]=(w[i]+a)%11
            yield 'single',[address,*w],[i+1,11-a,*edges]
    pairs=list(itertools.combinations(range(29),2))
    order=range(40600) if full else ((3911*t+17)%40600 for t in range(200))
    for index in order:
        pair,s=divmod(index,100)
        i,j=pairs[pair]
        a,b=divmod(s,10)
        w=base.copy()
        w[i]=(w[i]+a+1)%11
        w[j]=(w[j]+b+1)%11
        yield 'double',[address,*w],None


def controls():
    zero=[0]*7
    z=wire(1,zero)
    yield 'zero',[1,*z],[0,0,*zero]
    for i in [0,10,21,24,25,26,27,28]:
        x=z.copy()
        x[i]=(x[i]-1)%11
        yield 'zero_repair',[1,*x],[i+1,1,*zero]
    for addr in (0,2,1018):
        yield 'address',[addr,*z],None
    for index in (0,23,24,27,28):
        for v in (-1,11):
            x=z.copy()
            x[index]=v
            yield 'invalid_digit',[1,*x],None
    for v in range(1018,1023):
        yield 'invalid_edge',[1,*wire(1,[v]+zero[1:])],None
    z[3:6]=[1,9,1]
    yield 'three_error_limit',[1,*z],[28,2,221,*zero[1:]]


def run(root,full):
    golden=json.loads((HERE/'kroute_hia_goldens.json').read_bytes())
    source=SourceSet(root)
    vm=source.bind()
    from hepta.hia_program_runtime import HIAProgramTrap
    g=graph()
    raw=canonical(g)
    p=vm.verify_program(raw)
    need(p.canonical_bytes==raw and p.sha256==sha256(raw).hexdigest(),'graph')
    blocks={b['id']:len(b['ops']) for b in g['functions'][0]['blocks']}
    report=dict(schema='kroute.hia.v1',program=p.sha256,graph_bytes=len(raw),ops=blocks,
                limit=LIMIT,manifest=sha256((source.root/'hia-vm-sources.sha256').read_bytes()).hexdigest())
    for key in ('program','graph_bytes','ops','limit','manifest'):
        need(report[key]==golden[key],'pinned '+key+' received '+str(report[key]))
    def check(cases,key):
        summary=dict(calls=0,returned=0,traps=0,ticks=0,by={},histogram={})
        digest=sha256()
        for label,args,expect in cases:
            try:
                r=vm.execute_program(p,'repair',args,max_steps=LIMIT)
                need(r['status']=='returned' and expect is not None and r['values']==expect,'wrong result')
                got=r['values']
                summary['returned']+=1
            except HIAProgramTrap as exc:
                r=exc.report
                need(r['status']=='trapped' and exc.code=='bounds' and expect is None,'wrong trap')
                got=None
                summary['traps']+=1
            need(r['program_sha256']==p.sha256 and r['word_bits']==64 and
                 r['claims']['finite_core_execution'] is True and r['function']=='repair','identity')
            early=label=='invalid_digit' or (label=='address' and args[0]!=2)
            cost=126 if early else (282 if label=='double' else 420)
            need(r['steps']==cost,'steps '+label+' received '+str(r['steps']))
            stamp=str(r['steps'])
            summary['histogram'][stamp]=summary['histogram'].get(stamp,0)+1
            summary['by'][label]=summary['by'].get(label,0)+1
            summary['ticks']+=r['steps']
            summary['calls']+=1
            digest.update(canonical([args,got])+b'\n')
        summary['digest']=digest.hexdigest()
        need(summary==golden[key],'reference mismatch '+key)
        report[key]=summary
    check(records(full),'full' if full else 'pilot')
    check(controls(),'controls')
    report['loaded']=len(source.check())
    return report


if __name__=='__main__':
    if sys.argv[1:]==['--emit']:
        sys.stdout.buffer.write(canonical(graph()))
        sys.exit(0)
    need(len(sys.argv) in (2,3) and (len(sys.argv)==2 or sys.argv[2]=='--full'),'VM_ROOT [--full]')
    print(json.dumps(run(Path(sys.argv[1]),len(sys.argv)==3),sort_keys=True))
