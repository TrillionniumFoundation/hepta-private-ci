"""Fixed synthetic permits and pixel-sourced transitions for a disposable ledger."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import sys
import numpy as np
from apps import HERE,demand
sys.path[:0]=[str(HERE.parent/'joint_speech'),str(HERE.parent/'joint_counter'),str(HERE.parent)]
import speech,organ
from box import Note,iterative
from quantity_math.field import Page,edit
from quantity_math.model import Program

PIN='143d69eb1e8c9a148bf3432d9dd0cb90624ee83b6e4082ce876fdf35a724780f'
PERMITS=('10324','21833','32423','43335','50136','61236','72525','83623')
LEARN=tuple(str(i)*5 for i in range(10))+('60291',)
CARD='55555\n'+'\n'.join(LEARN+PERMITS)+'\n'


def open_page(p):
    raw=Path(p).read_bytes()
    demand(sha256(raw).hexdigest()==PIN,'page version')
    bits=np.frombuffer(raw,'u1')
    layer=bits.reshape(2560,28)
    math=Page(np.packbits(bits[68488:70328],bitorder='little').tobytes())
    return math,dict(old=organ.open_layer(layer),new=speech.open_page(layer,25248))


def expressions(z):
    x,r,n=z.x,z.rate,z.n
    return (f'{x}*{n}+{r}*{n}*({n}-1)/2',f'{x}+{r}*({n}-1)',
            f'{x}*({r}^{n}-1)/({r}-1)',f'{x}*{r}^({n}-1)')[z.kind]


def prepare(observed,permit,used,page):
    demand(permit in PERMITS and observed==permit,'not authorized')
    serial,kind,x,d,n=map(int,observed)
    demand(serial not in used,'spent')
    z=Note(serial,0,0,kind,x,d,n,999,0)
    demand(z.valid(),'bad request')
    expr=expressions(z)
    result=Program(page).numeric(expr)
    demand(result.denominator==1 and 1<=result<=z.cap,'domain')
    return z,expr,int(result)


def event(code,z,previous,guard):
    # Derive state and quantity from the visible register and its history.
    serial,amount=divmod(int(code),1000)
    demand(serial==z.serial and len(code)==4,'wrong ledger')
    if previous is None:
        demand(amount==0,'already occupied')
        return z.wire(1)
    old,last=Note.unpack(previous)
    demand(replace(last,amount=0)==z,'wrong history')
    if old==1 and amount>0:
        demand(amount==guard==iterative(z),'wrong value')
        return replace(z,amount=amount).wire(2)
    demand(old==2 and amount==0 and last.amount==guard,'unexpected transition')
    return last.wire(3)
