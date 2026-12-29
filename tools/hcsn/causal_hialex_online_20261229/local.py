"""Observed-only lexical and long-suffix experts. No component updates before scoring."""
from pathlib import Path
import sys
from collections import Counter
import numpy as np

HERE=Path(__file__).resolve().parent
TRANSFER=HERE.parent/'causal_hialex_transfer_20261229'
sys.path.insert(0,str(TRANSFER))
from trial import frozen,verified,development,GROUPS,check_ledger,model,need
from hia import State,ppm

EXPERTS=('frozen_mix','syntax','ppm_c','ppm_d','half','ppm_c16','ppm_d16','half16','name')
ROLES=('syntax_mark','spacing','numeric','identifier','declaration','type','operator','quoted')
EXTRA=16
FADING=.97


def lexical_prior():
    p=np.full(256,.0001)
    for ch in b'abcdefghijklmnopqrstuvwxyz':p[ch]=2.
    for ch in b'aeiourstnl':p[ch]=4.
    for ch in b'ABCDEFGHIJKLMNOPQRSTUVWXYZ':p[ch]=.12
    for ch in b'0123456789':p[ch]=.5
    for ch,v in zip(b'_: ,()=\n.',(13,6,6,6,4,4,1,1,2),strict=True):p[ch]=v
    return p/p.sum()


NAME_PRIOR=lexical_prior()


def letter(ch):
    return ch==95 or 65<=ch<=90 or 97<=ch<=122


def role(visible,word,numeric):
    if numeric:return 2
    line=visible.rsplit(b'\n',1)[-1]
    if line.count(b'"')%2:return 7
    if not word:
        if visible[-1] in b' \t\r\n':return 1
        if line.endswith(b':'):return 5
        return 0
    left=line[:-len(word)]
    if left.endswith(b':'):return 5
    if b' = ' in left and b'(' not in left.rsplit(b' = ',1)[-1]:return 6
    if left in (b'  ',b'fn ',b'block ') or line.startswith((b'block ',b'fn ')):return 4
    return 3


class Local:
    """Contains exactly one support segment plus common history. Never shared between windows."""
    def __init__(self,support,weights):
        self.parser=State(support,weights)
        self.long={}
        self.dictionary={}
        self.word=b''
        for j,ch in enumerate(support):self._record(support[max(0,j-EXTRA):j],ch)
        self.word=b''

    def _record(self,tail,ch):
        for k in range(6,min(len(tail),EXTRA)+1):
            self.long.setdefault(tail[-k:],Counter())[ch]+=1
        if self.word:
            self.dictionary.setdefault(self.word,Counter())[ch]+=1
        if letter(ch) or (self.word and 48<=ch<=57):
            self.word=(self.word+bytes([ch]))[-64:]
        else:self.word=b''

    def observe(self,y):
        need(type(y) is int and 0<=y<256 and len(self.parser.raw)<321,'byte')
        self._record(self.parser.raw[-EXTRA:],y)
        self.parser.observe(y)

    def experts(self):
        short=self.parser.query()
        raw=self.parser.raw
        kind=role(raw,self.word,self.parser.number is not None)
        rows=list(short.contexts)
        for k in range(6,min(len(raw),EXTRA)+1):
            rows.append(self.long.get(raw[-k:],{}))
        c,d=ppm(reversed(short.contexts))
        lc,ld=ppm(reversed(rows))
        # Two matched arms differ only in the underlying static probability table.
        g=np.stack([short._struct(short.physical),short._struct(short.direct)])
        out=np.empty((2,len(EXPERTS),256))
        small=.65*c+.35*d
        large=.65*lc+.35*ld
        out[:,0]=short.alpha*g+(1-short.alpha)*small
        out[:,1]=g
        out[:,2]=c
        out[:,3]=d
        out[:,4]=.5*g+.5*small
        out[:,5]=lc
        out[:,6]=ld
        out[:,7]=.5*g+.5*large
        if self.word and kind in (3,4,5,6,7):
            # Ordinary identifiers can continue with underscores or letters. Use only
            # previously observed next characters at this exact token prefix.
            hits=self.dictionary.get(self.word,{})
            strength=1+.5*len(hits)
            out[:,8]=(.25*g+.50*large+.25*NAME_PRIOR)*strength
            for y,count in hits.items():out[:,8,y]+=count
            out[:,8]/=strength+sum(hits.values())
        else:out[:,8]=out[:,7]
        need(np.min(out)>0 and np.max(abs(out.sum(2)-1))<1e-12,'expert law')
        return kind,out


def trajectory(block,weights):
    need(type(block) is bytes and len(block)==385,'window')
    state=Local(block[:64],weights)
    state.observe(block[64])
    labels=np.empty(320,np.uint8)
    scores=np.empty((320,2,len(EXPERTS)))
    for t in range(320):
        r,law=state.experts()
        y=block[t+65]
        labels[t]=r
        scores[t]=law[:,:,y]
        state.observe(y)
    return labels,scores
