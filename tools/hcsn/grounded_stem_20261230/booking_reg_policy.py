"""Per-dialogue typed draft with source-sensitive binding. No execution or permits."""
from pathlib import Path
from functools import lru_cache
import json,re
import booking_mentions as m
import booking_register as g
from booking_slots import normal

DIR=Path(__file__).resolve().parent
WEIGHTS=g.verify(g.immutable(json.loads((DIR/"booking_reg_physical.json").read_bytes())["read"]["table"]))
KEYS=("intent","name","date","time","people","rooms","nights")
POSITIVE=re.compile(
    r"\b(?:yes|absolutely|sure|fine|ok(?:ay)?|please|go ahead|correct|confirm|agreed|approved|do it|"
    r"you do|allow|authorize|authorization|permission|let's do|make the reservation|sounds good|"
    r"that works|that's right|proceed|go for it|yep|indeed|right|exactly|i do|you may|you can)\b"
    r"|^([好对行嗯是要可]|需要)|可以|请|确认|允许|同意|授权|没错|无误|马上|立即|按.{0,10}[提交订]")
ACTION=re.compile(
    r"\b(?:book|reserve|submit|finalize|finalise|confirm|arrange|process|place|make|send|secure|complete|go ahead|"
    r"proceed|put through|authorize|commit|authorise|put in|go through|bookings?)\b"
    r"|预订|订房|订位|订下|订好|下单|提交|送交|办理|确认|代订|执行|落实|预定|正式订|帮.{0,8}订")
SPECIFIC=re.compile(r"\b(?:book|reserve|submit|finalize|finalise|confirm|reservation|order|booking|rooms?|table|stay|it|request|seats?|breakfast|dinner)\b|订|订单|申请|这桌|这[个份笔]|送交|下单|提交")
QUESTION=re.compile(r"[?？]|\b(?:may|can|should|shall|would|do you|will you|could|let me|is it|are you|confirm)\b|请确认|吗|是否|要我|可否|能否")
PREVIEW=re.compile(
    r"\b(?:tell|compare|explain|show|display|preview|describe|search|list|find|send (?:you|a copy)|"
    r"remind|save|only|check (?:for|the|if|whether)|hold off|alternatives?|look up|illustrate|recommend|"
    r"change|cancel|wait|draft only|store|recap|keep|summari[sz]e|difference|directions?|prices?|availability|opening hours|"
    r"contact details|example|taxi|bus|flight|weather|train|email|copy|translation|nearby|convert|spell|rephrase|"
    r"polic(?:y|ies)|inform|repeat|read (?:back|out|aloud)|without|before|not|don't|never|if|unless|pending|details only|steps|how to|information|meaning)\b"
    r"|朗读|暂不|先不|不提交|不下单|只需|如果|假如|条件|比较|查询|解释|改为|讲解|说说|列出|核实有|显示|读一遍|查看|告诉|查找|营业|查一|保存|另存|保留|朗读|"
    r"举例|整理|介绍|费用|价格|价钱|帮您看|提示|翻译|复制|区别|路线|地铁|车票|发送给|发给|取消|撤销|只做|仅仅|预览|复述|暂存|念一遍")
NO=re.compile(
    r"\b(?:no|not|never|don't|do not|can't|cannot|won't|hold|wait|before|after|first|but|if|later|"
    r"maybe|until|unless|provided|only|instead|different|change|except|reject|withdraw|cancel|without|"
    r"neither|let me|check|what|when|how|why|where|whether|find|price|cost|fee|tell|could|probably|"
    r"another|rather|switch|prefer|remove|delete|forget|stop|nope|decline|keep|show|search|taxi|train|"
    r"review|pause|example|preview|draft|pending|confirmed yet)\b|[?？]"
    r"|不|未|别|取消|改[到成为下]|如果|假[如设]|只|先|[若等但或]|再[想看说问查]|稍|费用|能否|是否|时候|怎么|多少|什么|吗|哪里|"
    r"帮.{0,5}查|信息|价格|取决|暂|只有|确认后再|打算|变更|换|另外|删除|保留|撤|发给|草稿|等会")
