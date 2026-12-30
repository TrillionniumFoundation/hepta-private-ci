"""Dialogue memory under an explicit speaker order. The model receives words only."""
from functools import lru_cache
from pathlib import Path
import json,re,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
sys.path.insert(0,str(HERE/"turn_vm"))
import turn_clock as tm
import turn_roles as ev
from hia_action import choose

WEIGHTS=json.loads((HERE/"turn_role_physical.json").read_bytes())["table"]
if WEIGHTS!=ev.table():
    raise ValueError("coefficient mismatch")
Q=8192


@lru_cache(maxsize=1024)
def pick(scores,minimum,gap):
    k,full=choose([[x] for x in scores],[1],minimum,gap)
    if tuple(full)!=scores:
        raise ValueError("integer readout")
    return k


@lru_cache(maxsize=4096)
def features(s):
    ids=ev.lookup(s)
    z=[sum(WEIGHTS[i][j] for i in ids) for j in range(len(ev.KEYS))]
    return dict(zip(ev.KEYS,z,strict=True))


@lru_cache(maxsize=256)
def permits(bits):
    winner,z=choose([bits],[1]*8,8,1)
    if tuple(z)!=(sum(bits),):
        raise ValueError("lost evidence")
    return winner==0


def step(v,u):
    # One independent dyadic unit-DC mode per rate. Nearest integer, ties up.
    return tuple((a*w+(16-a)*u+8)//16 for a,w in zip((8,14,11),v,strict=True))


def recall(state,mode,sticky):
    if mode=="recent":
        return sticky
    if mode=="single":
        return state[2]>=512
    return state[0]+state[1]>=1024


def clear():
    return dict(intent=None,time=None,reply=None,correct=False,commit=False)


def clock(text,old):
    choices=tm.candidates(text)
    if not choices:
        return old,False
    value,firm=choices[-1]
    if not firm and old is not None and old%720==value%720:
        value=old
    return value,len({a for a,_ in choices})>1


def evidence(t,domain,v):
    if domain=="calendar":
        active=v["cal_anchor"]>=8
        conflict=v["clock_anchor"]>=8
    else:
        active=v["clock_anchor"]>=8
        conflict=v["cal_anchor"]>=8
    return active,conflict


def preference(t,domain,v):
    add=int(v["create"]>0)*5+v["new_set"]
    get=v["ask_time"]
    if domain=="calendar" and re.search(r"\b(?:available|free time|am i free|show me|check my)\b",t):
        get+=10
    if domain=="alarm" and re.search(r"\b(?:what time|when|how many|do i have|have i|are there|any alarms|my alarms|which alarms|tell me|check|show me|give me a list)\b",t):
        get+=10
    if get and not v["new_set"]:
        get+=6
    if get and re.search(r"\b(?:what|when|how many|already|check|have i|do i have|show)\b",t):
        get+=12
    k=pick((add,get),3,1)
    return ("set","query")[k] if k>=0 else None


def evaluate(history,utterance,domain="alarm",mode="theta"):
    if domain not in ("alarm","calendar") or mode not in ("theta","single","recent","never"):
        raise ValueError("arm")
    state=(0,0,0)
    pending=live=done=offered=False
    target=None
    bound=None
    answer=clear()
    for speaker,words in [*history,("USER",utterance)]:
        user=speaker=="USER"
        if not user and speaker!="SYSTEM":
            raise ValueError("speaker")
        u=tm.norm(words)
        v=features(u)
        direct,other=evidence(u,domain,v)
        attached=recall(state,mode,live)
        anchor=direct or attached
        yes=bool(v["consent"] and not v["danger"] and not v["unsure"])
        no=bool(v["danger"] or v["no"])
        conflict=bool(other and not direct or v["service_switch"] and not direct and not pending)
        if conflict or not anchor:
            state=(0,0,0)
            pending=live=done=offered=False
            target=bound=None
            if user:
                answer=clear()
            continue
        live=True
        values=tm.candidates(words)
        has_clock=bool(values)
        ambiguous=len({x for x,_ in values})>1
        # Clocks supplied in a confirmation are evidence. A generic offer is not.
        if not user:
            offer=bool(v["offer"] and not v["echo"] and not (has_clock and v["copula"]))
            if direct and not target:
                target=preference(u,domain,v)
                if target is None and has_clock and v["confirm"]:
                    target="set"
            if direct and v["new_set"] and not v["ask_time"]:
                target="set"
            if v["done"] and not (v["echo"] or v["copula"] or v["confirm"] or "?" in words):
                done=True
            question=bool(v["echo"] or v["copula"] or v["confirm"] or
                          ("?" in words and has_clock and not v["prompt"]))
            pending=bool(target=="set" and question and not ambiguous and not done and
                         not offer and (has_clock or (v["echo"] and bound is not None)))
            if pending and has_clock:
                bound=clock(words,bound)[0]
            offered=bool(offer and direct and not done)
            state=step(state,Q*int(direct or pending))
            continue

        reply=("accept" if yes else "reject" if no else None) if pending else None
        old=bound
        asked=pending
        preferred=preference(u,domain,v)
        if direct and not asked and not no:
            if done and preferred:
                bound=old=None
                done=False
            if preferred:
                target=preferred
            elif has_clock or target is None:
                target="set"
        if offered and yes:
            target=target if target in ("query","set") else "set"
            done=False
        if offered and no and not direct:
            target="other"
        if not target:
            target="set" if has_clock or yes else "other"
        if done and not direct and (no or v["final"]):
            if no:
                target="other"
        if target=="set":
            bound=clock(words,bound)[0]
        else:
            bound=None
        corrected=bool(old is not None and bound is not None and old!=bound and has_clock and not done)
        if asked and corrected:
            reply="reject"
        bits=(target=="set",bound is not None,asked,reply=="accept",not corrected,
              not ambiguous,not done,not v["unsure"] and not no)
        commit=bool(mode!="never" and permits(tuple(map(int,bits))))
        if commit:
            done=True
        state=step(state,Q*int(direct or (target=="set" and (has_clock or commit))))
        answer=dict(intent=target,time=tm.fmt(bound),reply=reply,correct=corrected,commit=commit)
        pending=offered=False
    return answer


def predict(history,utterance):
    return evaluate(history,utterance)
