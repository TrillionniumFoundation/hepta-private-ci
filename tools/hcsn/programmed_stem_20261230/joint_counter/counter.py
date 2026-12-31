"""A virtual reservation. No function here opens a device or delegates an external action."""
from dataclasses import dataclass,replace
from hashlib import sha256
from pathlib import Path
import re
import sys
import numpy as np
from box import Note,Counter

HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]
sys.path[:0]=[str(HERE.parent/'joint_coeff'),str(HERE.parent/'joint_temporal'),str(HERE.parent)]
import codec
import model
from controls import Table
from quantity_symbolic import Solver
from quantity_symbolic.field import NBITS

LAYER='aa06733096f99033f3307446a7eb5c23272a0ff32f9838901b3bad4ab37e5b5d'
CUE=re.compile(r'(等[差比]数列，首项为□，公([差比])为([1-3])，求(前([2-6])项和|a_([2-6])))。限额([1-9][0-9]{0,3})。')


def guard(ok):
    if not ok:
        raise ValueError('unsupported request')


def read_layer():
    raw=(BASE/'work/binding/visual34.u8').read_bytes()
    guard(sha256(raw).hexdigest()==LAYER)
    bits=np.frombuffer(raw,'u1')
    guard(len(bits)==71680 and bits.max()<=1)
    return bits


def parts(bits):
    text=np.packbits(bits[35840:35840+NBITS],bitorder='little').tobytes()
    clock=bits[model.OFFSET:model.OFFSET+model.BITS]
    return text,clock


@dataclass(frozen=True)
class Outcome:
    result:str
    value:int=-1
    serial:int=-1
    stage:int=0
    binding:bool=False
    code:int=-1
    completed_locally:bool=False
    void_read:bool=False
    retired:bool=False
    external_actions:int=0
    authority:str='DENY_ALL'


class Local:
    def __init__(self):
        self.box=Counter()
        self.writes=0

    def exchange(self,request):
        self.writes+=1
        return self.box.receive(request)


class Desk:
    def __init__(self):
        bits=read_layer()
        self.image=codec.open_layer(bits.reshape(2560,28))
        self._text,self._time=parts(bits)
        self._ids=self.image.ids
        self.table=Table()
        self.reset()

    def reset(self):
        self.image.ids=self._ids
        self.solver=Solver(self._text)
        self.clock=model.Reader(self._time)

    def edit(self,arm):
        self.reset()
        if arm=='rate6':
            out=bytearray(self._text)
            bit=37*5+14
            out[bit//8]^=1<<(bit%8)
            self.solver=Solver(bytes(out))
        elif arm=='lifetime':
            self.clock=model.Reader(model.edit_duration(self._time,0,0))
        elif arm=='rotate':
            self.image.ids=(self._ids+1)%10
        elif arm=='direct':
            self.solver=Solver()
            self.clock=self.table
        elif arm in ('no_clock','no_cancel','no_ticket','no_context','refresh'):
            self.clock=model.Reader(self._time,arm=arm)
        else:
            guard(arm in ('full','plain','forced','blind'))

    def digits(self,images,arm='full'):
        found=[]
        for i in range(0,len(images),64):
            votes=self.image.predict(images[i:i+64])
            branch='plain' if arm in ('plain','direct') else 'signed'
            for h in votes[branch]:
                found.append(int(h.name) if arm=='forced' and h.name else self.image.decision(h))
        return found

    def plan(self,x,query,serial,c=0,t=0):
        if type(x) is not int or not 0<=x<=9:
            return 'vision',None
        if type(query) is not str or len(query)>120:
            return 'text',None
        m=CUE.fullmatch(query)
        if not m or m[1][1]!=m[2]:
            return 'text',None
        gp=m[2]=='比'
        d,n,cap=int(m[3]),int(m[5] or m[6]),int(m[7])
        if gp and d<2 or cap>3999:
            return 'text',None
        kind=2*int(gp)+int(bool(m[6]))
        answer=self.solver.answer(m[1].replace('□',str(x)))
        if not answer or not re.fullmatch('[0-9]{1,4}',answer):
            return 'solver',None
        total=int(answer)
        if not 1<=total<=cap:
            return 'policy',None
        p=Note(serial,c,t,kind,x,d,n,cap,total)
        guard(p.valid())
        return 'request',p

    def run(self,image,text,serial,*,channel=None,context=0,ticket=0):
        # No real UI fallback. The default is a fresh local in-memory simulation.
        x=self.digits([image])[0]
        status,note=self.plan(x,text,serial,context,ticket)
        if not note:
            return Outcome(status)
        return self.process(note,Local() if channel is None else channel)

    def process(self,p,channel,*,event='ok',blind=False):
        guard(event in EVENTS)
        timer=self.clock
        timer.reset()
        c,g=p.context,p.ticket
        wire=p
        if event=='amount':
            wire=replace(p,amount=p.amount+1)
        if event=='route':
            wire=replace(p,context=c^1)
        stage,received=Note.unpack(channel.exchange(wire.wire(1)))
        guard(stage in (1,4))
        if event=='changed':
            received=replace(received,amount=received.amount+1)
        if event=='stale':
            received=replace(received,serial=received.serial%9999+1)
        match=stage==1 and received==p
        if stage==4:
            return Outcome('app_refused',p.amount,p.serial,stage,False)
        # Stage is an untrusted assertion. A transport mismatch writes a negative event.
        evidence=match or blind
        timer.step(c,g,2 if evidence else 1,0)
        wait=(5*c+3)%16
        if event=='cancel':
            timer.step(c,g,4,0)
        if event=='duplicate':
            timer.step(c,g,2,wait)
        if event!='missing':
            dt=wait+1 if event=='late' else wait if event=='edge' else 1
            timer.step(c^int(event=='neighbor'),g^int(event=='other'),3,dt)
        code=timer.step(c,g,0,0)
        done=False
        if code==1 and evidence:
            state,ack=Note.unpack(channel.exchange(p.wire(2)))
            done=state==2 and ack==p
        # Void even after a positive result. An undo does not require the same model gate.
        state,void=Note.unpack(channel.exchange(p.wire(3)))
        cancelled=state==3 and void.serial==p.serial and void==wire
        timer.step(c,g,4,0)
        retired=timer.step(c,g,0,0)==2
        return Outcome('reserved' if done else 'held',p.amount,p.serial,stage,match,code,
                       done,cancelled,retired)


EVENTS=('ok','edge','late','other','neighbor','missing','cancel','duplicate','amount','route',
        'changed','stale')