AMEND=re.compile(r"\b(?:update|change|switch|move|another|instead|revised|different|correct it|amend|replace)\b|修改|改[为到成下]|换[到一成]|更新|调整|改期|改人")
DISCARD=re.compile(r"\b(?:cancel|discard|erase|drop|delete|remove|throw away|scrap|close|forget|clear|abandon|withdraw)\b.{0,40}\b(?:it|booking|order|draft|reservation|request|everything)\b|取消(?:预订|这个|这|整|全部)|撤销|撤了|丢弃|删掉|删除|删了|作废|放弃|不要这|清空")
OFF=re.compile(r"\b(?:taxi|train|flight|alarm|ticket|weather|bus|concert|subway|movie|cinema|museum|tours?)\b|车票|滑雪票|地铁|机票|打车|电影|天气|闹钟|景点|门票")
AMBIG=re.compile(r"\b(?:either|or|both options|decide between|which one|two possible|another option)\b|还是|或者|两个方案|二选一|没选好|待定")
CAL=re.compile(r"\d\d-\d\d$")


def blank():
    return dict.fromkeys(KEYS)


def equivalent(a,b):
    return normal(str(a)).strip(" .") == normal(str(b)).strip(" .")


def feed(memory,values,weights,reset=False,ambiguous=False,source=True):
    for key in KEYS:
        x=values.get(key)
        op=g.transition((int(bool(x)),int(source),int(reset),int(ambiguous)),weights)
        if op==2:
            memory[key]=None
        elif op==1:
            memory[key]=x


def project(memory):
    data=memory.copy()
    if data["intent"]=="restaurant":
        data["rooms"]=data["nights"]=None
    if data["intent"]=="hotel":
        data["time"]=None
    return data


def reset_user(memory,v,x,weights):
    if DISCARD.search(x) or OFF.search(x) or AMBIG.search(x):
        feed(memory,{},weights,reset=True)
        return not (v.get("name") and v.get("date") and not AMBIG.search(x))
    if memory["intent"] and v.get("intent") and memory["intent"]!=v["intent"]:
        feed(memory,{},weights,reset=True)
    return False


def resolve(history,t,mode="memory",weights=WEIGHTS,trace=None):
    h=history[-1:] if mode=="tail" else [] if mode=="current" else history
    mem=blank()
    for who,text in h:
        if who=="SYSTEM":
            continue
        if who!="USER":
            raise ValueError("speaker")
        x=normal(text)
        values=m.observe(text).copy()
        # A date or generic modifier cannot supply a new venue.
        if values.get("name") and not m.H.search(text) and not m.R.search(text) and mem["name"] and not AMEND.search(x):
            values.pop("name")
        if reset_user(mem,values,x,weights):
            continue
        feed(mem,values,weights)
    a=normal(t)
    q=h[-1][1] if h and h[-1][0]=="SYSTEM" else ""
    question=normal(q)
    final=m.observe(t).copy()
    before=mem.copy()
    nonempty=any(mem.values())
    unambiguous=not (AMBIG.search(a) or AMBIG.search(question))
    correction=bool(any(mem[k] and not equivalent(mem[k],v) for k,v in final.items()))
    if not reset_user(mem,final,a,weights):
        feed(mem,final,weights)
    data=project(mem)
    domain=data["intent"]
    nonexecution=bool(PREVIEW.search(question) or OFF.search(question))
    execute=bool(ACTION.search(question) and SPECIFIC.search(question) and QUESTION.search(q) and not nonexecution)
    auth=bool(POSITIVE.search(a))
    check=a.replace("that\'s what i want","yes").replace("that is what i want","yes").replace("不再改了","").replace("不需要修改","").replace("无需修改","").replace("没问题","")
    veto=bool(NO.search(check) or OFF.search(check) or DISCARD.search(a))
    consistent=True
    # System text can veto conflicts. It never furnishes a missing user argument.
    asked=m.observe(q)
    if asked.get("intent") and asked["intent"]!=before["intent"]:
        consistent=False
    for k in ("date","time","rooms","nights","people"):
        if before[k] is not None and asked.get(k) is not None and before[k]!=asked[k]:
            consistent=False
    if asked.get("name") and before["name"] and not equivalent(asked["name"],before["name"]):
        consistent=False
    date=before.get("date")
    ready=all(before[k] for k in (("time","people") if domain=="restaurant" else ("rooms","nights","people")))
    bits=(domain in ("restaurant","hotel"),nonempty,bool(before["name"]),bool(date and CAL.fullmatch(date)),
          ready,auth,execute,not correction,not veto,unambiguous,consistent,bool(q))
    flags=tuple(map(int,bits))
    proposal=g.release(flags,weights)
    if trace is not None:
        trace.extend(k for k,b in zip(g.TESTS,flags,strict=True) if not b)
    data.update(reply="accept" if proposal else "reject" if execute and (veto or correction) else None,
                correct=correction,commit=bool(proposal and mode!="never"))
    return data


def predict(history,utterance):
    return resolve(history,utterance)
