"""Finite Chinese statement grammar. Reject any unsupported leftover instead of extracting a subterm."""
from dataclasses import dataclass
import re
from .syntax import clean,VAR
from .field import RULES,need

DENY=r"图中|如图|如右|如表|按图|以下|下列|选项|选择|求证|概率|几率|约为|近似|保留|估计|错误|正确|四舍五入|范围|最[大小]|单位|个数|几个|多少个|百分之|面积|长度|体积|至少|至多|分别是|为奇数|为偶数|不等式|相同的|相等的|平均数|有多少|不成立|分解|比较|的大小|个不同|其中一个根"
LEAD=r"^(?:(?:请问|请|试问|试求|已知|如果|若|设|当|求出|求解|求|计算题|计算|算式|式子|化简|代数式|方程组|方程|有(?!理数)|满足|则有|有下列|数值|:|,))*"
TAIL=r"(?:(?:的计算结果|的计算值|的结果|的值|之值|等于多少|是多少|为何|是几|为多少|是|为|等于|的解|的根|得|结果|多少|,|:))*$"
KINDS={"正整数":"positive_integer","有理数":"rational","实数":"real","整数":"integer","正实数":"positive","正数":"positive","负数":"negative","非零实数":"nonzero","非零数":"nonzero"}
DOMAIN="|".join(sorted(KINDS,key=len,reverse=True))
EQUALITY=re.compile(r"(?<![<≥≤>!])=")

@dataclass(frozen=True)
class Frame:
    tag:str
    left:str
    right:str
    kind:str

def strip(s):
    return re.sub(TAIL,"",re.sub(LEAD,"",s)).strip(",")

def events(t):
    features={"body"}
    for k,pat in {
        "equality":"=","goal":"则|那么|求|当|如果|时|的值|计算",
        "function":r"[fgh]\([a-z]\)=","roots":"根为|根是|两根|两个根|两个解|两个实根",
        "mod":"余数","hole":"□","letters":r"[A-Za-zαβγθ]","declared":DOMAIN,
        "unsupported":DENY,"multiple":"分别求|或|、求|同时求|各为|[?]","calculation":"求|计算|结果",
        "series":"…","numeric":r"\d","ratio":":"}.items():
        source=re.sub(r"\\[a-zA-Z]+","",t) if k=="letters" else t
        if re.search(pat,source):features.add(k)
    return features

def split(s):
    # Last request marker takes scope. Neither side may contain a second open request.
    parts=list(re.finditer("那么|则|所求|试求|求出|求",s))
    if parts:
        m=parts[-1]
        if "=" in s[:m.start()] and s[m.end():]:
            return s[:m.start()],s[m.end():]
    m=re.fullmatch(r"(?:当|已知|若|如果)?(.+=.+?)时,?(.+)",s)
    if m:return m[1],m[2]
    return s,""

def read(text,page,cfg):
    t=clean(text,cfg)
    tags=events(t)
    if page is not None:choices=page.choose(tags)
    else:
        choices=tuple(k for k,y,n in RULES if set(y.split())<=tags and
                 not set(n.split()+["unsupported","multiple"])&tags)
    need(len(choices)==1,"semantic_gate")
    mode=choices[0]
    kind="real"
    if mode in ("expr","series","unknown","mod"):
        return Frame(mode,strip(t),"",kind)
    domains=re.findall(DOMAIN,t)
    if domains:
        need(len(set(domains))==1,"domain_conflict")
        kind=KINDS[domains[0]]
    left,right=split(t)
    left=strip(left)
    right=strip(right)
    if mode=="system" and not right and "," in left:
        clause,tail=left.rsplit(",",1)
        if "=" in clause and "=" not in tail and tail:left,right=strip(clause),strip(tail)
    if mode=="system":
        # A mentioned restricted variable must occur in the equations. All bound
        # quantities in this subgrammar have the same scalar domain.
        decl=re.match(r"([a-z](?:[,和与][a-z])*)(?:都|均)?(?:为|是|满足)(?:"+DOMAIN+r"),?",left)
        # A local type mention cannot safely narrow all other unknowns.
        reserved=re.match(r"^(?:"+DOMAIN+r")([a-z](?:[,和与][a-z])*)(?:满足|,|且|=)",left)
        if kind!="real":
            need(decl or reserved,"domain_scope")
            declared=set(re.findall("[a-z]",(decl or reserved)[1]))
        if decl:
            left=left[decl.end():]
            need(all(v in left for v in re.findall("[a-z]",decl[1])),"declaration")
        left=re.sub(r"^(?:"+DOMAIN+")","",left)
        left=re.sub(r"^[a-z](?:[,和与][a-z])*满足","",left)
        left=re.sub(r"^,?且(?:满足)?","",left)
        left=strip(left)
        if kind!="real":
            actual=set(re.findall(VAR,re.sub(r"\\[a-zA-Z]+","",left)))
            need(declared==actual,"domain_scope")
    return Frame(mode,left,right,kind)
