"""Cut teacher evidence at the first complete approved profile. The caller owns raw fixtures."""
from dataclasses import dataclass

from prefix import task_root,root
from student.search import host,policy
from ..student_teacher_shadow import replay as shadow
from ..student_origins.visible import parse_tool

SAFE = {"find_user_id_by_email","find_user_id_by_name_zip","get_user_details",
        "list_all_product_types","get_product_details","calculate"}
SALT = "retail-search-a"
check = shadow.check


@dataclass(frozen=True)
class Cut:
    end:int
    text:str
    roster:tuple
    frames:tuple


def cut(messages,owner,db):
    bridge = shadow.Projector()
    staged,ready = [],False
    for j,msg in enumerate(messages):
        role = msg["role"]
        if role=="assistant":
            for call in msg.get("tool_calls") or ():
                if call["name"] not in SAFE:
                    return None,"prior_action"
                if call["name"]=="get_user_details" and call["arguments"].get("user_id")!=owner:
                    return None,"wrong_profile"
        elif role=="tool" and bridge.h.actions.get(msg["id"])=="get_user_details":
            if msg["error"]:
                return None,"profile_error"
            result = parse_tool(msg.get("content"))
            if not isinstance(result,dict) or result.get("user_id")!=owner:
                return None,"wrong_profile"
            ready = True
        staged.append(bridge.frame(j,msg))
        if ready and not bridge.slots:
            view = bridge.h.snapshot()
            if (view.scope!="known" or not view.roster or view.past or
                    set(view.roster)!=set(db.users[owner].orders)):
                return None,"roster_conflict"
            return Cut(j+1," ".join(bridge.h.text),view.roster,tuple(staged)),"ok"
    return None,"missing"


def profile(tools,db,owner,prefix):
    # The pinned Session validates ownership and invokes only get_order_details.
    return host.Session(tools,db,owner,prefix.text,SALT)


def tags(text):
    return " ".join(name for name,on in zip(("cancel","return","also"),policy.flags(text),strict=True) if on)


def demo_target(ep,prefix):
    # Training only, after interruption checks. No official evaluation actions in this path.
    later = ep["messages"][prefix.end:]
    return host.changed([call for msg in later if msg["role"]=="assistant"
                         for call in msg.get("tool_calls") or ()])


def logged_batch(ep,prefix):
    # Diagnostic only: the first immediate recorded action after the frozen prefix.
    if prefix.end>=len(ep["messages"]):
        return ()
    item = ep["messages"][prefix.end]
    if item["role"]!="assistant":
        return ()
    return tuple(dict.fromkeys(call["arguments"]["order_id"] for call in item.get("tool_calls") or ()
                               if call["name"]==host.READ))


def shadow_batch(prefix,models,fit):
    actor = shadow.local.Actor(models,fit)
    for frame in prefix.frames:
        if frame.kind=="assistant":
            actor.forecast()
            actor.answer(frame.calls,frame.observed)
        else:
            actor.observe(frame.kind,frame.view)
    return tuple(prefix.roster[i] for i in actor.forecast().indices)


def ordered(prefix):
    return tuple(sorted(prefix.roster,key=lambda k:(not host.mentioned(prefix.text,k),root([SALT,k]))))


def order_indices(prefix,handles,budget):
    order = ordered(prefix)
    allowed = set(order)
    return tuple(order.index(k) for k in handles if k in allowed)[:budget]
