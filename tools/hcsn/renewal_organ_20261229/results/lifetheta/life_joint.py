"""Apply sharp estimates with a fail-closed domain check, and replay both prior receipts."""
from pathlib import Path
import sys,json
from collections import Counter
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from life_capture import E,L,setup,capture,digest,dot
from life_edit import Edited,signals,synthetic
from life_sharp import domain_ok,optimum,projection
from life_train_check import TRAIN,grade

class Joint:
    def __init__(self,root,online=False,one_hot=False):
        self.ctx=setup(Path(root).resolve())
        self.online=online
        self.solution=optimum(projection(online))['one_hot' if one_hot else 'chosen']
        self.model=Edited(self.ctx,self.solution)
    def predict(self,row,retro=False):
        """Pass observations without labels. On an invalid cue keep the entire parent batch."""
        if self.online and retro:raise ValueError('online law does not cover retrospective calls')
        obs=capture(self.ctx,row,retro)
        c=signals(self.ctx,row,obs)
        parent=[[x[3]for x in seq]for seq in obs]
        child=[]
        for seq,cues in zip(obs,c,strict=True):
            values=[]
            for (e,l,v,old,item),tag in zip(seq,cues,strict=True):
                if tag and (not domain_ok('E',tag,e,self.online)or
                       (l is not None and not domain_ok('L',tag,l,self.online))):
                    return dict(valid=False,values=parent,restore=parent)
                values.append(self.model.update(e,l,v,tag))
            child.append(values)
        return dict(valid=True,values=child,restore=parent)

def norm(s):return ' '.join(s.casefold().split())
def test(root,train):
    if not __debug__:raise RuntimeError('no -O')
    ctx=setup(root)
    # Neither solver uses any training-derived parameters.
    policies={k:[Edited(ctx,q[t])for t in ('chosen','one_hot')]
               for k,q in ((False,optimum(projection(False))),(True,optimum(projection(True))))}
    examples=synthetic(ctx,policies[False])
    assert examples==json.loads((HERE/'life_edit.json').read_bytes())['tests']
    blob=train.read_bytes()
    assert digest(blob)==TRAIN
    rows=list(map(json.loads,blob.splitlines()))
    labels=[v.pop('states')for v in rows]
    results={}
    for retro in (False,True):
        proofs=policies[False]+([]if retro else policies[True])
        traces=[]
        for d,raw in enumerate(rows):
            obs=capture(ctx,raw,retro)
            flags=signals(ctx,raw,obs)
            for i,(values,cues) in enumerate(zip(obs,flags,strict=True)):
                track=[]
                for (e,l,v,old,item),z in zip(values,cues,strict=True):
                    if z:
                        for online in ([False]if retro else [False,True]):
                            assert domain_ok('E',z,e,online)
                            if l is not None:assert domain_ok('L',z,l,online)
                    y=[a.update(e,l,v,z)for a in proofs]
                    assert len(set(y))==1
                    track.append((e,l,norm(v),norm(old),norm(y[0]),z or 'normal'))
                traces.append((d,i,track))
        results['retro'if retro else'forward']=traces
    ref=json.loads((HERE/'life_train_check.json').read_bytes())
    counts={}
    for k,v in results.items():
        scored=grade(v,labels)
        assert scored==ref[k]
        counts[k]=dict(checked=sum(len(t)for d,i,t in v),correct=scored['totals']['new'])
    return dict(training=TRAIN,checked=counts,synthetic=examples['counts'],
                files={k:digest((HERE/k).read_bytes())for k in
                   ('life_sharp.py','life_sharp.json','life_joint.py','life_train_check.json')})
if __name__=='__main__':print(json.dumps(test(*[Path(x).resolve()for x in sys.argv[1:]]),sort_keys=True,separators=(',',':')))
