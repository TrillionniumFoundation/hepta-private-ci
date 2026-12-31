"""Single-coefficient writable HIA selectors and independent candidate trajectory check."""
from pathlib import Path
from collections import Counter
import json,itertools,sys,tempfile,subprocess
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from guard_replay import read,prepare,need,sha,validate,INPUT,G6
from guard_cert import Gate,FULL
PINS={'typed_kernel.py':'e3cd1e9ee0362dbaa6a9b56daac4ac6302d4183bb317978b9a660046c715ab03',
      'typed_host.cjs':'69024a3e42ab25e3830bb54d9ea47b277e8602722ef28b94da91285101b588c2'}
def replace(s,old,new):
    need(s.count(old)==1,'patch '+old[:30]);return s.replace(old,new)
def make(td,typed):
    # Read three dynamic fields after each frozen input buffer.
    kernel=read(typed/'typed_kernel.py',PINS['typed_kernel.py']).decode()
    kernel=replace(kernel,'        args=[load(i)for i in range(len(bounds))]', '''        nonlocal family,position,delta
        bounds=[*bounds,(0,7),(0,11),(-4,4)]
        args=[load(i)for i in range(len(bounds))]''')
    kernel=replace(kernel,'        return len(args),ok,[pick(ok,x,0)for x in args]','''        ok=both(ok,anyof(eq(args[-1],0),eq(args[-1],4),eq(args[-1],-4)))
        x=[pick(ok,v,0)for v in args]
        family,position,delta=x[-3:]
        return len(args),ok,x[:-3]''')
    kernel=replace(kernel,'    def dot(k,xs):return total(pick(x,w,0)for x,w in zip(xs,weights[k],strict=True)if w)','''    family=position=delta=None
    def dot(k,xs):
        base=total(pick(x,w,0)for x,w in zip(xs,weights[k],strict=True)if w)
        if k not in NAMES[7:]:return base
        active=anyof(*(both(eq(position,i),b)for i,b in enumerate(xs)))
        return add(base,pick(both(eq(family,NAMES[7:].index(k)),active),delta,0))''')
    (td/'kernel_dyn.py').write_text(kernel)
    host=read(typed/'typed_host.cjs',PINS['typed_host.cjs']).decode()
    host=host[:host.index('if(require.main===module){')]
    host=replace(host,' send(x);let i',' send([x[0],...edit,...x.slice(1)]);let i')
    host+="""
patch()
const local=require('./local_typed.cjs')
let edit
module.exports.run=(t,p,g,r,c,a)=>{
 edit=a;weightCheck=g
 return local.select(t,p,g,r,c)
}
"""
    (td/'typed_host.cjs').write_text(host)
    route=(HERE/'guard_walk.cjs').read_text()
    route=replace(route,'const parent={...arithmetic','const expected={...arithmetic')
    route=replace(route,'const cases=[]',"""const direct=require('./typed_host.cjs')
const {parent,edits}=JSON.parse(fs.readFileSync(__dirname+'/numeric.json'))
for(const [k,v]of Object.entries(expected))check(v.every((x,j)=>x===parent[k][j]),'parent bank')
const cases=[]""")
    route=replace(route,' cases.push({op:[k,i,d],bank:{...parent,[k]:tab}',""" check(tab.every((x,j)=>x===edits[cases.length][j]),'edited bank')
 cases.push({op:[k,i,d],params:[h,i,d],bank:{...parent,[k]:edits[cases.length]}""")
    route=replace(route,'const y=run?select(t,p,o.bank,o.r,o.c):ans',"""const y=run?direct.run(t,p,o.bank,o.r,o.c,o.params):ans
      if(run)check(J(y)===J(select(t,p,o.bank,o.r,o.c)),'typed decision')""")
    route=replace(route,'         s.delta++;',"""         if(history&&!old)unsafe.omitHistory++
         if(history&&!(improved[o.id]&o.bit))unsafe.omitHistoryNew++
         if(history&&o.c.every((x,j)=>x===cc[j])&&o.r.every((x,j)=>(x&128)===(rr[j]&128))){
           unsafe.omitPrior++
           if(!(improved[o.id]&o.bit))unsafe.omitPriorNew++
         }
         s.delta++;""")
    route=replace(route,'let turns=0','let turns=0;const unsafe={omitHistory:0,omitHistoryNew:0,omitPrior:0,omitPriorNew:0}')
    route=replace(route,'const result={base,','const result={unsafe,base,')
    (td/'guard_dyn.cjs').write_text(route)
    (td/'guard_features.cjs').write_bytes((HERE/'guard_features.cjs').read_bytes())
    return dict(kernel=sha(kernel.encode()),host=sha(host.encode()),walk=sha(route.encode()))
