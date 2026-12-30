"""A hand-assigned lexical front end with a fixed numeric PERC recurrence and a HIA event ledger."""
from copy import deepcopy
from pathlib import Path
import json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from eventfield_native import Engine,require,digest,bank
from story_cell import Cell,weights
import lexical_projection as lex
from story_weights import encode
HEAD='ef004a07432382da2a611a1abd567219f83782cebd816dacee8cf0a4e206a781'
class PairCell(Cell):
    def __init__(self,table,engine,codebook):
        super().__init__(table,engine)
        inventory=sorted(set(t for z in table['lexemes']for t in z.split()))
        require(len(inventory)<=62)
        self.vocab={v:i+1 for i,v in enumerate(inventory)}
        self.codebook=list(map(int,codebook))
        self.projection={}
        for word,weights in self.input.items():
            names=word.split()
            addr=self.vocab[names[0]]+64*(self.vocab[names[1]]if len(names)==2 else 0)
            require(addr not in self.projection)
            self.projection[addr]=weights
    def action(self,t):
        v=[self.vocab.get(w,63)for w in t]
        codes={self.codebook[i]for i in v}
        codes.update(self.codebook[i+64*j]for i,j in zip(v,v[1:]))
        rows=[self.projection[k] for k in codes if k in self.projection]
        if not rows:return ''
        a=[sum(y)for y in zip(*rows)]
        return self.w['actions'][a.index(max(a))] if max(a)>0 else ''
def disable(w,*names):
    for name in names:w['weights'][w['events'].index(name)][0]=0
def change(w,names,enabled):
    data=deepcopy(w)
    for name in names:data['weights'][w['events'].index(name)][0]=int(enabled)
    return data
def readouts(path):
    require(digest(path.read_bytes())==HEAD)
    exact,reset,stats=lex.emit(path,'0.1B')
    require(stats['equal']==4096 and stats['reset_unique']==1)
    return exact,reset
def set_up(root,head,elf,selected=None):
    weights0=weights(root)
    seed=deepcopy(weights0)
    disable(seed,'follow','past','relation','inherit')
    visit=change(seed,['follow','past'],True)
    order=change(visit,['relation'],True)
    main=order if selected is None else selected
    l1=deepcopy(main)
    l1['scalar']['second']=0
    disable(l1,'past','follow')
    move=deepcopy(main)
    disable(move,'body','copy','acquire')
    local=deepcopy(main)
    local['scalar']['multihop']=0
    blank=deepcopy(main)
    blank['scalar']['pronoun']=blank['scalar']['conjunction']=blank['scalar']['chronological']=0
    engine=Engine(elf)
    exact,reset=readouts(head)
    schedules=dict(seed=seed,visit=visit,order=order,early=weights0,main=main,
                   current=l1,static=move,single=local,ungrouped=blank)
    out={n:PairCell(w,engine,exact)for n,w in schedules.items()}
    out['reset']=PairCell(main,engine,reset)
    out['reverse']=PairCell(main,engine,[exact[k//64+64*(k%64)]if k>=64 else exact[k] for k in range(4096)])
    out['host']=Cell(main,engine)
    return out
def seal(w):return digest(encode(w))
