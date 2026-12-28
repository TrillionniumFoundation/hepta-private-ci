"""Pinned public simulator projection. No current action enters its own input."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re

from room_data import check,digest,encode
from site_data import HERE,read

PINS="5fd70c6ed3758e7d7cbb5a9f705aab9a25dff802ffe643cab8404cb795c323fd"
DOMAINS=("airline","retail")
TEACHERS=("gpt","claude")
DETAILS=("get_reservation_details","get_order_details")
LISTS=("reservations","orders")
NAMES=(
    "reply book_reservation calculate cancel_reservation get_flight_status get_reservation_details "
    "get_user_details list_all_airports search_direct_flight search_onestop_flight send_certificate "
    "transfer_to_human_agents update_reservation_baggages update_reservation_flights update_reservation_passengers",
    "reply calculate cancel_pending_order exchange_delivered_order_items find_user_id_by_email "
    "find_user_id_by_name_zip get_order_details get_product_details get_user_details list_all_product_types "
    "modify_pending_order_address modify_pending_order_items modify_pending_order_payment modify_user_address "
    "return_delivered_order_items transfer_to_human_agents")
TOOLS=tuple(tuple(z.split()) for z in NAMES)
CUES=("cancel change return exchange address payment order item product flight "
      "reservation book ticket baggage refund status yes confirm email zip name help human date").split()


@dataclass(frozen=True)
class Sample:
    x:tuple
    n:int
    prior:int
    y:tuple
    task:str
    source:str
    trial:int


def visible(m):
    if m["role"]=="user":
        return not m.get("tool_calls")
    if m["role"]=="tool":
        check(m.get("requestor") in ("assistant","user"),"tool recipient")
        return m["requestor"]=="assistant"
    check(m["role"]=="assistant","role")
    return True


def length(d,message):
    if message["role"]!="tool":
        return 0
    value=message.get("content")
    if isinstance(value,str):
        try:
            value=json.loads(value)
        except (ValueError,RecursionError):
            return 0
    items=value.get(LISTS[d]) if isinstance(value,dict) else None
    return min(13,len(items)) if isinstance(items,list) else 0


def project(d,messages):
    prev=None
    last=None
    seen=set()
    prior=multiple=repeat=False
    cues=set()
    step=0
    saved=(0,)*64
    skipped=0
    rows=[]
    for m in messages:
        if not visible(m):
            continue
        if m["role"]=="user":
            cues=set(re.findall("[a-z]+",(m.get("content") or "").lower()))
        if m["role"]=="assistant":
            score=prev is not None and prev["role"] in ("user","tool")
            if score:
                flags=[prev["role"]=="tool",step<2,step>=4,step>=8,step>=12,multiple,repeat,last==0]
                base=tuple(map(int,flags+[last==j for j in range(16)]+[j in seen for j in range(16)]+
                               [t in cues for t in CUES]))
                n=length(d,prev)
                indicator=tuple(int(k==n) for k in range(14))
                x=(1,)+base+saved+indicator+(int(prior),)+tuple(v*int(prior) for v in indicator)
                check(len(x)==158,"feature width")
                saved=base
            else:
                skipped+=1
            # Read the target only after constructing the current opportunity.
            y=tuple(TOOLS[d].index(item["name"]) for item in (m.get("tool_calls") or []))
            check(all(y),"unknown method")
            if score:
                rows.append((x,n,int(prior),y))
            first=y[0] if y else 0
            repeat=first==last
            multiple=len(y)>1
            prior|=multiple
            last=first
            seen.add(first)
            step+=1
        prev=m
    return rows,skipped


def panel(folder,d,training):
    check(TOOLS[d][5+d]==DETAILS[d],"method index")
    pin=HERE/"batch_inputs.json"
    check(digest(pin.read_bytes())==PINS,"archive manifest")
    files=read(pin)
    name=DOMAINS[d]
    rows=[]
    counts={}
    roster=None
    for teacher in TEACHERS:
        path,=[k for k in files if k.startswith(teacher+"-") and "_"+name+"_" in k]
        raw=(folder/path).read_bytes()
        check(len(raw)<=32*1024**2 and digest(raw)==files[path],"public source")
        episodes=json.loads(raw)["simulations"]
        def root(ep):
            return sha256(f"cell-v1/{name}/{ep['task_id']}".encode()).hexdigest()
        keys={(root(ep),ep["trial"]) for ep in episodes}
        ids=sorted(set(t for t,j in keys))
        check(len(episodes)==len(keys)==len(ids)*4 and
              all(sum(int(t==task) for t,j in keys)==4 for task in ids),"four trials")
        split=2*len(ids)//3
        included=set(ids[:split] if training else ids[split:])
        check(roster is None or roster==included,"common tasks")
        roster=included
        used=missing=0
        start=len(rows)
        for ep in episodes:
            if root(ep) not in included or (training and ep["reward_info"]["reward"]!=1):
                continue
            used+=1
            observed,lost=project(d,ep["messages"])
            missing+=lost
            rows.extend(Sample(x,n,prior,y,root(ep),teacher,ep["trial"]) for x,n,prior,y in observed)
        section=rows[start:]
        counts[teacher]=dict(attempts=used,skipped=missing,steps=len(section),
                             parallel=sum(len(s.y)>1 for s in section))
    scope=sorted({r.task for r in rows})
    check(set(scope)<=roster and (training or len(scope)==len(roster)),"owners")
    expected=((28,1583,63),(75,6142,230)) if training else ((17,1476,59),(38,3727,165))
    check((len(scope),len(rows),sum(len(s.y)>1 for s in rows))==expected[d],"identical denominator")
    return rows,dict(sources=counts,tasks=len(scope),roster=digest(encode(sorted(roster))))


def controls():
    u=dict(role="user",content="help with order please")
    a=dict(role="assistant",tool_calls=[dict(name="get_user_details")])
    t=dict(role="tool",requestor="assistant",content='{"orders":[1,2,3]}')
    for m in (dict(role="tool",requestor="user",content="ignored"),dict(role="user",tool_calls=[{}])):
        c=project(1,[u,a,t,m,a])
        check(c==project(1,[u,a,t,a]),"hidden actions")
    copy=dict(role="assistant",tool_calls=[dict(name="get_order_details")]*3)
    x=project(1,[u,a,t,a])[0]
    y=project(1,[u,a,t,copy,u,a])[0]
    check(x[1][:3]==y[1][:3] and y[1][1:]==(3,0,(6,6,6)) and y[2][2]==1,"causal inputs")
    check(length(1,dict(t,content="bad"))==0 and length(0,t)==0 and
          length(1,dict(t,content={"orders":list(range(100))}))==13,"missing or overflow")
