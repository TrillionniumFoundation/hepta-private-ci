"""Isolated synthetic 35-bit symbols at Eye.observe's boundary. No desktop or UI I/O."""
from pathlib import Path
from collections import Counter
from random import Random
from dataclasses import dataclass
import re,hashlib
import numpy as np
from decision import Bellman,pattern

HERE=Path(__file__).resolve().parent
LENS=(HERE.parent/'pixel_cell'/'Lens.java').read_bytes()
assert hashlib.sha256(LENS).hexdigest()=='37b30416d554934d0c09924fa587f849c46c82d1ed0d23d203eaf8d4fd12d7c2'
FONT=tuple(int(x[:-1]) for x in re.search(r'MASK=\{(.*?)\}',LENS.decode())[1].split(','))
CLEAR,SAVE=FONT[-2:]
assert len(FONT)==12


def generate(seed):
    random=Random(seed)
    out=[]
    while len(out)<10:
        x=random.getrandbits(35)
        if x.bit_count()>=9 and all((x^y).bit_count()>=6 for y in (*FONT,*out)):
            out.append(x)
    return tuple(sorted(out))


@dataclass(frozen=True)
class Frame:
    slots:tuple
    echo:tuple
    saved:bool


class Panel:
    def __init__(self,glyphs,labels,seed,bad=None,hidden=False):
        assert sorted(labels)==list(range(10)) and len(set(glyphs))==10
        self.rand=Random(seed)
        self.layout=list(glyphs)+[CLEAR,SAVE]
        self.effects=dict(zip(glyphs,labels))
        self.draft=()
        self.active=False
        self.stores=[]
        self.bad=bad
        self.hidden=hidden
        self.injected=False
        self.clears=self.undo=0
        self.buttons=[]
        self.visible=[]
        self.move()

    def move(self):
        prev=list(self.layout)
        while prev==self.layout:self.rand.shuffle(self.layout)

    def frame(self):
        echo=self.draft
        self.visible.append(echo)
        if self.bad and self.bad[0]==len(self.buttons):
            _,column,substitute=self.bad
            assert echo[column]!=substitute and not self.injected
            echo=echo[:column]+(substitute,)+echo[column+1:]
            self.injected=True
        return Frame(tuple(self.layout),tuple(FONT[x] for x in echo),self.active)

    def press(self,cell):
        assert 0<=cell<12 and len(self.buttons)<32
        glyph=self.layout[cell]
        self.buttons.append(cell)
        if glyph==CLEAR:
            self.undo+=int(self.active)
            self.clears+=1
            self.active=False
            self.draft=()
        elif glyph==SAVE:
            if not self.active and len(self.draft)==4:
                self.active=True
                result=self.draft
                if self.hidden:result=(int(result[0]==0),)+result[1:]
                self.stores.append(result)
        elif not self.active and len(self.draft)<4:
            self.draft+=self.effects[glyph],
        self.move()


def signs(x):return tuple(2*((x>>j)&1)-1 for j in range(35))


class Reader:
    def __init__(self,glyphs,weighted):
        self.keys=glyphs
        self.weighted=weighted
        self.bank=[None]*10
        self.reads=0
        self.inferred=0
        if weighted:
            self.X=np.array([signs(g) for g in glyphs],dtype=np.int16)
            self.W=np.zeros((10,35),np.int16)
        else:self.map={}

    def write(self,glyph,y,infer=False):
        if self.bank[y] is not None or glyph in self.bank:raise Reject()
        if self.weighted:
            self.W[y]=self.X[self.keys.index(glyph)]
            scores=self.X@self.W[y]
            if int((scores==35).sum())!=1:raise Reject()
            self.bank[y]=self.keys[int(scores.argmax())]
        else:
            self.map[y]=glyph
            self.bank[y]=self.map[y]
        self.reads+=1
        self.inferred+=infer

    def fire(self,y):
        if self.weighted:
            # Re-read the actual edited row at each intended action.
            scores=self.X@self.W[y]
            idx=int(scores.argmax())
            if int(scores[idx])!=35:raise Reject()
            return self.keys[idx]
        return self.map[y]

    def reverse(self):
        self.bank=[None]*10
        if self.weighted:
            self.W.fill(0)
            assert not self.W.any()
        else:self.map.clear()


class Reject(Exception):pass


