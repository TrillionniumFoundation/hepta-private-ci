"""Read only user-authored mentions. No dialogue IDs, venue dictionary or target queries."""
import re,unicodedata
from functools import lru_cache
import booking_slots as s

H=re.compile(r"\b(?:hotel|check[ -]?in|room(?:s)?|night(?:s)?|stay|inn|arriv\w*)\b|旅[馆社舍店]|客栈|住宿|入住|住[进下]|住[一二两三四五六七八九]|酒店|宾馆|客房|房间|订房|间房|[0-9一二三四五六七八九十两]+晚",re.I)
R=re.compile(r"\b(?:table|lunch\w*|brunch|dinner|breakfast|dining|restaurant|diners?|meal|seats?)\b|餐[厅馆桌室社舍]|[早午晚][餐饭]|就餐|聚餐|吃饭|餐位|订[位座桌]|饭店|这桌|食[堂坊]|座位",re.I)
DRAFT=re.compile(r"\b(?:draft|proposal|request|prepare|review|hold off|write down|note|plan|put together|booking|reservation|pending|tentative)\b|草稿|核对|提交|安排|确认|准备|留一份|拟|订单|预订|申请|客房",re.I)
YEAR=re.compile(r"(?<!\d)(?:19|20|21)\d\d(?=\D|$)")
MONTHS={x.lower() for x in s.MONTHS+s.WEEK}
BAD=set("do did does will have could should would please may can i you my we our an with that for it let on check room rooms seat seats they there no one draft two are shall hotel dinner breakfast lunch table restaurant from a book confirm reservation put only".split())|MONTHS
TOKEN=r"(?:[A-ZÀ-Þ][\w'’&-]*|[0-9]+(?:st|nd|rd|th)?)"
PROPER=re.compile(r"(?:^|(?i:\b(?:at|in|to|by|for|from|into|called|named|considering|choose|use|try|book|visit|select|restaurant|hotel|is|venue|place)\s+(?:the\s+)?))("+TOKEN+r"(?:\s+(?:(?:of|and|the|de|&)\s+)?"+TOKEN+r"){0,6})")
SUFFIX=r"(?:酒店|宾馆|饭店|旅[馆舍店社]|驿站|度假村|客栈|公寓|民宿|饭馆|餐[厅室馆舍社]|酒家|餐吧|食[堂坊]|小馆|[面菜]馆|面坊|食府|小厨|咖啡[厅馆]|茶[楼馆]|客舍|山庄)"
ZH_END=r"(?:[东南西北中甲乙丙丁正新主一二三四五六七八九十\d]{1,4}号?(?:分店|庭|号楼|楼|店|座|院|馆|厅|区|铺|苑|轩|栋))?"
VEN=re.compile(r"([\u4e00-\u9fffA-Za-z0-9·]{2,25}?"+SUFFIX+ZH_END+r")(?=[，。；、！？,;.!?\s]|$|吃|用餐|入住|住[一二两三四五六]|订|[12]\d{3}|做[个一]|的)")
CUT=re.compile(r"(?:想去|换到|改到|改去|更换为|改成|预订|预约|入住|住进|请选|选定|酒店是|旅馆是|店名是|店是|叫做|地点是|地方是|[在去住用选到叫订])")
QUOTE=re.compile(r"[“「『\"]([^”」』\"\n]{2,56})[”」』\"]")


def subject(raw):
    x=unicodedata.normalize("NFKC",raw)
    if QUOTE.search(x):
        return QUOTE.findall(x)[-1]
    got=[]
    for m in PROPER.finditer(x):
        p=m[1].strip()
        parts=p.lower().split()
        if parts[0] in BAD or not parts[0][0].isalpha() or len(p)<3:
            continue
        if len(parts)>1 or (m.start()!=0 and re.search(r"[a-z]",p)):
            got.append((m.start(),p))
    for m in VEN.finditer(x):
        name=m[1]
        parts=CUT.split(name)
        if len(parts[-1])>=4:
            name=parts[-1]
        name=re.sub(r"^(?:[一二三四五六七八九十两0-9]+[年月日号]|今天|明天|帮我|想|我想|帮忙|到|给我)+","",name)
        if len(name)>=4 and not re.search(r"这家|那家|送交|所属|您的|我们|本次|这笔|目前|本地|不向|提交|请问|(?:一|两|几)间|草稿|预订|准备|帮我|替我|^住宿|^已|^现在",name):
            got.append((m.start(),name))
    if not got:
        return None
    return max(got)[1]


def count(raw):
    x=s.normal(raw)
    # Count a stated party, not the number in a day or clock.
    adults=re.search(r"\b("+s.ENUM+r")\s+(?:adults?|parents?)\s*(?:,?\s*and|plus|with)\s*("+s.ENUM+r")\s+(?:children|child|kids?|infants?)\b",x)
    if adults:
        return s.num(adults[1])+s.num(adults[2])
    zh=re.search("("+s.CNUM+r")个?(?:大人|成人)和?("+s.CNUM+r")个?(?:小孩|孩子|儿童)",x)
    if zh:
        return s.num(zh[1])+s.num(zh[2])
    vals=[(i,v) for i,k,v in s.spans(raw) if k=="people"]
    for pattern in (r"\b("+s.ENUM+r")\s+(?:travellers?|travelers?|visitors?|individuals?|of us|covers?)\b",
                    r"\bfor\s+("+s.ENUM+r")(?=[.,;!?](?:\s|$)|\s+(?:at|on|now|exactly|and|please)\b|$)",
                    r"(?:一共|合计|总共|共|改成|为|按)?("+s.CNUM+r")个?(?:人|位|名|座位)"):
        for m in re.finditer(pattern,x):
            v=s.num(m[1])
            if v and (v!=1 or m[1] not in ("a","an")):
                vals.append((m.start(),v))
    return max(vals)[1] if vals else None


@lru_cache(maxsize=4096)
def observe(text):
    source=unicodedata.normalize("NFKC",text)
    # Keep an explicit ISO day and omit its year only in the protocol projection.
    iso=re.search(r"(?<!\d)(?:19|20|21)\d{2}[-/](\d{1,2})[-/](\d{1,2})(?!\d)",source)
    bare=YEAR.sub("",source)
    bare=bare.replace("点一刻","点十五分").replace("点三刻","点四十五分")
    v={k:item for _,k,item in s.spans(bare)}
    if iso:
        v["date"]=s.day(int(iso[1]),int(iso[2]))
    n=count(bare)
    if n:
        v["people"]=n
    name=subject(source)
    if name:
        v["name"]=name
    if "rooms" in v or "nights" in v or H.search(text) and not R.search(text):
        v["intent"]="hotel"
    elif R.search(text) or "time" in v and "people" in v:
        v["intent"]="restaurant"
    return v
