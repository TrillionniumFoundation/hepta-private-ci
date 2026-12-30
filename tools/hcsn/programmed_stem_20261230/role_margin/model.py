"""Classify existing legal role contributions before applying independently writable gains."""
from pathlib import Path
import sys,tempfile
from editor import Q,Profile
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'role_growth'))
import grow as g
from roles import BE,FIELD,side_weight,np

CHANNELS=('matched','negative','other_clause','other_participant')
CUT={'.',',','?','!',':',';','and','but','while','then'}
def neg(x):return x in ('no','not','never','except') or x.endswith("n't")


class Frame:
    def __init__(self,text,question,view):
        obj=g.Relation(text)
        self.obj=obj
        self.empty=True
        self.query=g.parse(question,view)
        _,s=obj.scores(question)
        self.profile=None
        if s is None:return
        self.empty=False
        base=s[g.PARENT]
        n=len(obj.span)
        self.profile=Profile(tuple(map(float,base)),(0.,)*n,(0,)*n)
        self.index=-1
        self.channel_events=[]
        if self.query is None:return
        self.index=self.query[1]
        self._build(view,base)
    def _build(self,view,base):
        obj=self.obj
        verb,col,role,anchors=self.query
        truth,used=obj.add(self.query,view)
        z=np.zeros(len(base))
        ch=[0]*len(base)
        n=len(obj.w)
        fired=0
        for i,token in enumerate(obj.l):
            if view.active(token)!=col:continue
            sentence=obj.s[i]
            local=[k for k in range(max(0,i-4),min(n,i+5)) if obj.s[k]==sentence]
            if any(neg(obj.l[k]) for k in local):continue
            by=next((k for k in local if i<k and obj.l[k]=='by'),None)
            passive=by is not None and any(k<i and obj.l[k] in BE for k in local)
            right=by if passive else i
            side=FIELD['role_to_side'][int(passive)][role]
            known=[k for k in range(max(0,i-12),min(n,i+13))
                if obj.s[k]==sentence and obj.r[k] in anchors and (k<i or k>right)]
            if not known:continue
            fired+=1
            opposite=[k for k in known if (k>right)!=bool(side)]
            if not opposite:continue
            lo=next((k+1 for k in range(i-1,-1,-1) if obj.s[k]!=sentence or obj.l[k] in CUT),0)
            hi=next((k for k in range(i+1,n) if obj.s[k]!=sentence or obj.l[k] in CUT),n)
            left=next((k for k in range(i-1,lo-1,-1) if obj.w[k][0].isupper()),None)
            east=next((k for k in range(right+1,hi) if obj.w[k][0].isupper()),None)
            answer,anchor=(east,left) if side else (left,east)
            for j,((a,b),_) in enumerate(obj.parts):
                if obj.s[a]!=sentence or not (b<=i or a>right) or int(a>right)!=side:continue
                d=a-1-right if side else i-b
                if d>=8 or any(obj.r[k] in anchors or view.active(obj.l[k])==col for k in range(a,b)):
                    continue
                if any(neg(obj.l[k]) for k in range(lo,i)):channel=1
                elif a<lo or b>hi or not any(lo<=k<hi for k in opposite):channel=2
                elif anchor not in opposite or answer is None or not a<=answer<b:channel=3
                else:channel=0
                v=FIELD['gain'][0]*side_weight(d,'flow')+FIELD['gain'][1]
                self.channel_events.append((j,i,d,channel))
                if v>z[j]:z[j]=v;ch[j]=channel
        assert fired==used and np.array_equal(truth[4],z)
        self.profile=Profile(tuple(map(float,base)),tuple(map(float,z)),tuple(ch))
    def select(self,scores):
        if self.empty:return (-1,-1)
        return self.obj.span[max(range(len(scores)),key=scores.__getitem__)]
    def answer(self,gains,mode='float'):
        if self.empty:return (-1,-1)
        return self.obj.span[self.profile.winner(gains,mode)]
    def rule(self,strict=False):
        if self.empty:return (-1,-1)
        allow={j for j,i,d,c in self.channel_events if c==0}
        if strict:
            values={self.obj.doc[slice(*self.obj.span[j])] for j in allow}
            if len(values)!=1:return (-1,-1)
            return self.obj.span[max(allow,key=lambda j:(self.profile.base[j],-j))]
        return self.select([v+4.*int(j in allow) for j,v in enumerate(self.profile.base)])
    def target(self,value):
        ids=[i for i,p in enumerate(self.obj.span) if self.obj.doc[slice(*p)]==value]
        if len(ids)!=1:raise ValueError('target must have exactly one existing address')
        return ids[0]
    def title(self,p):
        return None if p==(-1,-1) else self.obj.doc[slice(*p)]


def generations(key):
    # Two supporting source panels followed by a fresh, unrelated panel.
    blocks=[[f'Faye was {key} by Kira.'],[f'Nile was {key} by June.'],['Blue.']]
    return g.grow(blocks,backend='hia')[0]
