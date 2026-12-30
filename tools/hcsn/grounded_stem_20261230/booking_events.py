"""Bilingual evidence, row-stable direct assignments. No look-up of venues here."""
from pathlib import Path
from functools import lru_cache
import json,re
from booking_slots import normal
from hia_action import choose

# Each clause is a hand-authored concept. Both languages share a decision space.
CUES=[
 ("hotel",12,r"\b(?:hotels?|rooms?|resorts?|hostels?|accommodation|suites?|lodging|guest ?houses?)\b|酒店|飯店房|宾馆|旅[馆店]|賓館|旅館|客房|房间|房間|住宿|民宿|套房|入住|间房|晚房"),
 ("hotel",7,r"\b(?:stay|sleep|nights?|check ?in|checking in|check out|place to stay)\b|住[几一两三四五六七八九十0-9]|住[宿店]|退房|住下|住处|住處|入住|几晚|幾晚"),
 ("restaurant",12,r"\b(?:restaurants?|tables?|eatery|eateries|dining|cafe|diner|bistro|food|cuisine|dinner|lunch|breakfast|brunch|takeaway)\b|餐[廳厅馆館桌]|酒楼|饭店|茶楼|食肆|菜馆|美食|咖啡|吃|就餐|用餐|晚饭|午饭|晚餐|早餐|午餐|订位|订座|座位|飯館|餐饮|食物"),
 ("restaurant",7,r"\b(?:eat|seat|seats|party of|meal|menu|diners?|dishes?|delicious)\b|口味|晚[上餐]|订桌|[个几两0-9]位|[个几两0-9]人"),
 ("external",12,r"\b(?:weather|forecast|rain|temperature|humidity|subway|metro|mtr|train|route|attractions?|landmarks?|museum|sights?|monument|amusement|tourism|tourist|sightseeing|parks?|places? to visit)\b|天气|天氣|气温|温度|下雨|地铁|地鐵|港铁|路线|换乘|景点|景點|博物馆|旅游|游览|景区|去玩|公园|好玩"),
 ("order",10,r"\b(?:book|booking|reserve|reservation|reservations|secure|arrange|schedule|stay at|please get me|hold a table|booked)\b|预[定订]|預[訂定]|订[一两三四五六0-9个位房座桌间下]|帮我订|给我订|想订|订这|就订|订[了好]|订个|订餐|订位|订房|訂|留房|预约|定[个房座一下位两三]"),
 ("request",9,r"\b(?:i want|i would like|i'd like|i need|i'll|i will|let us|let's|can you|could you|please|for me|help me|like to|i choose|i'll take|we need)\b|帮我|給我|请|麻烦|我[想要需]|就[它这那]|可以帮|替我|给我|我要|选择"),
 ("seek",10,r"\b(?:suggest|looking for|look for|recommend|search|find|show me|anything else|any other|options?|another|how much|which|where|price|other places|different)\b|推荐|找|查[一下看询]|多少[钱塊]|搜索|有没|有没有|其他|别的|還有|还有|价格|哪[里儿家]|怎样|怎么样|什么样|换一[个家]"),
 ("detail",10,r"\b(?:address|telephone|phone|contact|location|postcode|zip code|rating|reviews?|star|distance|how far|allow|facilities|pets?|wifi|directions?|payment|price range|opens?|close|nearest)\b|地址|電話|电话|联系|评分|幾星|几星|怎么走|位置|设施|距离|营业时间|支付方式"),
 ("verify",12,r"\b(?:confirm|confirmation|correct|verify|right|is that|do you want|are you sure|you want to|would you like|is it|do i|have i got|shall i|should i|am i|you would like|go ahead|sound good|is this|okay|all right|please check)\b|确认|確[認定]|正[确確]|是否|没[有错问]|对[吗吧不的嘛]|對嗎|确定|可以[么吗吧]|是[吧吗不是]|核[实對对]|确认一下|一下对"),
 ("approve",12,r"\b(?:yes|yep|yeah|yup|correct|right|okay|ok|please|go ahead|sure|certainly|absolutely|that works|do so|sounds good|great|perfect|exactly|true|confirm|indeed|i do|i am|you got it|fine|affirmative|of course|i agree|proceed|book it|agreed|good|alright|all right|accurate|that is it|definitely|of course|that's it|it is|you can|that will do)\b|没[有错问]|正[确確]|[是对好行嗯]|可以|确认|确定|麻烦|請|请|没事|无误|就[这样這樣它这]|同意|好的|需要"),
 ("reject",12,r"\b(?:no|nope|not|never|wrong|incorrect|don't|cant|can't|cannot|wait|stop|hold off|decline|maybe|unsure|instead|cancel|rather|if|change|but|except|unless)\b|不是|不对|不[想要可以行订定能需]|不要|取消|等[等一]|再说|搞错|先别|别[订定]|错了|改成|换成|暂[时停]|还没|不确定|有误"),
 ("prompt",10,r"\b(?:how many|how long|what date|what day|what time|what is your|what's your|may i (?:know|have)|under what|which day|which date|which time|for how|when do|when would|what name)\b|几间|多少[间晚天房人位]|几[位晚天点号月人]|哪[一天号]|什么时间|您的名字|姓名|称呼|什么时候|名字是"),
 ("failed",10,r"\b(?:sorry|unavailable|failed|unable|not available|no availability|could not|couldn't|not possible|fully booked|sold out|no rooms|no tables|please change)\b|抱歉|很遗憾|失败|没有[空可房座]|已满|没房|客满|无[法空]|满了|换[一个下]|不能预订"),
 ("completed",10,r"\b(?:successfully|successful|is booked|have booked|has been|reserved for you|confirmed|complete|reference number|confirmation code|your reservation is|all set|i booked|i've booked|success)\b|成功|已[经为给帮预订完]|訂好了|预订好了|确认号|订单号|完成|订好|编号"),
 ("close",9,r"\b(?:goodbye|bye|thanks|thank you|that's all|that is all|no more|nothing else|see you|good day)\b|谢谢|再见|多谢|不用了|没了|没什么|就这样|拜拜|辛苦|够了"),
 ("modify",10,r"\b(?:change|instead|rather|make it|switch|replace|different|another time|actually|how about|try|update|new date|new time|new number)\b|更改|换成|改[为成一到]|试试|要不|重新|那就|另外|改[天期]"),
]
COLUMNS=list(dict.fromkeys(k for k,_,_ in CUES))
PATTERNS=[re.compile(t) for _,_,t in CUES]


def table():
    rows=[]
    for k,r,_ in CUES:
        rows.append([r if c==k else 0 for c in COLUMNS])
    return rows


def validate(w):
    if w!=table():
        raise ValueError("unexpected weight table")
    return tuple(tuple(row) for row in w)


@lru_cache(maxsize=4096)
def classify(text,coeff):
    subject=normal(text)
    ids=[i for i,p in enumerate(PATTERNS) if p.search(subject)]
    return {c:sum(coeff[i][j] for i in ids) for j,c in enumerate(COLUMNS)}


@lru_cache(maxsize=4096)
def domain(scores):
    out,values=choose([[a] for a in scores],[1],6,2)
    if tuple(values)!=scores:
        raise ValueError("HIA score")
    return ("restaurant","hotel","external")[out] if out>=0 else None


@lru_cache(maxsize=256)
def release(bits):
    k,v=choose([list(bits)],[1]*len(bits),len(bits),1)
    if v[0]!=sum(bits):
        raise ValueError("V9 gate")
    return k==0
