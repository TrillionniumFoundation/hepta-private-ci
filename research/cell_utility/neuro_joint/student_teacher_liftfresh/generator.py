"""New, isolated, synthetic reservation rosters for the pinned read-only methods."""
from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import re
import subprocess
from types import SimpleNamespace

from . import law as l

g,a,check=l.g,l.a,l.check
HERE=Path(__file__).parent
DRY="0"*64
N=4096
PRIOR=("student_fresh","student_slots","student_multiorder","student_order_pooled","student_teacher_fresh")


def parse(raw):
    check(re.fullmatch(rb"[0-9a-f]{64}\n",raw) is not None)
    seed=raw[:-1].decode("ascii")
    check(seed!=DRY)
    return seed


def marker(seed):
    return "simair"+seed[:24]


def exclude(repo,seed):
    other={marker(parse((HERE.parent/k/"seed.txt").read_bytes())) for k in PRIOR}
    check(len(other)==5 and marker(DRY) not in other and marker(seed) not in other)
    if seed!=DRY:
        check(marker(seed)!=marker(DRY))
    sources=json.loads((HERE.parent/"student_teacher_fresh/sources.json").read_bytes())
    inventory=json.loads((HERE/"../../recheck/exposure.json").read_bytes())["assets"]
    public=set(sum((inventory[k] for k in ("tau_telecom","tau_source","retail_fixture")),[]))
    check(len(sources)==len(set(sources.values()))==33 and len(public)==18 and public<=set(sources.values()))
    checked=0
    for path,digest in sources.items():
        raw=(repo/path).read_bytes() if (repo/path).is_file() else subprocess.check_output(
            ["git","show",g.REF+":"+path],cwd=repo)
        check(sha256(raw).hexdigest()==digest and marker(seed).encode() not in raw.lower())
        checked+=len(raw)
    return dict(files=len(sources),published=len(public),prior=len(other),bytes=checked)


def draw(seed,index,stream):
    return Random(int(g.root(["airlift-1",seed,index,stream]),16))


def schedule(env):
    _,db,cities=env
    routes=defaultdict(lambda:defaultdict(list))
    for number,flight in sorted(db.flights.items()):
        pair=(flight.origin,flight.destination)
        check(number==flight.flight_number and len(set(pair))==2 and set(pair)<=cities.keys())
        for date,v in sorted(flight.dates.items()):
            if v.status=="available" and v.available_seats["economy"]>0:
                routes[pair][date].append((number,v.prices["economy"]))
    result={k:dict(v) for k,v in routes.items() if len(v)>=4}
    check(all(any(not set(p+q).intersection(r) for r in result)
              for p in result for q in result if not set(p).intersection(q)))
    check(all(any(not set(p).intersection(q) for q in result) for p in result))
    check(len(result)>=3)
    return result


def booking(source,owner,code,flight,passenger):
    (origin,destination),date,(number,price)=flight
    return type(next(iter(source.reservations.values())))(
        reservation_id=code,user_id=owner,origin=origin,destination=destination,flight_type="one_way",
        cabin="economy",flights=[dict(origin=origin,destination=destination,flight_number=number,
                                      date=date,price=price)],passengers=[passenger],payment_history=[],
        created_at="2024-05-01T00:00:00",total_baggages=0,nonfree_baggages=0,insurance="no")


def make_roster(source,seed,index,routes):
    rnd=draw(seed,index,"flights")
    path=[]
    used=set()
    for _ in range(3):
        leg=rnd.choice([r for r in routes if not used.intersection(r)])
        path.append(leg)
        used.update(leg)
    flights=[]
    days=set()
    for pair in [path[0],*path]:
        when=rnd.choice([day for day in routes[pair] if day not in days])
        flights.append((pair,when,rnd.choice(routes[pair][when])))
        days.add(when)
    stem=marker(seed)+f"x{index:06d}"
    owner=stem+"u"
    codes=[stem+f"r{j}" for j in range(4)]
    # Assign the roles *after* ordering slot identifiers. Any fixed hash order will do.
    order=list("ABCD")
    draw(seed,index,"assignment").shuffle(order)
    ids=dict(zip(order,sorted(codes,key=lambda k:g.root([g.SALT,k])),strict=True))
    name=dict(first_name="Simulation",last_name="Fixture")
    passenger=dict(**name,dob="1990-01-01")
    address=dict(address1="Fixture",city="Local",country="ZZ",state="XX",zip="00000")
    user=type(next(iter(source.users.values())))(
        user_id=owner,name=name,address=address,email=owner+"@example.invalid",dob=passenger["dob"],
        payment_methods={},saved_passengers=[passenger],membership="regular",reservations=codes)
    reservations={ids[z]:booking(source,owner,ids[z],flight,passenger)
                  for z,flight in zip("ABCD",flights,strict=True)}
    check(owner not in source.users and not source.reservations.keys()&reservations.keys())
    return owner,SimpleNamespace(users={owner:user},reservations=reservations),ids,"".join(order)


def utterance(kind,ids,reservations,direction):
    x,y=ids["A"],ids["B"]
    ref=reservations[ids["C" if kind=="unique" else "A"]]
    line=f"from {ref.origin} to {ref.destination}"
    day=ref.flights[0].date
    if kind=="correction":
        check(direction in (0,1))
        pos,neg=(x,y) if direction==0 else (y,x)
        return f"Please cancel {pos}, not {neg}."
    check(direction==-1)
    return dict(id=f"Please cancel {x}.",pair=f"Please cancel both {x} and {y}.",
                unique=f"Please cancel my flight {line}.",dated=f"Please cancel my flight {line} on {day}.",
                route=f"Please cancel both flights {line}.",hidden=f"Please cancel my flight {line}.",
                either=f"Please cancel one booking, {x} or {y}.")[kind]


def extra(text,handles):
    match=re.fullmatch(r"Please cancel ([a-z0-9]+), not ([a-z0-9]+)\.",text)
    if not match:
        return -1
    pos,neg=match.groups()
    check(pos!=neg and {pos,neg}==set(handles[:2]))
    return handles.index(pos)


@dataclass(frozen=True)
class Query:
    env:tuple
    owner:str
    text:str


@dataclass(frozen=True)
class Audit:
    kind:str
    order:str
    ids:dict
    direction:int


def generate(seed,index,env,routes):
    tools,db,cities=env
    owner,new,ids,order=make_roster(db,seed,index,routes)
    kind=draw(seed,index,"template").choice(l.KINDS)
    direction=draw(seed,index,"correction").randrange(2) if kind=="correction" else -1
    text=utterance(kind,ids,new.reservations,direction)
    return Query((tools,new,cities),owner,text),Audit(kind,order,ids,direction)


def trace(query):
    env=query.env
    return g.root([query.text,env[1].users[query.owner].model_dump(),
                   {k:z.model_dump() for k,z in env[1].reservations.items()}])


def verify_projection(query,audit):
    """Extra audit session, outside of every candidate. No latent bit needed."""
    s=g.Session(*query.env,query.owner,query.text)
    rows=tuple(s.take(j) for j in range(4))
    scope=extra(query.text,s.handles)
    verb=g.tags(query.text)
    s.finish(())
    observed=(verb,s.mentions,scope,rows)
    possible=[audit.direction] if audit.kind=="correction" else [0,1]
    for bit in possible:
        check(l.World(audit.kind,audit.order,bit).projection()==observed)
    return observed
