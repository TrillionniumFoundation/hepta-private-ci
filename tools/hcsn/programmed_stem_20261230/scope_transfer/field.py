"""Hungarian projections. No optimization, corpus IDs or sentence-specific answers."""
from pathlib import Path
import itertools, json, re, sys, unicodedata
from functools import lru_cache

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from hia_theta import _native_lerp, Q
OLD=json.loads((HERE.parent/'role_scope'/'FIELD.json').read_bytes())
LABELS=('neutral','entailment','contradiction')
N,E,C=range(3)
# The first matching lexical class wins. '*' marks a productive prefix.
LEX={
    'uncertain': 'lehet* lehetséges* elképzelhető* előfordul* fordulhat* valószínű* bizonytalan* feltehető* feltéve tegyük tételezzük képzeljük képzeld képzelje képzelném gondolná* mondaná* bizonyítaná* megkérdez* kérdez* kérdés* szeret* akar* kíván* remél* remény* bízik bízom számít* várható* várják aggód* tartok tartunk feltételezhető* tudna* tudná* tudhat* tudunk érdekel vajon kíváncsi* érdeklőd* reményked* gyanít*',
    'refute': 'hamis* hamisság* hazugság* tévedés* képtelenség* kizárt kizárható lehetetlen* kétséges* cáfol* tagad* vitat* kételked* kétlem alaptalan*',
    'project': 'felejt* felejts* elfelejt* elfelejts* sajnál* bánom megbán* örül* öröm* szomorú* meglep* meglepőd* zavar* szégyell* emléksz* emlékez* emlékeztet* emlékezz* rájött* rájön* rájö* ráébred* döbben* megdöbben* tisztában felismer* tudatos* észlel* aggassz* aggaszt* ismeretes* köztudott* nyilvánvaló* nyilvánvalóvá világos* lényeges* felháborít* érzékel* belát* gondoljunk kár örvendetes örvend* megdöbbentő tény tényét ténynek tényt ténye tényként elismer* megemlít* hangsúlyoz* tudom tudjuk tudtam tudtuk tudta tudták látja látják értjük értem megért* tetszik elhallgat* elkerülhetetlen* elfogad*',
    'commit': 'hiszem hisszük hiszek elhiszem vélem véljük gondolom gondoljuk gondoltam gondoltuk látom látjuk láttam láttuk látni láthat* érzem érezzük éreztem látok hallom hallottam hallottuk hallhat* feltételezem feltételezzük föltételezem képzelem sejtem mondom mondhatom mondhatjuk állítom állítjuk kijelentem kijelenthet* gondolok tapasztal* vettem vettük tűnik bizonyít* bizonyos biztos meggyőződ* igaz igazság biztosak beláthat* nyugodtan állapíthat* mondhat* kiderít* biztosan egyértelmű kétségtelen* vitathatatlan* kiderül* derül* mutat* bebizony*',
    'opinion': 'hisz hiszi hiszik hitt* elhisz* gondol* tartják gondolja fél félni félek félünk félnek vél* érez* bíz* garantál* mondanám tűnt hallott* látott*',
    'report': 'mond* kijelent* állít* közöl* mondt* mesél* nyilatkoz* hírlik hírek* tudja tudják tudni olvas* ír írja írják írt* jelez* hall* beszél* szól* jelent* kérde* értesül* hivatkoz* informál* magyaráz* beszámol* állítólag*',
}
LEX={k:list(dict.fromkeys(v.split())) for k,v in LEX.items()}
NEG={'ne','nem','sem','se','nincs','nincsen','nincsenek','sincs','sincsen','sosem','sose'}
MODAL={'ha','hogyha','mintha','volna','lenne','talán','esetleg','hátha','amennyiben','feltéve','minthogyha','esetleges'}
ASK={'vajon','kérdés','megkérdezném','kérdezem','kérdeztem','megkérdezem','érdeklődnék'}
RESET={'de','viszont','hanem','és','vagy','hogy'}
END={'.','!','?',';',':'}
TOKEN=re.compile(r'\w+|[,!?;:.]')
def tokens(s):
    return TOKEN.findall(unicodedata.normalize('NFC',s).casefold())

@lru_cache(maxsize=4096)
def kind(w):
    for name,exprs in LEX.items():
        if any(w.startswith(z[:-1]) if z.endswith('*') else w==z for z in exprs):
            return name
    return 'unknown'

def project(k,b,q,m):
    """b matrix negation parity, q interrogative, m conditional/hypothetical."""
    if k=='project':return E if not m else N
    if q or m:return N
    if k=='commit':return C if b else E
    if k=='refute':return E if b else C
    if k=='opinion':return C if b else N
    return N

def opposite(x):
    return [N,C,E][x]

def build():
    return dict(labels=LABELS,lexicon=LEX,negative=sorted(NEG),modal=sorted(MODAL),
        question=sorted(ASK),reset=sorted(RESET),
        context=OLD['context'],suffix=OLD['suffix'],
        projection={k:[project(k,s&1,s&2,s&4) for s in range(8)] for k in (*LEX,'unknown')},
        orientation=[[x,opposite(x)] for x in (N,E,C)])

def stem(w):
    return w[:5] if len(w)>=6 else w

def lcs(a,b):
    r=[0]*(len(b)+1)
    for x in a:
        u=[0]
        for i,y in enumerate(b):
            u.append(r[i]+1 if x==y else max(r[i+1],u[-1]))
        r=u
    return r[-1]

def agree(h,c):
    a=list(map(stem,h[:24]))
    b=list(map(stem,c[:len(a)+3]))
    return (5*lcs(a,b)+2*sum(x==y for x,y in zip(a,b))+
        int(bool(a and b and a[0]==b[0]))*3,lcs(a,b))