class Controller:
    """Generator receives only target and visible frames, sends current slot numbers."""
    def __init__(self,target,policy,weighted=True,table=None):
        self.target=target
        self.policy=policy
        self.weighted=weighted
        self.table=table
        self.taps=self.probed=0

    def step(self,glyph):
        self.taps+=1
        frame=yield self.slots.index(glyph)
        self.read(frame)

    def read(self,frame):
        if set(frame.slots)!=self.allkeys or len(frame.slots)!=12:raise Reject()
        self.slots=frame.slots
        self.echo=tuple(FONT.index(x) for x in frame.echo)
        self.saved=frame.saved

    def clear(self):
        yield from self.step(CLEAR)
        if self.echo or self.saved:raise Reject()

    def probe(self,g):
        before=self.echo
        yield from self.step(g)
        self.probed+=1
        if self.echo[:-1]!=before or len(self.echo)!=len(before)+1:raise Reject()
        self.r.write(g,self.echo[-1])

    def packed(self):
        for j,g in enumerate(self.symbols[:9]):
            yield from self.probe(g)
            if j in (3,7,8):yield from self.clear()
        self.complete()

    def complete(self):
        free=[g for g in self.symbols if g not in self.r.bank]
        assert len(free)==1
        self.r.write(free[0],self.r.bank.index(None),True)

    def legacy(self):
        for _ in range(10):
            g=next(x for x in self.slots if x in self.symbols and x not in self.r.bank)
            yield from self.probe(g)
            yield from self.clear()

    def adaptive(self):
        t=self.target
        unique=tuple(dict.fromkeys(t))
        while self.echo!=t:
            free=[g for g in self.symbols if g not in self.r.bank]
            if len(free)==1 and any(self.r.bank[y] is None for y in unique):
                self.complete()
                free=[]
            idx=sum(1<<i for i,y in enumerate(unique) if self.r.bank[y] is None)
            v=self.echo==t[:len(self.echo)]
            budget=18-self.taps if self.policy=='cap18' else None
            score=self.table.solve(len(free),idx,len(self.echo),v,budget)
            if score[2]=='probe':
                yield from self.probe(free[0])
            elif score[2]=='next':
                y=t[len(self.echo)]
                yield from self.step(self.r.fire(y))
                if self.echo!=t[:len(self.echo)]:raise Reject()
            elif score[2]=='clear':yield from self.clear()
            else:raise Reject()

    def robust(self):
        # Use the new digit only. A corrupted old slot never counts as a new fact.
        observed=[]
        for j,g in enumerate(self.symbols):
            yield from self.step(g)
            self.probed+=1
            observed.append(self.echo[-1])
            if j in (3,7):yield from self.clear()
        freqs=Counter(observed)
        if len(freqs)!=10:
            if len(freqs)!=9:raise Reject()
            duplicate=next(x for x,n in freqs.items() if n==2)
            missing=next(x for x in range(10) if x not in freqs)
            a,b=[i for i,y in enumerate(observed) if y==duplicate]
            yield from self.step(self.symbols[a])
            self.probed+=1
            answer=self.echo[-1]
            if answer not in (duplicate,missing):raise Reject()
            observed[a if answer==missing else b]=missing
        for g,y in zip(self.symbols,observed):self.r.write(g,y)
        yield from self.clear()

    def run(self,first):
        self.allkeys=set(first.slots)
        self.symbols=tuple(sorted(self.allkeys-{CLEAR,SAVE}))
        self.r=Reader(self.symbols,self.weighted)
        try:
            if len(self.symbols)!=10:raise Reject()
            self.read(first)
            if self.echo or self.saved:raise Reject()
            if self.policy=='legacy':yield from self.legacy()
            elif self.policy=='packed':yield from self.packed()
            elif self.policy=='robust':yield from self.robust()
            elif self.policy in ('mean','cap18'):yield from self.adaptive()
            else:raise Reject()
            if self.policy not in ('mean','cap18'):
                for i,y in enumerate(self.target):
                    yield from self.step(self.r.fire(y))
                    if self.policy!='robust' and self.echo!=self.target[:i+1]:raise Reject()
            if self.echo!=self.target and self.policy=='robust':
                yield from self.step(self.symbols[0])
            if self.echo!=self.target or self.saved:raise Reject()
            yield from self.step(SAVE)
            if self.saved and self.echo!=self.target and self.policy=='robust':
                yield from self.step(self.symbols[0])
            if not self.saved or self.echo!=self.target:raise Reject()
            yield from self.clear()
            return True
        except Reject:
            return False
        finally:
            self.r.reverse()


def play(target,labels,keys,seed,policy,weighted,table,bad=None,hidden=False):
    ui=Panel(keys,labels,seed,bad,hidden)
    ctrl=Controller(target,policy,weighted,table)
    dialog=ctrl.run(ui.frame())
    try:
        cmd=next(dialog)
        while True:
            ui.press(cmd)
            cmd=dialog.send(ui.frame())
    except StopIteration as e:done=e.value
    assert ui.injected==bool(bad)
    wrong=int(bool(ui.stores) and ui.stores!=[target])
    good=int(done and ui.stores==[target] and ui.undo==1 and not ui.active and not ui.draft)
    data=(good,wrong,int(done),len(ui.buttons),ui.clears,ctrl.r.reads,
            ctrl.r.inferred,ctrl.probed,int(ui.active or bool(ui.draft)))
    return data,tuple(ui.buttons),tuple(ui.visible)
