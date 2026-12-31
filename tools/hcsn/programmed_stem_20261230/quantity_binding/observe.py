"""Observation extractor. A request is the only text visible to the inference path."""
from dataclasses import dataclass
from pathlib import Path
import re,json,zlib,sys,unicodedata
import numpy as np
D=Path(__file__).resolve().parent
E=D.parent
sys.path[:0]=[str(D),str(E/"quantity_language"),str(E/"quantity_linear")]
from lex import Field,ROLES,Stop,need,sha,image
from weights import field
from linear_cell import LinearCell,EquationCell,from_layers
from planner import Planner

def token(w):
    return (r'(?<![a-z])' if 'a'<=w[0]<='z' else '')+re.escape(w)+(r'(?![a-z])' if 'a'<=w[-1]<='z' else '')

def pattern(words):
    return re.compile('|'.join(token(w) for w in sorted(words,key=lambda w:(-len(w),w))))

class Read:
    def __init__(self,matrix,mode,extra):
        self.old=Field(matrix)
        self.mode=mode
        expected=field()
        if extra is None:extra=expected
        if not isinstance(extra,np.ndarray) or extra.shape!=expected.shape or extra.dtype!=np.uint8:
            raise ValueError("field shape")
        if not np.array_equal(extra,expected):raise ValueError("binding version")
        self.digest=sha(extra.tobytes())
        raw=np.packbits(extra,bitorder="little").tobytes()
        assert raw[:4]==b"QBF1"
        end=6+int.from_bytes(raw[4:6],"little")
        config=json.loads(zlib.decompress(raw[6:end]))
        self.tags={k:pattern(words) for k,words in config["tokens"].items()}
        self.unit={k:v for k,v in self.old.unit.items() if k not in ("时","分","日","角","s","h","b","件","只","个","份","台","条","张","枚","项","块","颗","支","次","本","把")}
        for row in config["units"]:
            a,f,*forms=row.split()
            for key in forms:self.unit[key]=a,f
        self.units=pattern(self.unit)
        self.features=config["features"]
        self.classes=config["classes"]
        size=len(self.classes)*len(self.features)
        self.weights=np.frombuffer(raw,"i1",size,end).reshape(len(self.classes),-1).astype("i4")
        assert not any(raw[end+size:])
        if mode=="no_votes":self.weights[:]=0
        self.used=set()
    def has(self,tag,text):
        return any(self.tags[t].search(text) for t in tag.split())
    def choice(self,candidates,features,minimum=1):
        features={k for k,b in features.items() if b}
        assert not features-set(self.features)
        self.used.update(features)
        if self.mode=="direct":
            from weights import VOTES
            score=[sum(row.get(k,0) for k in sorted(features)) for row in VOTES.values()]
        else:score=self.weights@np.asarray([int(f in features) for f in self.features],"i4")
        rank=sorted([(int(score[self.classes.index(k)]),k) for k in candidates.split()],reverse=True)
        if rank[0][0]<minimum or len(rank)>1 and rank[0][0]==rank[1][0]:return None
        return rank[0][1]
    def inherited(self,left,right,axis,space,aggregate,compare):
        if self.mode=="no_prior":return 0
        codes=self.old.cues(left)
        tag=next((c for c in reversed(codes) if c in ROLES),None)
        if tag is None:tag=next((c for c in self.old.cues(right) if c in ROLES),"UNK")
        return self.old.change(tag,axis,space,aggregate,compare,False)
    def scale(self,factor):return "1" if self.mode=="no_scale" else factor

CN="零一二三四五六七八九"
EN="zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
NUM=re.compile(r"(?:[0-9]+/[0-9]+|[0-9]+(?:\.[0-9]+)?)")
CUT=re.compile(r"[.!?;:。！？,，]|(?<![a-z])(?:then|but|and)(?![a-z])|后来|随后|接着|然后")
def chinese(m):
    s=m[0].replace("两","二")
    if s=="一" and not m.string[m.end():].startswith(("小时","分钟","元","千克","厘米")):return s
    if "十" not in s:return str(CN.index(s))
    tens,ones=s.split("十")
    return str(CN.index(tens) if tens else 1)+str(CN.index(ones) if ones else 0)

def clean(text):
    need(type(text) is str and 0<len(text)<=1600,"input")
    s=unicodedata.normalize("NFKC",text).lower().strip().replace("’","'")
    s=re.sub(r"(?<=\d),(?=\d{3}(?!\d))","",s)
    need(not re.search(r"(?<!\w)[−-]\d|\d:\d|\d\s*[~–至]\s*\d|(?<!\d)\.\d",s),"ambiguous")
    s=re.sub(r"\b(?:a )?dozen\b","12",s)
    s=re.sub(r"\bhalf\b|一半","50%",s)
    s=re.sub(r"\btwice\b(?!\s*[.?])","2 times",s)
    s=re.sub(r"\b(?:"+"|".join(EN)+r")\b",lambda m:(
        m[0] if m[0]=="one" and not re.match(r" (?:hour|minute|second|dollar|meter)\b",s[m.end():]) else str(EN.index(m[0]))),s)
    s=re.sub(r"(?<=\d)-(?=[a-z])"," ",s)
    # Recognize Chinese cardinals only before measurement or count words. Ordinal names stay lexical.
    s=re.sub(r"(?<![第〇零一二三四五六七八九十两])(?:[两一二三四五六七八九]?十[一二三四五六七八九]?|[两一二三四五六七八九])(?!号)(?=[位组人份双根排个桌箱袋盒卷盘台次段瓶小时分钟秒元克千厘米杯队块张支只包捆辆架轮题条批倍笔])",chinese,s)
    # Qualifying nouns before a number, not independent arithmetic operands.
    s=re.sub(r"(?<=\d)个(?=小时|分钟|星期)","",s)
    return re.sub(r"\s+"," ",s)

