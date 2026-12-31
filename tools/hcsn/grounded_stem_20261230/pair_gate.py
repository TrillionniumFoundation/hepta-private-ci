"""V9 state gate for unlabelled binary sequences of length 8 or 14."""
from pathlib import Path
import sys,json,itertools
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from meta_physical import VM,SOURCE,need
import hia_draft as d

def program():
    g=d._Builder('p')
    k,eq,add,sel=g.k,g.eq,g.add,g.mux
    sub=lambda x,y:g.emit('int.sub.checked',x,y)
    lt=lambda x,y:g.emit('compare.lt',x,y)
    gt=lambda x,y:g.emit('compare.gt',x,y)
    neg,zero,pos=k(-1),k(0),k(1)
    def bit(a):
        return g.either(eq(a,neg),eq(a,pos))
    names=['level','width','choice']+['x'+str(j) for j in range(14)]
    short=eq('width',k(8))
    checks=[g.range_ok('level',6),g.range_ok('choice',2),g.either(short,eq('width',k(14)))]
    K=zero
    for j,s in enumerate(names[3:]):
        ok=bit(s)
        if j>=8:ok=g.either(g.all(short,eq(s,zero)),g.all(eq('width',k(14)),ok))
        checks.append(ok)
        K=add(K,s)
    x=sel(short,'x7','x13')
    flipped=sub(add(x,x),K)
    stat=sel(eq('choice',zero),flipped,sel(eq('choice',pos),x,K))
    y=sel(eq(stat,zero),x,sel(gt(stat,zero),pos,neg))
    # K - x is odd. Evidence for persistence if its sign agrees with the last observation.
    other=sub(K,x)
    agree=g.either(g.all(gt(other,zero),eq(x,pos)),g.all(lt(other,zero),eq(x,neg)))
    level=sel(agree,sel(eq('level',k(6)),k(6),add('level',pos)),
              sel(eq('level',zero),zero,sub('level',pos)))
    args=list(map(d._typed,names))
    e=dict(id='entry',params=args,ops=g.ops,term={'op':'branch','cond':g.all(*checks),
              'then':dict(target='ok',args=[y,level]),'else':dict(target='bad',args=[])})
    yes=dict(id='ok',params=[d._typed('value'),d._typed('next')],ops=[],
             term=dict(op='ret',values=['value','next']))
    no=dict(id='bad',params=[],ops=[],term=dict(op='trap',code='bounds'))
    f=dict(name='binary',params=args,returns=['i64','i64'],effects=['trap'],entry='entry',blocks=[e,yes,no])
    return dict(schema='hepta.hia.program.v9',module='evidence',exports=['binary'],functions=[f])

def build():
    raw=json.dumps(program(),sort_keys=True,separators=(',',':')).encode()
    p=VM.verify_program(raw)
    need(p.canonical_bytes==raw,'canonical')
    log=dict(program=p.sha256,bytes=len(raw),done=0,bounds=0,steps=0)
    def call(level,choice,x,pad=0,reject=False):
        need(type(x) is list and len(x)<=14 and all(type(a) is int for a in x+[level,choice,pad]),'inputs')
        try:
            r=VM.execute_program(p,'binary',[level,len(x),choice]+x+[pad]*(14-len(x)),max_steps=400)
        except Exception as e:
            need(reject and getattr(e,'code',None)=='bounds','trap')
            log['bounds']+=1
            return
        y,s=r['values']
        need(not reject and y in (-1,1) and 0<=s<=6 and r['word_bits']==64 and
             r['program_sha256']==p.sha256 and r['status']=='returned','V9')
        log['done']+=1
        log['steps']+=r['steps']
        return [y,s]
    return call,log

def direct(level,x):
    n=len(x)
    k=sum(x)
    t=2*x[-1]-k
    f=lambda z:3**((n+z)//2)-3**((n-z)//2)
    z=3**max(level-3,0)*f(k)+3**max(3-level,0)*f(t)
    delta=1 if x[-1]*(k-x[-1])>0 else -1
    return [1 if z>0 else -1,max(0,min(6,level+delta))]

CHOICES=[0,0,1,1,1,2,2]
def controls():
    call,log=build()
    count=0
    for n in (8,14):
        for s in range(7):
            for j in range(n):
                for last in (-1,1):
                    x=[1]*j+[-1]*(n-1-j)+[last]
                    out=call(s,CHOICES[s],x)
                    need(out==direct(s,x),'pair disagreement')
                    count+=1
    for s,choice,x,pad in [(-1,0,[1]*8,0),(7,1,[1]*8,0),(3,-1,[1]*8,0),(3,3,[1]*14,0),
         (2,1,[1]*9,0),(0,0,[1]*8,1),(4,1,[0]*14,0),(5,2,[1]*7+[-2],0)]:
        call(s,choice,x,pad,True)
    SOURCE.check()
    return dict(classes=count,vm=log)

if __name__=='__main__':
    print(json.dumps(controls(),sort_keys=True,separators=(',',':')))