def check(deps,typed,src,inp,g6,safe,guard,full_path):
    full=json.loads(read(full_path,FULL))
    need(sha(inp.read_bytes())==INPUT,'input')
    base=json.loads(read(g6,G6))['weights']
    with tempfile.TemporaryDirectory(dir=HERE)as work:
        td=Path(work);prepare(td,src)
        pins=make(td,typed)
        sys.path.insert(0,str(td))
        import kernel_dyn as core
        child=json.loads(subprocess.check_output(['node','-e','console.log(JSON.stringify(require(process.argv[1]).W))',td/'sheet_types.cjs']))
        w={**base,**child}
        gate=Gate(deps,td,False);api={};builds={}
        for k in core.FUNCS:api[k],builds[k]=core.build(deps,td,k,w)
        counts=Counter()
        def call(k,x):
            counts[k]+=1
            out=api[k](*x);need(out[-1]==0,'status '+k)
            return out[:-1]
        parent={k:[]for k in w};edits=[]
        for i in range(4096):
            v=call('typedbank',(i,0,0,0))
            for k,x in zip(parent,v,strict=True):parent[k].append(x)
        for h,j,d in itertools.product(range(8),range(12),(-4,4)):
            row=[]
            for m in range(4096):
                row.append(call('typedbank',(m,h,j,d))[7+h])
            edits.append(row)
        (td/'numeric.json').write_text(json.dumps(dict(parent=parent,edits=edits),separators=(',',':')))
        proc=subprocess.Popen(['node',td/'guard_dyn.cjs',inp,g6,'native'],text=True,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        out=None;editsUsed=Counter()
        try:
            for line in proc.stdout:
                req=json.loads(line)
                if isinstance(req,dict):out=req;break
                if isinstance(req[0],str):
                    key='typed'+req[0];param=req[1:4];x=req[4:]
                    data=call(key,x+param)
                    if key=='typedrow':
                        editsUsed[tuple(param)]+=1
                        data=(*data,*call('typedfilter',x+[data[0],data[5]]+param))
                else:data=gate.decide(req)
                proc.stdin.write(json.dumps(data)+'\n');proc.stdin.flush()
            need(proc.wait()==0 and out,'actor')
        finally:
            if proc.poll()is None:proc.kill();proc.wait()
    got=validate(out['result'],safe,guard)
    totals=Counter()
    for i,((op,stats,h),(prior,ref,target))in enumerate(zip(got['details'],full['details'],strict=True)):
        k,j,d=op
        need(op==prior and h==target,'candidate digest')
        need(editsUsed[(list(child).index(k),j,d)]==stats['newCalls'],'per candidate work')
        totals.update(stats)
    need(all(counts[k]==totals['newCalls']for k in core.FUNCS[1:]),'coverage')
    return dict(totals=totals,unsafe=got['unsafe'],arms=len(editsUsed),all_digests_matched=len(got['details']),
                counts=counts,gate_calls=gate.calls,builds=builds,pins=PINS,derived=pins,full_sha256=FULL,
                native_trace=sha(json.dumps(got['details'],sort_keys=True,separators=(',',':')).encode()))
if __name__=='__main__':
    need(len(sys.argv)==9,'DEPS TYPED SRC INPUT G6 SAFE1 GUARD1 FULL')
    print(json.dumps(check(*map(lambda s:Path(s).resolve(),sys.argv[1:])),sort_keys=True,separators=(',',':')))
