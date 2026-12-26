"""Only pinned public simulation data. Nothing here calls a booking or writes a record."""
import ast
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace
from pydantic import BaseModel

from prefix import PINS,read,root,split,task_root
from student import retail
from student.search import host,policy
from ..student_teacher_objective import train as base
from ..student_origins.visible import parse_tool

HERE=Path(__file__).parent
REF="9daa383b5fe51615248e320759c86a9e100ba5fa"
PINS_A={
    "src/tau2/domains/airline/tools.py":"6ec01c8c362ab0242eff658fc79547cf9519b93422ab113b6930cb627d202779",
    "src/tau2/domains/airline/data_model.py":"a8083e2f590e4b9b66a65d7cd50b7a0247e4fa33d6961aaeb02e4d92488b3cff",
    "src/tau2/utils/text_match.py":retail.SOURCE["src/tau2/utils/text_match.py"],
    "data/tau2/domains/airline/db.json":"1af9fea6e03ca7ca15a22bb3fcaf3e351393e3fc9070b6777947da8996f7531b",
}
METHODS=("_get_user","_get_reservation","get_reservation_details","get_user_details","list_all_airports")
CHANGE=frozenset(("cancel_reservation","update_reservation_baggages","update_reservation_flights",
                  "update_reservation_passengers"))
BOUND=CHANGE|{"get_reservation_details","book_reservation","send_certificate","transfer_to_human_agents"}
SOURCES=host.SOURCES
check=base.check
SALT="airline-set-lift-1"


def artifact(repo,path):
    raw=((repo/path).read_bytes() if (repo/path).is_file() else
         subprocess.check_output(["git","show",REF+":"+path],cwd=repo))
    check(0<len(raw)<32*1024**2 and sha256(raw).hexdigest()==PINS_A[path])
    return raw


def environment(repo):
    code,schema,text,data=(artifact(repo,k) for k in PINS_A)
    ns=dict(DB=BaseModel,__name__="student.local_airline")
    for source in (text,schema):
        keep=[z for z in ast.parse(source).body if
              isinstance(z,ast.ImportFrom) and z.module in {"typing","pydantic"}
              or isinstance(z,ast.Import) and [a.name for a in z.names]==["unicodedata"]
              or isinstance(z,(ast.ClassDef,ast.Assign))
              or isinstance(z,ast.FunctionDef) and z.name=="fold_for_match"]
        exec(compile(ast.Module(keep,[]),"airline_schema","exec"),ns)
    parsed=ast.parse(code).body
    [resolve]=[z for z in parsed if isinstance(z,ast.FunctionDef) and z.name=="_resolve_key_folded"]
    [tools]=[z for z in parsed if isinstance(z,ast.ClassDef) and z.name=="AirlineTools"]
    keep=[z for z in tools.body if isinstance(z,ast.FunctionDef) and z.name in METHODS]
    check(len(keep)==len(METHODS))
    for z in keep:
        z.decorator_list=[]
    exec(compile(ast.Module([resolve,*keep],[]),"local_airline","exec"),ns)
    tools=type("LocalAirline",(),{k:ns[k] for k in METHODS})
    tools.regional_settings=None
    db=ns["FlightDB"].model_validate_json(data)
    cities={p.iata:p.city for p in tools().list_all_airports()}
    check(len(cities)==20 and len(db.users)==500 and len(db.reservations)==2000)
    return tools,db,cities


@dataclass(frozen=True)
class Group:
    owner:str
    # Scoring-only identities are stripped before lessons and action generation.
    truth:frozenset


def references(calls):
    return frozenset(z["arguments"]["reservation_id"] for z in calls if z["name"] in CHANGE)


