"""Bounded bilingual mention extraction. No entity or answer vocabulary."""
from dataclasses import dataclass
import re
from entity_field import *

@dataclass(frozen=True)
class Ref:
    kind:int
    name:str=""
    rank:int=0

@dataclass(frozen=True)
class Event:
    op:int
    left:Ref
    right:object=None
    noun:str=""
    certain:bool=True

class Outside(Exception):pass

def found(rx,s):return bool(re.search(rx,s))
ZH=r"[\u4e00-\u9fff]"
PRONOUN=r"\b(?:it|he|she|they|him|her|them|its|their)\b|他|她|它|该设备|该盘|此人|该组"
FIRST_PAIR=r"\bformer\b|前者"
LAST_PAIR=r"\blatter\b|后者"
ORDINAL_INDEX={"first":1,"second":2,"third":3,"fourth":4,"fifth":5,"sixth":6,"seventh":7,"eighth":8,
         **{"第"+s:i+1 for i,s in enumerate("一二三四五六七八")}}
ORDER=re.compile(r"\b(?:first|second|third|fourth|fifth|sixth|seventh|eighth)\b|第[一二三四五六七八]")
def symbolic(s):
    if found(FIRST_PAIR,s):return Ref(FORMER)
    if found(LAST_PAIR,s):return Ref(LATTER)
    m=ORDER.search(s)
    if m:return Ref(ORDINAL,rank=ORDINAL_INDEX[m[0]])
    if found(PRONOUN,s):return Ref(SINGULAR)
    return None

DEV_EN=re.compile(r"\b(?:device|disk|drive|node|server|card|ssd|volume|laptop|tablet)\s+([a-z][a-z_-]{0,24})\b")
DEV_CN=re.compile(r"(?:设备|磁盘|硬盘|终端|主机|服务器|盘)\s*([a-z][a-z_-]{0,24}|[甲乙丙丁戊己庚辛壬癸])|([甲乙丙丁戊己庚辛壬癸a-z])(?:号)?(?:盘|机|设备|终端|服务器)")
VERBS=set("has had have of is was can with stores reads writes saves holds and for copies takes uses in as keeps from free to needs reports available at contains may moves releases reserved size capacity memory into only a_new by then name called or".split())
def machines(s):
    result=[(m.start(),m[1]) for m in DEV_EN.finditer(s) if m[1] not in VERBS]
    result.extend((m.start(),m[1] or m[2]) for m in DEV_CN.finditer(s))
    return [name for _,name in sorted(result)]
def device_ref(s):
    names=machines(s)
    if len(names)>1:return Ref(NONE)
    if names:return Ref(NAME,names[0])
    return symbolic(s)

def entity_ref(s,device=False):
    s=s.strip()
    if device:return device_ref(s)
    if not s:return None
    sym=symbolic(s)
    if sym:return sym
    s=re.sub(r"^(?:then |now |each |later |next |and |接着|然后|后来|随后|最后|现在)","",s).strip()
    if found(r"^(?:一共|原来|一开始|共|另|又|还|总共|还有|分|新|现|净|后来|后来又|全体|还有|剩下|再|the|an|another|both|each|everyone)$",s):return None
    if re.fullmatch(r"[a-z][a-z'-]{0,23}|[\u4e00-\u9fff]{1,8}",s):return Ref(NAME,s)
    return None

def certain(t):
    return not found(r"\b(?:might|maybe|not|never|no|unless|possibly|either|could)\b|如果|不曾|未曾|没有|并未|可能|或许",t.left+" "+t.right)

def continuation(t):
    return (not found(r"[.。?!;]",t.before) and
          found(r"\b(?:and|then|next)\b|[,又并再]|接着|然后|随后",t.before))

def omitted(t):
    return Ref(ELLIPSIS) if continuation(t) else Ref(NONE)

def device_event(t,storage_event):
    a=device_ref(t.left) or omitted(t)
    b=None
    tail=t.right
    m=re.search(r"(?:\b(?:to|onto|into)\b|(?:复制|拷贝|移动|转移)?[到至给])\s*(.+)$",tail)
    if m and found(r"\b(?:mov(?:e|es|ed)|transfer(?:s|red)?|copies|copied|copy)\b|移动|转移|拷贝|复制",t.left+" "+tail):
        b=device_ref(m[1]) or Ref(NONE)
        op=COPY if found(r"cop(?:y|ied|ies)|复制|拷贝",t.left+" "+tail) else MOVE
    else:
        event=storage_event(t)
        op={1:CAPACITY,2:FREE,3:USED,4:WRITE,5:DELETE,6:WRITE,7:DELETE}.get(event)
        if op is None:raise Outside
    return Event(op,a,b,certain=certain(t))

