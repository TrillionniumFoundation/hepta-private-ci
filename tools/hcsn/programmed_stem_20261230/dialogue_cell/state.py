"""Causal English task state. The transition never sees an annotation or dataset name."""
from dataclasses import dataclass,replace,astuple
from functools import lru_cache
from pathlib import Path
import json,re,sys
import numpy as np

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from context_edit import gate as E
from context_edit.gate import F,C,need
from bilingual.lex import tokens

W=json.loads((ROOT/'WEIGHTS.json').read_bytes())
DATE,TIME,TITLE,LOCATION=1,2,4,8
MODES=('single','user_only','prompt_only','full','no_question','sticky')
LEX={}
for role,v in W.items():
    if isinstance(v,list) and role not in ('cancel','filler'):
        for word in v:
            t=tuple(tokens(word))
            need(1<=len(t)<=5)
            LEX.setdefault(t,set()).add(role)


def cues(text):
    words=tokens(text)
    need(len(words)<=512)
    tags=set()
    for i in range(len(words)):
        for j in range(i+1,min(i+6,len(words)+1)):
            tags.update(LEX.get(tuple(words[i:j]),()))
    return tags,' '.join(words),len(words)


@dataclass(frozen=True)
class Memory:
    focus:int=-1
    confidence:int=0
    remaining:int=0
    asked:int=0
    seen:int=0
    last:int=-1


@dataclass(frozen=True)
class Decision:
    index:int
    phase:str
    memory:Memory
    asked:int=0


def system(mem,text):
    c,phrase,n=cues(text)
    ask='?' in text or 'question' in c
    direct='device' in c or ('personal' in c and 'outside' not in c)
    if ('closed' in c and not (direct and ask)) or ('outside' in c and 'device' not in c):
        return Memory(seen=mem.seen)
    if not ask or n==0:
        return replace(mem,asked=0)
    mask=sum(bit for name,bit in [('date',DATE),('time',TIME),('title',TITLE),('location',LOCATION)]
             if name in c)
    if not mask:
        return replace(mem,asked=0)
    focus=1 if 'device' in c else 4 if 'personal' in c else mem.focus if mem.remaining>0 else -1
    if focus not in (1,4):
        return replace(mem,asked=0)
    if focus==1:
        mask &= TIME|TITLE
    return Memory(focus,max(mem.confidence if focus==mem.focus else 0,W['remote']),
                  max(1,mem.remaining),mask,mem.seen,mem.last)


VALUE=re.compile(r"\b(?:[0-9]+|noon|midnight|today|tomorrow|tonight|called|named|titled|name|title|"
                 r"located|held|place|starts?|begins?|location|label|at|morning|afternoon|evening)\b",re.I)


def observe(text):
    c,phrase,n=cues(text)
    old=E.classify(text)['index']
    direct='explicit' in c
    competing=('outside' in c and bool({'explicit','writing'}&c)) or old==6
    focal=(1 if 'device' in c else 4 if 'personal' in c else -1)
    if old in (1,4) and not competing:
        seed=old
        confidence=W['strong'] if 'writing' in c and focal==old else W['weak']
    elif focal>=0 and 'writing' in c and not competing and old<0:
        seed,confidence=focal,W['weak']
    else:
        seed,confidence=-1,0
    return old,c,phrase,n,direct,competing,focal,seed,confidence,bool(VALUE.search(text))


def write(text,focus):
    """Write exactly two role channels at the first row and read the frozen clock."""
    z=F.encode(text)
    m=W['select'][str(focus)]
    y=np.minimum(z,m)
    y[0]=np.maximum(y[0],m)
    selected=C.decide(y)
    need(selected==focus)
    return selected


def transition(mem,text,mode,signal):
    old,c,phrase,n,direct,competing,focal,seed,confidence,value=signal
    first=('first' if mem.last<0 else 'repeat' if old==mem.last else
           'change' if old//3==mem.last//3 else 'switch')
    if mode=='single':
        return Decision(old,'first' if old>=0 else 'reject',Memory())
    if not n:
        return Decision(-1,'reject',Memory(seen=1))
    if phrase in W['cancel']:
        return Decision(-1,'cancel',Memory(seen=1))
    pending=mem.focus in (1,4) and mem.remaining>0
    conflicting=(focal>=0 and focal!=mem.focus) or old in (2,5,6)
    new_command=direct or conflicting or competing
    short=n<=12 and '?' not in text
    bonus=W['explicit_value'] if value else W['fragment'] if short else 0
    score=mem.confidence+(W['asked'] if mem.asked and mode!='no_question' else 0)+bonus
    usable=pending and phrase not in W['filler'] and not new_command
    consumed=usable and (mode=='sticky' or score>=W['threshold'])
    if consumed:
        i=write(text,mem.focus)
        nxt=Memory(i,max(0,mem.confidence-W['decay']),mem.remaining-1,0,1,i)
        return Decision(i,'fill',nxt,mem.asked)
    if phrase in W['filler'] and pending:
        return Decision(-1,'reject',Memory(mem.focus,max(0,mem.confidence-W['decay']),
                                           mem.remaining-1,0,1,mem.last))
    nxt=Memory(seed,confidence,W['ttl'] if seed>=0 else 0,0,1,old)
    if old<0:
        return Decision(-1,'reject',nxt)
    return Decision(old,first,nxt)


class Session:
    """One instance per session. No retained utterances, names, dates or device identifiers."""
    def __init__(self,mode='full'):
        if mode not in MODES:
            raise ValueError('unsupported mode')
        self.mode=mode
        self.memory=Memory()

    def feed(self,speaker,text):
        if type(text) is not str or len(text)>16384 or len(tokens(text))>512:
            raise ValueError('expected bounded utterance')
        if speaker=='SYSTEM':
            if self.mode not in ('single','user_only'):
                start=Memory(seen=self.memory.seen) if self.mode=='prompt_only' else self.memory
                self.memory=system(start,text)
            return None
        if speaker!='USER':
            raise ValueError('unsupported speaker')
        d=transition(self.memory,text,self.mode,observe(text))
        self.memory=d.memory
        return dict(index=d.index,phase=d.phase,asked=d.asked,state=astuple(d.memory),
                    authority='DENY_ALL',executed=False)
