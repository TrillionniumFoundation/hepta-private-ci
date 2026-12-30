"""Post-protocol diagnostic. Edit a single event selector, leaving parent logits fixed."""
from dataclasses import dataclass
from collections import Counter
from pathlib import Path
import sys,json
import numpy as np
from model import View,Bound,R,FIELD,NAMES,ask,readonly
from panels import constructed
from audit import lock,text


@dataclass(frozen=True)
class Patch:
    """One immutable owner column or a narrower (column, role, anchor) slice."""
    column:int
    role:int=-1
    anchor:str=''
    def allows(self,owner):
        return owner is not None and self.column==owner[0] and (self.role<0 or self.role==owner[1]) and (
            not self.anchor or self.anchor==owner[2])


class Projection:
    def __init__(self,obj,q,view=View()):
        self.owner=None
        self.spans=obj.span if obj.parts else []
        _,s=obj.scores(q)
        if s is None:
            self.old=self.delta=None
            return
        self.base=s[R.PARENT]
        old=R.parse(q,view)
        before=np.zeros((2,len(self.spans)))
        if old is not None:
            z,_=obj.add(old,view)
            before=z[[4,3]]
        self.old=before
        self.delta=before
        query=ask(q)
        if query is None or query[0] in view.disabled or (old and old[1]!=query[0]):return
        matches=obj.match(q,view)
        if len({text(obj.doc,self.spans[j]) for j in matches})!=1:return
        self.owner=query
        self.delta=np.zeros_like(before)
        for i,kernel in enumerate(('flow','direct')):
            for j,d in matches.items():
                self.delta[i,j]=FIELD['gain'][0]*R.side_weight(d,kernel)+FIELD['gain'][1]
    def read(self,patch=None):
        if self.old is None:return [(-1,-1),(-1,-1)]
        z=self.delta if patch is not None and patch.allows(self.owner) else self.old
        return [self.spans[j] for j in (self.base[None,:]+z).argmax(1)]


def check_one_hot():
    patches=[Patch(i) for i,_ in enumerate(NAMES)]
    focused=Patch(NAMES.index('invite'),1,'Grant')
    labels=('flow','direct')
    checks=Counter()
    focus=Counter()
    for key,doc,q,target in constructed():
        obj=Bound(doc)
        x=Projection(obj,q)
        baseline=x.read()
        frozen=readonly(obj,q)[3]
        assert baseline==[frozen[6],frozen[5]]
        assert x.owner is not None
        expected=obj.read(q)[:2]
        for patch in patches:
            pred=x.read(patch)
            checks['tests']+=1
            if x.owner[0]==patch.column:
                assert pred==expected
                checks['inside']+=1
                for arm,label in enumerate(labels):
                    checks[label+'_changed']+=int(pred[arm]!=baseline[arm])
                    checks[label+'_gain']+=int(pred[arm]==target and baseline[arm]!=target)
                    checks[label+'_loss']+=int(pred[arm]!=target and baseline[arm]==target)
                disabled=Projection(obj,q,View().minus(NAMES[patch.column]))
                assert disabled.read(patch)==[frozen[0],frozen[0]]
                checks['disable_restored_parent']+=1
            else:
                assert pred==baseline
                checks['outside']+=1
        assert x.read()==baseline
        checks['restored']+=1
        selected=x.read(focused)
        if focused.allows(x.owner):
            focus['inside']+=1
            for arm,label in enumerate(labels):
                focus[label+'_gain']+=int(selected[arm]==target and baseline[arm]!=target)
                focus[label+'_loss']+=int(selected[arm]!=target and baseline[arm]==target)
        else:
            assert selected==baseline
            focus['outside']+=1
    return dict(event=checks,invite_patient_Grant=focus)


def occlusion():
    doc='Miro invited and invites Dara.'
    q='Who did Miro invite?'
    obj=Bound(doc)
    trace={}
    for token in ('','invited','invites'):
        # Hypothetical partial lexeme edit to a separate copy. No change to the
        # frozen field or the fixed predicate-detection vocabulary.
        field=R.Columns()
        if token:del field.rows[token]
        z,n=obj.add(R.parse(q,field),field)
        score={text(doc,span):float(z[4,j]) for j,span in enumerate(obj.span)}
        trace[token or 'baseline']=dict(used=n,flow_bonus=score,winner=text(doc,readonly(obj,q,field)[3][6]))
    a,b,c=[t['flow_bonus'] for t in trace.values()]
    assert a==b and a['Dara']>c['Dara'] and a['invites']<c['invites']
    return dict(doc=doc,q=q,trace=trace)


def extreme():
    doc='Miro '+'often '*7+'invited '+'once '*4+'Dara. Dara invited Alba and Dara invited Alba.'
    q='Who invited Dara?'
    obj=Bound(doc)
    proj=Projection(obj,q)
    patch=Patch(NAMES.index('invite'))
    p=proj.read(patch)
    values=[text(doc,s) for s in p]
    assert values==['Alba','Miro']
    idx=next(iter(obj.match(q)))
    return dict(doc=doc,q=q,expected='Miro',armed=values,distance=obj.match(q)[idx],base_deficit=float(
        proj.base.max()-proj.base[idx]),bonus=proj.delta[:,idx].tolist(),
        strict=[text(doc,p) for p in obj.read(q)[2:]])


if __name__=='__main__':
    assert __debug__
    result=dict(source_lock=lock(),patch=check_one_hot(),occlusion=occlusion(),extreme=extreme())
    with Path(sys.argv[1]).open('x') as f:f.write(json.dumps(result,sort_keys=True,indent=1)+'\n')
