"""Entity binding uses visible spans and source agreements, never an entity lexicon."""
import re,unicodedata
from collections import defaultdict
from functools import lru_cache
import bitod_name as old
import booking_mentions as mentions

key=old._key
TYPES=r"(?:restaurant|hotel|inn|motel|lodge|hostel|apartments?|rooms?|resort|餐馆|饭店|餐厅|酒店|宾馆|旅馆|旅舍|民宿|客栈)"
GENERIC=re.compile("(?i)^"+TYPES+"$")
PREFIX=re.compile(r"(?i)^(?:the|a|an|hotel|restaurant|at|for|in|on|reserve|this|that)\s+|^(?:这家|那家|这间|那间|名字是|叫做?|推荐|一家|这里是|要订|的位置|酒店是|餐厅是|您要|是在)")
SUFFIX=re.compile(r"(?i)(?:'s|’s|(?:\s+|的)(?:hotel|restaurant|宾馆|酒店|餐厅|房间|位置|桌子|座位|预订|房价|地址|价格|评分|电话))$")
OWN=dict(hotel=re.compile(r"\b(?:rooms?|hotel|inn|stay|overnight|nights?|lodging|hostel|motel)\b|[间晚]|酒店|宾馆|旅馆|住|客房",re.I),
         restaurant=re.compile(r"\b(?:restaurants?|table|reservations?|lunch|dinner|breakfast|dine|dining|eatery|seats?|food)\b|餐|吃饭|菜|订桌|订座|用膳",re.I))
ORDER=re.compile(r"(?i)\b(?:book|reserve|booking|reservation|table|rooms?|overnight|nights?|stay)\b|订|预定|房间|间房|入住|晚")
CHOICE=re.compile(r"(?i)\b(?:book|choose|switch|prefer|go with|move|try|take|instead|use|want|like|reserve)\b|改为|换到|换成|选择|更换|订|改去|想去|想住|改成")
POSSIBLE=re.compile(r"\b(?:put|substitute|was|try|down|visit|have|request|switch to|choose|pick|use|prefer|select|in|at|for|called|named|to|is|visit|choose|use|try|book|suggest|recommend|down|considering|hotel|restaurant)\s+(?:the\s+)?",re.I)
ENTITY=re.compile(r"[A-ZÀ-Þ][\w’'&-]*(?:\s+(?:(?:and|of|the|de|&)\s+)?(?:[A-ZÀ-Þ][\w'’&-]*|[0-9]+)){0,6}")
AMBIG=re.compile(r"\b(?:either|or|two options|available options)\b|或者|还是|或是",re.I)
NOISE=re.compile(r"(?i)\b(?:january|february|march|april|may|june|july|august|september|october|november|december|"
                 r"monday|tuesday|wednesday|thursday|friday|saturday|sunday|tomorrow|location|price|phone|address|"
                 r"reservation|rating|dinner|lunch|guest|person|people|night|total|booking)\b|[0-9一二三四五六七八九十]+[年月日号]|"
                 r"这里|住宿|草稿|[房客]间|位置|我想|价格|入住|餐厅的|推荐|为您|预订|这家|地址|评分|打算|人数")
ZH_ANCHOR=re.compile(r"(?:想吃|先去|记一笔|存个|记下|填上|写下|选用|拟订|准备|新增|草拟|要去|入住在|预备|想住|选择|[把写订填住吃]|[地场]点(?:是|叫|定在)|名字是|店名是|酒店是|宾馆是|餐厅是|旅馆是|店是|换成|换到|改去|改成|搬到|改到|改在|改为|想去|想住|要去|要住|入住|旅店选|住进|选定|预订|选择|地点换成|改订|[在去选])([\u3400-\u9fffA-Za-z0-9·]{2,19})")
ZH_END=re.compile(r"(?:[，。？！、]|先[写做拟]|的(?:一|两|三|团体|下午茶|订|入住|午|早|晚|住宿|房|住|预订|餐|早餐)|的(?:位置|桌|房|预订|座位|双人间|客房)|吃|用餐|[一二两三四五六七八九十\d]+[号日年月位间人晚点]|"
                  r"就餐|聚餐|入住|住宿|开始|订位|住[一二两三四五六七八九十\d]|住下|午饭|早餐|晚饭|下单|确认|好吗|可以吗|对吗|吧$)")
