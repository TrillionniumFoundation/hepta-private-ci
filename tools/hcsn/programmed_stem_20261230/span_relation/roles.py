"""Event -> role -> source address. No authorization or side effects."""
from pathlib import Path
import sys,json,math
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'span_norm'))
from matched import Matched,ARMS,MAIN,PULSE,TOK,useful,root,np,require,old
from run import sha,pack
from fill import compile_weights
FIELD=json.loads((HERE/'FIELD.json').read_bytes())
require(FIELD==compile_weights())
ROUTES=('parent','exp','undirected','reversed','literal','direct','flow','exp_role','exp_both','withdraw')
PARENT=ARMS.index(MAIN)
EXP=ARMS.index('exp_boost_4.6')
WH={'who','whom','whose','which','what'}
DO={'do','did','does','would','can','will','could','should'}
BE={'was','were','is','are','be','being','been','am','got','gets','get'}
IGNORE={'also','have','has','had','does','did','do','first','last','before','after','originally','previously','initially'}
class Columns:
    def __init__(self):
        self.rows=dict(FIELD['entries'])
        self.withdrawn=None
    def active(self,t):
        return self.rows.get(t,-1)
    def withdraw(self,name):
        require(self.withdrawn is None)
        k=FIELD['names'].index(name)
        self.withdrawn={w:g for w,g in self.rows.items() if g==k}
        require(self.withdrawn)
        for w in self.withdrawn:del self.rows[w]
    def restore(self):
        require(self.withdrawn is not None)
        self.rows.update(self.withdrawn)
        self.withdrawn=None
        require(self.rows==FIELD['entries'])

def parse(q,field):
    w=[t.group().lower() for t in TOK.finditer(q)]
    if not w or w[0] not in WH|{'by'}:return
    if w[0]=='by' and w[1:2]!=['whom']:return
    if any(t in ('no','not','never','except') or t.endswith("n't") for t in w):return
    ix=[i for i,t in enumerate(w) if t in FIELD["entries"]]
    if len(ix)!=1 or field.active(w[ix[0]])<0:return
    i=ix[0]
    pre=w[:i]
    anchors={root(s) for j,s in enumerate(w) if i!=j and useful(s) and s not in IGNORE}
    if not anchors:return
    # 0 asks for actor, 1 for patient. Use the presence and placement of an explicit nominal.
    if w[0]=='by':role=0
    elif set(pre)&BE:
        if 'by' not in w[i+1:]:return
        role=int(any(useful(t) and t not in IGNORE for t in w[w.index('by',i+1)+1:]))
    else:
        aux=[j for j in range(i) if w[j] in DO]
        role=int(bool(aux) and any(useful(t) and t not in IGNORE for t in pre[aux[-1]+1:]))
    return w[i],field.active(w[i]),role,anchors

def side_weight(d,k):
    if k=='direct':return 1.
    if k=='exp':return math.exp(-.20*d)
    return PULSE[0,d]/PULSE[0,0]

class Relation(Matched):
    def add(self,query,field):
        verb,col,role,anchors=query
        where=np.zeros((6,len(self.span)))
        n=len(self.w)
        used=0
        for i,token in enumerate(self.l):
            if field.active(token)!=col:continue
            s=self.s[i]
            local=[k for k in range(max(0,i-4),min(n,i+5)) if self.s[k]==s]
            if any(self.l[k] in ('no','not','never','except') or self.l[k].endswith("n't") for k in local):continue
            by=next((k for k in local if i<k and self.l[k]=='by'),None)
            passive=by is not None and any(k<i and self.l[k] in BE for k in local)
            right=by if passive else i
            north=FIELD['role_to_side'][int(passive)][role]
            known=[k for k in range(max(0,i-FIELD['max_anchor']),min(n,i+FIELD['max_anchor']+1))
                    if self.s[k]==s and self.r[k] in anchors and (k<i or k>right)]
            if not known:continue
            used+=1
            for j,((a,b),tags) in enumerate(self.parts):
                if self.s[a]!=s or not (b<=i or a>right):continue
                side=int(a>right)
                d=a-1-right if side else i-b
                if d>=FIELD['max_span']:continue
                # Never take the known argument itself or a repeated predicate.
                if any(self.r[k] in anchors or field.active(self.l[k])==col for k in range(a,b)):continue
                other=any((k>right)!=bool(side) for k in known)
                for slot,kernel in enumerate(('flow','flow','flow','direct','flow','exp')):
                    if slot==1 and side==north:continue
                    if slot>1 and side!=north:continue
                    if slot==2 and verb!=token:continue
                    if slot>=1 and not other:continue
                    v=FIELD['gain'][0]*side_weight(d,kernel)+FIELD['gain'][1]*(other or slot==0)
                    where[slot,j]=max(where[slot,j],v)
        return where,used
    def predict(self,q,field):
        kind,scores=self.scores(q)
        if scores is None:
            return kind,-1,0,[(-1,-1)]*len(ROUTES)
        base,exp=scores[PARENT],scores[EXP]
        pick=lambda t:self.span[int(np.argmax(t))]
        x,y=pick(base),pick(exp)
        r=parse(q,field)
        if not r:
            return kind,-1,0,[x,y,x,x,x,x,x,y,y,x]
        z,n=self.add(r,field)
        # Withdraw the event and restore the exact dictionary after measuring the changed query.
        field.withdraw(FIELD['names'][r[1]])
        try:
            require(parse(q,field) is None)
            back=pick(base)
        finally:field.restore()
        require(parse(q,field)==r)
        return kind,r[1],n,[x,y,*(pick(base+v) for v in z[:5]),pick(exp+z[4]),pick(exp+z[5]),back]
def examples():
    field=Columns()
    n=0
    records=[]
    for verb,stem in [('defeated','defeat'),('appointed','appoint'),('invited','invite')]:
        for text in (f'Alba {verb} Miro. Miro {verb} Dara.',
                     f'Miro was {verb} by Alba. Dara was {verb} by Miro.'):
            obj=Relation(text)
            cases=[(f'Who {verb} Miro?','Alba'),(f'Who did Miro {stem}?','Dara'),
                   (f'Who was Miro {verb} by?','Alba'),(f'Who was {verb} by Miro?','Dara')]
            for q,answer in cases:
                kind,e,m,out=obj.predict(q,field)
                got=[text[a:b] for a,b in out]
                records.append(dict(verb=verb,passive='was' in text,q=q,expected=answer,output=got))
                require(got[0]==got[-1])
                if got[6]==answer:n+=1
    return dict(n=len(records),correct=n,rows=records)
if __name__=='__main__':
    r=examples()
    print(r['correct'],r['n'])
    for v in r['rows'][:8]:print(v['q'],v['output'])
