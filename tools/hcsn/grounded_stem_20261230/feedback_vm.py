"""HIA V9 reward-driven transition for one GSM program address."""
from pathlib import Path
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from meta_physical import VM, SOURCE, need
import hia_draft as d

def graph():
    # 3 scalar inputs, then 5 candidate-major vectors as 5 consecutive length-16 arrays.
    names=['active','init','now']+['in'+str(i) for i in range(80)]
    b=d._Builder('r')
    k,eq,add,mux=b.k,b.eq,b.add,b.mux
    sub=lambda a,t:b.emit('int.sub.checked',a,t)
    mul=lambda a,t:b.emit('int.mul.checked',a,t)
    ge=lambda a,t:b.emit('compare.ge',a,t)
    gt=lambda a,t:b.emit('compare.gt',a,t)
    valid=[b.range_ok(names[i],n) for i,n in enumerate((1,15,15))]
    hits,unique,last=[],[],[]
    for j in range(16):
        h,u,p,y,w=names[3+j::16]
        valid.extend((b.range_ok(h,1023),ge(h,u),ge(u,k(0)),ge(h,p),ge(p,k(0)),
                      b.range_ok(y,512),ge(y,w),ge(w,k(0))))
        a,c=add(h,y),add(u,w)
        valid.append(ge(k(1023),a))
        hits.append(a)
        unique.append(c)
        last.append(y)
        same=eq('now',k(j))
        tie=add(mux(same,k(2048),k(0)),add(mul(c,k(2)),mux(eq('init',k(j)),k(1),k(0))))
        rank=add(mul(a,k(4096)),tie)
        if j==0:
            top,best,bh,bu,bp,by=rank,k(j),a,c,p,y
            ch,cp,cy=a,p,y
        else:
            win=gt(rank,top)
            top,best,bh,bu,bp,by=[mux(win,x,y0) for x,y0 in zip((rank,k(j),a,c,p,y),(top,best,bh,bu,bp,by))]
            ch,cp,cy=[mux(same,x,y0) for x,y0 in zip((a,p,y),(ch,cp,cy))]
    take=b.all(eq('active',k(1)),ge(bh,add(ch,k(2))),ge(bp,cp),ge(by,cy),
               gt(add(bp,by),add(cp,cy)),ge(bu,k(2)))
    choice=mux(take,best,'now')
    values=hits+unique+last+[choice,best,sub(bh,ch),sub(bp,cp),sub(by,cy),bu]
    args=list(map(d._typed,names))
    first=dict(id='entry',params=args,ops=b.ops,term={'op':'branch','cond':b.all(*valid),
        'then':dict(target='ok',args=values),'else':dict(target='bad',args=[])})
    result=['o'+str(i) for i in range(len(values))]
    ok=dict(id='ok',params=list(map(d._typed,result)),ops=[],term=dict(op='ret',values=result))
    bad=dict(id='bad',params=[],ops=[],term=dict(op='trap',code='bounds'))
    f=dict(name='feedback',params=args,returns=['i64']*len(result),effects=['trap'],
           entry='entry',blocks=[first,ok,bad])
    return dict(schema='hepta.hia.program.v9',module='reward',exports=['feedback'],functions=[f])

def compile_gate():
    data=json.dumps(graph(),sort_keys=True,separators=(',',':')).encode()
    prog=VM.verify_program(data)
    need(prog.canonical_bytes==data,'serialization')
    log=dict(graph=prog.sha256,bytes=len(data),returned=0,rejected=0,steps=0)
    def gate(x,deny=False):
        need(len(x)==83 and all(type(z) is int for z in x),'inputs')
        try:
            r=VM.execute_program(prog,'feedback',x,max_steps=3000)
        except Exception as e:
            need(deny and getattr(e,'code',None)=='bounds',str(e)[:100])
            log['rejected']+=1
            return
        need(not deny and r['program_sha256']==prog.sha256 and r['word_bits']==64
             and r['status']=='returned' and len(r['values'])==54,'execution')
        log['returned']+=1
        log['steps']+=r['steps']
        return list(r['values'])
    return gate,log

def check():
    gate,log=compile_gate()
    x=[1,4,5]+[0]*80
    for n,k in [(0,2),(1,-1),(2,16),(3,1024),(19,1),(35,1),(51,513),(67,1),(51,-1)]:
        a=x[:]
        a[n]=k
        gate(a,True)
    x[51+6]=x[67+6]=2
    need(gate(x)[48:]==[6,6,2,0,2,2],'positive control')
    x[0]=0
    need(gate(x)[48:]==[5,6,2,0,2,2],'freeze')
    x[0]=1
    x[3+6]=1021
    need(gate(x)[6]==1023,'exact limit')
    x[3+6]+=1
    gate(x,True)
    SOURCE.check()
    return log

if __name__=='__main__':
    print(json.dumps(check(),sort_keys=True,separators=(',',':')))
