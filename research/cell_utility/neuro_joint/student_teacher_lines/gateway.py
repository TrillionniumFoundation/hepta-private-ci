"""Frozen local TelecomDB, read-only access to one authorized synthetic account."""
import ast
import datetime
from dataclasses import dataclass
from enum import Enum
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import re
import subprocess
import tomllib
from typing import Any,Dict,List,Optional

from pydantic import BaseModel,ConfigDict

from . import train as t
from prefix import root

a,g,check,HERE=t.a,t.g,t.check,t.HERE
DRY="0"*64
N=4096
KINDS=("id","pair","status","plan","joint","alias","correction","hidden")
MODES=("canonical","literal")
SOURCES={
    "src/tau2/domains/telecom/tools.py":"d9d080a61b99a47523c838fe8036451ff7dfbd285946b3e87554e1033cbac44a",
    "src/tau2/domains/telecom/data_model.py":"f868cbbd344cadf6c376f21976edfa38b8cfe199922748e31eee666f791a0628",
    "data/tau2/domains/telecom/db.toml":"562d647ef9d7df8df91eafd8ee76036e707c8f9e32aaedc4a7fde06975aea2c0",
    "src/tau2/utils/pydantic_utils.py":"618dfc39b619bb0f623151682962ddc52bf2ea70bc2562dded884f118c84b78a",
}
ALLOWED=("get_customer_by_id","_get_line_by_id","get_details_by_id")
PRIOR=(*t.public.y.PRIOR,"student_teacher_liftfresh")


def artifact(repo,path):
    raw=(repo/path).read_bytes() if (repo/path).is_file() else subprocess.check_output(
        ["git","show",g.REF+":"+path],cwd=repo)
    check(sha256(raw).hexdigest()==SOURCES[path])
    return raw


def environment(repo):
    source,schema,data,utils=(artifact(repo,k) for k in SOURCES)
    ns=dict(DB=BaseModel,BaseModel=BaseModel,ConfigDict=ConfigDict,Enum=Enum,Any=Any,Dict=Dict,
            List=List,Optional=Optional,datetime=datetime,__name__="student.local_telecom")
    fields=[z for z in ast.parse(utils).body if isinstance(z,ast.ClassDef) and z.name=="BaseModelNoExtra"]
    fields.extend(z for z in ast.parse(schema).body if
                  isinstance(z,(ast.ClassDef,ast.Assign)) or isinstance(z,ast.ImportFrom) and z.module=="pydantic")
    exec(compile(ast.Module(fields,[]),"local_telecom_schema","exec"),ns)
    [tools]=[z for z in ast.parse(source).body if isinstance(z,ast.ClassDef) and z.name=="TelecomTools"]
    methods=[z for z in tools.body if isinstance(z,ast.FunctionDef) and z.name in ALLOWED]
    check(len(methods)==len(ALLOWED))
    for method in methods:
        method.decorator_list=[]
    exec(compile(ast.Module(methods,[]),"local_telecom_read","exec"),ns)
    api=type("LocalTelecom",(),{name:ns[name] for name in ALLOWED})
    # No existing subscriber record enters the generated database.
    plans=[ns["Plan"].model_validate(z) for z in tomllib.loads(data.decode())["plans"]]
    catalog={p.plan_id:g.host.words(p.name) for p in plans}
    check(len(catalog)==5 and all(len(v)==2 for v in catalog.values()))
    return api,ns,plans,catalog


def parse(raw):
    return t.public.y.parse(raw)


def marker(seed):
    return "simlines"+seed[:24]


def exclude(repo,seed):
    previous={parse((HERE.parent/k/"seed.txt").read_bytes())[:24] for k in PRIOR}
    check(len(previous)==6 and seed[:24] not in previous and DRY[:24] not in previous)
    check(seed==DRY or seed[:24]!=DRY[:24])
    sources=json.loads((HERE.parent/"student_teacher_fresh/sources.json").read_bytes())
    inventory=json.loads((HERE/"../../recheck/exposure.json").read_bytes())["assets"]
    public=set(sum((inventory[k] for k in ("tau_telecom","tau_source","retail_fixture")),[]))
    check(len(sources)==len(set(sources.values()))==33 and len(public)==18 and public<=set(sources.values()))
    size=0
    for path,digest in sources.items():
        raw=(repo/path).read_bytes() if (repo/path).is_file() else subprocess.check_output(
            ["git","show",g.REF+":"+path],cwd=repo)
        check(sha256(raw).hexdigest()==digest and marker(seed).encode() not in raw.lower())
        size+=len(raw)
    return dict(archives=len(sources),previous=len(previous),published=len(public),bytes=size)


def draw(seed,index,kind):
    return Random(int(root([t.SALT,seed,index,kind]),16))


def alternate(text):
    return text.replace(" active "," live ").replace(" suspended "," paused ").replace(
        " all "," every ").replace(" both "," the duo of ")


