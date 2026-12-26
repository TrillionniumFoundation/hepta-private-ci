"""Fresh local τ² TelecomDB fixtures. Never returns a target set, score or queue meaning."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import subprocess

from .cell import TERMS,check
from ..student_teacher_lines import gateway as u

HERE=Path(__file__).parent
N=4096
ROUNDS=4
PEERS=3
MODES=("aligned","inverted","unregistered")
UNKNOWN="unlisted"
PRIOR=(*u.PRIOR,"student_teacher_lines","student_teacher_crosscell","student_teacher_crossonline")
DRY="0"*64


def namespace(seed):
    return "simvoc"+seed[:24]


def exclude(repo,seed):
    prior={u.parse((HERE.parent/k/"seed.txt").read_bytes())[:24] for k in PRIOR}
    check(len(prior)==len(PRIOR)==9 and seed[:24] not in prior and DRY[:24] not in prior)
    check(seed==DRY or namespace(seed)!=namespace(DRY))
    sources=json.loads((HERE.parent/"student_teacher_fresh/sources.json").read_bytes())
    inventory=json.loads((HERE/"../../recheck/exposure.json").read_bytes())["assets"]
    published=set(sum((inventory[k] for k in ("tau_telecom","tau_source","retail_fixture")),[]))
    check(len(sources)==len(set(sources.values()))==33 and len(published)==18)
    check(published<=set(sources.values()))
    size=0
    for path,digest in sources.items():
        raw=(repo/path).read_bytes() if (repo/path).is_file() else subprocess.check_output(
            ["git","show",u.g.REF+":"+path],cwd=repo)
        check(sha256(raw).hexdigest()==digest and namespace(seed).encode() not in raw.lower())
        size+=len(raw)
    return dict(archives=len(sources),published=len(published),previous=len(prior),bytes=size)


@dataclass(frozen=True)
class Request:
    db:object
    owner:str
    text:str


def code(seed,group):
    return Random(bytes.fromhex(seed)+b"/service/v1/"+group.to_bytes(2,"big")).choice(TERMS)


def new(seed,group,turn,user,inverted,environment):
    check(0<=group<N and 0<=turn<ROUNDS and 0<=user<PEERS)
    _,ns,plans,_=environment
    cue=code(seed,group)
    idx=(group*ROUNDS+turn)*PEERS+user
    rng=Random(bytes.fromhex(seed)+b"/roster/v1/"+idx.to_bytes(4,"big"))
    stem=namespace(seed)+str(int(inverted))+f"x{idx:06d}"
    owner="C"+stem
    ids=["L"+stem+str(j) for j in range(4)]
    order=list(range(4))
    rng.shuffle(order)
    layout=rng.sample(plans,3)
    assignment=[layout[0],*layout]
    # Before shuffling, first and second are exchangeable on group membership.
    # Randomly assign the forced status within this pair. Complement all statuses under drift.
    active=[bool(rng.getrandbits(1)) for _ in ids]
    active[rng.randrange(2)]=cue in ("cancel","change")
    lines=[]
    for i,pos in enumerate(order):
        on=active[pos]^bool(inverted)
        lines.append(ns["Line"](line_id=ids[i],phone_number="V"+stem+str(i),
                     plan_id=assignment[pos].plan_id,status="Active" if on else "Suspended"))
    customer=ns["Customer"](customer_id=owner,full_name="Simulated Subscriber",date_of_birth="1991-01-01",
        email=owner+"@example.invalid",phone_number="V"+stem+"c",line_ids=ids,account_status="Active",
        address=dict(street="Fixture",city="Local",state="XX",zip_code="00000"),created_at="2025-01-01T00:00:00")
    db=ns["TelecomDB"](plans=plans,customers=[customer],lines=lines)
    text=f"Find all lines using {layout[0].name} in the {cue} queue."
    return Request(db,owner,text)
