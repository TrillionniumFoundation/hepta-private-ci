"""Fresh bounded state per caller-supplied sequence. No implicit cross-call memory."""
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from field import Field,Reduced,Direct,HEADS,DT,events,check,latest,ASK,decode
from causal import Net


def recent_pair(g,seq,strict=False):
    """Return (batch,2,32) with the final source and terminal query."""
    if (type(strict) is not bool or type(seq) is not np.ndarray or seq.dtype!=DT or
            seq.ndim!=3 or not 1<=len(seq)<=2048 or (strict and seq.shape[1]!=2)):
        raise ValueError('format')
    try:
        check(g,seq)
    except AssertionError:
        raise ValueError('format') from None
    _,idx=latest(g,seq)
    return np.stack((seq[np.arange(len(seq)),idx],seq[:,-1]),axis=1)


class RecentReader:
    def __init__(self,joint_dir,key):
        if key not in ('05','10'):
            raise ValueError('expected 05 or 10')
        self.field=Field(Path(joint_dir),key)
        self.g=self.field.g
        self.reduced=Reduced(self.field)
        self.attention=Net(self.field)
        self.table=Direct(self.field,True)

    def pair(self,tag,source,question):
        if not all(type(n) is int and 0<=n<limit for n,limit in
                   ((tag,self.g.numtypes),(source,self.g.N),(question,128))):
            raise ValueError('outside event alphabet')
        return events(self.g,[tag*self.g.W+source*128+question])[0]

    def read(self,sequence,strict=False):
        """Single F32 sequence. Refuse malformed or unassigned events. No actions."""
        out=dict(status='rejected',reason='format',heads=None,authority='DENY_ALL',external_actions=0)
        if type(sequence) is not np.ndarray or sequence.ndim!=2:
            return out
        try:
            pair=recent_pair(self.g,sequence[None],strict=strict)
        except ValueError:
            return out
        y=self.reduced(pair)[0]
        if not np.isfinite(y).all() or abs(y).min()<.90 or abs(y).max()>1.10:
            out['reason']='score'
            return out
        heads=dict(zip(HEADS,(y>0).astype('u1').reshape(7,4).tolist(),strict=True))
        return dict(out,status='read',heads=heads,reason=None,
                    source=int(latest(self.g,pair)[0][0]),
                    tag=int(decode(pair[:,-1],self.g.tags)[0]),
                    question=int(decode(pair[:,-1],ASK)[0]))


def exercise(folder,code):
    reader=RecentReader(folder,code)
    g=reader.g
    p=reader.pair(21,0,4)
    alt=reader.pair(21,g.N-1,30)
    good=reader.read(p)
    other=reader.read(alt)
    assert good['status']==other['status']=='read' and good['heads']!=other['heads']
    assert reader.read(p,strict=True)==good
    assert reader.read(reader.pair(g.L,0,0))['reason']=='score'
    bad=alt[0].copy()
    bad[1]=1
    broken=alt[1].copy()
    broken[20]=0
    invalid={'missing':p[1:],'noSource':p[[1,1]],'leadingQuestion':p[[1,0,1]],
             'trailingSource':p[[0,1,0]],'emptySource':np.vstack((p[0]*0,p[1])),
             'mixedSources':np.vstack((bad,p)),'brokenOldQuery':np.vstack((p[0],broken,alt)),
             'tooLong':np.vstack((p,p,p)),'dtype':p.astype('f8'),'wrongWidth':p[:,:31],
             'nonfinite':np.vstack((p[0],np.full(32,np.nan,DT),p))}
    for x in invalid.values():
        z=reader.read(x)
        assert z['reason']=='format' and z['heads'] is None and z['external_actions']==0
    assert reader.read(p[1:])['reason']=='format'
    # Bypass the contract solely to measure how each unchecked numerical path behaves.
    no_source=invalid['noSource'][None]
    methods=dict(attention=reader.attention.forward(no_source,skip=True),
                 table=reader.table(no_source),reduced=reader.reduced(no_source,reset=True))
    bypass={k:bool(abs(y).min()>=.9) for k,y in methods.items()}
    tests={'repeat':p[[0,1,1]],'samePairTwice':np.vstack((p,p)),
           'sourceChange':np.vstack((p,alt)),'orphanAfterEarlierQuery':np.vstack((p,alt[1]))}
    valid={}
    for name,x in tests.items():
        outcome=reader.read(x)
        assert outcome['status']=='read' and reader.read(x,strict=True)['status']=='rejected'
        assert np.array_equal(outcome['heads']==other['heads'],name=='sourceChange')
        valid[name]=dict(source=outcome['source'],question=outcome['question'],
                         strict='rejected',matchesNewerPair=outcome['heads']==other['heads'])
    # All addresses with two successive copies of the final query, including illegal labels.
    accepted=wrong=illegal=0
    for i in range(0,g.W*g.numtypes,512):
        ids=np.arange(i,i+512)
        pair=events(g,ids)
        repeated=pair[:,[0,1,1]]
        recent=recent_pair(g,repeated)
        assert np.array_equal(recent,pair)
        y=reader.reduced(recent)
        legal=ids<g.I
        ok=(abs(y).min(1)>=.9)&(abs(y).max(1)<=1.1)
        accepted+=int((ok&legal).sum())
        illegal+=int((ok&~legal).sum())
        wrong+=int(((y[legal]>0)!=(reader.field.content.reshape(-1,28)[ids[legal]]>0)).any(1).sum())
    assert accepted==g.I and wrong==illegal==0
    return dict(invalidRejected=sorted(invalid),bypassNoSourceAccepted=bypass,
                validShort=valid,repeatAll=dict(correct=accepted,wrong=wrong,illegalAccepted=illegal,
                                              illegalRejected=g.W*g.numtypes-g.I))


if __name__=='__main__':
    import json
    print(json.dumps({key:exercise(sys.argv[1],key) for key in ('05','10')},sort_keys=True,indent=2))
