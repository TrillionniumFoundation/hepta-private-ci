"""Host observations and symbolic slot allocation. Arithmetic always goes to the existing solver."""
from pathlib import Path
import re,sys
HERE=Path(__file__).resolve().parent
Q=HERE.parent/"quantity_binding"
sys.path[:0]=[str(HERE),str(Q)]
from role_field import (Bank,actor_index,memory_index,C,F,U,OBS_C,OBS_F,OBS_U,
                        WRITE,DELETE,RESERVE,RELEASE,KEEP,ASSIGN,UP,DOWN)
from binding import Bind
from observe import need,Stop,Read,LinearCell,from_layers,image

def match(text,pattern):
    return bool(re.search(pattern,text))

def mentioned(s,key):
    if not key:return False
    if "a"<=key[0]<="z":
        return match(s,r"(?<![a-z])"+re.escape(key)+r"(?![a-z])")
    return key in s

def question(q):
    return re.split(r"[。;!,]",q.rstrip(" ,;?!."))[-1].strip()

def en_head(s):
    m=re.match(r"^\s*(?:(?:a|an|the) )?([a-z][a-z'-]*)\b",s)
    if not m or m[1] in ("the","another","there","how","each","she","he","they",
                         "it","we","his","her","their","itself","which","that"):return None
    return m[1]

def possessor(s):
    m=re.search(r"(?:^|\s)([a-z][a-z'-]{1,25})\s+(?:owns?|holds?|has|had|keeps?|possesses|collected|received)\s*$",s)
    if m:return en_head(m[1])
    z=re.fullmatch(r"([\u4e00-\u9fff]{1,8}?)(?:现有|持有|拥有|保管|领到|收到|存有|原有|有)",s)
    if z and z[1] not in ("另","又","还","共","总共","一共","共有","剩下","现在"):return z[1]
    return None

def compatible_counts(p,q):
    if p.axis!="N" or q.axis!="N":return True
    def noun(s):
        head=re.split(r"[\s、,，和与并]",s)[0]
        return re.sub(r"^(本|支|把|枚|件|份|张|只|个|颗)","",head)
    x,y=noun(p.right),noun(q.right)
    return not x or not y or x==y

def comparisons(p,q):
    # Return actor names in grammatical order. Nominal or adjectival comparisons can decline.
    a=re.search(r"([\u4e00-\u9fff]{1,10})比([\u4e00-\u9fff]{1,10}?)(多|少|高|低)",q.left)
    if a:return a[1],a[2],a[3] in ("多","高"),a[3] in ("少","低")
    m=re.search(r"\b(more|fewer|less|greater|lower|higher)\b[^.?!,]*?\bthan\b\s+(.+)",q.right)
    if not m:return None
    left=en_head(p.left if match(q.left,r"^(?:which|that) (?:was|is|were|are)\b") else q.left)
    right=en_head(m[2])
    if not left or not right:return None
    return left,right,m[1] in ("more","greater","higher"),m[1] in ("less","fewer","lower")

FREE=r"\b(?:free|available|unused|unoccupied|unallocated|left|remaining)\b|空闲|空着|可用|剩余|还剩|空余|未占用|未使用"
USED=r"\b(?:used|occupied|in use|allocated|taken up)\b|已用|已占|占用|用掉|已使用|占了"
CAP=r"\b(?:capacity|size|drive|disk|ssd|storage|card|memory|stick|device|cache)\b|容量|总量|存储|硬盘|内存|盘符"
WRITE_RX=r"\b(?:save[ds]?|writ(?:e|es|ing)|wrote|written|add(?:ed|s)?|cop(?:ied|ies|y)|downloads?|downloaded|stores?|stored|installs?|installed)\b|写入|存入|新增|下载|装入|复制"
REMOVE_RX=r"\b(?:delete[ds]?|removed?|removes|eras(?:e|es|ed)|emptied|cleared)\b|删除|清除|删掉|移除|移走"
RELEASE_RX=r"\b(?:release[ds]?|frees?|freed|reclaimed)\b|清理|释放|腾出"
HOLD_RX=r"\b(?:reserv(?:e|es|ed)|reserving|sets? aside)\b|预留|保留|留出"
def goal_slot(q):
    if match(q,FREE):return OBS_F
    if match(q,USED):return OBS_U
    if match(q,CAP):return OBS_C
    return 0

def storage_event(observation):
    before,tail=observation.left,observation.right
    # Verbs before the amount bind first. A passive verb in its local tail may also bind.
    candidates=[]
    for pat,kind in [(WRITE_RX,WRITE),(REMOVE_RX,DELETE),(HOLD_RX,RESERVE),(RELEASE_RX,RELEASE),
                     (FREE,OBS_F),(USED,OBS_U),(CAP,OBS_C)]:
        for m in re.finditer(pat,before):
            if kind==RELEASE and m[0]=="free":continue
            candidates.append((m.end(),kind))
    if candidates:
        k=max(candidates)[1]
        if k!=OBS_C:return k
    if match(tail,FREE):return OBS_F
    if match(tail,USED):return OBS_U
    if match(tail,WRITE_RX):return WRITE
    if match(tail,REMOVE_RX):return DELETE
    if match(tail,HOLD_RX):return RESERVE
    if match(tail,RELEASE_RX):return RELEASE
    if candidates or match(tail,CAP):return OBS_C
    return 0

