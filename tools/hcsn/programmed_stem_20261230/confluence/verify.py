"""Check the runtime against earlier cells, ordinary arithmetic and state invariants."""
from collections import Counter
from pathlib import Path
import itertools,sys,json
import numpy as np
D=Path(__file__).resolve().parent
E=D.parent
sys.path[:0]=[str(D),str(E)]
from reader import Readout,DecimalRead,h,OPS
from intent.route import route
from bilingual.cell import draft
from fact_cell.journal import replay
def token_check(model):
    # Exhaust both vocabularies. Also combine verbs and objects for conflicting or implicit commands.
    assert model.bi==json.loads((E/'bilingual/WEIGHTS.json').read_bytes())
    assert model.temporal==json.loads((E/'intent/WEIGHTS.json').read_bytes())
    out={}
    for mode in ('joint','intent'):
        labels=Counter();calls=0
        if mode=='joint':
            stream=[key for x in model.bi['lex'].values() for key in x]
            for xs,ys in [(['please show','add','cancel','delete','set','get'],['alarms','alarm','event','appointment','weather','music','alarm and calendar']),
             (['帮我新增','取消','现在查看','删除','不要删除','设个'],['闹钟','日程','天气','定时器','闹钟和日程','邮件','会议'])]:
                stream+=[' '.join(z) for z in itertools.product(xs,ys)]
        else:stream=list(model.temporal['lexicon'])
        for x in stream:
            answer=model.language(x,mode)
            if mode=='joint':item=draft(x);label=item['task'];n=item['hia_calls']
            else:item=route(x);label=item['intent'];n=item['hia_theta_calls']
            assert not answer['permission'] and label==answer['proposal'] and n==answer['native']
            labels[label or 'unknown']+=1
            calls+=n
        out[mode]=dict(exact=len(stream),native_calls=calls,labels=dict(labels))
    return out
def facts(model,version):
    ref=replay(E/'fact_cell',version)
    kinds=['project','room','terminal','card'];count=0;success=Counter()
    for name in ref.aliases:
        for n in range(4):
            status,x=ref.address(name)
            if x!=None:
                a=kinds.index(ref.names[x][0])
                if a+n>3:x=None
                elif n>0:(status,x),_=ref.walk(x,tuple(range(a,a+n)))
            z=model.fact(name,n)
            if x==None:assert z==None
            else:
                assert z['trace'][-1]==x and z['label']==list(ref.names[x]) and len(z['trace'])==n+1
                success[n]+=1
            count+=1
    assert model.fact('absent from index',0)==None
    return dict(exact=count,ok=dict(success),wave=model.fact('波纹终端',1))
def control(model):
    count=0;transition=Counter()
    for i in range(8):
        for j in range(128):
            k,flags=model.change(i,j)
            assert sum(flags)<=1 and (not any(flags) or k and flags[k-1])
            assert flags[2]==(i==2 and j==4)
            assert flags[1]==(i==1 and j==2)
            assert flags[3]==(i==3 and j==8)
            if i==7 or j>=64:assert k==7
            elif j&32:assert k==6
            elif j&16 or j.bit_count()>1:assert k==5
            elif not j:assert k==i and not any(flags)
            else:assert k=={(0,1):1,(4,1):1,(5,1):1,(6,1):1,(1,2):2,(2,4):3,(3,8):4}.get((i,j),5)
            assert not model.read(23,i,j)[-1]
            count+=1;transition[k]+=1
    failed=0
    for event in [(24,0,0),(-1,0,1),(1,True,1),(22,8,1),(23,1,128),(0,2,-1),(0,0,1.)]:
        try:model.read(*event)
        except ValueError:failed+=1
    assert failed==7
    return dict(edges=count,states=dict(transition),invalid_rejected=failed)
def arith(m):
    n=0
    for x,y,c in itertools.product(range(10),repeat=3):
        z=x*y+c
        assert m.digit('mul',x,y,c)==(z%10,z//10);n+=1
        if c>1:continue
        for op,v in [('add',x+y+c),('sub',x-y-c)]:
            assert m.digit(op,x,y,c)==(v%10,abs(v//10));n+=1
    cnt=0
    for a,b in itertools.product(range(100),repeat=2):
        v,w=sorted([a,b])
        targets=[a+b,w-v,a*b,w//v if v and not w%v else None]
        for op,z in zip(OPS[1:],targets,strict=True):
            assert m.run(op,str(a),str(b))==(str(z) if z!=None else None)
            cnt+=1
    d=DecimalRead(m)
    rows=[('add','0.00001','3.09999','3.1'),('diff','11.000','11','0'),('div','0','1','0'),
          ('div','1','3',None),('rdiv','2.5','1','0.4'),('mul','12.04','2.5','30.1'),
          ('mul','9'*64,'2',None),('add','9'*64,'1',None),('div','1','0',None),
          ('div','1','1'+'0'*63,'0.'+'0'*62+'1'),('div','01','2',None)]
    for a,b,c,v in rows:assert d.run(a,b,c)==v
    return dict(digits=n,two_digits=cnt,decimals=len(rows))
def test(path):
    m=Readout.open(path)
    return dict(field=m.digest,language=token_check(m),facts=facts(m,0),numeric=arith(m),control=control(m))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    print(json.dumps(test(Path(sys.argv[1])),indent=1,sort_keys=True))
