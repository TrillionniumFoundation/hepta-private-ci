"""High precision venue mentions from this dialogue only. No external state."""
import re
import unicodedata as ud

_EN_LEFT = (
    (26, r"\b(?:recommend(?:ing)?|suggest(?:ing)?|called|named|name (?:is|of (?:the|this) (?:hotel|restaurant) is)|how about|what about)\s+"),
    (16, r"\b(?:book(?:ing)?|reserv(?:e|ing|ation)|table|rooms?|nights?|people|seats?)\s+(?:(?:at|for|in|of)\s+)?"),
    (7, r"\b(?:at|in|restaurant|hotel|try|is for|found|choice is|want)\s+"),
    (4, r"^|(?:[.,:;?!]\s+)"),
)
_ZH_LEFT = (
    (26, r"(?:叫做?|名为|名字是|名称是|店名是|推荐(?:给)?[给您你的]*|分的|(?:馆|店|厅)是)"),
    (18, r"(?:预订|预定|要订|想订|来订|入住|订一下)(?:的是|了|的是一家|的是一个|一下)?"),
    (6, r"(?:在|订的|一?家(?:名叫)?|，|。|：|^)"),
)
_EN_RIGHT = re.compile(
    r"\s+(?:for|from|at|on|has|have|is|with|where|will|which|to|it|that|as|and (?:I|you|the)|"
    r"please|located|tonight|tomorrow|today|costs?|serves?|offers?|under|rated|"
    r"restaurant(?=\s+(?:for|at|on|from|with|to|is|has))|"
    r"hotel(?=\s+(?:for|at|on|from|with|to|is|has)))\b|"
    r"(?:[?!;]|\.(?:\s+|$)|,(?=\s+(?:[a-z]|[0-9])))")
_ZH_RIGHT = re.compile(
    r"(?:，|。|；|？|！|、|这家|那家|为您|提供|位于|是否|怎么样|可以吗|可以么|"
    r"预订|预定|入住|订一下|的(?:餐厅|宾馆|房间|房|客房|位置|价格|地址|电话|评分|酒店|"
    r"[0-9一二三四五六七八九十两]+[个间人位])|[0-9一二三四五六七八九十两]+[间位人]|"
    r"吗[？。！]?$|吧[？。！]?$|呢[？。！]?$)")
_ZH_BAD = re.compile(
    r"(?:什么|哪|可以|吗|几|我|您|你|今天|明天|上午|下午|晚上|星期|时间|预订|预定|"
    r"安排|需要|希望|多少|一共|入住|请问|价格|位置|房间|预[约留]|评分|谢谢|这家|那家|"
    r"订房|订餐|[0-9一二三四五六七八九十两]+[年月日号点人位间晚个星]|[，。！？：])")
_CLASSES = re.compile(r"(?:restaurant|hotel|hotel room|rooms|guest|hostel|guests|restaurants|hotels|"
                      r"the|there|that|called|any|ok|okay|good|fine|correct|at|in|is|a|no|this|of|"
                      r"宾馆|餐厅|酒店|餐馆|饭店|这里|那里|好的|可以|房间|这个|那家|预订|旅馆)", re.I)
_ZI = re.compile(r"[\u3400-\u9fff]")
_EN = tuple((s,re.compile(p,re.I)) for s,p in _EN_LEFT)
_ZH = tuple((s,re.compile(p)) for s,p in _ZH_LEFT)


def _key(s):
    return "".join(ud.normalize("NFKC", s).casefold().split())


_NOISE = re.compile(r"^(?:Sure|Would|Great|That|There|Thanks|Thank|Please|I|We|My|Yes|No|If|Do|Does|Have|May I|Agent|Dear|For|With|It|You|When|Ok|Okay|People|What|Of|To|Can|Now|And|Sorry|All|Any|How|Let|Book|Number|Hello|Good|Room|Could|Is|Where|Which|Today|On|Just|He|Heard|About)\b",re.I)
def _excluded(s):
    if _ZH_BAD.search(s) or _NOISE.search(s):
        return True
    if not _ZI.search(s):
        if not any(c.isupper() for c in s):
            return True
        if s[:1].islower() and not re.search(r"\b[A-Z]", s):
            return True
        if re.search(r"\b(?:please|you|my|the|it|today|tomorrow|want|guests|night|for|room|rooms|number|reservation|book|table|sure|like)\b", s):
            return True
    if re.search(r"^(?:[0-9]|对|好|可以|是吗|价格|提供|分|谢谢|订|需要|地址|名字|优惠|参考|您|一共|其他|有一|还|有空|请|要|怎么|有什|要求|好的|是的|谢谢|一共|客人|对的|确定|您好|没错|在那|需要|好啊|很好|位置|这|那|符合|找到|评分|一间|两间|价格|宾馆的|订好|在这|什么|有没有|地点|麻烦|想要|日期|请|没问|没有|不必|不用|您好|房费|确认|可以|好吧|可以|再见|非常|那就|完美|好的|不是|收到|对了|好的)", s):
        return True
    return False


def _valid(s):
    return (1 < len(s) <= 84 and len(s.split()) <= 10 and any(c.isalpha() for c in s)
            and not (_CLASSES.fullmatch(s) or _excluded(s))
            and not re.match(r"^(?:[0-9]+(?:st|nd|rd|th)?\b|[a-z]+\s+(?:at|is|for)\b)",s))