HOLD_EN=r"(?:owns?|holds?|has|had|have|keeps?|possesses|is (?:the )?owner of|is in possession of|is holding|started with|initially had)"
HOLD_CN=r"(?:拥有|有|持有|分得了?|保管着?|现在有|现有|存有|原有|原来有|手里有|拿着|持有着)"
INC_EN=r"(?:receive[ds]?|gains?|gets?|got|finds?|buys?|bought|wins?|won|earned|collected|adds?)"
DEC_EN=r"(?:loses?|lost|uses?|used|spends?|spent|discards?|sells?|sold|gives away|gave away)"
INC_CN=r"(?:领到|收到|得到|再得|新增|获得|获赠|又得|多得|买了|买入|捡到|找回)"
DEC_CN=r"(?:用去|丢失|丢了|拿走|减少|送出|卖出|用掉|消耗|失去|捐出|花掉|送走|卖掉)"
OWNER=re.compile(r"^(.+?)\s+(?:"+HOLD_EN+r")\s*$|^(.+?)"+HOLD_CN+r"$")
TRANSFER=re.compile(r"^(.+?)\s+(gives?|gave|hands?|sends?|sent|passes|gifts?|donate[ds]?|transfers?|transferred|receive[ds]?|gets?|got)(?:\s+(.+?))?$")
DELTA=re.compile(r"^(?:(.+?)\s+)?("+INC_EN+"|"+DEC_EN+r")$|^(.*?)("+INC_CN+"|"+DEC_CN+r")$")
def noun(t):
    s=re.split(r"\b(?:to|from|than)\b|交给|转给|送给|留给|还给|和|给",t.right)[0].strip()
    s=re.sub(r"^(?:more|fewer|less)\b\s*","",s)
    z=re.match(r"^([\u4e00-\u9fff]{1,8})",re.sub(r"^[只本面枚把个支件张份颗块条袋朵根套箱台盒]","",s))
    if z:return z[1]
    en=re.match(r"^[a-z][a-z-]*",s)
    if en:return en[0].rstrip("s")
    return ""
def owner_event(t):
    left,tail=t.left,t.right
    a=b=None
    op=None
    m=re.search(r"^(.+?)比(.+?)(多|少)(?:了|出|拿|得|收)?$",left)
    h=OWNER.match(left)
    pair=re.search(r"(?<![a-z])([a-z]+) and ([a-z]+) (?:together )?(?:own|hold|have|keep|collected)$",t.before.strip())
    joined=re.fullmatch(r"([\u4e00-\u9fff]{1,8}?)[和与]([\u4e00-\u9fff]{1,8}?)(?:合计|一起|共|总共|一共)(?:有|持有|保管)?",left)
    if pair and found(r"\btogether\b|\bin total\b|\baltogether\b",t.before+" "+t.right):
        a,b,op=entity_ref(pair[1]),entity_ref(pair[2]),TOTAL
    elif joined:
        a,b,op=entity_ref(joined[1]),entity_ref(joined[2]),TOTAL
    elif m:
        a,b=entity_ref(m[1]),entity_ref(m[2])
        op=MORE if m[3]=="多" else LESS
    elif h:
        a=entity_ref(h[1] or h[2])
        d=re.search(r"^(more|fewer|less)\b.*?\bthan (.+)$",tail)
        if d:
            b=entity_ref(d[2])
            op=MORE if d[1]=="more" else LESS
        else:op=FACT
    else:
        m=TRANSFER.match(left)
        other=re.search(r"\b(to|from)\s+(.+)$",tail)
        if m and (m[3] or other):
            a=entity_ref(m[1])
            b=entity_ref(m[3] or other[2])
            received=found(r"^(?:receive|gets?|got)",m[2])
            if other and received!=(other[1]=="from"):raise Outside
            op=GET if received else GIVE
        z=re.match(r"^(.+?)(?:交给|转给|送给|给了?|还给|分给|递给)(.+?)$",left)
        tail_target=re.search(r"(?:转交给|转给|送给|给|交给|还给)(.+)$",tail)
        take=re.match(r"^(.+?)从(.+?)(?:收到|拿到|取得|获得|取走)$",left)
        if z:
            a,b=entity_ref(z[1]),entity_ref(z[2])
            op=GIVE
        elif tail_target and left.endswith("把"):
            a,b=entity_ref(left[:-1]),entity_ref(tail_target[1])
            op=GIVE
        elif take:
            a,b=entity_ref(take[1]),entity_ref(take[2])
            op=GET
        if op is None:
            change=DELTA.match(left)
            if change:
                a=entity_ref(change[1] or change[3] or "") or omitted(t)
                op=GAIN if re.fullmatch(INC_EN+"|"+INC_CN,change[2] or change[4]) else SPEND
    if op==GAIN:
        d=re.search(r"^(more|fewer|less)\b.*?\bthan (.+)$",tail)
        if d:
            b=entity_ref(d[2])
            op=MORE if d[1]=="more" else LESS
    if not a or op is None or (op in (MORE,LESS,GET,GIVE,TOTAL) and not b):raise Outside
    return Event(op,a,b,noun(t),certain(t))

def asks(q,names,device,aggregate):
    if device:
        explicit=machines(q)
    else:
        explicit=[name for name in names if
                    (found(r"(?<![a-z])"+re.escape(name)+r"(?![a-z])",q) if name.isascii() else name in q)]
    if len(explicit)==1:return Ref(NAME,explicit[0])
    if aggregate and (not explicit or set(explicit)==set(names)):return Ref(EVERY)
    if explicit:return Ref(NONE)
    return symbolic(q) or Ref(NONE)
