"""An English alarm role with a fixed veto path and sparse signed integer events."""
from functools import lru_cache
from pathlib import Path
import re,json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import turn_policy as v2
from turn_clock import norm,candidates,fmt

# The old role bank, immutable vetoes and the new one-coordinate proposals are distinct.
EVENTS=[
 ("authorize",r"(?:may|can|shall|should|would|do|could) (?:i|you|we)|permission|authorize|ready for me"),
 ("enact",r"create|save|saving|add|set|setting|schedule|activate|enable|put|proceed|go ahead|turn on|submit|program"),
 ("approve",r"approve|approved|approval|i agree|you may|you can|i confirm|i grant|do so|by all means|absolutely|correctly"),
 ("discard",r"discard|forget|drop|cancel|scrap|no longer|changed my mind|nevermind|never mind|delete|abort|retract"),
 ("info",r"information|explain|features|learn|learning|how does|how do i|how to|help page|tutorial|about the service"),
 ("existing",r"already|existing|currently|saved|scheduled|active|enabled|have i|do i|any alarm|what alarms?|are there|is there"),
 ("fresh",r"add|make|set|create|schedule|new|another|need|want|wake|put|have to|set up|draft|prepare"),
 ("reference",r"this|that|the proposed|now|it|for you|ahead|permission|proposed|one time|we discussed"),
 ("echo_clock",r"correct|right|accurate|ok|okay|fine|true|confirm|verify|sure|exactly|that is|is that|to be clear"),
 ("readback",r"you (?:would like|want|need|asked|requested|d like)|you(?:r)? alarm|you have chosen|i will|i ll|shall be|i can"),
 ("question",r"what|when|show|which|check|tell|list|know|find|look|read|see|any|details|how many|remind|review"),
 ("continue_set",r"yes|yeah|sure|ok|okay|please|want|like|need|one|set|add|create|another|new|put|schedule|go ahead"),
 ("denial",r"no|nope|never|wrong|dont|not|instead|change|hold|replace|rather|incorrect|stop|wait"),
 ("failed",r"unable|couldnt|cant|failed|cannot|problem|error|wasnt|didnt|could not|was not|not able|did not"),
 ("echo_request",r"you would like|you want|you need|you d like|asking me|just to|you are asking|you requested|i have it|have i got|you wish"),
]
NAMES=[k for k,_ in EVENTS]
RX=tuple(re.compile(r"\b(?:"+s+r")\b") for _,s in EVENTS)
FULL=(1<<len(EVENTS))-1
FIXED=dict.fromkeys(("authorize","enact","reference"),10)
BASE=sum(1<<NAMES.index(k) for k in FIXED)
CANCEL=re.compile(r"\b(?:discard|forget|drop|cancel|scrap|no longer|changed my mind|nevermind|never mind|abort|retract|delete)\b")
BLOCK=re.compile(r"\b(?:hold|stop|pause|later|unsure|first|before|only|tentative|draft|maybe|not|dont|wont|cant|cannot|never|none|delay|until|without|reconsider|unconfirmed|replace|but|except|unless|repeat|explain|whether|rather|instead|change|avoid|incorrect|wrong|no|negat\w*|if|or|undo|unsure|wait|hesitant|reschedule|postpone|yet)\b")
COMPLETED=re.compile(r"\b(?:already|successfully|i have|i ve|has been|was set|is now|was created|went through|is set|is scheduled|done|completed)\b")
ASK_OBJECT=re.compile(r"\b(?:what (?:name|label|time|day|date|should)|which|when|how|call it|name it|what would|what do)\b")
SWITCH=re.compile(r"\b(?:taxi|cab|weather|train|flight|hotel|restaurant|reservation|ticket|calendar|appointment|transfer|buy|send|payment|message|email|delete|remove)\b")


def mask_for(table):
    n=len(v2.WEIGHTS)
    w=len(EVENTS)
    if len(table)!=n+w or any(len(x)!=w+len(v2.ev.KEYS) for x in table):
        raise ValueError("shape")
    if table[:n]!=[[0]*w+r for r in v2.WEIGHTS]:
        raise ValueError("old block")
    bits=0
    for i,row in enumerate(table[n:]):
        if any(v!=(row[i] if j==i else 0) or type(v)!=int for j,v in enumerate(row)) or row[i] not in (0,10):
            raise ValueError("not a local edit")
        if row[i]:
            bits|=1<<i
    if bits&BASE!=BASE:
        raise ValueError("missing base")
    return bits


def table_for(bits):
    if bits<0 or bits>FULL or bits&BASE!=BASE:
        raise ValueError("mask")
    new=[[0]*len(EVENTS)+row for row in v2.WEIGHTS]
    for i in range(len(EVENTS)):
        row=[0]*len(new[0])
        row[i]=10*int(bool(bits&(1<<i)))
        new.append(row)
    return new


@lru_cache(maxsize=8192)
def parse(s):
    u=norm(s)
    # Normalize paired lexical clocks, keep full 24-hour and dotted AM/PM forms.
    cleaned=re.sub(r"\b(?:12(?::00)?|twelve)\s+(noon|midnight|midday)\b",r"\1",u)
    cleaned=re.sub(r"\bone (time|alarm|more|other|for)\b",r"\1",cleaned)
    cleaned=re.sub(r"\b(?:that|this|another|new|the|which|same) one\b","it",cleaned)
    times=tuple(candidates(cleaned))
    v=v2.features(u)
    bits=sum(1<<i for i,rx in enumerate(RX) if rx.search(u))
    return u,v,times,bits,("?" in s)


def bind(values,old):
    if not values:
        return old
    n,firm=values[-1]
    if old is not None and not firm and old%720==n%720:
        return old
    return n


@lru_cache(maxsize=32768)
def active(mask):
    return frozenset(k for i,k in enumerate(NAMES) if (mask>>i)&1)


def parts(history,utterance):
    return tuple((who=="USER",*parse(text)) for who,text in [*history,("USER",utterance)])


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
            if "failed" in f:
                pending=offered=done=False
                state=v2.step(state,v2.Q*int(direct))
                continue
            if direct and (not target or target=="other"):
                target=pref or ("set" if have and v["confirm"] else None)
            if direct and v["new_set"] and not v["ask_time"] and target!="query":
                target="set"
            if past or (v["done"] and not (v["echo"] or v["copula"] or v["confirm"] or qmark)):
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
            if "readback" in f and concrete and have and not past:
                question=True
            if "echo_request" in f and have and target=="set":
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
        if "discard" in f or "info" in f:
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
