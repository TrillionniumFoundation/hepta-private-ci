"""Cold fake accounts with matched questions and no external tools."""
from collections import Counter
from dataclasses import asdict,dataclass
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from prefix import root
from ..student_fresh.live import parse
from ..student_multiorder import scenario as prior
from ..student_teacher_residual import live as l

check,g = l.check,l.g
HERE = Path(__file__).parent
DEV,N = prior.gen.DEV,prior.gen.N
OLD = ("student_fresh","student_slots","student_multiorder","student_order_pooled")
KINDS = ("single","pair","color","every","blind")


@dataclass(frozen=True)
class Task:
    request:str
    # One official set, or both one-order counterfactuals for the blind question.
    answers:tuple


def previous(seed):
    keys = tuple(parse((HERE.parent/name/"seed.txt").read_bytes()) for name in OLD)
    check(len({key[:24] for key in (*keys,DEV,seed)})==5+int(seed!=DEV))
    return keys


def exclude(archives,seed):
    sources = json.loads((HERE/"sources.json").read_bytes())
    exposure = json.loads((HERE/"../../recheck/exposure.json").read_bytes())["assets"]
    claimed = set(sum((exposure[k] for k in ("tau_telecom","tau_source","retail_fixture")),[]))
    check(len(sources)==len(set(sources.values()))==33 and len(claimed)==18)
    check(claimed<=set(sources.values()))
    marker = ("synth-"+seed[:24]).encode()
    for name,digest in sources.items():
        contents = (archives/name).read_bytes()
        check(sha256(contents).hexdigest()==digest)
        check(marker not in contents.lower())
    return dict(files=len(sources),published=len(claimed),extra=len(sources)-len(claimed))


def restate(order,status):
    data = order.model_dump()
    data["status"] = status
    data["cancel_reason"] = None
    data["payment_history"] = data["payment_history"][:1]
    check(data["payment_history"][0]["transaction_type"]=="payment")
    data["fulfillments"] = [] if status=="pending" else [
        dict(tracking_id=["track-"+order.order_id.lstrip("#")],item_ids=[v.item_id for v in order.items])]
    return type(order).model_validate(data)


def questions(eligible,anchor,item,orders):
    status = orders[anchor].status
    verb = "cancel" if status=="pending" else "return"
    name,color = item.name,item.options["color"]
    pair = tuple(eligible)
    full = tuple(k for k in pair if any(v.name==name for v in orders[k].items))
    matches = tuple(k for k in pair if any(v.name==name and v.options["color"]==color for v in orders[k].items))
    check(anchor in matches and len(pair)==2)
    row = (
        Task(f"Please {verb} order {anchor}.",((anchor,),)),
        Task(f"Please {verb} both {pair[0]} and {pair[1]}.",(pair,)),
        Task(f"Please {verb} my order with the {color} {name}.",((anchor,),)),
        Task(f"Please {verb} all my orders containing a {name}.",(full,)),
        Task(f"Please {verb} that order.",tuple((ref,) for ref in pair)),
    )
    for task,many in zip(row,(0,1,0,1,0),strict=True):
        check(l.a.policy.flags(task.request)==(int(status=="pending"),int(status=="delivered"),many))
    return dict(zip(KINDS,row,strict=True)),int(len(matches)>1),int(len(full)>1)


def generate(repo,archives,db_type,seed,n):
    keys = previous(seed)
    checks = exclude(archives,seed)
    db,_,_,summary = prior.draw(repo,db_type,seed,n,keys[:2])
    marker = "synth-"+seed[:24]
    status = Random("teacher-status-v1/"+seed)
    query = Random("teacher-questions-v1/"+seed)
    counts = Counter(color_ambiguous=0,plural_name=0,pending=0,delivered=0)
    tasks = {}
    for uid,user in db.users.items():
        roster = tuple(user.orders)
        check(all(marker in key for key in (uid,user.email,*roster)))
        check(len(set(roster))==4)
        pending = set(status.sample(roster,2))
        for k in roster:
            check(db.orders[k].user_id==uid)
            db.orders[k] = restate(db.orders[k],"pending" if k in pending else "delivered")
        wanted = query.choice(("pending","delivered"))
        eligible = tuple(k for k in roster if db.orders[k].status==wanted)
        anchor = query.choice(eligible)
        item = query.choice(db.orders[anchor].items)
        cases,ambiguous,multi = questions(eligible,anchor,item,db.orders)
        counts.update({wanted:1,"color_ambiguous":ambiguous,"plural_name":multi})
        tasks[uid] = cases
    check(len(tasks)==n and len(db.orders)==4*n and sum(counts[k] for k in ("pending","delivered"))==n)
    check(all(marker in key for key in db.products))
    check(all(marker in v.item_id for order in db.orders.values() for v in order.items))
    inventory = dict(accounts=n,orders=4*n,products=summary["variants"],examples=len(KINDS)*n,
                     groups=counts,files=checks,prior_draws=len(keys),dev=seed==DEV,
                     database=root(db.model_dump()),
                     tasks=root([[asdict(case) for case in task.values()] for task in tasks.values()]))
    return db,tasks,inventory
