"""Read-only views of four fixed τ-bench airline tools. No archived commands are dispatched."""
from hashlib import sha1, sha256
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import NamedTuple
from dataclasses import dataclass, field
import json, os, subprocess, sys

D=Path(__file__).resolve().parent
TAU=Path(os.environ.get("TAU_DATA_GIT",D/"../../tau_base")).resolve()
REV="59a200c6d575d595120f1cb70fea53cef0632f6b"
PINS={
 "tool.py":"067d8636c68b4e14fbc14c49df1c7b56e96d44c3",
 "airline/tools/get_user_details.py":"db6e72f27200514f104b017c0a5dda8800b6c41b",
 "airline/tools/get_reservation_details.py":"b3ba46aef20f86bd13bc586c42ed9c1b0fa286c2",
 "airline/tools/search_direct_flight.py":"3dfa8e0f7cc11b4d474dd79fd1bc7bc1bb28d800",
 "airline/tools/search_onestop_flight.py":"098fa780a7bd3ee7912323e477525727d19c70fb",
 "airline/data/users.json":"3c611cebf115a65ffecaf8c7f362e007b4739228",
 "airline/data/reservations.json":"d3e77598bf90486a2805a19332996ec9713295b5",
 "airline/data/flights.json":"ecfc0351cb211cf2601317f14c6dd105ee163a30"}
MANIFEST="1630572806c6fb82a803bd24c4a7dad9f830e046aae11e196e8f843133ed7489"
KINDS=('U','B','D','C','F')
FILTERS=('all','one_way','round_trip')
BUDGET=64

def require(ok,msg):
    if not ok:raise ValueError(msg)

def canonical(o):
    return json.dumps(o,sort_keys=True,separators=(',',':'),allow_nan=False).encode()

def source(k):
    raw=subprocess.check_output(['git','-C',str(TAU),'show',REV+':tau_bench/envs/'+k])
    require(sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==PINS[k],'source pin')
    return raw

OLD=b'result2.update(flight2["dates"][date])'
NEW=b'result2.update(flight2["dates"][date2])'
PATCH_SHA256='a118e342b85fe7541c046a29ff1474cf91b14c509a6bd4c2258dd67dc11b4d70'
def tools():
    require('tau_bench' not in sys.modules,'use fresh python')
    with TemporaryDirectory() as path:
        root=Path(path)/'tau_bench'/'envs'
        base=root/'airline'/'tools'
        base.mkdir(parents=True)
        for d in (root.parent,root,base.parent,base):
            (d/'__init__.py').write_bytes(b'')
        for k in PINS:
            if k.endswith('.py'):(root/k).write_bytes(source(k))
        # Separate file in a temporary source tree. Original and corrected functions coexist.
        src=(base/'search_onestop_flight.py').read_bytes()
        require(src.count(OLD)==1,'wrong patch site')
        alt=src.replace(OLD,NEW)
        require(sha256(alt).hexdigest()==PATCH_SHA256,'corrected source')
        (base/'corrected.py').write_bytes(alt)
        sys.path.insert(0,path)
        try:
            out={}
            for key,mod in zip(KINDS,('get_user_details','get_reservation_details',
                                       'search_direct_flight','search_onestop_flight')):
                x=import_module('tau_bench.envs.airline.tools.'+mod)
                require(Path(x.__file__).parent==base,'import path')
                out[key]=getattr(x,''.join(s.title() for s in mod.split('_'))).invoke
            altmod=import_module('tau_bench.envs.airline.tools.corrected')
            require(Path(altmod.__file__).parent==base,'import path')
            out['K']=altmod.SearchOnestopFlight.invoke
            return out
        finally:sys.path.pop(0)

def ident(uid):
    return sha256(('hepta4379tauV1|airline|'+uid).encode()).hexdigest()

def load():
    raw=(D.parent/'teacher'/'manifest.json').read_bytes()
    require(sha256(raw).hexdigest()==MANIFEST,'manifest')
    splits=json.loads(raw)['ids']['airline']
    data={k:json.loads(source('airline/data/'+k+'.json')) for k in ['users','reservations','flights']}
    people={ident(k):k for k in data['users']}
    roster=sum(splits.values(),[])
    require(len(people)==500 and len(set(roster))==len(roster)==34 and
            set(roster)<=people.keys(),'split membership')
    splits['extra']=sorted(people.keys()-set(roster))
    return data,{part:[people[h] for h in keys] for part,keys in splits.items()},tools()

