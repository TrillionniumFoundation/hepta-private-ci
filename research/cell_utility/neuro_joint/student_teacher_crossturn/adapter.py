"""Project only the six pinned archive files through an empty-mask local Endpoint."""
from collections import Counter
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from time import process_time_ns,perf_counter_ns
import json

from host import Controller,LEARN,SHADOW
from host.adapter.demo import fixture
from host.adapter.projection import Exporter
from host.adapter.receiver import Endpoint,decode
from host.adapter.replay import project_turn
from prefix import ACTIONS,DOMAINS,root,task_root

from ..student_teacher_lift import gateway as g
from ..student_teacher_stream import train as auth

HERE = Path(__file__).parent
TEACHERS = g.SOURCES
check = g.check
RESOLVE,PROFILE,DETAIL,SEARCH,EFFECT = range(5)
SAY,LOOK,ACT = range(3)
METHOD = {name:i for i,group in enumerate((
    ("find_user_id_by_email","find_user_id_by_name_zip"),
    ("get_user_details",),
    ("get_reservation_details","get_order_details"),
    ("calculate","get_product_details","list_all_product_types","get_flight_status",
     "list_all_airports","search_direct_flight","search_onestop_flight"),
    ("book_reservation","cancel_reservation","send_certificate","transfer_to_human_agents",
     "update_reservation_baggages","update_reservation_flights","update_reservation_passengers",
     "cancel_pending_order","exchange_delivered_order_items","modify_pending_order_address",
     "modify_pending_order_items","modify_pending_order_payment","modify_user_address",
     "return_delivered_order_items"),
)) for name in group}
check(set(METHOD)=={name for names in ACTIONS.values() for name in names[1:]})


def now():
    return process_time_ns(),perf_counter_ns()


def elapsed(start):
    return [x-y for x,y in zip(now(),start,strict=True)]


def inventory(repo,domain):
    if domain=="airline":
        eps,train,diagnostic,permitted = g.inventory(repo,g.environment(repo)[1])
        owners = {k:v.owner for k,v in train.items()}
        check(len(permitted)==len(owners)==9)
    else:
        _,_,eps,train,diagnostic = g.host.load(repo)
        names = sorted(set(train.values()),key=lambda n:root(["authorized-replay-1",n]))
        selected = auth.authorize(len(names),"partial")
        prior = json.loads((auth.HERE/"lock.json").read_bytes())
        check(root(names)==prior["order"] and root(sorted(selected))==
              prior["streams"]["partial"]["grant_digest"])
        owners = {k:v for k,v in train.items() if names.index(v) in selected}
        check(len(owners)==31 and len(set(owners.values()))==20)
    held = {k:v.owner for k,v in diagnostic.items()}
    check(set(owners.values()).isdisjoint(held.values()) and not owners.keys()&held.keys())
    return eps,owners,held


def records(eps,members,domain,train):
    # No outcome gate for diagnostic episodes. The trial key aligns all three teachers.
    by_name = {}
    for name in TEACHERS:
        table = {}
        for ep in eps[name]:
            tag = task_root(domain,ep["task_id"])
            if tag not in members or train and ep["reward_info"]["reward"]!=1:
                continue
            key = tag,ep["trial"]
            check(key not in table)
            table[key] = ep
        by_name[name] = table
    shared = sorted(set.intersection(*(set(v) for v in by_name.values())))
    check(len(shared)==((9 if domain=="airline" else 74) if train else len(members)*4))
    return [(k,[by_name[t][k] for t in TEACHERS]) for k in shared]


@dataclass(frozen=True)
class Row:
    bucket:int
    frozen:object
    truth:int


class Reader:
    """Only the first method class, parallelism and past batch count can reach predict."""
    def __init__(self,domain,predict):
        self.domain = domain
        self.predict = predict
        self.actions = []
        self.prefix = []
        self.groups = 0
        self.pending = None
        self.state = None

    def accept(self,data,ready):
        kind = data["kind"]
        if kind in ("reply","calls"):
            role = METHOD[ACTIONS[self.domain][data["first"]]] if kind=="calls" else None
            if self.pending is not None:
                x,prediction = self.pending
                label = SAY if role is None else ACT if role==EFFECT else LOOK
                self.actions.append(Row(x,prediction,label))
                self.pending = None
            if role is not None:
                parallel = int(data["count"]>1)
                self.state = 6*role+3*parallel+min(self.groups,2)
                self.groups += 1
        elif kind=="result" and ready:
            check(self.pending is None and self.state is not None)
            self.pending = self.state,self.predict(self.state)
            self.prefix.append(self.pending)
            self.state = None
        elif kind=="user":
            check(data["mask"]==0)


def play(channel,episode,predict,meter,train):
    agent = object()
    exporter = Exporter(channel,agent)
    reader = Reader(channel.endpoint.domain,predict)
    try:
        for m in episode["messages"]:
            kind = m["role"]
            if kind=="user":
                check(not m.get("tool_calls"))
                exporter.user(None,accepted=True)
            elif kind=="assistant":
                exporter.turn(lambda:project_turn(agent,m),accepted=True)
            else:
                check(kind=="tool" and m["requestor"]=="assistant")
                exporter.result(lambda:fixture(agent,"tool_output",m["id"]),accepted=True)
            raw = channel._last
            channel.check()
            reader.accept(decode(raw),channel.phase=="assistant")
            meter["bytes"] += len(raw)
            meter["frames"] += 1
            meter[kind] += 1
            meter["incomplete_batch"] += int(kind=="tool" and bool(channel.remaining))
        # SHADOW has no learning side effect. Do not access its reward at this stage.
        result = exporter.finish(success=train and episode["reward_info"]["reward"]==1)
        check(result==("learned" if train else "observed"))
        meter[result] += 1
        meter["terminal_unscored"] += int(reader.pending is not None)
        meter["labels"] += len(reader.actions)
        meter["forecasts"] += len(reader.prefix)
        return reader
    except ValueError:
        meter["protocol_rejected"] += 1
        return None
    finally:
        exporter.abort()


def replay(repo,domain,train,predict):
    eps,authorized,test = inventory(repo,domain)
    members = authorized if train else test
    data = records(eps,members,domain,train)
    meter = Counter(slots=len(data),eligible_accounts=len(set(members.values())))
    groups = []
    with TemporaryDirectory() as tmp,closing(Controller(
            Path(tmp)/"local.sqlite",domain,create=True,clock=lambda:1)) as host:
        endpoint = Endpoint(host,{"sim_"+n:n for n in ACTIONS[domain][1:]})
        purpose = LEARN if train else SHADOW
        permits = {}
        for key,episodes in data:
            owner = members[key[0]]
            origin = root(["approved-archive",domain,owner])
            if origin not in permits:
                permits[origin] = endpoint.grant(origin,purpose,until=99,approved=True)
            jobs = []
            for name,ep in zip(TEACHERS,episodes,strict=True):
                handle = root(["matched-tool",domain,name,key[0]])
                flags = {"learn" if train else "shadow":permits[origin]}
                channel = endpoint.start(origin,handle,key[1],**flags)
                jobs.append(play(channel,ep,predict,meter,train))
            groups.append((key,owner,jobs))
        meter["granted_accounts"] = len(permits)
        for token in permits.values():
            host.revoke(token)
        check(not any(e[-1] for e in endpoint.ledger()))
        meter["closed_grants"] = len(permits)
    return groups,meter
