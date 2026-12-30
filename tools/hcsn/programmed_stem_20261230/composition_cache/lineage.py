"""Revision-bound numeric caches over the unmodified composition.Program readout."""
from collections import OrderedDict
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
from threading import RLock

import numpy as np

HERE=Path(__file__).resolve().parent
BASE=HERE.parent/'composition'
sys.path.insert(0,str(BASE))
LOCK='028e2f557c405e842ba00a0ae3a99ab12cbbbea0c76b88207a6de9d979064cdb'


def require(test):
    if not test:
        raise ValueError('invalid snapshot or binding')


def code_id():
    raw=(BASE/'FREEZE.json').read_bytes()
    require(sha256(raw).hexdigest()==LOCK)
    for path,pin in json.loads(raw).items():
        require(sha256((BASE/path).read_bytes()).hexdigest()==pin)


code_id()
from model import Program,PINS
import hia_theta
tempfile.tempdir=str(HERE)


def digest(data):
    return sha256(json.dumps(data,sort_keys=True,ensure_ascii=True,separators=(',',':'),
                             allow_nan=False).encode('ascii')).hexdigest()


def make(mapping,arm):
    p=Program(arm)
    require(len(mapping)==4 and all(type(i) is int and 0<=i<4 for i in mapping))
    token=p.w['token'].copy()
    token[:4]=p.w['token'][list(mapping)]
    token.flags.writeable=False
    p.w={**p.w,'token':token}
    return p


def bind(program):
    profile=dict(protocol='composition-cache.v1',runtime=sha256(Path(__file__).read_bytes()).hexdigest(),
        source=LOCK,models=PINS,backend=program.arm,dt=program.dt,configuration=program.cfg,
        hia=[hia_theta.ELF_SHA,hia_theta.ASM_SHA,hia_theta.CORE_SHA],
        numpy=np.__version__,python=list(sys.version_info[:3]),tensors=list(program.w))
    return program.audit()['weight_sha256'],digest(profile)


@dataclass(frozen=True,slots=True)
class Revision:
    recipient:str
    version:int
    depth:int
    parent:int
    weights:str
    compiler:str


@dataclass(frozen=True,slots=True)
class Ticket:
    revision:Revision
    serial:int


@dataclass(frozen=True,slots=True)
class Key:
    revision:Revision
    tokens:tuple


@dataclass(frozen=True,slots=True)
class Entry:
    key:Key
    result:object
    tag:str


@dataclass(frozen=True,slots=True)
class Reply:
    ticket:Ticket
    query:str
    output:tuple
    commitment:str


def identity(r):
    return [r.recipient,r.version,r.depth,r.parent,r.weights,r.compiler]


def stamp(k,v):
    return digest([identity(k.revision),k.tokens,v])


def seal(ticket,query,output):
    return digest([identity(ticket.revision),ticket.serial,query,output])


class Table:
    """No public import or disk deserialization. Only internal immutable numeric results."""
    def __init__(self,limit):
        require(type(limit) is int and limit>0)
        self._lock=RLock()
        self._limit=limit
        self._rows=OrderedDict()

    @staticmethod
    def valid(key,entry):
        require(type(entry) is Entry and type(entry.key) is Key)
        require(entry.key.revision is key.revision and type(entry.key.tokens) is tuple)
        require(1<=len(entry.key.tokens)<=4 and all(type(t) is int and 0<=t<13 for t in entry.key.tokens))
        require(entry.key.tokens==key.tokens and entry.tag==stamp(key,entry.result))
        return entry.result

    def get(self,key):
        with self._lock:
            if key not in self._rows:
                return False,None
            v=self.valid(key,self._rows[key])
            self._rows.move_to_end(key)
            return True,v

    def insert(self,key,value):
        item=Entry(key,value,stamp(key,value))
        with self._lock:
            if key in self._rows:
                require(self.valid(key,self._rows[key])==value)
            self._rows[key]=item
            self._rows.move_to_end(key)
            if len(self._rows)>self._limit:
                self._rows.popitem(last=False)


