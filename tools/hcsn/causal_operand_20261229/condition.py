"""Operand-conditioned operator histories. No filenames, line numbers or result names."""
from operand import ROOT,ONLINE,load,train_data,save,check
from collections import defaultdict
from online import Source,Candidates,Native,contexts,sha,normalized
from controls import mixture
from field import Field
from stem import Q,digest,step
from scipy.special import softmax
import numpy as np

LABELS=('full_online','signature','context','repeat','source_ratio','joint_ratio','token')
N=len(LABELS)


def addresses(j,x,history):
    left,lt,base,c1,right,rt,rbase,c2,link,order,multi,*pattern=x
    check(link==-1 or 0<=link<len(history),'history link')
    prev=-1 if link==-1 else history[link][1]
    root=(j,lt,left,right)
    sig=(root,base,rt,rbase,c1,c2)
    pair=(j,prev,order)
    recent=tuple(v for _,v in history[-2:])
    op=tuple(pattern)
    # Prefixes for source, local and syntax-specific backoff.
    typed=(('kind',root),('sig',sig))
    code=(('last',j,op[-2:],multi),('block',sig,op),('rich',sig,op,recent))
    same=(('repeat',pair),('which',pair,sig)) if link!=-1 else ()
    chain=(('prev',sig,recent[-1:]),('two',sig,recent))
    return typed,code,same,chain


def increment(mapping,groups,y):
    for group in groups:
        for key in group:
            if key not in mapping:
                mapping[key]=np.zeros(6)
            mapping[key][y]+=1.


class Data:
    def __init__(self,records):
        self.raw=Source({i:r for i,(r,_) in enumerate(records)})
        self.table={}
        for rows,x in records:
            hist=[]
            for (_,j,y),v in zip(rows,x,strict=True):
                increment(self.table,addresses(j,v,hist),y)
                hist.append((j,y))
        self.prior=load(ONLINE/'selected.json')['winner']


class Model:
    def __init__(self,source,op=None):
        self.candidates=Candidates(source.raw,op)
        self.data=source
        self.table={}
        self.hist=[]
        self.anchor=np.array(source.prior['prior'])
        self.state=np.tile(self.anchor,(32,1))
        self.pending=None

    def pool(self,p,keys,source=True,local=True):
        for key in keys:
            c=self.table.get(key) if local else None
            s=self.data.table.get(key) if source else None
            if c is None and s is None:
                continue
            donor=0. if s is None else (8/(12+s.sum()) if local else 1.)*s
            obs=0. if c is None else c
            mass=2+np.count_nonzero(obs+donor)
            p=normalized(obs+donor+mass*p)
        return p

    def predict(self,j,x):
        check(self.pending is None,'prediction order')
        p=self.candidates.predict(j)
        base=self.state[j]@p
        conditional=self.data.raw.base[j]
        features=addresses(j,x,self.hist)
        typed,code,same,chain=features
        self.group=0 if same else (1 if typed[-1] in self.table else
                                     (2 if typed[-1] in self.data.table else 3))
        syntax=self.pool(conditional,typed+code+same,local=False)
        context=self.pool(p[3],typed+code+chain+same)
        repeat=self.pool(base,same)
        ratio=normalized(base*syntax/conditional)
        joint=normalized(base*context/p[3])
        token=self.pool(base,typed+code+chain+same,source=False)
        self.pending=j,p,features
        values=np.stack([base,syntax,context,repeat,ratio,joint,token])
        check(values.min()>0 and abs(values.sum(1)-1).max()<1e-12,'probabilities')
        return values

    def reveal(self,y):
        check(self.pending is not None and type(y) is int and 0<=y<6,'feedback')
        j,p,features=self.pending
        prior=self.data.prior
        self.state[j]=(1-prior['share'])*normalized(self.state[j]*p[:,y]**prior['eta'])+prior['share']*self.anchor
        self.candidates.reveal(y)
        increment(self.table,features,y)
        self.hist.append((j,y))
        self.pending=None


def source_predictions():
    groups,records=train_data()
    n=len(groups[0])+len(groups[1])
    source=Data(records[:n])
    result=[]
    for rows,x in records[n:]:
        model=Model(source)
        likelihood=[]
        keys=[]
        regimes=[]
        for (_,j,y),f in zip(rows,x,strict=True):
            bank=model.predict(j,f)
            likelihood.append(bank[:,y])
            keys.append(j)
            regimes.append(model.group)
            model.reveal(y)
        result.append((np.array(keys),np.stack(likelihood),np.array(regimes)))
    return result


