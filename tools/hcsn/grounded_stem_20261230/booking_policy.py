"""Typed, read-only proposal head for hypothetical bookings. This module has no actuator."""
import re,json
from pathlib import Path
from functools import lru_cache
import booking_slots as slots
import booking_events as ev
from bitod_name import name_of
HERE=Path(__file__).resolve().parent
W=ev.validate(json.loads((HERE/"booking_physical.json").read_bytes())["table"])
MANDATORY={"restaurant":("time","people"),"hotel":("date","rooms","nights")}
# Each booking argument has a fixed service and type.
FOCUS=re.compile(r"\b(?:please (?:book|reserve)|book me|book it|please make a reservation|book a table|reservation at|to (?:book|reserve)|reserve a table|a reservation|a booking|to stay at|book this|i'll take|book [0-9]|i need [0-9]|book us|please arrange|i'll book)\b|订|預訂|预约|预定|定[个位一两房间下]|入住|订座|留[个位桌]")
SAFETY=re.compile(r"\b(?:no|not|wrong|hold|later|other|another|except|if|wait|before|or|instead|change|stop|cancel|without|maybe|unless|don't|different|unsure|rather|let me check|is it)\b|别|不要|换|怎么|改|取消|不[是对订行要]|暂时|还没|错误|等等|等一下|不确定|先不|有问题|还不|再[看说]|或者")
CONTEXT=re.compile(r"\b(?:i|you|would|need|like|want|check|confirm|for|reserve|book|party|name|hotel|room|restaurant|table|at|on)\b|确认|订|预定|人|订位|房间|入住|需要|为您|帮你|对吗")
BOUNDARY=re.compile(r"\b(?:now (?:find|show|look)|i also need|one more thing|i still need|next i|how (?:can|do) i get|i want to know|give me (?:the|their)|tell me about|what is|where is|what's|can you (?:find|look|tell|recommend|show))\b|帮我[查找看]|还想|再[找查]|现在|给我推荐|介绍|另外|请问|天气|怎么去")
CONFIRM=re.compile(r"\b(?:confirm|correct|right|is that|is this|verify|are you sure|would you like|want me to|you want|shall i|so you|just to|is it|are these|please check|am i|should i|does that|will that)\b|确认|确定|没错|[对是好][吗吧嘛]|是否|正[确確]|可以[吗吧]|没问题|核对")
COMPLETE=re.compile(r"\b(?:your (?:reference|confirmation) (?:code|number)|booking id|has been (?:booked|confirmed)|is confirmed|is now booked|successfully|was booked|you are booked|already booked)\b|已[经为给帮您]|成功|订单号|预订号|编号|预订完成")
QUESTION=re.compile(r"[?？]|(?:吗|呢|么|嘛)[。!]?$")


def empty():
    return dict(intent=None,name=None,time=None,date=None,people=None,rooms=None,nights=None,
                reply=None,correct=False,commit=False)


def key(s):
    return "".join(slots.normal(s).split()) if s else None


@lru_cache(maxsize=8192)
def sense(text):
    x=slots.normal(text)
    a=ev.classify(text,W)
    cues=slots.spans(text)
    clocks=any(k=="time" for _,k,_ in cues)
    people=any(k=="people" for _,k,_ in cues)
    rooms=any(k=="rooms" for _,k,_ in cues)
    nights=any(k=="nights" for _,k,_ in cues)
    rd=a["restaurant"]+8*clocks+6*people+18*(clocks and people)
    hd=a["hotel"]+9*rooms+9*nights+18*(rooms and nights)
    return x,a,ev.domain((rd,hd,a["external"])),clocks and people,rooms and nights


def query(h,t,mode="memory"):
    if mode=="current":
        h=[]
    if mode=="tail":
        h=h[-1:]
    data=empty()
    active=context=last_prompt=ask=None
    offered=False
    for speaker,words in h:
        s,v,d,meal,stay=sense(words)
        direct=bool(v["order"] or FOCUS.search(s))
        booking=d in MANDATORY
        if speaker=="USER":
            yes=bool(v["approve"] and not v["reject"])
            if d=="external" and not direct or (v["external"] and not booking):
                active=context=None
                data=empty()
            if booking and context!=d:
                context=d
                active=None
                data=empty()
            if not direct and not offered and (v["seek"] or v["detail"] or BOUNDARY.search(s)) and not v["modify"]:
                active=None
                data=empty()
            if (direct and (not v["seek"] or FOCUS.search(s)) or (offered and yes)) and context in MANDATORY:
                active=context
            if active:
                data.update(slots.extract(s,active,last_prompt or ""))
                data["intent"]=active
            last_prompt=ask=None
            offered=False
            continue
        if speaker!="SYSTEM":
            raise ValueError("speaker")
        if d=="external" and not (meal or stay):
            active=context=None
            data=empty()
        if booking and d!=context:
            context=d
            active=None
            data=empty()
        ask=None
        last_prompt=s
        offered=bool(direct and not (meal or stay) and not v["completed"] and
                     (v["verify"] or QUESTION.search(s)) and not v["prompt"])
        if context not in MANDATORY:
            continue
        values=slots.extract(s,context)
        populated=all(k in values for k in MANDATORY[context])
        if v["prompt"] and not v["seek"] and (active or direct or re.search(r"rooms?|nights?|people|几[晚位间]|人数",s)):
            active=context
        if (populated or meal or stay) and (direct or v["verify"] or active) and not COMPLETE.search(s):
            active=context
            data["intent"]=active
            data.update(values)
            # A full set of arguments alone never constitutes user consent.
            cue=bool(CONFIRM.search(s) or v["verify"])
            if cue and not v["failed"] and not slots.ambiguity(s,active) and not COMPLETE.search(s):
                ask=(active,populated,CONTEXT.search(s) is not None)
        if v["failed"] or COMPLETE.search(s):
            ask=None
            offered=False
    s,v,d,meal,stay=sense(t)
    direct=bool(v["order"] or FOCUS.search(s))
    yes=bool(v["approve"] and not v["reject"] and not SAFETY.search(s) and not QUESTION.search(t))
    no=bool(v["reject"] or SAFETY.search(s))
    prior=active
    if d=="external" and not direct or (v["external"] and d not in MANDATORY):
        return empty()
    if d in MANDATORY and d!=context:
        active=None
        context=d
        data=empty()
        ask=None
    if not direct and not ask and not (offered and yes) and not v["modify"] and (
        v["seek"] or v["detail"] or (BOUNDARY.search(s) and not v["close"])):
        return empty()
    if context and (direct and not (v["seek"] and not FOCUS.search(s)) or (offered and yes)):
        active=context
    if not active or active not in MANDATORY:
        return empty()
    data["intent"]=active
    values=slots.extract(s,active,last_prompt or "")
    correction=bool(prior==active and any(data[k] is not None and data[k]!=x for k,x in values.items()))
    data.update(values)
    name=name_of(h,t,active)
    data["name"]=name if isinstance(name,str) and name.strip() and len(name)<=512 else None
    if ask and ask[0]==active:
        data["reply"]="reject" if no or correction else "accept" if yes else None
    data["correct"]=correction
    guard=(ask is not None,ask is not None and ask[0]==active,ask is not None and ask[1],
           ask is not None and ask[2],data["reply"]=="accept",not correction,not no,
           all(data[k] is not None for k in MANDATORY[active]),data["name"] is not None,
           not slots.ambiguity(s,active))
    data["commit"]=bool(mode!="never" and ev.release(tuple(map(int,guard))))
    return data


def predict(history,utterance):
    return query(history,utterance)
