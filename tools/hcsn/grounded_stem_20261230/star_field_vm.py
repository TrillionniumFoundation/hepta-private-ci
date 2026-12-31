"""HIA V9 child-count editing and all four integer shrinkage experts. No native float scores."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from meta_physical import VM,need,h
from tools.hcsn.grounded_stem_20261230 import hia_draft as d
Q=1<<32
def digits(v):
    need(len(v)==3 and 0<=v[2]<=v[1]<=v[0]<=65536,'nested')
    return [x//(7**j)%7 for x in v for j in range(6)]

def graph():
    def fields(v):
        return list(map(d._typed,v))
    def branch(label,names,b,ok,to,values):
        return dict(id=label,params=fields(names),ops=b.ops,term=dict(op='branch',cond=ok,
                    then=dict(target=to,args=values),**{'else':dict(target='bad',args=[])}))
    names=['d'+str(i) for i in range(18)]+['n','x','y','near','far','choice']
    b=d._Builder('i')
    tests=[b.range_ok(n,6) for n in names[:18]]
    tests+=[b.range_ok(v,65536) for v in names[18:21]]
    tests+=[b.range_ok(k,Q-1) for k in ['near','far']]
    tests+=[b.emit('compare.ge',a,z) for a,z in [('n','x'),('x','y'),('near','far'),('far',b.k(1))]]
    tests.append(b.range_ok('choice',3))
    entry=branch('entry',names,b,b.all(*tests),'derive',names)
    b=d._Builder('u')
    args=['v'+str(i) for i in range(len(names))]
    k=b.k
    def op(s):
        return lambda a,c:b.emit('int.'+s+'.checked',a,c)
    mul,div,rem=map(op,('mul','div','rem'))
    a=[]
    new=[]
    display=[]
    for j in range(3):
        r=k(0)
        for w in reversed(args[6*j:6*j+6]):
            r=b.add(mul(r,k(7)),w)
        a.append(r)
        v=b.add(r,args[18+j])
        new.append(v)
        for i in range(6):
            display.append(rem(v,k(7)))
            if i<5:
                v=div(v,k(7))
    ok=[b.emit('compare.ge',a[0],a[1]),b.emit('compare.ge',a[1],a[2]),b.range_ok(new[0],65536)]
    expert=[]
    for m in [24,8,72]:
        # Bound even on malformed count tuples. Every latent sum is <= 7**6-1+65536.
        expert.append([div(b.add(mul(k(m),args[21+h]),mul(k(Q),new[1+h])),b.add(k(m),new[0])) for h in (0,1)])
    expert.append(args[21:23])
    selected=expert[3]
    for j in (2,1,0):
        test=b.eq(args[23],k(j))
        selected=[b.mux(test,expert[j][h],selected[h]) for h in (0,1)]
    for x,y in expert:
        ok.extend([b.emit('compare.ge',x,y),b.emit('compare.ge',y,k(1)),b.range_ok(x,Q-1)])
    ret=display+new+selected+sum(expert,[])
    middle=branch('derive',args,b,b.all(*ok),'done',ret)
    out=['z'+str(j) for j in range(len(ret))]
    done=dict(id='done',params=fields(out),ops=[],term=dict(op='ret',values=out))
    bad=dict(id='bad',params=[],ops=[],term=dict(op='trap',code='bounds'))
    fn=dict(name='step',params=fields(names),entry='entry',returns=['i64']*len(ret),
            effects=['trap'],blocks=[entry,middle,done,bad])
    return dict(schema='hepta.hia.program.v9',module='split',exports=['step'],functions=[fn])

def compiled():
    raw=json.dumps(graph(),sort_keys=True,separators=(',',':')).encode()
    p=VM.verify_program(raw)
    need(p.canonical_bytes==raw,'bytes')
    stats=dict(program=p.sha256,bytes=len(raw),good=0,denied=0,steps=0)
    def call(v,deny=False):
        try:
            r=VM.execute_program(p,'step',v,max_steps=600)
        except Exception as ex:
            need(deny and getattr(ex,'code',None)=='bounds',str(ex)[:140])
            stats['denied']+=1
            return
        need(not deny and r['status']=='returned' and r['word_bits']==64 and r['program_sha256']==p.sha256,'result')
        stats['good']+=1
        stats['steps']+=r['steps']
        return r['values']
    return call,stats

def controls(call):
    basic=digits([5,4,2])+[4,3,1,Q//2,Q//3,0]
    for i,z in [(0,-1),(17,7),(18,65536),(18,2),(19,5),(20,-1),(21,Q),(22,0),(22,Q-1),(23,4)]:
        v=basic[:]
        v[i]=z
        call(v,True)
    for v in [[6]*18,digits([9,8,7])[:6]+digits([1,1,1])[6:12]+digits([4,4,4])[12:]]:
        call(v+basic[18:],True)
    for x in [[0,0,0],[65536,65536,65536],[65536,12,0],[15,4,4]]:
        for k in range(4):
            q=[Q-1,Q//2]
            got=call(digits(x)+[0]*3+q+[k])
            need(got[:21]==digits(x)+x,'digits')
            expected=[]
            for m in [24,8,72,0]:
                expected+=q if not m else [(m*q[h]+Q*x[1+h])//(m+x[0]) for h in (0,1)]
            need(got[21:23]==expected[2*k:2*k+2] and got[23:]==expected,'expert')
if __name__=='__main__':
    call,stats=compiled()
    controls(call)
    print(json.dumps(stats,sort_keys=True))
