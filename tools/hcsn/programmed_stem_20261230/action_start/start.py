"""Finite nominal action proposals. No execution or authorization."""
from view import *
from collections import defaultdict
from selector import Model
from decode import inside,near

P=json.loads((HERE/"RULES.json").read_bytes())
WORDS={k:set(s.split()) for k,s in P.items() if type(s)==str}
CUT=re.compile(r"[^\s,:;!?()\[\]{}]+")
BANNED=re.compile(r"[\x00-\x1f/\\<>|=~$]")
PASS=("stay",None)


def raw_name(goal):
    words=[s.strip(".\"“”'‘’\x60") for s in CUT.findall(goal)]
    words=[s for s in words if s]
    choices=[]
    for i,w in enumerate(words):
        if w.casefold() not in ("app","application") or i==0:
            continue
        a=[]
        for t in reversed(words[:i]):
            if t.casefold() in WORDS["words"] or len(a)>=5:
                break
            a.append(t)
        if not a:
            continue
        a.reverse()
        if a[-1][0].isupper():
            start=len(a)-1
            while start and (a[start-1][0].isupper() or a[start-1] in ("&","+")):
                start-=1
            if start>0 and not any(s[0].isupper() for s in a[:start]):
                a=a[start:]
        phrase=" ".join(a)
        marker=i-len(a)==0 or words[i-len(a)-1].casefold() in WORDS["words"]
        if (BANNED.search(phrase) or len(phrase)>52 or not tokens(phrase) or
            any(t in WORDS["reject"] for t in tokens(phrase))):
            continue
        choices.append((phrase,marker))
    return choices[0] if len({tokens(s) for s,b in choices})==1 else ("",False)


def match(name,pkg,wtitle):
    t=tokens(name)
    n="".join(t)
    return bool(n) and (wtitle==t or (len(n)>=4 and (n in "".join(tokens(pkg)) or n in "".join(wtitle))))


def unique(counter,n=1):
    high=counter.most_common(2)
    if high and high[0][1]>=n and (len(high)<2 or high[0][1]>high[1][1]):
        return high[0][0]
    return None


class Library:
    """Only observe() feeds the unlabelled path."""
    def __init__(self):
        self.verified=defaultdict(Counter)
        self.goals=defaultdict(Counter)
        self.display=defaultdict(Counter)
        self.exact=defaultdict(Counter)
        self.observations=0

    def observe(self,goal,windows):
        phrase,_=raw_name(goal)
        t=tokens(phrase)
        for tag,title,home in set(windows):
            if home or not tag:
                continue
            self.observations+=1
            if title and len(title)<=7:
                self.display[title][tag]+=1
            if t:
                self.goals[t][tag]+=1
                if match(phrase,tag,title):
                    self.verified[t][tag]+=1

    def package(self,t):
        return (unique(self.verified.get(t,Counter())) or unique(self.display.get(t,Counter())) or
                unique(self.goals.get(t,Counter()),P["history_support"]))

    def supervised(self,goal,app):
        t=tokens(raw_name(goal)[0])
        if t and app and len(app)<=52 and not BANNED.search(app):
            self.exact[t][app]+=1

    def counts(self):
        return dict(observations=self.observations,grounded=len(self.verified),window_names=len(self.display),
                    goals=len(self.goals),supervised_names=len(self.exact))


def control(goal,items):
    q=set(tokens(goal))
    if not q&WORDS["verbs"] or q&WORDS["negative"]:
        return PASS
    hits=[]
    for j,b in enumerate(items):
        if b.role not in ("button","image","tab","menu","link") or b.selected:
            continue
        if any(len(t:=tokens(t0))==1 and t[0] in q&WORDS["browse"] for t0 in b.names):
            hits.append(j)
    return ("click",hits[0]) if len(hits)==1 else PASS


ARMS=("primary","integer","broad","direct_state","home","different","language","registered","no_state",
      "no_templates","catalogue","supervised","control","joint","stop")


class Reader:
    def __init__(self,library):
        self.lib=library
        self.native=Model().op
        self.calls=0

    def predict(self,goal,tree):
        pkg,title,home=current(tree)
        f,items=window(tree)
        name,marker=raw_name(goal)
        t=tokens(name)
        old=self.lib.package(t)
        grounded=t in self.lib.verified or t in self.lib.display
        known=bool(old and pkg and old!=pkg)
        current_app=match(name,pkg,title) or bool(pkg and old==pkg)
        negative=bool(set(tokens(goal))&WORDS["negative"]) or bool(re.search(r"n['’]t\b",goal.lower()))
        conflict=not pkg or not t or not size(f)
        proper=any(c.isupper() for c in name)
        explicit=bool(name)
        supported=bool(unique(self.lib.goals.get(t,Counter()),P["history_support"]))
        visible=any(tokens(s)==t for b in items for s in b.names)
        x=tuple(map(int,(explicit,proper,len(t)<=3,home,grounded,known,supported,visible,
                         current_app,conflict,negative,marker)))
        d=[]
        check(len(x)==len(P["axes"]),"axis")
        for w,v in zip(P["weights"],x,strict=True):
            z=self.native(0,abs(w)<<12,v<<12)*(1 if w>0 else -1)
            self.calls+=1
            check(z==v*w,"native")
            d.append(z)
        score=sum(d)
        opened=("open_app",name)
        def emit(ok):
            return opened if ok and name else PASS
        out={}
        out["broad"]=emit(score>=P["threshold"])
        check(score==sum(w*v for w,v in zip(P["weights"],x,strict=True)),"broad integer")
        valid=explicit and not conflict and not negative
        change=valid and not current_app
        out["direct_state"]=emit(change and (home or known))
        out["home"]=emit(valid and home)
        out["different"]=emit(change)
        out["language"]=emit(explicit and not negative)
        out["registered"]=emit(change and known)
        out["no_state"]=emit(sum(m for i,m in enumerate(d) if i not in (3,5,7,8,9))>=P["threshold"])
        plain=score-sum(d[j] for j in (4,5,6,8))-64*int(match(name,pkg,title))
        out["no_templates"]=emit(plain>=P["threshold"])
        out["primary"]=out["no_templates"]
        out["integer"]=emit(valid and home and not match(name,pkg,title))
        out["catalogue"]=emit(change and (grounded or supported))
        alias=unique(self.lib.exact.get(t,Counter()))
        out["supervised"]=("open_app",alias or name) if valid and not current_app and (alias or home) else PASS
        out["control"]=control(goal,items) if not negative else PASS
        out["joint"]=out["primary"] if out["primary"]!=PASS else (out["control"] if current_app else PASS)
        out["stop"]=PASS
        check(out["primary"]==out["integer"],"integer")
        return f,tuple(b.rect for b in items),tuple(out[k] for k in ARMS),x