@dataclass
class Observation:
    text:str
    axis:str
    scale:str
    mark:str
    left:str
    right:str
    before:str
    after:str
    start:int
    end:int
    pct:bool=False
    compound:bool=False

def short_denominator(s):return bool(re.search(r"(?:\bper\s+|\beach\s+|/)\s*$",s))
def parse(f,text):
    s=clean(text)
    a=list(f.tags["ASK"].finditer(s))
    need(a and s.count("?")<=1,"question")
    ask=a[-1]
    last=max([0]+[m.end() for m in re.finditer(r"[。?!;]|(?<![0-9])\.|\.(?![0-9])",s[:ask.start()])])
    query=s[last:]
    # Explicit conversions such as one unit equaling a specified number of another unit are assertions.
    conversions=[]
    u=r"(?:[kmgt]i?b|kilobytes?|megabytes?|gigabytes?)"
    def conversion(m):
        x,ax,y,ay=m.groups()
        conversions.append((x,f.unit[ax],y or "1",f.unit[ay]))
        return " "
    s=re.sub(r"(\d+)\s*("+u+r")\s*(?:as|=|equals?|等于|相当于|per)\s*(\d+)?\s*("+u+r")",conversion,s)
    asks=list(f.tags["ASK"].finditer(s))
    need(asks,"question")
    at=asks[-1].start()
    post=s[asks[-1].end():]
    # Select the requested unit from the question. Do not capture the numerator of a conversion assertion.
    markers=[m for m in f.units.finditer(post)]
    target=f.unit[markers[0][0]] if markers else None
    if markers and short_denominator(post[:markers[0].start()]):target=("N","1")
    if not target and re.search(r"多少钱|几元|多少元|money|pay|income|cost",query):target=("C","1")
    if not target and re.search(r"以(?:[^\s,]{1,5})计|express in",query):
        target=next((f.unit[m[0]] for m in f.units.finditer(query) if f.unit[m[0]][0]!="N"),None)
    if not target and f.has("HEAD",query):target=("D","1")
    if not target and re.search(r"\bhow many\b|几[人支枚个件只箱盒袋张条块本圈队段]|多少[段队块支站只个箱件盒]",query):target=("N","1")
    matches=list(NUM.finditer(s))
    need(1<=len(matches)<=12,"size")
    terms=[]
    for i,m in enumerate(matches):
        before=s[matches[i-1].end() if i else 0:m.start()]
        after=s[m.end():matches[i+1].start() if i+1<len(matches) else len(s)]
        left=CUT.split(before)[-1].strip()
        right=CUT.split(after)[0].strip()
        if m.start()>at and re.match(r"(?:\s+)?(?:gib|mib|gb|mb|kb|kg|km)",right) and "per" in left:raise Stop("rate_unit")
        marker=f.units.match(right)
        mark=marker[0] if marker else ""
        axis,scale=f.unit.get(mark,("N","1"))
        if before.rstrip().endswith(("$","¥","￥")):axis,scale,mark="C","1","$"
        if right.startswith("percentage points"):axis="D"
        pct=bool(re.match(r"^(?:%|percent\b)",right))
        if pct:axis,scale="D","1"
        # Collective and anaphoric counts describe the set already named elsewhere.
        if terms and axis=="N" and not re.search(r"其中|按|安装|拿出|取出|播放|领走|交还|抽样|购入|另取",left) and (re.search(r"\b(?:those|these)\s*$",left)
                or re.match(r"个?工位$",right) and f.has("RATE",s) and f.has("COMPARE",s)
                or re.match(r"(?:次|批|侧|队|个?工位|家|位|台|个)?[^。,.?!]{0,5}(?:共|一共|同时|合计)",right)
                    and not re.search(r"平均|平分|分成|分给|装成|均分|买|添|另有|等分|收到",left)
                or m.start()>at and f.has("TOTAL",right) and not re.match(r"^of\b",right)
                or re.search(r"^这\s*$",left)):continue
        if not terms and axis=="N" and (re.search(r"独立|等高|分别|团队|[人员]共|^[a-z]+ were (?:tested|compared|observed)",right)
              or re.search(r"[,、]",before) and "共" in right):continue
        if axis=="T" and m[0]=="1" and terms and f.has("TOTAL",right) and f.has("RATE",s):continue
        terms.append(Observation(m[0],axis,scale,mark,left,right,before,after,m.start(),m.end(),pct))
    need(terms,"no_observations")
    return s,query,terms,target,conversions
