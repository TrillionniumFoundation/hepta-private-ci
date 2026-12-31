"""A host associates a typed measurement with one natural language cue and one operand."""
from pathlib import Path
import sys,json,hashlib
import numpy as np
D=Path(__file__).resolve().parent
if (D/'run.py').exists():sys.path.insert(0,str(D))
else:sys.path[:0]=[str(D.parent/k) for k in ('joint_distribution','quantity_equations')]
from run import weights,project,Field,check
TASKS=[
    ('N', '17', '收到', '21'),
    ('N', '52', 'gave', '18'),
    ('B', '60', '写入', '7'),
    ('B', '98', '删除', '21'),
    ('N', '47', '放回', '6'),
    ('N', '13', 'sold', '4'),
    ('N', '19', 'each', '5'),
    ('N', '84', '平均分', '7'),
    ('C', '101', '购买', '8'),
    ('C', '11', 'sells', '16'),
    ('B', '61', 'added', '5'),
    ('B', '39', 'removed', '3'),
    ('N', '144', 'divided', '12'),
    ('N', '23', '每', '7'),
    ('N', '34', '拿走', '34'),
    ('N', '91', 'returns', '19'),
]
def sha(v):return hashlib.sha256(v).hexdigest()
def acquire(key,edition):
    obj,ref=weights(key,edition)
    bits=obj[1]
    image=np.zeros_like(bits)
    logs=[]
    for i in range(27,30):
        w,z=project(obj,ref,which=i)
        image[i]=(z>0).astype('u1')
        check(np.array_equal(image[i],bits[i]),'projected signs')
        logs.append(dict(index=i,tensor=sha(w),score_min=float(abs(z).min()),decoded=sha(image[i])))
    raw=image[27:30,:2048].copy().ravel()
    start=1685664-4096*28-27*2048*28
    control=raw[start:start+4096*28].reshape(-1,28)
    check(sha(control)=='b751a73a75065a5ed314d3e6570c205c49d75a85b1038739b5422390e72977ee','controller')
    return Field(image),control@(1<<np.arange(28)),logs
def plan(key,edition):
    f,control,logs=acquire(key,edition)
    proposal=[];refs=[]
    for axis,a,word,b in TASKS:
        cues=f.cues(word)
        rel=None
        if len(cues)==1:
            cue=cues[0]
            if cue=='EACH':rel=6
            elif cue=='EVEN':rel=11
            elif cue in ('IN','OUT','BUY','SELL'):
                decision=f.change(cue,axis,axis=='B',False,False,False)
                rel={1:4,2:5}.get(decision)
        if rel is None:
            proposal.append(None)
            refs.append(None)
            continue
        idx=rel|48|128
        value=int(control[idx])
        check(value>>11==idx and value&7==1 and (value>>5)&63==36,'relation binding')
        proposal.append([a,'+-*/'[(value>>3)&3],b])
        refs.append(idx)
    return dict(key=key,edition=edition,model=logs,steps=proposal,controller=refs)
def reference(work):
    from equation_cell import EquationCell,from_layers
    from lex import image
    w=image(work,'05')
    same=(0,0,0,0,0,1)
    count=(0,0,0,0,0,0)
    with EquationCell(work/'deps',*from_layers(w)) as h:
        rows=[]
        for (axis,a,word,b),rel in zip(TASKS,[4, 5, 5, 4, 4, 5, 6, 11, 5, 4, 5, 4, 11, 6, 5, 4],strict=True):
            u={'C':(1,0,0,0,0,0),'B':(0,0,0,1,0,0),'N':same}[axis]
            v=u if rel%4<2 else count
            value=h.solve({0:(a,u),1:(b,v)},[(rel,0,1,2)],2,{2:u})
            check(value is not None and value[0].isdigit(),'non-canonical case')
            rows.append([a,'+-*/'[rel&3],b,value[0]])
        return dict(cases=rows,calls=h.stats()['calls'])
if __name__=='__main__':
    w=Path(sys.argv[1])
    r=reference(w)
    for key in ('05','10'):
        for edition in (1,2):
            item=plan(key,edition)
            item['match']=sum(c[:3]==t for c,t in zip(r['cases'],item['steps']))
            r[key+'_'+str(edition)]=item
            if edition==2:check(item['match']==len(TASKS),'new candidate cannot act')
    print(json.dumps(r,indent=1,sort_keys=True))
