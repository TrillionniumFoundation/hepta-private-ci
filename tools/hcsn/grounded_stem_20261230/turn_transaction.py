"""Revised handling of a switch from a query to a new draft. Keep physical addresses fixed."""
from turn_patch import (v2,active,bind,parts,fmt,SWITCH,CANCEL,BLOCK,COMPLETED,ASK_OBJECT)

def infer(seq,weights,mode="theta"):
    if mode not in ("theta","recent","single","never"):
        raise ValueError(mode)
    live=done=offered=pending=False
    state=(0,0,0)
    target=bound=None
    answer=v2.clear()
    for user,u,v,values,hits,qmark in seq:
        f=active(hits&weights)
        direct,other=v2.evidence(u,"alarm",v)
        switched=bool(other or v["service_switch"] or SWITCH.search(u))
        if (switched and not direct) or not (direct or v2.recall(state,mode,live)):
            live=done=offered=pending=False
            state=(0,0,0)
            target=bound=None
            answer=v2.clear()
            continue
        live=True
        multi=len({n for n,_ in values})>1
        have=bool(values)
        no=bool(v["no"] or v["danger"] or CANCEL.search(u) or "denial" in f)
        yes=bool((v["consent"] or "approve" in f) and not no and not v["unsure"])
        pref=v2.preference(u,"alarm",v)
        if not user:
            past=bool(COMPLETED.search(u) and not (v["echo"] or qmark))
            if "failed" in f and done:
                pending=offered=done=False
                state=v2.step(state,v2.Q*int(direct))
                continue
            if direct and (not target or target=="other"):
                target=pref or ("set" if have and v["confirm"] else None)
            if direct and v["new_set"] and not v["ask_time"]:
                target="set"
            if (v["done"] and not (v["echo"] or v["copula"] or v["confirm"] or qmark)):
                done=True
            # Permit reference to a concrete existing draft. A general offer alone is insufficient.
            concrete=bool(bound is not None and target=="set")
            enact=bool("authorize" in f and "enact" in f and (concrete or have) and
                       (qmark or v["confirm"]) and (have or "reference" in f or direct))
            if enact and not target and direct and have:
                target="set"
            offer=bool(v["offer"] and not v["echo"] and not (have and v["copula"]) and not enact)
            question=bool(v["echo"] or v["copula"] or v["confirm"] or
                          (qmark and have and not v["prompt"]) or enact)
            if "echo_clock" in f and have and concrete:
                question=True
                offer=False
            if "readback" in f and concrete and have and not past and not done:
                question=True
            if "echo_request" in f and have and target=="set" and not past:
                question=True
                offer=False
            pending=bool(target=="set" and question and not multi and not done and
                         not offer and not switched and not ASK_OBJECT.search(u) and
                         (have or (concrete and (v["echo"] or enact))))
            if pending and have:
                bound=bind(values,bound)
            offered=bool(offer and direct and not done)
            state=v2.step(state,v2.Q*int(direct or pending))
            continue
        old=bound
        reply=("accept" if yes else "reject" if no else None) if pending else None
        if direct and not pending and not no:
            if done and pref:
                bound=old=None
                done=False
            if pref:
                target=pref
            elif have or target is None:
                target="set"
        if offered and yes:
            target=target if target in ("query","set") else "set"
            done=False
        if offered and no and not direct:
            target="other"
        if not target:
            target="set" if have or yes else "other"
        if done and not direct and no:
            target="other"
        if direct and not pending:
            if ("question" in f and not v["new_set"] and not have or
                "existing" in f and (qmark or v["ask_time"])):
                target="query"
        if not pending and not done and not no:
            if "fresh" in f and not v["ask_time"] and not qmark and (have or offered or v["new_set"]):
                target="set"
            if "continue_set" in f and offered and (yes or have) and not v["ask_time"]:
                target="set"
        if (pending or direct or not done) and ("discard" in f or ("info" in f and direct and not have)):
            target="other"
            done=False
        bound=bind(values,bound) if target=="set" else None
        changed=bool(old is not None and bound is not None and old!=bound and have and not done)
        if pending and changed:
            reply="reject"
        if pending and (multi or switched or qmark or v["unsure"] or BLOCK.search(u)) and reply=="accept":
            reply=None
        bits=(target=="set",bound is not None,pending,reply=="accept",not changed,
              not multi,not done,not no and not switched and not qmark and
              not v["unsure"] and not BLOCK.search(u) and not v["unrelated"])
        commit=bool(mode!="never" and v2.permits(tuple(map(int,bits))))
        done=done or commit
        state=v2.step(state,v2.Q*int(direct or (target=="set" and (have or commit))))
        answer=dict(intent=target,time=fmt(bound),reply=reply,correct=changed,commit=commit)
        pending=offered=False
    return answer


def evaluate(history,text,weights,mode="theta"):
    return infer(parts(history,text),weights,mode)
