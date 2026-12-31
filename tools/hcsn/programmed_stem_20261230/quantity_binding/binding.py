"""Compositional host grammar with bounded arguments and scored bilingual event roles."""
from dataclasses import dataclass
import re
from observe import parse,need,Stop,NUM
from typed import Graph

@dataclass
class Item:
    t:object
    x:object
    paired:bool=False

def short(s,pat):
    return bool(re.search(pat,s))

def subjects(s):
    # Locally match descriptions rather than indexing a list of names.
    words=set(re.findall(r"[a-z]{2,}",s))-set("a the and did was which at he she her his to is as had for than from when there each more fewer collected has have many how does do it in on of less".split())
    for group in re.findall(r"[\u4e00-\u9fff]+",s):
        words.update(group[i:i+2] for i in range(len(group)-1))
    return words

class Bind:
    def __init__(self,f):
        self.f=f
        self.has=f.has
        self.g=Graph(f)
        self.path="decline"
        self.check=False
        self.solver="none"
        self.codes=[]
        self.status="ok"
    def classify(self,names,minimum=1,**evidence):
        y=self.f.choice(names,evidence,minimum)
        if y:self.codes.append(y)
        return y
    def protect(self):
        s,q=self.s,self.q
        last=self.z[-1]
        report=self.has("WITNESS",last.before)
        if len(self.z)>=3 and short(last.left,r"\b(?:has|have|now holds?)\s*$|现在有|现有|现存") and self.has("LEFT",last.right):
            report=True
        self.check=bool(self.classify("check",minimum=16,report=report,explicit=self.has("EXACT",s)))
        scope=re.sub(r"\bno [a-z ]{1,50} or [a-z ]{1,40}(?=[.?!,])"," ",s)
        imprecise=self.has("INCOMPLETE",scope)
        if short(s,r"(?:不计|without)"):
            imprecise=imprecise or short(s,r"余下?一截|shorter|unmeasured")
        if short(s,r"\b(?:plus|and) (?:a )?single\s+[a-z]|加上.{0,6}(?:同样|相同)") and (self.has("UNITARY",q) or short(q,r"\bone\b")):
            imprecise=True
        if short(s,r"\bincluding\b.+\band\b.+\bequal\b") and len(self.z)<3:imprecise=True
        if short(s,r"\b(?:once|twice)\b") and not short(s,r"nobody|no one|once by"):imprecise=True
        textual=short(s,r"\b(?:describe|explain|invitation|name only|color only|which of|without any numbers)\b|请(?:只|简|用)|代号|名字|颜色|不用数字")
        stop=self.classify("skip",uncertain=imprecise,non_numeric=textual)
        need(not stop,"scope")
        need(not short(s,r"(?:\d+:\d+|\bam\b|\bpm\b|\bdozens\b|\bseveral\b)|\d+(?:年|月)"),"domain")
        need(not (len(self.z)==1 and not self.goal),"missing")
        if self.has("SHARE",s) and short(s,r"类别|种类|两类|不相等"):raise Stop("insufficient")
    def answer(self,text,h):
        try:
            self.s,self.q,self.z,self.goal,c=parse(self.f,text)
            self.protect()
            for x,(u,s),y,(v,t) in c:
                need(u==v,"conversion_axis")
                self.g.equal(self.g.measured(x,u,s),self.g.measured(y,v,t))
            items=[Item(t,self.g.value(t)) for t in self.z]
            if self.check and self.f.mode!="no_check":
                need(len(items)>=2,"witness_count")
                witness=items.pop()
                if len(items)>1:result=self.plan(items)
                else:
                    result=items[0].x
                    self.path="measured"
                need(result.a==witness.x.a,"witness_dimension")
                self.g.equal(result,witness.x)
            else:result=self.plan(items)
            need(self.f.mode!="short" or self.g.steps<=1,"short")
            values,facts,k,dims=self.g.finish(result,self.goal)
            answer=h.solve(values,facts,k,dims)
            self.solver=getattr(h,"path","direct")
            need(answer is not None,"solve_"+h.last_status)
            v=answer[0]
            need(not v.startswith("-"),"negative")
            if result.a=="N":need("/" not in v,"fractional_count")
            return v
        except Stop as exc:
            self.status=str(exc)
            return None
    def compare(self,a,b):
        s=self.s
        if a.x.a!=b.x.a or b.x.a=="D" or not self.has("COMPARE",s):return None
        near=b.t.before+" "+b.t.right
        more=self.has("MORE",near)
        less=self.has("LESS",near)
        if more==less:return None
        coupled=self.has("TOTAL",s[:b.t.start]) and not self.has("TOTAL",self.q)
        sign=self.classify("more less",compare_more=more,compare_less=less,collective=coupled)
        need(sign,"orientation")
        relation=8 if sign=="more" else 9
        idx=s.find("比")
        actor=1
        if idx>=0:
            before=re.split(r"[,.。;]",s[:idx])[-1]
            after=re.split(r"[多少低高\d]",s[idx+1:])[0]
            x,y=subjects(before),subjects(after)
            match=subjects(self.q)
            if match&(y-x):actor=0
            if not coupled:
                known=subjects(s[:a.t.start])
                if known&(x-y):actor=0 if match&(y-x) else 1
                elif known&(y-x):actor=1
                else:raise Stop("comparison_reference")
                first_is_left=bool(known&(x-y))
        else:
            after=re.split(r"\bthan\b",s,maxsplit=1)
            if len(after)!=2:return None
            target=subjects(self.q)
            right=subjects(re.split(r"[.?!]",after[1])[0])
            actor=int(not bool(target&right))
            first_is_left=short(b.t.before,r"\b(?:which|that) (?:was|is|were|are)\b")
        self.path="comparison"
        if coupled:
            self.path="coupled"
            lhs=self.g.new(a.x.a);rhs=self.g.new(a.x.a)
            self.g.bind(12,lhs,rhs,a.x)
            self.g.bind(relation,rhs,b.x,lhs)
            self.g.steps+=2
        else:
            if first_is_left:lhs,rhs=a.x,self.g.new(a.x.a)
            else:lhs,rhs=self.g.new(a.x.a),a.x
            self.g.bind(relation,rhs,b.x,lhs)
            self.g.steps+=1
            if self.has("TOTAL",self.q):return self.g.move(lhs,rhs)
        return lhs if actor else rhs
    def rate_factor(self,s):
        m=re.search(r"(?:\b(?:per|each|every)\s+|每|/)([a-z]+|小时|分钟|秒|天|周)",s)
        if not m:return None
        u=self.f.unit.get(m[1])
        if u and u[0]=="T":return self.f.scale(u[1])
        return self.f.scale({"s":"1","h":"3600"}.get(m[1])) if m[1] in ("s","h") else None
    def time(self,z):
        if len(z)==2 and z[0].x.a==z[1].x.a and self.goal and self.goal[0]=="T":
            den=self.rate_factor(z[0].t.left+" "+z[0].t.right)
            if den:
                self.path="duration"
                d=self.g.new("T")
                t=self.g.times(z[0].x,d,den)
                self.g.equal(t,z[1].x)
                return d
        ts=[p for p in z if p.x.a=="T"]
        actions=[p for p in z if p.x.a!="T"]
        if len(ts) in (1,2) and len(actions) in (2,3) and ts[0] in z[:2]:
            clock=self.rate_factor(self.s)
            cmp=self.has("COMPARE",self.s)
            pct=actions[-1].t.pct
            if clock and self.classify("parallel",minimum=18,clock=True,
                        multi=self.has("MULTIRATE",self.s),compared=cmp,proportion=pct,
                        group=self.has("ALL",self.q)):
                a=actions[0].x
                if len(actions)==3:
                    t=actions[1].t
                    need(self.has("SUB",t.left+" "+t.right),"bad_rate")
                    a=self.g.move(a,actions[1].x,-1)
                self.path="parallel"
                base=self.g.share(a,ts[0].x,clock)
                r=actions[-1]
                if pct:other=self.percent(base,r)
                else:
                    t=r.t.before+" "+r.t.right
                    role=self.classify("more less",compare_more=self.has("MORE",t),compare_less=self.has("LESS",t))
                    need(role,"orientation")
                    other=self.g.move(base,r.x,1 if role=="more" else -1)
                total=self.g.move(base,other) if self.has("ALL",self.q) else other
                return self.g.times(total,ts[1].x,clock) if len(ts)>1 else total
        if len(z)==3 and len(ts)==2 and len(actions)==1 and not self.has("RATE",self.s):
            self.path="proportional"
            rate=self.g.op(7,actions[0].x,ts[0].x,None)
            self.g.steps+=2
            return self.g.op(6,rate,ts[1].x,actions[0].x.a)
        if len(z)==2 and len(ts)==1 and len(actions)==1:
            x,y=actions[0],ts[0]
            den=self.rate_factor(self.q) if not NUM.search(self.q.split("多少")[0]) else None
            if self.rate_factor(x.t.left+" "+x.t.right):return None
            if den and (not self.goal or self.goal[0]!="T"):
                self.path="per_time"
                return self.g.share(x.x,y.x,den)
            if self.goal and self.goal[0]=="T" and x.x.a=="N" and self.has("UNITARY",self.s) and not short(y.t.left,r"每|each|per"):
                self.path="per_object"
                return self.g.share(y.x,x.x)
        return None
    def pair(self,a,b,first):
        if a.t.pct or b.t.pct or a.paired or b.paired:return None
        g=self.g
        aa,bb=a.x.a,b.x.a
        middle=b.t.before
        outer=a.t.left+" "+b.t.right
        if "T" in (aa,bb) and aa!=bb:
            p,n=(a,b) if bb=="T" else (b,a)
            if p.x.a=="W" and self.goal and self.goal[0]=="E":
                g.steps+=1
                return g.op(2,p.x,n.x,"E")
            den=self.rate_factor(p.t.left+" "+p.t.right)
            if den and self.classify("pair",explicit_rate=True):
                return g.times(p.x,n.x,den)
        if "N" not in (aa,bb):return None
        p,n=(b,a) if aa=="N" else (a,b)
        # A new clause groups its own counts before attaching to a preceding amount.
        head=re.split(r"[。.,;!?]",middle)[0]
        delimited=short(middle,r"[。.,;!?]")
        per=self.has("STRONG_PAIR",middle)
        strong=per or self.has("STRONG_PAIR",outer)
        container=self.has("CONTAINER",head)
        link=short(middle,r"\b(?:of|with|at|on|for|holding|lasting|uses?|each)\b|各|每|单价")
        price="C" in (aa,bb) and short(middle,r"[$¥]|\b(?:for|at|per)\b|单价|每")
        distributed=self.has("SHARE",middle) or self.has("SHARE",a.t.left) or short(b.t.right,r"均摊|平摊")
        if short(a.t.left,r"每|\beach\b|\bper\b|单价") and not self.has("SHARE",middle) and short(b.t.left,r"买|购|站满|有|用|需要"):
            per=strong=True
        if short(a.t.left,r"^每|单价") and not delimited:hint_local=True
        else:hint_local=False
        # An additive clause or a time interval interrupts products unless 'per' binds a price to a count.
        if short(middle,r"\b(?:plus|and|then|also)\b|另有|加上|还有|然后") and not per:return None
        hint=hint_local or short(middle,r"with|holding|lasting|各|均为|每|单价|of mass|of length|乘以|长的|分配给")
        if self.has("SHARE",a.t.left) and not self.has("STRONG_PAIR",a.t.left):return None
        if self.has("UNSET",b.t.right):return None
        if delimited and (self.has("PAIR",head) and self.has("ADD",a.t.left) or short(b.t.left,r"^with$")):return None
        if aa=="C" and bb=="N" and self.has("SUB",b.t.left) and self.has("LEFT",self.q):return None
        if short(a.t.left,r"已有|原有|留出|set aside|spare|already|each of"):return None
        if short(b.t.left,r"已有|取出|试吃|库存|原有|另有|剪去|去掉|领走|交还|拿出|setting aside|already|left|lost|removed") and not per:return None
        if short(middle,r"\b(?:split|among|equally|into|shared|divided|share)\b|平分|均分|分成|平均|均摊|分给|送出"):return None
        if self.has("INVERSE",a.t.left) and not per and self.has("LEFT",self.q):return None
        if a.x.a=="T" and (b.x.a=="N") and not per and not short(middle,r"\beach\b"):return None
        if aa=="C" and bb=="N" and short(a.t.left,r"costs?|单价") and short(b.t.left,r"bought|buy|采购|买"):
            return g.times(p.x,n.x)
        if delimited and not per:return None
        if distributed and not hint:return None
        if self.has("SUB",b.t.left) and not per and not price:return None
        if not self.classify("pair",minimum=7,strong=strong,container=container,
            distribution=distributed,link=link,different=aa!=bb,delimited=delimited and not per,
            price=price,product_hint=hint,head=first):return None
        return g.times(p.x,n.x)
    def percent(self,base,t):
        s=t.t.left+" "+t.t.right
        raw=self.g.strip(t.x)
        value=self.g.op(3,raw,self.g.put("100"),"R")
        gain=self.has("P_GAIN",s)
        loss=self.has("P_LOSS",s) or self.has("LEFT",self.q) and not self.has("P_PART",t.t.left)
        part=self.has("P_PART",t.t.left)
        if part and not self.has("LEFT",self.q):loss=False
        if gain:loss=False
        role=self.classify("portion surcharge remainder",percent=True,partial=part,
                           increase_pct=gain,decrease_pct=loss)
        need(role,"percentage")
        x=self.g.scale(base,value)
        return x if role=="portion" else self.g.move(base,x,1 if role=="surcharge" else -1)
    def plan(self,z):
        g=self.g
        has=self.has
        if len(z)==1:
            a=z[0]
            need(self.goal and a.x.a==self.goal[0] and self.goal[1]!=a.t.scale,"missing")
            self.path="conversion"
            return a.x
        if len(z)==2:
            x=self.compare(*z)
            if x:return x
            if has("SIZE",self.s) and z[0].x.a==z[1].x.a=="L":
                need(short(self.s,r"perimeter|四边|围|周长"),"geometry")
                self.path="perimeter"
                return g.scale(g.move(z[0].x,z[1].x),g.put("2"))
        x=self.time(z)
        if x:return x
        if len(z)==2 and z[0].x.a==z[1].x.a and has("SUB",self.q) and (
            has("OUTCOME LEFT",z[1].t.left) or short(self.s,r"\b(?:trim|remove)\b|领用|卖出")):
            self.path="missing_change"
            delta=g.new(z[0].x.a)
            g.bind(5,z[0].x,delta,z[1].x)
            g.steps+=1
            return delta
        if len(z)==2 and z[0].x.a==z[1].x.a and self.classify("reverse",minimum=17,
            prior=has("INVERSE",self.q),removal=has("SOLD",z[0].t.left),
            outcome=has("OUTCOME LEFT",z[1].t.before)):
            base=g.new(z[0].x.a)
            g.bind(5,base,z[0].x,z[1].x)
            g.steps+=1
            self.path="initial"
            return base
        if z[0].t.pct and z[1].x.a!="D":z[0],z[1]=z[1],z[0]
        compact=[]
        i=0
        divided=False
        if len(z)>=3:
            x,y,r=z[:3]
            # Restore the pre-loss amount and infer a common unit size from an observed remainder.
            if has("SUB",x.t.right) and has("SAME",y.t.right) and has("LEFT",r.t.right):x,y=y,x
            if (x.x.a=="N" and y.x.a==r.x.a and (has("SUB",y.t.before+y.t.right)
                    or short(y.t.before,r"交还|送出|领走")) and
                    (has("LEFT",r.t.before+r.t.right) or short(r.t.before,r"余|剩")) and
                    (has("INVERSE SAME",self.s) or short(self.s,r"original|同长|原标准"))):
                base=g.new(r.x.a)
                g.bind(5,base,y.x,r.x)
                g.steps+=1
                compact.append(Item(x.t,g.share(base,x.x),True))
                i=3
                divided=True
        if not i and z[0].x.a=="N" and z[1].x.a!="N" and (
            short(z[1].t.before,r"\bshare\b|\bequal\b|\bidentical\b|总长|合计|共用|等大|相同|同长")
                or len(z)==2 and has("TOTAL",z[1].t.before) and has("UNITARY",self.q)):
            base=z[1].x
            i=2
            if len(z)>2 and z[2].x.a==base.a and has("SECTION",z[2].t.right) and has("SUB",z[2].t.before):
                base=g.move(base,z[2].x,-1)
                i=3
            compact.append(Item(z[0].t,g.share(base,z[0].x),True))
            divided=True
        if len(z)==3 and z[0].x.a==z[2].x.a!="N" and z[1].x.a=="N" and short(z[1].t.before,r"stretches|lengths|portions") and short(z[2].t.before,r"\band\b") and has("LEFT",self.q):
            self.path="segments"
            mid=g.measured(z[1].t.text,z[2].x.a,z[2].t.scale)
            return g.move(g.move(mid,z[2].x),z[0].x,-1)
        while i<len(z):
            a=z[i]
            if i+1<len(z):
                b=z[i+1]
                x=None if divided and short(a.t.right,r"fresh|additional|original|原标准") else self.pair(a,b,i==0)
                if x:
                    compact.append(Item(a.t,x,True))
                    i+=2
                    continue
            compact.append(a)
            i+=1
        self.path="events"
        base=compact[0].x
        need(len(compact)>1 or compact[0].paired,"empty")
        if len(compact)==2 and all(x.x.a=="C" for x in compact) and self.classify("reverse",minimum=17,change=has("RECEIPT",self.q)):
            return g.move(compact[-1].x,base,-1)
        for i,r in enumerate(compact[1:],1):
            t=r.t
            a=r.x
            if t.pct:
                base=self.percent(base,r)
                continue
            left=t.left
            bridge=t.before
            right=t.right
            if a.a=="N" and not r.paired:
                share=has("SHARE",left+" "+right) or short(bridge,r"平分|均分|分给|装成|编成|等分|split|divid|among|packed|packs of|covered") or short(right,r"等时|同样的|等长")
                if short(left,r"每(?:盒|袋)?$") and short(self.q,r"几盒|几箱|几袋"):share=True
                if short(left,r"试吃|sample|取出|送出|卖出|删掉|不合格"):share=False
                pool=short(left+" "+right,r"合在一起|播放|取其中|用.*其中|回放|一起|需要|改做|原速|pooled|\b(?:pool|combine|intact|such)\b")
                if divided and not share and (a.a!=base.a or short(left+" "+right,r"同样|^.*原标准|\b(?:fresh|expanded|same|new|additional|first)\b|按|标准|需要")):pool=True
                if not divided and base.a!=a.a and (has("SAME",right) or short(right,r"^cycles|^个?同样|^盒|^瓶")) and not share:pool=True
                if share and divided and short(right,r"同样|同长|equal|identical|原来") and not short(left,r"平分|均分|分成|split|divid|among|into"):
                    pool=True;share=False
                if short(left,r"分出|拿走|卖出|减去|另有|拿出|添加") and not divided:pool=False
                multiple=short(right,r"^倍|\btimes\b")
                per=has("UNITARY",self.q) and len(compact)==2 and not compact[0].paired
                per=per and not short(left,r"取出|之前|送出|卖了")
                if per and base.a!=a.a and not has("PAIR",compact[0].t.left):share=True
                if short(left,r"\b(?:with another|plus|adding|joined by|add|including)\s*$"):pool=False
                if share or pool or multiple:
                    action=self.classify("divide multiply",share=share,portion=per,denominator=per,
                        multiple=multiple,pool=pool,piece_count=divided and pool)
                    need(action,"allocation")
                    if action=="divide":
                        base=g.share(base,a);divided=True
                    else:
                        p=g.times(base,a)
                        base=g.move(base,p) if multiple and has("TOTAL",self.q) else p
                    continue
            if base.a==a.a and base.a!="N" and self.goal and self.goal[0]=="N" and i==len(compact)-1 and has("WHOLE UNITARY",self.s):
                base=g.count(base,a)
                continue
            if base.a=="N" and a.a!="N" and self.goal and self.goal[0]==a.a and short(left,r"weighs|each|单个|每"):
                base=g.times(a,base)
                continue
            if has("COMPARE",left+" "+right) and has("MORE LESS",left+" "+right) and len(compact)>1:
                role=self.classify("more less",compare_more=has("MORE",left+" "+right),compare_less=has("LESS",left+" "+right))
                need(role,"orientation")
                sign=-1 if role=="less" else 1
                other=g.move(base,a,sign)
                base=g.move(base,other) if has("ALL",self.q) or (i+1<len(compact) and has("UNSET",compact[i+1].t.after)) else other
                continue
            if r.paired and not has("SUB",left):plus=True
            else:plus=has("ADD",left) or short(bridge,r"\band\b|又|另") or has("ADD",right)
            minus=has("SUB",left) or short(right,r"去掉|用去|用来|不合格|开场|\b(?:went to|removed|spent|was removed|were rejected|were then put|reserved|intermission|opening|offline|break|already|returned|on hand|off)\b")
            if short(right,r"\b(?:in use|completed)\b"):minus=True
            if short(left,r"cuts|cut off|compressed|discard|除去|占用|截去|用去|已用|Calibrat"):minus=True
            if short(right,r"\bmore\b") or short(left,r"\b(?:plus|gains?|another|extra|further)\b|添加|添|获赠|用了|另用|写入|补送|又得到"):plus=True
            if minus and not (divided and has("SECTION",right)):plus=False
            if short(left,r"另用|另播放"):plus=True;minus=False
            if has("EXPENSE",left) and has("TOTAL",self.q) and not short(self.q,r"net|income|keep|left"):
                plus=True;minus=False
            if not left and has("SUB",bridge) and not r.paired:minus=True
            prior=self.f.inherited(left,right,base.a,base.a=="B" and has("LEFT",self.q),has("TOTAL",self.q),has("COMPARE",self.s))
            signed=self.classify("gain lose",increase=plus,decrease=minus,
                positive_role=prior==1,negative_role=prior==2,
                join=has("TOTAL",self.q) and not minus,paired=r.paired,
                inventory=has("LEFT",self.q) and minus,expense_income=has("EXPENSE",left) and short(self.q,r"net|income|keep|left"),
                released=has("FREED",bridge),reserve=has("UNSET",t.after) and not plus,
                capacity_write=short(left,r"写入|已用|占用|writes?") and has("LEFT",self.q),price_total=has("PRICE",self.q) and not minus and not short(self.q,r"net|income"),
                later_section=has("SECTION",right) and divided and plus)
            need(signed,"event")
            base=g.move(base,a,1 if signed=="gain" else -1)
        return base
