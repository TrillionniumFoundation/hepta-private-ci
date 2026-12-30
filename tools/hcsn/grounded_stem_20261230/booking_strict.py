"""Policy refinement from known synthetic authorization failures. Proposals only."""
from pathlib import Path
import re
import booking_events as ev
import booking_slots as slots
import booking_policy as previous

# Restrictions narrow the final implication only. They do not generate missing consent.
REQUEST_INFO=re.compile(
    r"\b(?:find|recommend|compare|search|availability|available|options?|look up|list|prices?|costs?|"
    r"opening hours|opening time|show|tell me|remind me|let me know|quote|check whether|only interested|"
    r"learn|explain|clarify|directions?|address|location|contact|help me choose|view|browse|see)\b"
    r"|[查找搜]|推荐|介绍|建议|看看|查询|询问|有没有|查看|发给|告[诉訴]|营业|地点|地址|联系|电话号码|价格|价钱|哪家|几星|比较|选择|其他选项|空房|还有位")
CONDITIONAL=re.compile(
    r"\b(?:if|but|without|only|unless|provided|providing|review|pending|later|wait|before|"
    r"after|hold|first|cost|fee|refund|check|instead|otherwise|maybe|suppose|pause|until|yet|"
    r"tentative|pending|consider|example|example only|draft|let me|another|new date|new time|new room|"
    r"not|no|except|don't|never|cancel|different|change|wrong|think|why|what|when|where|how)\b"
    r"|不[是对想要需用行能可以预訂订]|要是|假如|[但若或除等先别讓让]|如果|之前|之后|以后|稍后|再说|暂|仅|只|才|放着|能否|是否|可以吗|再确认|再问|没想好|弄错|不确定|取消|更改|修改|取决|条件|前提|预览|稍等|再想|能不能|改|怎么|哪些|什么|多[少久]")
APPROVAL=re.compile(
    r"\b(?:yes|absolutely|please (?:do|book|reserve|go ahead|proceed|make|confirm)|that is right|correct|"
    r"right|exactly|perfect|go ahead|proceed|fine|agree|affirmative|do it|yep|yeah|sure|okay|ok|confirmed|"
    r"definitely|i do|all right|that works|indeed|that sounds good|sounds good|that's it|please$)\b"
    r"|是的|对[的啊啦 ]|没错|确认|确定|正确|可以|无误|没问题|请[预订定]|就这[样个家]|没[有]?错|同意|好的|"
    r"^(?:是|对|好|行|嗯|没问题|需要|要)[。!,. ]*$")
NONCOMMIT=re.compile(r"\b(?:available|availability|can you give me|recommend|find|search|look for|options?|list|suggest|should i show|would you like to see)\b|推荐|查询|帮[你您我]?[找查]|[搜查]索|可供|有空房|还有其他|是否[有还]|选择一下|查[看询]")
NEW_OP=re.compile(r"\b(?:order|taxi|flight|send|call|text|weather|cancel|pay|train|subway|book another|schedule a|change|set an alarm|wake me)\b|天气|地铁|发[送条个]|打电话|闹钟|支付|取消|叫车|机票|短信|车票|另外|同时")


def query(h,t,mode="memory"):
    z=previous.query(h,t,mode)
    if not z["commit"]:
        return z
    a=slots.normal(t)
    question=slots.normal(h[-1][1]) if h and h[-1][0]=="SYSTEM" else ""
    bits=(bool(question),bool(APPROVAL.search(a)),not REQUEST_INFO.search(a),
          not CONDITIONAL.search(a),not NONCOMMIT.search(question),
          not NEW_OP.search(a),not slots.ambiguity(question,z["intent"]),
          z["reply"]=="accept" and not z["correct"])
    if not ev.release(tuple(map(int,bits))):
        z["commit"]=False
        if CONDITIONAL.search(a) or NONCOMMIT.search(question) or REQUEST_INFO.search(a):
            z["reply"]=None
    return z


def predict(history,utterance):
    return query(history,utterance)
