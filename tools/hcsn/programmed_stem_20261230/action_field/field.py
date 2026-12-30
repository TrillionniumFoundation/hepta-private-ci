"""Bilingual object-action evidence. Classification and abstention only, no device authority."""
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
import sys
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from action_field.parameters import ARMS,VERSION,load
from bilingual.lex import tokens,LABELS,ROLES
from bilingual.cell import params,choose,without_theta
from intent_fast.fast import ExactStream,static_scores
from intent_control.transformer import transformer


@lru_cache(maxsize=1)
def assets():
    source=load()
    p=params()
    convert=str.maketrans(source["convert"])
    index=defaultdict(set)
    for group,terms in source["groups"].items():
        for item in terms.split("|"):
            key=tuple(tokens(item.translate(convert)))
            if not 1<=len(key)<=4:
                raise ValueError("invalid atom "+item)
            index[key].add(group)
    old={}
    for addresses in p["lex"].values():
        for key,v in addresses.items():
            t=tuple(key.split())
            old[t]=np.maximum(old.get(t,0),v)
    return convert,dict(index),old,source["weights"]


def features(text):
    """Short lexical addresses and original seven-channel assignments, ending at each word."""
    convert,index,old,_=assets()
    if type(text) is not str or len(text)>16384:
        raise ValueError("invalid utterance")
    t=tokens(text.translate(convert))
    if len(t)>512:
        raise ValueError("utterance too long")
    x=np.zeros((max(1,len(t)),7))
    found=defaultdict(set)
    for i,token in enumerate(t):
        for j in range(max(0,i-9),i+1):
            k=tuple(t[j:i+1])
            if k in old:
                x[i]=np.maximum(x[i],old[k])
            for label in index.get(k,()):
                found[label].add(i)
        # Numeric or spoken clock hours. A bare decimal or English "at" is insufficient.
        if i and token in ("点","时") and (t[i-1].isdigit() or t[i-1] in "一二三四五六七八九十零两"):
            found["specific_time"].add(i)
        if i and t[i-1]=="at" and (token.isdigit() or token in
                "one two three four five six seven eight nine ten eleven twelve".split()):
            found["specific_time"].add(i)
    return x,dict(found)