def restore(text):
    return text.replace(" live "," active ").replace(" paused "," suspended ").replace(
        " every "," all ").replace(" the duo of "," both ")


def tags(text):
    words=g.host.words(text)
    many=bool(words & a.a.policy.MANY)
    return " ".join(term for term,on in (("cancel","active" in words),
        ("return","suspended" in words),("also",many)) if on)


@dataclass(frozen=True)
class Query:
    tools:object
    db:object
    catalog:dict
    owner:str
    canonical:str
    literal:str


@dataclass(frozen=True)
class Meta:
    kind:str
    identifiers:dict
    requested:str
    excluded:str


def generate(seed,index,env):
    api,ns,plans,catalog=env
    stem=marker(seed)+f"x{index:06d}"
    owner="C"+stem
    codes=["L"+stem+str(j) for j in range(4)]
    aliases=["V"+stem+str(j) for j in range(4)]
    order=list("ABCD")
    draw(seed,index,"order").shuffle(order)
    draw(seed,index,"alias").shuffle(aliases)
    ids=dict(zip(order,sorted(codes,key=lambda k:root([t.SALT,k])),strict=True))
    chosen=draw(seed,index,"catalog").sample(plans,3)
    allocation=dict(zip("ABCD",(chosen[0],chosen[1],chosen[0],chosen[2]),strict=True))
    lines={z:ns["Line"](line_id=ids[z],phone_number=aliases[j],plan_id=allocation[z].plan_id,
                         status="Active" if z in "AB" else "Suspended")
           for j,z in enumerate("ABCD")}
    customer=ns["Customer"](customer_id=owner,full_name="Simulation Fixture",date_of_birth="1990-01-01",
        email=owner+"@example.invalid",phone_number="V"+stem+"c",line_ids=codes,account_status="Active",
        address=dict(street="Fixture",city="Local",state="XX",zip_code="00000"),created_at="2025-01-01T00:00:00")
    db=ns["TelecomDB"](plans=plans,customers=[customer],lines=[lines[z] for z in order])
    kind=draw(seed,index,"template").choice(KINDS)
    rng=draw(seed,index,"assignment")
    first,other=rng.sample("ABCD",2)
    if kind in ("status","joint","hidden"):
        first=rng.choice("AC")
    status=lines[first].status.value.lower()
    x,y=ids[first],ids[other]
    canonical=dict(id=f"Please identify line {x}.",pair=f"Please identify both lines {x} and {y}.",
        status=f"Please identify all {status} lines.",
        plan=f"Please identify all lines using the {chosen[0].name} offer.",
        joint=f"Please identify the {status} line using the {chosen[0].name} offer.",
        alias=f"Please identify my line known as {lines[first].phone_number}.",
        correction=f"Please identify {x}, do not include {y}.",
        hidden=f"Please identify my {status} line.")[kind]
    literal=alternate(canonical)
    check(restore(literal)==canonical)
    return Query(api,db,catalog,owner,canonical,literal),Meta(kind,ids,first,other)


def digest(query):
    return root([query.canonical,query.literal,query.db.model_dump_json()])


def correction(text,handles):
    match=re.fullmatch(r"Please identify (L[a-z0-9]+), do not include (L[a-z0-9]+)\.",text)
    if not match:
        return None
    yes,no=match.groups()
    check(yes!=no and {yes,no}==set(handles[:2]))
    return handles.index(yes)


class Session:
    def __init__(self,query,text):
        tools=query.tools()
        tools.db=query.db
        account=tools.get_customer_by_id(query.owner)
        roster=account.line_ids
        check(account.customer_id==query.owner and len(set(roster))==len(roster)==4)
        check(len(tools.db.customers)==1 and set(roster)=={v.line_id for v in tools.db.lines})
        marked={key for key in roster if g.host.mentioned(text,key)}
        self.handles=tuple(sorted(roster,key=lambda k:(k not in marked,root([t.SALT,k]))))
        self.mentions=tuple(k in marked for k in self.handles)
        self.tokens=g.host.words(text)
        self.catalog=query.catalog
        self.tools=tools
        self.count=0
        self.closed=False

    def take(self,j):
        check(not self.closed and type(j)==int and j==self.count and j<4)
        code=self.handles[j]
        check(code.startswith("L"))
        row=self.tools.get_details_by_id(code)
        check(row.line_id==code)
        title=self.catalog[row.plan_id]
        self.count+=1
        return g.host.Visible(self.mentions[j],row.status.value=="Active",row.status.value=="Suspended",
            len(title & self.tokens),int(title<=self.tokens),int(row.phone_number.lower() in self.tokens))

    def finish(self,choice,n):
        check(not self.closed and self.count<=n<=4)
        check(len(choice)==len(set(choice)) and set(choice)<=set(range(self.count)))
        self.closed=True
        return a.Outcome(tuple(sorted(choice)),tuple(range(self.count)),1,n)