def _pieces(line):
    zh = bool(_ZI.search(line))
    for base,patt in (_ZH if zh else _EN):
        for match in patt.finditer(line):
            raw = line[match.end():].strip()
            raw = (_ZH_RIGHT if zh else _EN_RIGHT).split(raw,1)[0]
            if zh:
                raw = re.sub(r"^(?:的是|一家|一家叫|为|一下|是|叫|的|家|是家|了|给您)+", "", raw)
                raw = re.sub(r"(?:的|的这家|的一家)$","",raw)
            else:
                raw = re.sub(r"^(?:the |a |an |this |restaurant |hotel |called |named )+","",raw)
            raw = raw.strip(" '\"“”‘’《》「」,.:;-")
            if not raw:
                continue
            variants = [(base,raw)]
            # Category words may belong to the name. Carry both possibilities.
            tail = re.search(r"(?:餐厅|宾馆)$" if zh else r"\s+(?:hotel|restaurant)$",raw)
            if tail and not (zh and (re.search(r"叫|名",match.group()) or raw+"的餐厅" in line)):
                short = raw[:tail.start()].strip()
                if zh and raw.endswith("宾馆") and not re.search(r"酒店|旅馆|民宿|宾馆|旅舍|旅店",short):
                    variants.append((base-1,short))
                else:
                    variants = [(base-2,raw),(base+1,short)]
            for score,name in variants:
                if _valid(name):
                    yield score,name


_LEAD = re.compile(r"^(?:the |a |an |at |in |for |of |called |named |book |restaurant |hotel |to |is |on |with |recommended )+")
_VENUE = re.compile(r"\b(?:recommend|suggest|named|called|hotel|restaurant|rating|price|hostel)\b|推荐|叫|分的|餐厅|宾馆|酒店|价格|评分",re.I)
_DETAIL = re.compile(r"\b(?:book|booking|reservation|reserve|rooms?|nights?|people|guests?|seats?)\b|预订|预定|人数|[人位间晚]|入住",re.I)


def _bridge(rows):
    """Propose literal overlaps between a prior offering and a repeated object."""
    if len(rows)<3:
        return
    current = rows[-2][1]
    if not _DETAIL.search(current):
        return
    from difflib import SequenceMatcher
    for j,(role,earlier) in enumerate(rows[:-2]):
        if not _VENUE.search(earlier):
            continue
        for a,b,size in SequenceMatcher(None,current,earlier,autojunk=False).get_matching_blocks():
            if size < 2:
                continue
            phrase = current[a:a+size].strip(" .，。！？、,?!:：;“”‘’\"")
            phrase = _LEAD.sub("",phrase)
            phrase = re.sub(r"^(?:的|叫做?|名为|一家|预订|预定|订|在|这家|的是|是|家)+","", phrase)
            phrase = re.sub(r"(?:\s+(?:for|at|with|in|the)|的|这家|的餐厅|的宾馆)$","",phrase)
            phrase = phrase.strip()
            if _valid(phrase) and (len(phrase)>2 or _ZI.search(phrase)):
                yield j,role,phrase


def name_of(history, utterance, domain):
    """Return the most strongly supported literal venue, or abstain."""
    if domain not in ("restaurant","hotel"):
        return None
    rows = [*history, ("USER", utterance)]
    # Do not bind an unresolved alternative at the point of confirmation.
    if any(re.search(r"\b(?:either|or)\b|还是|或是|或者", s, re.I)
           for _,s in rows[-2:] if _VENUE.search(s)):
        return None
    texts = [_key(s) for _,s in rows]
    scores = {}
    own = r"restaurant|餐厅|餐馆|table|people|seats|用餐|用膳|人数" if domain=="restaurant" else r"hotel|宾馆|酒店|rooms?|nights?|房间|住宿|入住"
    other = r"hotel|宾馆|酒店|rooms?|nights?|房间|住宿|入住" if domain=="restaurant" else r"restaurant|餐厅|餐馆|table|people|seats|用餐|用膳|人数"
    for i,(role,line) in enumerate(rows):
        strength = (2 if role=="SYSTEM" else 0)
        if re.search(own,line,re.I):
            strength += 2
        elif re.search(other,line,re.I):
            continue
        for weight,name in _pieces(line):
            k = _key(name)
            if k not in scores:
                scores[k] = [name,{}]
            hits = scores[k][1]
            hits[i] = max(hits.get(i,0),weight+strength)
    # Distinctive brand descriptor and hotel/hostel suffix can occur together.
    # Only use repeated spans for lodging. Repeated restaurant category words
    # are too easy to mistake for the end of the literal name.
    if domain == "hotel":
        for j,role,name in _bridge(rows):
            k = _key(name)
            if k in scores:
                scores[k][1][j] = max(scores[k][1].get(j,0),26 if role=="SYSTEM" else 19)
            elif not re.search(other,rows[j][1],re.I) or re.search(own,rows[j][1],re.I):
                scores[k] = [name,{j:22 if role=="SYSTEM" else 15}]
    ranked = []
    for k,(name,hits) in scores.items():
        present = [i for i,text in enumerate(texts) if k in text]
        last = max(present)
        rank = (max(hits.values()) + 8*(len(hits)>1) + 10*(len(present)>1)
                - min(15, (len(rows)-1-last)*0.75) + min(4,len(k)/(3 if domain=="hotel" else 6))
                + (16 if domain=="hotel" else 12)*(last==len(rows)-2 and len(present)>1)
                + 3*(last==len(rows)-2 and max(hits.values())>=15))
        ranked.append((rank, last, len(k), name))
    ranked.sort(reverse=True)
    if not ranked or ranked[0][0] < 14:
        return None
    if len(ranked)>1 and ranked[0][0]==ranked[1][0] and ranked[0][1]==ranked[1][1]:
        return None
    return ranked[0][-1]
