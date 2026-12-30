"""Algebraic compilation of the frozen whole-sentence action rules into scalar programs."""
from pathlib import Path
import sys
import hashlib
import itertools as it
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from action_field import field as f

for name,key in (
    ("field.py","9a5cb00699a04b0e60088ed62870aeaeb0214f4be787f3804ac8fc9a75dbc8aa"),
    ("WEIGHTS.json","201cb698152ddf2dac230cb9e20d44cd02d177f20c9cf095a77ae69dca971989"),
):
    if hashlib.sha256((ROOT/"action_field"/name).read_bytes()).hexdigest()!=key:
        raise ValueError("unexpected source")
NAMES=tuple(sorted(f.load()["groups"]))+("_negated",)
INDEX={k:i for i,k in enumerate(NAMES)}
ACTIONS=f.assets()[3]


def compile_rules(seen):
    """Program row 0 is the cap. Other rows are contributions of active lexical endings."""
    w=ACTIONS
    matrix=np.zeros((1+len(INDEX),7),np.uint8)
    matrix[0]=16
    scoped=refined=True

    def has(*groups):
        return any(k in seen for k in groups)

    def lift(channel,rank,*groups):
        for key in groups:
            i=1+INDEX[key]
            matrix[i,channel]=max(int(matrix[i,channel]),w[rank])

    def limit(channel,rank):
        matrix[:,channel]=np.minimum(matrix[:,channel],w[rank])

    timed=has("when","specific_time")
    request=has("strong_set","request_remove","invite","remind")
    own=has("personal","first_person_event","reference")
    question=has("strong_query","status")
    deleting=has("request_remove")
    # Conflicting scopes and external effects never get a positive object-action label.
    if has("veto","external_alarm") or (has("past") and has("appointment","activity","entry")):
        lift(6,"direct","veto","external_alarm","past")
    if has("negate") and (has("strong_set") or deleting):
        lift(6,"direct","_negated")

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
    return matrix


def possible():
    """A finite superset of late-bound scalar programs, independent of request length."""
    programs=[{} for _ in range(7)]

    def add(c,cap,*grants):
        z=np.zeros(len(INDEX)+1,np.uint8)
        z[0]=cap
        for value,groups in grants:
            for key in groups.split():
                z[1+INDEX[key]]=value
        programs[c][z.tobytes()]=z

    add(0,16)
    add(0,16,(16,"alarm wake"))
    # If a late calendar clip is applied, only the first-person optional grant can be
    # present, as the guard excludes all the other calendar groups.
    for extra in ("","commitment_query"):
        add(1,16,(12,extra))
        add(1,7,(12,extra))
        add(1,7,(7,"first_person_event"),(12,extra))
        for bits in it.product([False,True],repeat=6):
            groups="plans activity occasion invite remind first_person_event".split()
            active=[g for g,v in zip(groups,bits) if v]
            grants=[(16 if g=="invite" else 12,g) for g in active]
            add(1,16,(16,"entry"),*grants,(12,extra))
    for gear in ("","wear where"):
        add(2,7,(7,"weather"),(12,gear))
        add(2,16,(16,"weather"),(12,gear))
        add(2,16,(16,"weather"),(12,"mild"),(12,gear))
    for cap,late in it.product((7,8,16),(False,True)):
        add(3,cap,(cap,"strong_query status"),(min(12,cap),"soft_query"),
            (16,"commitment_query" if late else ""))
    for cap,request,reopen in it.product((4,7,8,16),(False,True),(False,True)):
        add(4,cap,(cap,"strong_set invite alarm_set"),
            (min(12,cap),"future_request first_person_event specific_time" if request else ""),
            (16,"strong_set alarm_set" if reopen else ""))
    add(5,16,(16,"request_remove"))
    add(5,8,(8,"request_remove"))
    # Any active extra grant in role 6 is a hard 16-point veto. Its nonlinear score
    # cannot affect the chooser. Track the base role for non-vetoed samples.
    add(6,16)
    return tuple(np.array(list(g.values()),dtype=np.uint8) for g in programs)


TABLES=possible()
CANDIDATES=np.vstack(TABLES).T.copy()
COLUMNS=np.repeat(np.arange(7),list(map(len,TABLES)))
STARTS=np.cumsum([0]+list(map(len,TABLES[:-1])))
NEG="_negated"


def select_programs(seen):
    matrix=compile_rules(seen)
    active=[0]+[1+INDEX[k] for k in seen]
    selected=[]
    for c,group in enumerate(TABLES[:6]):
        target=matrix[active,c]
        matches=np.flatnonzero(np.all(group[:,active]==target,axis=1))
        if not len(matches):
            raise ArithmeticError(("program not represented",c,sorted(seen)))
        selected.append(int(STARTS[c]+matches[0]))
    selected.append(int(STARTS[6]))
    return selected,bool(np.any(matrix[active[1:],6]==16))


def projected(matrix,row,names):
    out=np.minimum(row,matrix[0])
    for tag in names:
        np.maximum(out,matrix[1+INDEX[tag]],out=out)
    return out
