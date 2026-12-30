"""Direct event assignments for scope and approval. Labels never enter the role."""
from pathlib import Path
import re,sys,json
from functools import lru_cache
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import turn_patch as prior
from turn_clock import norm,candidates,fmt
import hia_draft as draft

# Terms express semantic predicates, never a sample identity, task number or clock constant.
EXTRA=[
 ("write",10,r"set|create|make|add|enable|activate|switch on|turn on|need|schedule|draft|prepare|start|put|new|wake me|want|going to need|plan"),
 ("read",10,r"list|check|see|show|tell me|find|look up|look at|review|details|which|how many|what|when|read out|any|existing|have i|do i|are there|already|earliest|active|disabled|enabled|scheduled|turned on|go off|ringing"),
 ("specific_read",10,r"my alarms|alarms? (?:do|have|is|are|did|will|currently)|have set|already|currently|saved|my (?:next|current|active|scheduled|existing)|what time (?:is|are|did)|how many|look up|check|review|show|list|tell me|is there|are there|when|what does|which"),
 ("foreign",12,r"grocery|groceries|shopping|cart|basket|order|pickup|delivery|food|bakery|restaurant|table reservation|camera|motion alert|doorbell|porch|timer|countdown|calculator|calculate|transit|train|trains|bus|subway|rail|transport|northbound|flight|airport|ticket|taxi|cab|ride|score|sports match|game score|weather|forecast|soccer|football|sports|stock|message|email|chat|call|playlist|volume control|music|movie|song|video|radio|calendar|appointment|reminder|task list|to do|to dos|notification|memo app|light|lights|transfer|payment|bank|thermostat|map|navigation|directions|recipe|package|shipment|hotel|booking|account|reservation|task app|notes app|app store|smart home|door lock"),
 ("depart",12,r"switch (?:to|over)|set aside|put aside|move (?:over |on )?to|change (?:the )?(?:subject|topic)|different (?:topic|service|app|subject|request)|another (?:topic|service|app|subject|request)|something else|put (?:it|that|this) aside|set (?:it|that|this) aside|leave (?:it|that|this) alone|back to|let s (?:talk|work)|forget about that for now|unrelated"),
 ("drop",12,r"discard|cancel|scrap|delete|remove|abandon|drop|erase|forget|scratch|retract|withdraw|bin|wipe|clear|throw (?:it |that |this )?(?:out|away)|get rid|call (?:the |this |that |it )?(?:whole )?(?:thing |request |alarm )?off|nevermind|never mind|take (?:it|that) back|no longer (?:need|want)|dont (?:need|want) (?:it|this|that|an alarm)|changed my mind"),
 ("retain",10,r"pending|keep|leave|retain|draft|hold|wait|before|unconfirmed|not yet|dont (?:set|save|activate|do)|do not (?:set|save|activate|do)|pause|later|still deciding|undecided|not now|stop|without|until|not ready|let me think"),
 ("amend",10,r"new time|make it|make that|change|shift|switch (?:it|that) to|correct|move|meant|mistake|instead|replace|should be|rather|actually|different|earlier|later|update|reschedule|adjust"),
 ("enact",10,r"activat(?:e|ing|ion)|enabl(?:e|ing)|sav(?:e|ing)|creat(?:e|ing|ion)|set(?:ting)?|schedul(?:e|ing)|put|switch|turn|add|proceed|finish|go ahead|make|apply|carry (?:it |that )?out|lock|commit|finali[sz](?:e|ing)|submit|execute|process|confirm|register|send (?:it|that) through|put into effect|implement|start|install|go live|take effect|complete|program"),
 ("request",10,r"should (?:i|we)|shall (?:i|we)|can (?:i|we)|may (?:i|we)|do you|would you|are you|would it|is (?:it|that|this)|does (?:it|that|this)|will you|ready|permission|authori[sz]|approval|approve|go ahead|confirm|proceed|okay (?:if|to)|all right (?:if|to)|want me|like me|wish me|agree|correct|right"),
 ("point",10,r"it|that|this|alarm|pending|proposal|draft|entry|item|those|these|now|as (?:is|discussed)|request|plan|details|ahead|one|above|agreed|go live"),
 ("details",12,r"which|what|when|where|whose|how|(?:a|the|an|another) (?:name|label|note|tone|sound|chime|bell|ringtone|title|description|device)|volume|snooze|repeat|choose|select|or|anything else|what else|which day|give me|tell me|just once|change any|before (?:i|we)|for what time"),
 ("accept",12,r"yes|yep|yeah|yup|indeed|absolutely|sure|perfect|certainly|approved|approve|approval|i do|i confirm|i agree|i accept|i consent|you may|you can|i authori[sz]e|i give|go ahead|proceed|do it|do so|please do|make it so|sounds good|that works|fine|okay|ok|correct|right|affirmative|looks good|agreed|exactly|by all means|please (?:activate|save|enable|start|create|apply|set|put)|confirmed"),
 ("veto",12,r"no|nope|not|never|dont|wont|cant|cannot|hold|wrong|incorrect|error|reject|decline|instead|change|different|rather|wait|stop|mistake|maybe|unless|if|first|except|before|yet|or|but|only|later|unsure|whether|perhaps|without|pause|refuse|delay|postpone|negative|unconfirmed|pending|doubt"),
 ("inform",12,r"features|information|how do i|explain|tell me about the service|what can|tutorial|teach|example|demo|practice|test only|just asking"),
 ("completed",12,r"has been|have been|was set|successfully|i ve set|i have set|is now|set successfully|all set|is scheduled|already saved|went through|was created|alarm is set|i set (?:the|your)|booking complete"),
 ("failed",12,r"failed|unable|couldnt|could not|cannot|cant|didnt|not able|wasnt|error|problem|unsuccessful"),
 ("negative",12,r"no|not|nope|wrong|decline|reject|never|dont|negative|wait|hold off|incorrect|instead|meant|rather|stop|refuse|not yet|not now|unconfirmed|change|actually"),
]
KEYS=[k for k,_,_ in EXTRA]
RX=[re.compile(r"\b(?:"+r+r")\b") for _,_,r in EXTRA]
ALL=(1<<len(KEYS))-1