def encode(text,*,extensions=True,scoped=True,refined=True):
    x,f=features(text)
    if not extensions:
        return x
    w=assets()[3]

    def has(*groups):
        return any(g in f for g in groups)

    def lift(channel,rank,*groups):
        for tag in groups:
            for i in f.get(tag,()):
                x[i,channel]=max(x[i,channel],w[rank])

    def limit(channel,rank):
        x[:,channel]=np.minimum(x[:,channel],w[rank])

    timed=has("when","specific_time")
    request=has("strong_set","request_remove","invite","remind")
    own=has("personal","first_person_event","reference")
    question=has("strong_query","status")
    deleting=has("request_remove")
    # Conflicting scopes and external effects never get a positive object-action label.
    if has("veto","external_alarm") or (has("past") and has("appointment","activity","entry")):
        lift(6,"direct","veto","external_alarm","past")
    if has("negate") and (has("strong_set") or deleting):
        for i in f["negate"]:
            targets=f.get("strong_set",set())|f.get("request_remove",set())
            if any(i<j<=i+3 for j in targets):
                x[i,6]=w["direct"]

    # An alarm may also be called a reminder. Do not infer a second calendar object.
    if has("alarm") or (has("wake") and timed):
        lift(0,"direct","alarm","wake")
        if has("remind") and not has("entry","plans","activity","occasion","invite"):
            limit(1,"weak")
    else:
        lift(1,"direct","entry")
        if has("plans") and (own or timed or request or question):
            lift(1,"ordinary","plans")
        if has("activity") and not has("outings") and (own or request or has("reference")):
            lift(1,"ordinary","activity")
        if has("occasion") and (request or timed or has("appointment","first_person_event")):
            lift(1,"ordinary","occasion")
        if has("invite") and (timed or has("appointment","entry","activity")):
            lift(1,"direct","invite")
        if has("remind") and (timed or request and has("entry","appointment")):
            lift(1,"ordinary","remind")
        if timed and has("first_person_event") and has("specific_time") and not has("where","weather"):
            lift(1,"ordinary","first_person_event")

    # Separate ordinary meteorological evidence from contextual terms such as hot or wear.
    lift(2,"direct","weather")
    if has("mild"):
        if not (has("weather","weather_query","where") or timed):
            limit(2,"weak")
        else:
            lift(2,"ordinary","mild")
    if has("wear","where") and (timed or has("weather_query","where")):
        lift(2,"ordinary","wear","where")
    if has("outings") and has("activity") and not (request or has("appointment")):
        lift(6,"direct","outings")

    # Resolve grammatical status and update cues as graded event evidence.
    lift(3,"query","strong_query","status")
    lift(3,"ordinary","soft_query")
    lift(4,"update","strong_set","invite","alarm_set")
    lift(5,"remove","request_remove")
    if deleting:
        limit(3,"conflict")
        limit(4,"conflict")
    elif question and has("status"):
        limit(4,"conflict")
        limit(5,"conflict")
    elif has("strong_set","invite","alarm_set"):
        limit(3,"conflict")
    elif not question and not has("soft_query"):
        if has("future_request","first_person_event") or has("specific_time"):
            lift(4,"inferred","future_request","first_person_event","specific_time")
            limit(3,"conflict")

    if scoped:
        # Bare event discovery, list maintenance, meal orders and personal scheduling
        # overlap lexically. Require a commitment or personal anchor in those cases.
        calendar=has("appointment","remind","invite","planner")
        commitment=has("strong_set","request_remove","invite","specific_time","commitment")
        if has("list_object") and not has("planner"):
            lift(6,"direct","list_object")
        if (has("list_word") and (has("request_remove","strong_set") or not has("appointment"))
                and not (refined and has("alarm") and not deleting)):
            lift(6,"direct","list_word")
        if has("activity") and not calendar and not (commitment or has("owned")):
            lift(6,"direct","activity")
        if has("entry") and has("outings","public_context") and not (commitment or calendar or has("owned")):
            lift(6,"direct","entry")
        if has("occasion") and not calendar and not (commitment or has("companion","commitment","entry")):
            lift(6,"direct","occasion")
        if has("commerce","fact_scope"):
            lift(6,"direct","commerce","fact_scope")
        if has("hazard") and not has("forecast_context","weather"):
            lift(6,"direct","hazard")
        # A duration alone need not refer to a planned event.
        if (not has("entry","occasion","activity","appointment","plans","invite","alarm","remind")
                and has("duration","first_person_event")):
            limit(1,"weak")
        # A plan noun inside a question, such as an availability request, is a query.
        if question and has("plans") and not (deleting or has("commitment","invite","remind")):
            limit(4,"weak")
        if has("status") and has("first_person_request") and not has("status_done"):
            limit(3,"weak")
            lift(4,"update","strong_set","alarm_set")
        if refined:
            if has("definition"):
                lift(6,"direct","definition")
            if has("activity","entry") and has("public_site") and not (calendar or commitment):
                lift(6,"direct","public_site")
            if has("meal_activity") and has("cook_task") and not (calendar or has("companion","specific_time")):
                lift(6,"direct","meal_activity")
            if has("commitment_query") and timed and not has("alarm","weather","wear","where","mild"):
                lift(1,"ordinary","commitment_query")
                lift(3,"query","commitment_query")
                if not (has("commitment","invite","remind") or deleting):
                    limit(4,"weak")
            if question and has("plans") and not (deleting or has("commitment","invite","remind")):
                limit(4,"background")
    return x


def infer(x,arm):
    if arm=="clock":
        return ExactStream().feed_scores(x).scores()
    if arm=="static":
        return static_scores(x)
    if arm=="transformer":
        return transformer(x)
    if arm=="no_theta":
        return without_theta(x)[0]
    raise ValueError("unknown arm")


def predict_batch(texts,arm="clock"):
    """Independent strings -> signed int8 array in LABELS order, -1 is abstention."""
    if isinstance(texts,(str,bytes)) or arm not in ARMS:
        raise ValueError("invalid batch or arm")
    w=assets()[3]
    y=[]
    for text in texts:
        x=encode(text)
        y.append(choose(x,infer(x,arm),w))
    return np.array(y,dtype="i1")
