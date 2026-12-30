"""Dialogue memory under an explicit speaker order. The model receives words only."""
from functools import lru_cache
from pathlib import Path
import json,re,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
sys.path.insert(0,str(HERE/"turn_vm"))
import turn_time as tm
import turn_events as ev
from hia_action import choose

WEIGHTS=json.loads((HERE/"turn_physical.json").read_bytes())["table"]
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


def signals(v,domain):
    secondary="alarm" if domain=="calendar" else "calendar"
    return v[domain]>0,v[secondary]>0 or v["unrelated"]>=10


def is_request(t):
    return bool(re.search(r"\b(?:can you|could you|will you|please|want|need|would like|help me|let me|i d like)\b",t))


def evaluate(history,utterance,domain="alarm",mode="theta"):
    if domain not in ("alarm","calendar") or mode not in ("recent","theta","single","never"):
        raise ValueError("requested comparison")
    scene=list(history)+[("USER",utterance)]
    relevant=False
    current=None
    state=(0,0,0)
    bound=None
    asked=False
    finished=False
    tentative=False
    answer=clear()
    for speaker,words in scene:
        if speaker not in ("SYSTEM","USER"):
            raise ValueError("speaker")
        u=tm.norm(words)
        v=features(u)
        direct,other=signals(v,domain)
        user=speaker=="USER"
        affirmative=bool(v["yes"] and not v["no"] and not v["unsure"])
        negative=bool(v["no"])
        if not direct and other and not (user and asked and affirmative):
            relevant=False
            current=None
            state=(0,0,0)
            bound=None
            asked=finished=tentative=False
        was=recall(state,mode,relevant)
        if direct:
            relevant=True
        hit=direct or was
        state=step(state,Q*int(direct))
        if not hit:
            if user:
                answer=clear()
            continue
        if not user:
            # An offer to enter a service and a completed transaction are not confirmations.
            changed_time,ambiguous=clock(words,bound)
            if direct and current is None and v["get"] and not v["create"]:
                current="query"
            if direct and current is None and v["create"]:
                current="set"
            if v["done"] and not v["confirm"]:
                finished=True
                tentative=False
            tentative=bool(direct and v["offer"] and not v["confirm"] and current is None)
            asked=bool(current=="set" and not finished and not v["offer"] and not ambiguous and
                       (v["confirm"]>=8 or ("?" in words and direct and changed_time is not None and
                                               not v["prompt"] and not v["done"])))
            if asked and changed_time is not None:
                bound=changed_time
            continue

        prev=bound
        reply=None
        if asked and (affirmative or negative):
            reply="accept" if affirmative else "reject"
        fresh=bool(direct and (is_request(u) or v["create"] or v["get"]))
        if finished and fresh:
            bound=prev=None
            asked=False
            current=None
            finished=False
        if (direct and not asked) or (tentative and affirmative):
            create,query=v["create"],v["get"]
            if re.search(r"\b(?:already|do i have|what (?:time|alarms)|are there|is there|when|have i)\b",u):
                query+=12
            if is_request(u) and create and not re.search(r"\b(?:check|what time|find|show|when)\b",u):
                create+=6
            if domain=="calendar" and re.search(r"\b(?:free|available|check|list|show)\b",u):
                query+=10
            winner=pick((int(create),int(query)),5,1)
            if winner>=0:
                current=("set","query")[winner]
            elif not current:
                current="set" if tm.candidates(words) or affirmative or is_request(u) else "other"
            if current=="query":
                bound=None
        if tentative and negative:
            current="other"
            bound=None
        if current is None:
            current="other"
        target,ambiguous=clock(words,bound) if current=="set" else (None,False)
        corrected=bool(current=="set" and prev is not None and target is not None and prev!=target)
        if corrected and asked:
            reply="reject"
        if finished and (v["final"] or negative) and not fresh:
            current="other" if negative or not affirmative else current
        bound=target if current=="set" else None
        # An explicit previous confirmation question, an affirmative reply and a known instant
        # must all survive. Any amendment, multiple times or repeated commit disqualifies it.
        bits=[int(x) for x in (current=="set",bound is not None,asked,reply=="accept",
                              not corrected,not ambiguous,not finished,not v["unsure"])]
        commit=bool(mode!="never" and permits(tuple(bits)))
        if commit:
            finished=True
        answer=dict(intent=current,time=tm.fmt(bound),reply=reply,correct=corrected,commit=commit)
        asked=tentative=False
    return answer


def predict(history,utterance):
    return evaluate(history,utterance)