def table(mask=ALL):
    d=len(EXTRA)
    rows=[[0]*d+row for row in prior.table_for(255)]
    for i,(_,v,_) in enumerate(EXTRA):
        r=[0]*len(rows[0])
        if (mask>>i)&1:
            r[i]=v
        rows.append(r)
    return rows


def extract(readout):
    old=prior.table_for(255)
    if len(readout)!=len(old)+len(EXTRA):
        raise ValueError("field size")
    mask=sum(int(row[i]!=0)<<i for i,row in enumerate(readout[len(old):]))
    if table(mask)!=readout:
        raise ValueError("unrecognized coordinate")
    return mask

TIME_SIGNAL=re.compile(r"\b(?:am|pm|oclock|clock|past|midnight|noon|midday|morning|evening|night|afternoon|tonight|dawn|daybreak|sunrise|sunset)\b|\d\s*:\s*\d")
COUNT=re.compile(r"\b(?:loaf|loaves|loaf of|slices?|litres?|pounds?|dozen|units?|cans?|packets?|dollars?|tickets?|tables?|portions?|points?|items?|people|boxes?|bags?|bottles?|kilos?|cartons?|orders?|times?|steps?|guests?|packages?|things?)\b")
AMEND=re.compile(r"\b(?:make it|change|set|new|switch|replace|instead|move|meant|reschedule|adjust)\b")
ENDED=re.compile(r"\b(?:whole|entire|altogether|completely|for good|cancel (?:it|the|this)|delete|forget|discard|unwanted|erase|abandon)\b")
SOFT=re.compile(r"\b(?:dont|do not|never) (?:delete|cancel|discard|forget|drop|erase|remove)\b")
HOLD=re.compile(r"\b(?:dont|do not|not|no|maybe|wait|later|before|only|proposal|draft only|as a draft|keep (?:it |this |that )?(?:as |a )*draft|hold|pause|tentative|undecided|without|if|or|but|whether)\b")
FRESH=re.compile(r"\b(?:new|another|draft|prepare|create|set up|please set|add (?:me |a |an )|need|want|wake me)\b")
MOVE=re.compile(r"\b(?:instead|switch to|now|different|else|unrelated|about|lets|let s|open|back to|start|rather|work on|move on|use the|order|search|check the)\b")
ALARM=re.compile(r"\b(?:alarm|alarms|wake me|wake us|wake up call)\b")
SCOPE=re.compile(r"\b(?:only|hold|alone|aside|pause|later|forget|leave|ignore|put aside|instead)\b")
THIRD=re.compile(r"\b(?:for (?:the |my )?(?:name|label|title)|call (?:it|this|that)|named|called|label it|title it)\b")
ONCE=re.compile(r"\b(?:once|one time|one off)\b")
AUTH=re.compile(r"\b(?:permission|approval|authorized|authorised|authorize|authorise|consent|go ahead|ready for|may i|can i|shall i|should i|do you|would you)\b")
DENY_ASK=re.compile(r"\b(?:not|dont|no|without|what if|example|imagine|suppose|why|discuss|details about|learn|walk through)\b")


