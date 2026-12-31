"""Receiver checks the visual state record and decoded files. No application controls."""
from pathlib import Path
from dataclasses import dataclass
from tempfile import TemporaryDirectory
from apps import demand
from route import Note
from listen import Listener
from observer import inspect
from tasks import phrase


@dataclass(frozen=True)
class Frame:
    card:str
    cell:str
    cell_sha:str
    source_sha:str
    previous:str
    now:str


@dataclass(frozen=True)
class Bundle:
    evidence:Frame
    channel:str
    digest:str
    label:tuple


def validate(record,observed):
    demand(observed.evidence==record,'unrelated record')
    action,z=Note.unpack(record.now)
    demand(record.card==f'{z.serial}{z.kind}{z.x}{z.rate}{z.n}','mixed card')
    demand(record.cell[0]==record.card[0],'mixed register')
    balance=int(record.cell[1:])
    if action==1:
        demand(not record.previous and balance==z.amount==0,'bad initial state')
    elif action==2:
        old,p=Note.unpack(record.previous)
        demand(old==1 and p.serial==z.serial and p.amount==0 and
               balance==z.amount>0,'bad result')
    elif action==3:
        old,p=Note.unpack(record.previous)
        demand(old==2 and p==z and balance==0 and z.amount>0,'bad reversal')
    else:
        raise ValueError('unrecognized event')
    demand(observed.label==(('wait','held','void')[action-1],z.amount),'bad media')


def both(heads,frame,room,listener,rows):
    out=[]
    for name,head in heads.items():
        with TemporaryDirectory(dir=room) as temp:
            path=head.emit(frame.now).save(Path(temp)/'media')
            label,pcm,n,sounded,faults,digest=inspect(path)
            named=Bundle(frame,name,digest,label)
            validate(frame,named)
            goal=phrase(label)
            wide=listener.decode(pcm,'wide',16000)
            fmt=listener.decode(pcm,'format',16000)
            rows.append([name,goal,wide,fmt,n,sounded,faults,digest])
            out.append(named)
    demand(len(out)==2 and out[0].label==out[1].label,'disagree')
    return out