def anchor(p,h):
    # Prefer an explicit complementizer over unmarked complements at the same similarity.
    hits=[]
    for j,w in enumerate(p):
        if w not in ('hogy',',') and kind(w)=='unknown':continue
        end=next((k for k in range(j+1,len(p)) if p[k] in END),len(p))
        c=[x for x in p[j+1:end] if x.isalnum()]
        score,num=agree(h,c)
        hits.append((score+int(w=='hogy')*7+int(w==',')+int(j>len(p)//2)*2,j,num))
    if not hits:return -1,0
    _,j,n=max(hits)
    return j,n

def sensor(premise,hypothesis):
    p=tokens(premise)
    h=tokens(hypothesis)
    has_source='szerint' in h
    h=[w for w in (h[h.index('szerint')+1:] if has_source else h) if w.isalnum()]
    j,hits=anchor(p,h)
    lo=max((i+1 for i,v in enumerate(p[:max(j,0)]) if v in END),default=0)
    hi=next((i+1 for i in range(j+1,len(p)) if p[i] in END),len(p))
    left=[w for w in p[lo:(j if p[j]=='hogy' else j+1)] if w.isalnum()] if j>=0 else []
    candidates=[i for i,v in enumerate(left) if i>=len(left)-7 and kind(v)!='unknown']
    ix=candidates[-1] if candidates else len(left)
    word=left[ix] if candidates else ''
    k=kind(word)
    if k=='project' and 'úgy' in left[max(0,ix-2):ix] and word.startswith('tud'):k='report'
    if k=='commit' and word.startswith('vett') and 'észre' not in left[ix+1:]:k='unknown'
    if len(left)>=2 and left[-1]=='rá' and left[-2].startswith('jött'):
        k,ix,word='project',len(left)-2,left[-2]
    # Ignore detached answers and earlier matrix clauses before the current predicate.
    before=left[max(0,ix-8):ix]
    if candidates:
        cuts=[i+1 for i,t in enumerate(before) if kind(t) in ('commit','opinion','project','report')]
        before=before[max(cuts,default=0):]
    if len(before)>1 and before[0]=='nem' and p[lo:lo+2]==['nem',',']:before=before[1:]
    prefix=before+left[ix+1:]
    prefix=[('neg' if w in NEG else 'modal' if w in MODAL else 'question' if w in ASK else
        'conjunction' if w in RESET else 'word') for w in prefix]
    tail=['question' if w=='?' else 'word' for w in p[j+1:hi]]
    c=[w for w in p[j+1:hi] if w.isalnum()]
    flip=bool(sum(w in NEG for w in h)%2 ^ sum(w in NEG for w in c[:len(h)])%2)
    # Only invert nearly literal complements after insertion/deletion of a negator.
    def strip(xs):return [stem(w) for w in xs if w not in NEG]
    flip=bool(flip and len(strip(h))>=2 and strip(c)[:len(strip(h))]==strip(h))
    return dict(prefix=prefix,tail=tail,kind=k,word=word,flip=flip,
        covered=bool(j>=0 and p[j]=='hogy' and k!='unknown' and has_source and len(h)>=2 and
            hits*3>=2*min(24,len(h))),aligned=bool(j>=0 and hits*3>=2*max(min(24,len(h)),1)),
        neg=any(w in NEG for w in p),local_neg=any(w in NEG for w in left[-5:]),
        marker=bool(j>=0 and p[j]=='hogy'))

class Machine:
    """Use HIA to select an entry of a fixed unsigned field, including the old parity register."""
    def __init__(self,field):
        assert field==json.loads(json.dumps(build()))
        self.f=field
        self.native=_native_lerp()
        self.calls=0
    def choose(self,row,a):
        assert 0<=a<len(row) and len(row) in (2,8)
        values=row
        i=a
        while len(values)>1:
            values=[self.native(x,y,Q*(i&1)) for x,y in zip(values[::2],values[1::2])]
            self.calls+=len(values)
            i>>=1
        assert values[0]==row[a]
        return values[0]
    def scan(self,reg,seq):
        state=0
        for v in seq:
            state=self.choose(self.f[reg]['columns'][v],state)
        return state
    def evaluate(self,s):
        a=self.scan('context',s['prefix'])
        b=self.scan('suffix',s['tail'])
        state=a|b
        k=s['kind']
        y=self.choose(self.f['projection'][k],state)
        answer=self.choose(self.f['orientation'][y],int(s['flip']))
        # Closed-form check of both scope states and readout, with no transitions.
        mark=max((i+1 for i,w in enumerate(s['prefix']) if w=='conjunction'),default=0)
        neg=s['prefix'][mark:].count('neg')%2
        q='question' in s['prefix']+s['tail']
        m='modal' in s['prefix']+s['tail']
        assert state==neg+2*q+4*m
        expected=project(k,neg,q,m)
        if s['flip']:expected=opposite(expected)
        assert expected==answer
        return state,answer
    def check(self):
        n=0
        for reg in ['context','suffix']:
            for mode,col in self.f[reg]['columns'].items():
                for s in range(8):
                    x=self.choose(col,s)
                    assert x==dict(word=s,neg=s^1,question=s|2,modal=s|4,conjunction=s&6)[mode]
                    n+=1
        for k,row in self.f['projection'].items():
            for s,flip in itertools.product(range(8),range(2)):
                y=self.choose(row,s)
                z=project(k,s&1,s&2,s&4)
                assert self.choose(self.f['orientation'][y],flip)==(opposite(z) if flip else z)
                n+=1
        return n

if __name__=='__main__':
    print(json.dumps(build(),sort_keys=True,ensure_ascii=False,indent=1))
