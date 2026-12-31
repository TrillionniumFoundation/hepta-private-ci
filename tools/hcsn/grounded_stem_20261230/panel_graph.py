"""Lower one full numeric transition into an HIA V9 graph, independent of the rule text."""
import json
from hashlib import sha256

def require(ok,name):
    if not ok:raise ValueError(name)

def graph(w):
    n,e,o,r=w.state_width,w.event_width,w.output_width,w.rule_count
    require((n,e,o,r)==(8,15,8,14),'specializer cap')
    def typed(name,t='i64'):return dict(name=name,type=t)
    def build(prefix):
        ops=[]
        cache={}
        def emit(op,*args,**attrs):
            key=prefix+str(len(ops))
            t='bool' if op.startswith(('bool.','compare.')) else 'i64'
            ops.append(dict(op=op,args=list(args),attrs=attrs,out=[typed(key,t)]))
            return key
        def k(value):
            if value not in cache:cache[value]=emit('const',value=value)
            return cache[value]
        return ops,emit,k
    names=['s'+str(i) for i in range(n)]+['event']
    args=list(map(typed,names))
    entry,g,h=build('g')
    good=None
    for j,v in enumerate(names):
        t=g('bool.and',g('compare.ge',v,h(0)),g('compare.ge',h(1 if j<n else e-1),v))
        good=t if good is None else g('bool.and',good,t)
    vs=['x'+str(i) for i in range(n+1)]
    first=dict(id='entry',params=args,ops=entry,term={'op':'branch','cond':good,
         'then':dict(target='work',args=names),'else':dict(target='bad',args=[])})
    ops,f,k=build('v')
    add=lambda a,b:f('int.add.checked',a,b)
    sub=lambda a,b:f('int.sub.checked',a,b)
    bit=lambda cond:f('select',cond,k(1),k(0))
    positive=lambda a:bit(f('compare.ge',a,k(1)))
    def threshold(bias,coef,values):
        for a,b in zip(coef,values,strict=True):
            require(a in (-1,0,1),'ternary')
            if a:bias=add(bias,b) if a==1 else sub(bias,b)
        return positive(bias)
    xx=vs[:n]+[bit(f('compare.eq',vs[-1],k(i))) for i in range(e)]
    guards=[]
    active=[]
    count=k(0)
    for i in range(r):
        row=w.guard_weights[i*(n+e):(i+1)*(n+e)]
        guard=threshold(k(w.guard_bias[i]),row,xx)
        guards.append(guard)
        active.append(positive(sub(guard,count)))
        count=add(count,guard)
    out=[]
    for i in range(n+o):
        data=w.update_weights if i<n else w.output_weights
        j=i if i<n else i-n
        out.append(threshold(vs[i] if i<n else k(0),data[j*r:(j+1)*r],active))
    def packed(bits):
        value=bits[-1]
        for digit in reversed(bits[:-1]):
            value=add(add(value,value),digit)
        return value
    values=[packed(v) for v in (out[:n],out[n:],guards,active)]
    last=dict(id='work',params=list(map(typed,vs)),ops=ops,term=dict(op='ret',values=values))
    bad=dict(id='bad',params=[],ops=[],term=dict(op='trap',code='bounds'))
    fn=dict(name='step',params=args,returns=['i64']*len(values),entry='entry',
            effects=['trap'],blocks=[first,last,bad])
    obj=dict(schema='hepta.hia.program.v9',module='reg',exports=['step'],functions=[fn])
    return json.dumps(obj,sort_keys=True,separators=(',',':')).encode()

def execute(vm,model):
    raw=graph(model)
    p=vm.verify_program(raw)
    require(p.canonical_bytes==raw and p.sha256==sha256(raw).hexdigest(),'graph')
    stats=dict(program=p.sha256,bytes=len(raw),calls=0,steps=0,bounds=0,peak=0)
    def step(x,invalid=False):
        try: result=vm.execute_program(p,'step',list(x),max_steps=1024)
        except Exception as ex:
            require(invalid and getattr(ex,'code',None)=='bounds','unexpected '+str(ex)[:90])
            stats['bounds']+=1
            return
        require(not invalid and result['program_sha256']==p.sha256 and result['word_bits']==64
                and result['status']=='returned','return')
        stats['calls']+=1
        stats['steps']+=result['steps']
        stats['peak']=max(stats['peak'],result['steps'])
        return tuple(result['values'])
    return step,stats