@lru_cache(maxsize=4096)
def parse(text):
    s=norm(text)
    v=prior.v2.features(s)
    h=sum(1<<i for i,r in enumerate(RX) if r.search(s))
    clock=re.sub(r"\b(?:twelve|12(?::00)?)\s+(noon|midnight|midday)\b",r"\1",s)
    clock=ONCE.sub("once",clock)
    clock=re.sub(r"\b(?:that|another|which|new|same|this) one\b","it",clock)
    clock=re.sub(r"\bone (?:alarm|more|for)\b","alarm",clock)
    clock=re.sub(r"\b(?:i|we|they) am\b","i",clock)
    marker=TIME_SIGNAL.search(clock)
    if not marker and (COUNT.search(clock) or THIRD.search(clock)):
        times=[]
    else:
        times=candidates(clock)
        if not marker and not re.search(r"\b(?:by|for|at|to|around|about|until|make it|change it|set it)\b",clock) and len(clock.split())>1:
            times=[]
    return s,v,h,tuple(times),"?" in text


@lru_cache(maxsize=512)
def labels(bits):
    return frozenset(k for i,k in enumerate(KEYS) if bits>>i&1)


def run(history,text,mask=ALL,mode="vm",trace=None):
    if mode not in ("vm","python"):
        raise ValueError("machine")
    step=draft.vm_step if mode=="vm" else draft.step
    state=0
    focus=None
    concluded=None
    prompt=False
    ans=prior.v2.clear()
    def emit(e,m=None):
        nonlocal state
        old=state
        state,out=step(state,e,m)
        if trace is not None:
            trace.append((old,e,m,state,out))
        return out
    for who,words in [*history,("USER",text)]:
        if who not in ("USER","SYSTEM"):
            raise ValueError("actor")
        user=who=="USER"
        s,v,bits,values,q=parse(words)
        f=labels(bits&mask)
        direct=v["clock_anchor"]>=8
        prior_time,armed=draft.decode(state)
        if not direct and focus is None:
            continue
        foreign=bool("foreign" in f or v["service_switch"])
        switching=bool((user and "depart" in f and not ("enact" in f and not foreign and direct))
                      or (foreign and (not direct or MOVE.search(s) or SCOPE.search(s))))
        clauses=[norm(x) for x in re.split(r"[.?!;]+",words) if norm(x)]
        if user and direct and len(clauses)>1 and SCOPE.search(clauses[0]) and not ALARM.search(clauses[-1]):
            if re.search(r"\b(?:instead|lets|let s|move|different|other|switch to|open|configure|prepare|search|read|send|start|make a|create a)\b",clauses[-1]):
                switching=True
        if user and direct and "depart" in f and re.search(r"\b(?:aside|different|switch to|instead|else)\b",s):
            switching=True
        # A label can mention another domain. It never doubles as approval.
        if user and not direct and THIRD.search(s) and not ("depart" in f or MOVE.search(s)):
            switching=False
        if switching:
            emit("switch")
            focus=concluded=None
            prompt=False
            ans=prior.v2.clear()
            continue
        multi=len({n for n,_ in values})>1
        minute=None if multi else prior.bind(values,None)
        if minute is not None and prior_time is not None and not values[-1][1] and minute%720==prior_time%720:
            minute=prior_time
        if not user:
            if "completed" in f and not q:
                emit("receipt_ok")
                prompt=False
                continue
            if "failed" in f:
                emit("receipt_fail")
                prompt=False
                continue
            if direct and not focus:
                focus="query" if "specific_read" in f and "write" not in f else "set"
            if direct and (v["new_set"] or "write" in f) and "specific_read" not in f:
                focus="set"
            permission=bool(("request" in f or AUTH.search(s)) and "enact" in f and
                            ("point" in f or minute is not None))
            echoed=bool(v["echo"] and (minute is not None or v["confirm"] and "point" in f))
            ask=bool(focus=="set" and prior_time is not None and not multi and not foreign
                    and not DENY_ASK.search(s) and (q or echoed or v["confirm"])
                    and (permission or echoed) and ("details" not in f or echoed and minute is not None))
            prompt=bool("details" in f and re.search(r"\b(?:time|when|what hour|clock)\b",s))
            if ask:
                emit("ask",minute)
            else:
                emit("idle")
            continue

        yes=bool("accept" in f or v["consent"])
        reject=bool("negative" in f or "drop" in f or v["danger"] or v["no"])
        veto=bool(reject or "veto" in f or HOLD.search(s) or "retain" in f and not ("enact" in f and "draft" in s and "keep" not in s and "pending" not in s) or v["unsure"] or q or multi or foreign or "inform" in f)
        cancel=bool("drop" in f and not any(SOFT.search(norm(x)) for x in re.split(r"[.?!;]+",words)) and
                    not (minute is not None and AMEND.search(s) and not ENDED.search(s)))
        if not armed and direct:
            if "inform" in f or re.search(r"\b(?:no (?:alarm )?(?:request|questions)|not (?:looking|asking) (?:to|for))\b",s):
                focus="other"
            elif "specific_read" in f and (not FRESH.search(s) or minute is None and re.search(r"\b(?:look up|check|list|review|show|find|see|tell|read|how many)\b",s)):
                focus="query"
            elif "read" in f and "write" not in f:
                focus="query"
            elif "write" in f or minute is not None or not focus:
                focus="set"
        if not armed and focus=="query" and minute is not None and FRESH.search(s):
            focus="set"
        # New input cannot count as the previous service's consent.
        reply=None
        corrected=False
        out=None
        if cancel or focus=="other":
            reply="reject" if armed else None
            emit("cancel")
            focus="other"
            concluded=None
        elif focus=="query":
            emit("cancel")
            concluded=None
        elif armed and minute is not None and prior_time!=minute:
            corrected=True
            reply="reject"
            emit("repeat",minute)
        elif armed and reject:
            reply="reject"
            emit("reject")
        elif armed and yes and not veto:
            reply="accept"
            out=emit("yes",minute)
            concluded=out
        elif focus=="set" and minute is not None and not multi and (prompt or direct or prior_time is not None or "amend" in f):
            corrected=bool(prior_time is not None and prior_time!=minute)
            emit("draft" if prior_time is None else "repeat",minute)
            concluded=None
        else:
            emit("idle")
        value=draft.decode(state)[0]
        if value is None and focus=="set":
            value=concluded
        ans=dict(intent=focus,time=fmt(value),reply=reply,correct=corrected,commit=out is not None)
        prompt=False
    return ans