FEATURES=("base","weak","firm","label","asked","echo","recent","choice","match","clash",
          "repeat","offered","dual","length","category","noise","parent","user","last_user","replaced",
          "longer","shorter","two_voices","stale","plain","same_type","theta_fast","theta_slow")
INITIAL=(-5,1,3,4,3,6,2,1,2,-5,3,1,3,1,-1,-8,7,1,2,-3,0,0,2,-1,1,1,0,0)


def plausible(value):
    return 2<=len(value)<=84 and len(value.split())<=10 and any(c.isalpha() for c in value) and not GENERIC.fullmatch(value)


@lru_cache(maxsize=8192)
def pieces(text):
    found={}
    def add(p,s):
        s=s.strip(" .，、:;。？! ?'\"《》“”")
        if not plausible(s):
            return
        if p>found.get(s,0):
            found[s]=p
    for p,s in old._pieces(text):
        add(p,s)
        for r in (PREFIX,SUFFIX):
            add(min(10,p),r.sub("",s))
    for p in POSSIBLE.finditer(text):
        x=ENTITY.match(text,p.end())
        if x and old._valid(x[0]):
            add(12,x[0])
    for p in ZH_ANCHOR.finditer(text):
        s=ZH_END.split(p[1],1)[0]
        if old._valid(s) and not re.search(r"帮|一下|^(?:写|准备|吃|个|在|去|预|有|到)|时间|开始|一个|两个|一份|晚饭|餐厅订|这次|餐厅预",s):
            add(10,s)
    s=mentions.subject(text)
    if s and old._valid(s):
        add(13,s)
    return tuple(sorted(found.items()))


def observe(history,t,domain,parent):
    if domain not in OWN:
        return []
    other="hotel" if domain=="restaurant" else "restaurant"
    rows=[*history,("USER",t)]
    pool=defaultdict(dict)
    spell={}
    def add(i,label,strength):
        k=key(label)
        spell[k]=label
        pool[k][i]=max(pool[k].get(i,0),strength)
    for i,(actor,s) in enumerate(rows):
        for label,strength in pieces(s):
            add(i,label,strength)
    if domain=="hotel":
        for i,actor,name in old._bridge(rows):
            add(i,name,15 if actor=="USER" else 22)
    texts=[key(s) for _,s in rows]
    if parent:
        for i,txt in enumerate(texts):
            if key(parent) in txt:
                add(i,parent,1)
    results=[]
    size=len(rows)
    flags=[(role=="USER",bool(OWN[domain].search(s)),bool(OWN[other].search(s)),
            bool(CHOICE.search(s)),bool(ORDER.search(s))) for role,s in rows]
    for k,hits in pool.items():
        name=spell[k]
        at=[i for i,z in enumerate(texts) if k in z]
        if not at:
            continue
        last=at[-1]
        age=size-last-1
        source=[q for q in at if flags[q][0]]
        other_mentions=[q for q in at if not flags[q][0]]
        choice=any(flags[i][3] for i in source)
        asked=(size>=2 and size-2 in at and not flags[-2][0])
        strength=max(hits.values())
        prior=[q for q in pool if q!=k and (k in q or q in k)]
        f=[1,strength>=6,strength>=15,strength>=24,asked,asked and len(at)>1,
           age<=3,choice,any(flags[i][1] for i in at),
           all(flags[i][2] and not flags[i][1] for i in at),
           len(at)>1,any(not flags[i][0] and not flags[i][4] for i in at),
           len(hits)>=2,min(3,len(k)//(3 if old._ZI.search(k) else 6)),
           bool(re.search(TYPES+"$",name,re.I)),bool(NOISE.search(name)),bool(parent and k==key(parent)),
           bool(source),bool(source and source[-1]>=size-3),
           any(flags[i][0] and flags[i][3] and pieces(rows[i][1]) for i in range(last+1,size)),
           any(k in q for q in prior),any(q in k for q in prior),bool(source and other_mentions),
           min(4,age//3),not bool(PREFIX.match(name)),bool(OWN[domain].search(name)),
           round(8*(.5**age)),round(8*(.875**age))]
        results.append((name,tuple(map(int,f))))
    return sorted(results,key=lambda v:key(v[0]))
