"""Typed recurrent operator head. New 512 x 16 F32 direct edit on the old packet shape."""
import sys,functools,re,unicodedata,json
from pathlib import Path
import numpy as np
from sheet_split import check,canonical,sha,write
import sheet_control as prev
HERE=Path(__file__).resolve().parent
PARENT='b79bdf4bffdf85c7e8c01058e2a4b8862ff22d3de81d8852ecdb68b65f7d9459'
# 16 token classes. Last event is a grounded value. Unrecognized text is class zero.
CLASSES=['','and or where who which that while when but if','greater larger higher more bigger longer older later faster newer further',
 'less lesser fewer smaller lower shorter younger earlier slower','than','above over exceeding exceeds after beyond',
 'below under before beneath','how','many','number count','of',
 'max maximum highest largest greatest biggest most longest latest best furthest fastest oldest top',
 'min minimum lowest smallest least fewest shortest earliest worst slowest youngest',
 'sum sums combined together total altogether added cumulative','avg average averaged mean','']
LEX={word:e for e,group in enumerate(CLASSES)for word in group.split()}
check(sum(len(t.split())for t in CLASSES)==len(LEX),'lex')
def cell(s,e):
    # [state:5][aggregate:3][strength:4][comparison:2][reserved:2]
    nxt=agg=power=comp=0
    if e==15:
        comp=int(5<=s<15)+2*int(15<=s<25)
    elif e==1:pass
    elif e==7:nxt=1
    elif e==9:nxt=2
    elif e==8 and s==1:agg,power=3,8
    elif e==10 and s==2:agg,power=3,6
    elif e in (2,3):nxt=e+1
    elif e==4 and s in (3,4):nxt=14 if s==3 else 24
    elif e in (5,6):nxt=14 if e==5 else 24
    elif e in (11,12,13,14):agg,power=(1,2,4,5)[e-11],(10,10,7,12)[e-11]
    elif 5<s<15 or 15<s<25:nxt=s-1
    return (nxt<<11)|(agg<<8)|(power<<4)|(comp<<2)
def matrix():
    key=np.array([cell(s,e)for s in range(32)for e in range(16)],dtype='>u2')
    return (np.unpackbits(key.view('u1')).reshape(512,16).astype('<f4')*2-1).astype('<f4')
def edit():
    w=prev.weights().copy();old=w.copy()
    check(sha(w.tobytes())==PARENT,'parent')
    v=matrix();mask=w!=v
    w[mask]=v[mask]
    patch=dict(shape=list(v.shape),positions=int(mask.sum()),f32=sha(w.tobytes()),
               xor=np.packbits(mask).tobytes().hex(),lex=sha(canonical(LEX)),parent=PARENT)
    w[mask]*=-1
    check(w.tobytes()==old.tobytes(),'undo')
    return patch
def restore(p):
    check(p==edit(),'unexpected lineage')
    w=prev.weights().copy()
    mask=np.unpackbits(np.frombuffer(bytes.fromhex(p['xor']),dtype='u1')).reshape(w.shape).astype(bool)
    w[mask]*=-1
    check(sha(w.tobytes())==p['f32'],'restore')
    return w
class Engine(prev.Native):
    def __init__(self,deps):
        super().__init__(deps)
        from hepta.hia_agent_assembly import assemble_program
        self.program=assemble_program((HERE/'rq_control.hepta').read_text())
        self.reset()
class Head:
    def __init__(self,w,engine=None):
        check(w.dtype==np.dtype('<f4') and w.shape==(512,16) and np.array_equal(w,matrix()),'F32')
        self.table=np.packbits(w>0,axis=1).view('>u2').ravel().astype('i4').tolist()
        self.hia=engine
    def emit(self,s,e,enabled):
        check(0<=s<32 and 0<=e<16 and enabled in (0,1),'state')
        i=16*s+e
        if self.hia is not None:
            a=self.hia('address',s,e);check(a==i,'HIA address')
            i=a
        w=self.table[i];r=w if enabled else w&2047
        if self.hia is not None:
            v=self.hia('response',w,enabled);check(v==r,'HIA response')
            r=v
        return r>>11,(r>>8)&7,(r>>4)&15,(r>>2)&3
    def run(self,events,mode):
        check(mode in ('coupled','reset','reverse','mute'),'mode')
        scores=[0]*6;cond={}
        if mode=='mute':return scores,cond
        order=range(len(events))
        if mode=='reverse':order=reversed(order)
        s=0
        for i in order:
            event=events[i]
            s,k,strength,op=self.emit(s,event,int(mode!='reset'))
            if k:scores[k]+=strength
            if event==15:cond[i]=op
        return scores,cond
