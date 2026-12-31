"""A short, fully consumed postfix language. Positions index normalized code points."""
from fractions import Fraction as F
import re,unicodedata
from quantity_external.rules import convert
from quantity_bridge.routes import normalize
from quantity_symbolic.exact import Outside
from .page import need,Reject

# This grammar starts at a named scalar, not any punctuation inside a formula.
TARGET=re.compile(r"余式|之和|的和|系数和|半径|直径|之值|的值|最小值|最大值|"
                  r"第[0-9一二三四五六七八九十]+项|前[0-9一二三四五六七八九十]+项和")
ENDING=re.compile(r"(?:等于多少|是多少|为何值|为多少|是几|为何|的值|之值|为|等于|是|=)?$")
ARG=r"([+-]?(?:[0-9]{1,6}/[0-9]{1,6}|[0-9]{1,6}(?:\.[0-9]{1,6})?|[零一二三四五六七八九十两]))"
LAND=r"(?:,(?:所得值|结果|其))?(?:的|之)"
SEQ=r"(?:,?(?:再|然后|接着|最后|将结果|把结果|并将结果))"
FORMS=tuple((name,re.compile(pattern)) for name,pattern in (
 ("neg",LAND+"相反数"),("inverse",LAND+"倒数"),("abs",LAND+"绝对值"),
 ("sqrt",LAND+"算术平方根"),("square",LAND+"平方(?!根)"),("cube",LAND+"立方(?!根)"),
 ("floor",SEQ+"向下取整"),("ceil",SEQ+"向上取整"),
 ("times",LAND+ARG+"倍"),("percent",LAND+ARG+"%"),("power",LAND+ARG+"次方"),
 ("times",SEQ+"乘以"+ARG),("divide",SEQ+"除以"+ARG),
 ("plus",SEQ+"加上"+ARG),("minus",SEQ+"减去"+ARG),
 ("rightsub",SEQ+"用"+ARG+"减去(?:它|所得值)"),("rightdiv",SEQ+"用"+ARG+"除以(?:它|所得值)"),
))
TRAD=str.maketrans("術著將從後減結果絕與","术着将从后减结果绝与")
MAX_DEPTH=8

def literal(text):
    if text is None:return F(0)
    digits="零一二三四五六七八九十"
    if text=="两":return F(2)
    if text in digits:return F(digits.index(text))
    try:return F(text)
    except (ZeroDivisionError,ValueError):raise Reject("literal")

def normal(text):
    try:return normalize(text).translate(TRAD)
    except Outside:raise Reject("unsupported_text")

def locate(s):
    # Plain terminal punctuation or a linking copula does not create a new instruction.
    # A nonterminal assignment such as "...余式为..., 求..." is left to the core.
    for m in TARGET.finditer(s):
        tail=s[m.end():]
        if ENDING.fullmatch(tail):continue
        if re.match(r",?(?:的|之|再|然后|接着|最后|将结果|把结果|并将结果|所得|结果|其|与|"
                    r"乘|除|加|减|取|平方|倒数|相反数|开方|翻倍|[+*/^%\-])",tail):
            return m.end()
    return None

def surface(text):
    # A malformed new request must not silently reuse an old numeric answer.
    need(type(text) is str and 0<len(text)<=1400,"length")
    s=convert(unicodedata.normalize("NFKC",text)).translate(TRAD)
    return locate(re.sub(r"[\s$]","",s.replace("、",",")).rstrip("?,。._"))

def parse(s,start):
    if start is None:return ()
    end=ENDING.search(s).start()
    cursor=start
    actions=[]
    while cursor<end:
        need(len(actions)<MAX_DEPTH,"depth")
        hits=[(key,m) for key,pat in FORMS if (m:=pat.match(s,cursor,end))]
        need(len(hits)==1,"unconsumed_or_ambiguous")
        op,m=hits[0]
        need(not (s[cursor] in "的之" and s[cursor-1] in "0123456789零一二三四五六七八九十两"),"operand_scope")
        v=literal(m[1] if m.lastindex else None)
        actions.append((op,v,cursor,m.end()))
        cursor=m.end()
    need(actions and cursor==end,"incomplete")
    return tuple(actions)