class RoleBind(Bind):
    def __init__(self,f,bank):
        super().__init__(f)
        self.bank=bank
        self.mode=bank.mode
        self.audit_nodes={}
        self.lookups=[]
        self.channel="base"
        self.replays=0
    def fetch(self,i):
        w=self.bank.fetch(i)
        self.lookups.append((i,w))
        need(w,"role_reject")
        return w
    def guard(self,node):
        self.audit_nodes[node.i]=node.a
        return node
    def plan(self,z):
        if self.mode=="previous" or self.check:return super().plan(z)
        if self.mode!="no_actor" and len(z)==2 and all(t.x.a=="N" for t in z):
            node=self.actors(z[0],z[1])
            if node:return node
        if self.mode!="no_storage" and all(t.x.a=="B" for t in z):
            node=self.storage(z)
            if node:return node
        return super().plan(z)
    def actors(self,a,b):
        p,q=a.t,b.t
        comparison=comparisons(p,q)
        req=question(self.q)
        total=self.has("TOTAL",req)
        combined=False
        if comparison:
            x,y,up,down=comparison
            context=self.s[:p.start]+" "+p.right
            combined=self.has("TOTAL",context)
            l,r=(False,False) if combined else (mentioned(context,x),mentioned(context,y))
            dimension_ok=True
        else:
            x,y=possessor(p.left),possessor(q.left)
            if not x or not y or self.has("COMPARE",self.s):return None
            if x==y and not (mentioned(req,x) or total):return None
            up=down=False
            l=r=True
            dimension_ok=compatible_counts(p,q)
        self.channel="actors"
        self.path="actors"
        requested_l=mentioned(req,x) and not total
        requested_r=mentioned(req,y) and not total
        distinct=x!=y and not mentioned(x,y) and not mentioned(y,x)
        # Repeated generic nouns can still denote two different objects when explicitly numbered.
        if not comparison and x==y and total and match(q.left,r"\b(?:another|second|other|different)\b|另一个|第二"):
            distinct=True
        valid=distinct and not match(req,r"\b(?:before|originally|difference|ratio|per|each)\b|差几|相差|原来|原本|每人|平均")
        k=actor_index(comparison,l,r,requested_l,requested_r,total,up,down,combined,dimension_ok,valid)
        out=self.fetch(k)
        choice=out&3
        source=(out>>2)&7
        op=(out>>5)&15
        g=self.g
        if source==4:left,right=a.x,b.x
        else:
            left=a.x if source==1 else g.new("N")
            right=a.x if source==2 else g.new("N")
            if source==3:
                g.bind(12,left,right,a.x)
                g.steps+=1
            g.bind(op,right,b.x,left)
            g.steps+=1
        self.guard(left)
        self.guard(right)
        if choice==3:return g.move(left,right)
        return left if choice==1 else right
    def storage(self,z):
        request=goal_slot(question(self.q))
        if not request:return None
        events=[storage_event(a.t) for a in z]
        if not any(e in (OBS_F,OBS_U,OBS_C) for e in events):return None
        if len(z)==1 and request==OBS_C:return None
        self.channel="storage"
        self.path="storage"
        g=self.g
        slots=[None,None,None]
        mask=0
        for i,(item,event) in enumerate(zip(z,events)):
            k=memory_index(mask,event,request if i==len(z)-1 else 0,
                       not match(item.t.left,r"\b(?:might|never|not|unless)\b|可能|没有|未曾"))
            w=self.fetch(k)
            for j in range(3):
                cmd=(w>>(3+2*j))&3
                v=slots[j]
                if cmd==ASSIGN:
                    if v:g.equal(v,item.x)
                    else:slots[j]=item.x
                elif cmd!=KEEP:
                    need(v,"storage_input")
                    slots[j]=self.guard(g.move(v,item.x,1 if cmd==UP else -1))
            if (w>>9)&1:
                for j in range(3):
                    if slots[j] is None:slots[j]=self.guard(g.new("B"))
                g.steps+=1
            mask=w&7
            if mask==7:g.bind(12,slots[1],slots[2],slots[0])
            need(mask==sum(1<<j for j,x in enumerate(slots) if x),"storage_slots")
        need((w>>10)==request,"storage_request")
        return slots[(w>>10)-1]
    def answer(self,text,h):
        value=super().answer(text,h)
        if value is None or self.mode=="no_guard":return value
        for i,kind in self.audit_nodes.items():
            self.replays+=1
            check=h.solve(self.g.values,self.g.facts,i,self.g.dims)
            if check is None or check[0].startswith("-") or kind=="N" and "/" in check[0]:
                self.status="slot_infeasible"
                return None
        return value