def inventory(repo,db,*,scoring=False):
    archive=repo/"data/tau2/results/final"
    episodes={}
    task_sets=[]
    for source in SOURCES:
        keys,episodes[source]=read(archive,"airline",source)
        [name]=[s for s in PINS if s.startswith(source+"-") and "_airline_" in s]
        task_sets.append(json.loads(retail.pinned(archive/name,PINS[name]))["tasks"])
    check(task_sets[0]==task_sets[1]==task_sets[2])
    cases={}
    for t in task_sets[0]:
        check(t["initial_state"] is None)
        ids=references(t["evaluation_criteria"]["actions"] or ())
        if not ids:
            continue
        owners={db.reservations[k].user_id for k in ids}
        check(len(owners)==1)
        uid=owners.pop()
        check(ids<=set(db.users[uid].reservations))
        cases[task_root("airline",t["id"])]=Group(uid,ids if scoring else frozenset())
    train,test=[{k:cases[k] for k in part if k in cases} for part in split(keys)]
    out={z.owner for z in test.values()}
    seen={z.owner for z in train.values()}
    check((len(train),len(test),len(seen),len(out),len(seen&out))==(16,6,15,6,3))
    owners=sorted(seen-out,key=lambda k:root([SALT,"permission",k]))
    allowed=[k for i,k in enumerate(owners) if i%4!=3]
    check(len(allowed)==9 and not out.intersection(allowed))
    train={k:z for k,z in train.items() if z.owner in allowed}
    return episodes,train,test,allowed


@dataclass(frozen=True)
class Cut:
    text:str
    index:int
    profile:bool


def cut(messages,owner):
    user=[]
    pending=set()
    seen=False
    for i,msg in enumerate(messages):
        if msg["role"]=="assistant":
            calls=msg.get("tool_calls") or ()
            if any(z["name"] in BOUND for z in calls):
                return Cut(" ".join(user),i,seen),"ok"
            for z in calls:
                if z["name"]=="get_user_details":
                    if z["arguments"].get("user_id")!=owner:
                        return None,"wrong_account"
                    pending.add(z["id"])
        elif msg["role"]=="tool" and msg["id"] in pending:
            profile=parse_tool(msg.get("content"))
            if msg["error"] or not isinstance(profile,dict) or profile.get("user_id")!=owner:
                return None,"account_error"
            pending.remove(msg["id"])
            seen=True
        elif msg["role"]=="user" and msg.get("content"):
            user.append(msg["content"])
    return None,"no_boundary"


def tags(text):
    words=host.words(text)
    change=words&(policy.MOVE|{"reschedule","upgrade","rebook","baggage","passengers"})
    many=words&(policy.MANY|{"reservations","bookings","tickets"})
    return " ".join(v for v,ok in (("cancel",change),("also",many)) if ok)


def segment(row,text,cities,mention):
    tokens=host.words(text)
    def hit(code):
        city=host.words(cities[code]) if code in cities else set()
        return int(code.lower() in tokens or bool(city and city<=tokens))
    routes=hit(row.origin)+hit(row.destination)
    cabin=host.words(row.cabin.replace("_"," "))
    attributes=int(bool(cabin) and cabin<=tokens)
    for flight in row.flights:
        attributes+=int(flight.flight_number.lower() in tokens)
        attributes+=int(flight.date in text)
    return host.Visible(mention,False,False,routes,int(routes==2),attributes)


class Session:
    def __init__(self,tools,db,cities,owner,text,masked=False):
        self.tools=tools()
        self.tools.db=SimpleNamespace(users={owner:db.users[owner]})
        user=self.tools.get_user_details(owner)
        ids=user.reservations
        check(user.user_id==owner and 0<len(ids)<=256 and len(set(ids))==len(ids))
        check(all(db.reservations[k].user_id==owner for k in ids))
        self.tools.db=SimpleNamespace(reservations={k:db.reservations[k] for k in ids})
        marked={k for k in ids if not masked and host.mentioned(text,k)}
        self.handles=tuple(sorted(ids,key=lambda k:(k not in marked,root([SALT,k]))))
        self.mentions=tuple(k in marked for k in self.handles)
        self.owner,self.text,self.cities=owner,text,cities
        self.done=set()
        self.closed=False

    def take(self,j):
        check(not self.closed and type(j)==int and 0<=j<len(self.handles) and j not in self.done)
        key=self.handles[j]
        record=self.tools.get_reservation_details(key)
        check(record.reservation_id==key and record.user_id==self.owner)
        self.done.add(j)
        return segment(record,self.text,self.cities,self.mentions[j])

    def finish(self,selected):
        check(not self.closed and len(selected)==len(set(selected)) and set(selected)<=self.done)
        self.closed=True
        return tuple(sorted(selected)),tuple(sorted(self.done))