class Scope:
    """Pins all hits and writes needed by this batch, even when the LRU is evicted."""
    def __init__(self,revision,table,pause):
        self._r=revision
        self._table=table
        self._reads={}
        self._pause=pause

    def __contains__(self,key):
        if key not in self._reads:
            ok,value=self._table.get(Key(self._r,key))
            if not ok:
                return False
            self._reads[key]=value
        return True

    def __getitem__(self,key):
        value=self._reads[key]
        if self._pause is not None:
            hook,self._pause=self._pause,None
            hook()
        return value

    def __setitem__(self,key,value):
        self._table.insert(Key(self._r,key),value)
        self._reads[key]=value


class Family:
    """Each instance is one receiver in this process. Snapshots and generations are immutable."""
    def __init__(self,recipient,limit=4096,arm='hia48'):
        require(type(recipient) is str and 0<len(recipient)<=64 and arm in ('hia48','f64'))
        self._name=recipient
        self._arm=arm
        self._lock=RLock()
        self._bank=Table(limit)
        self._revisions={}
        self._live=Ticket(self._spawn(None,(0,1,2,3)),0)

    def head(self):
        with self._lock:
            return self._live

    def _mapping(self,rev):
        require(type(rev) is Revision and rev.version in self._revisions)
        saved,plan=self._revisions[rev.version]
        require(saved is rev and rev.recipient==self._name)
        return plan

    def _spawn(self,parent,mapping):
        weights,compiler=bind(make(mapping,self._arm))
        r=Revision(self._name,len(self._revisions)+1,0 if parent is None else parent.depth+1,
                   0 if parent is None else parent.version,weights,compiler)
        self._revisions[r.version]=(r,mapping)
        return r

    def fork(self,rev,word,meaning):
        # Destinations are canonical movement channels, not other ongoing edits.
        with self._lock:
            plan=list(self._mapping(rev))
            words=('walk','run','look','jump')
            require(word in words and meaning in words)
            plan[words.index(word)]=words.index(meaning)
            return self._spawn(rev,tuple(plan))

    def publish(self,expected,child):
        with self._lock:
            require(self._live is expected)
            self._mapping(child)
            require(child.parent==expected.revision.version)
            self._live=Ticket(child,expected.serial+1)
            return self._live

    def rollback(self,expected,target):
        with self._lock:
            require(self._live is expected)
            plan=self._mapping(target)
            current=expected.revision
            index=current.parent
            while index and index!=target.version:
                index=self._revisions[index][0].parent
            require(index==target.version)
            # A rollback publishes a fresh child with the old content, never a reused ticket.
            return self.publish(expected,self._spawn(current,plan))

    def run(self,texts,*,at=None,_pause=None):
        # Historical evaluations may retain a valid snapshot from this receiver. Only the
        # current ticket is eligible for receive(). No switch during inference is followed.
        with self._lock:
            ticket=self._live
            if at is None:
                r=ticket.revision
            else:
                r=at
                if r is not ticket.revision:
                    ticket=Ticket(r,-1)
            plan=self._mapping(r)
        require(type(texts) in (list,tuple))
        batch=tuple(texts)
        require(1<=len(batch)<=25000 and all(type(s) is str and len(s)<=1800 for s in batch))
        program=make(plan,self._arm)
        require(bind(program)==(r.weights,r.compiler))
        program.cache=Scope(r,self._bank,_pause)
        result=tuple(program.predict(batch))
        query=digest(batch)
        return Reply(ticket,query,result,seal(ticket,query,result)),program.audit()

    def receive(self,reply,texts):
        require(type(reply) is Reply and type(texts) in (tuple,list))
        query=digest(tuple(texts))
        require(reply.query==query and reply.commitment==seal(reply.ticket,query,reply.output))
        with self._lock:
            require(reply.ticket is self._live)
            return reply.output