class Action(NamedTuple):
    kind:str
    i:int=-1
    shift:int=0

class Booking(NamedTuple):
    origin:str
    destination:str
    day:int
    cabin:str
    group:int
    category:str
    original:tuple
    cap:int

class Witness(NamedTuple):
    kind:str
    shift:int
    legs:tuple
    price:int

@dataclass
class View:
    segment:str
    n:int|None=None
    records:dict=field(default_factory=dict)
    observations:dict=field(default_factory=dict)
    winners:dict=field(default_factory=dict)
    last:str='S'
    def eligible(self,i):
        b=self.records[i]
        return 16<=b.day<=29 and self.segment in ('all',b.category)
    def candidates(self):
        # Bind only to actual observed slots. No progress, repetition or order filter.
        yield Action('U')
        if self.n is not None:
            for i in range(self.n):yield Action('B',i)
        for i in sorted(self.records):
            for k in ('D','C'):
                for s in (0,1):yield Action(k,i,s)
        yield Action('F')
    def seen(self,a):
        if a.kind=='U':return self.n is not None
        if a.kind=='B':return a.i in self.records
        return a in self.observations
    def pending(self,i):
        return self.eligible(i) and i not in self.winners and any(
            Action(k,i,t) not in self.observations for k in 'DC' for t in (0,1))
    def accept(self,a,value):
        require(not self.seen(a),'duplicate input')
        if a.kind=='U':self.n=value
        elif a.kind=='B':self.records[a.i]=value
        else:
            require(a.kind in 'DC' and a.i in self.records,'unbound result')
            self.observations[a]=value
            if value is not None:self.winners.setdefault(a.i,value)
        self.last=a.kind
    def answer(self):
        # No oracle call. A provisional negative or an incomplete roster is rejected by grading.
        return {i:self.winners.get(i) for i in self.records if self.eligible(i)}

class Environment:
    def __init__(self,data,methods,uid,corrected=True):
        # Only synthetic slot indices go into the tool views. No names, addresses,
        # booking keys, traveler identities, or payment information leave these tables.
        self.methods=dict(methods,C=methods["K"]) if corrected else methods
        self.flights={'flights':data['flights']}
        keys=data['users'][uid]['reservations']
        self.roster={'users':{'self':{'reservations':list(range(len(keys)))}}}
        rows={}
        for i,key in enumerate(keys):
            v=data['reservations'][key]
            require(v['user_id']==uid,'invalid membership')
            rows[i]={k:v[k] for k in ('origin','destination','flight_type','cabin','flights')}
            rows[i]['group']=len(v['passengers'])
        self.table={'reservations':rows}
    def read(self,v,a,allow_overnight_transfer=True):
        method=self.methods[a.kind]
        if a.kind=='U':
            slots=json.loads(method(self.roster,'self'))['reservations']
            require(slots==list(range(len(slots))),'bad slots')
            return len(slots)
        if a.kind=='B':
            require(v.n is not None and 0<=a.i<v.n,'unbound reservation')
            x=json.loads(method(self.table,a.i))
            legs=x['flights']
            end=next(j+1 for j,r in enumerate(legs) if r['destination']==x['destination'])
            date=legs[0]['date']
            require(date.startswith('2024-05-') and 1<=end<=2,'outside data schema')
            return Booking(x['origin'],x['destination'],int(date[-2:]),x['cabin'],
                           x['group'],x['flight_type'],tuple(z['flight_number'] for z in legs[:end]),
                           sum(z['price'] for z in legs[:end]))
        b=v.records[a.i]
        day='2024-05-%02d'%(b.day+a.shift)
        rows=json.loads(method(self.flights,b.origin,b.destination,day))
        hits=[]
        for candidate in rows:
            legs=candidate if isinstance(candidate,list) else [candidate]
            if len(legs)>1 and not allow_overnight_transfer and (
                    legs[0]['date']!=legs[1]['date'] or '+1' in legs[0]['scheduled_arrival_time_est']):
                continue
            if any(leg['available_seats'][b.cabin]<b.group for leg in legs):continue
            seq=tuple(z['flight_number'] for z in legs)
            price=sum(z['prices'][b.cabin] for z in legs)
            if price<=b.cap and (a.shift!=0 or seq!=b.original):
                hits.append(Witness(a.kind,a.shift,seq,price))
        return min(hits,key=lambda w:(w.price,w.legs),default=None)
