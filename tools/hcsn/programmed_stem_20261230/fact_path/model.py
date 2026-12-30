"""Read globally pooled edited weights, without any answer or original chain."""
from graph import *
from native import Native,temporal
from functools import lru_cache
from itertools import product
CUES=defaultdict(list)
for rel,primary,alternate in lines('cues.txt'):
    for field,strength in [(primary,3),(alternate,1)]:
        for expr in field.split(','):
            if expr:
                w=words(expr)
                CUES[rnum(rel)].append((w,min(4,strength+int(len(w)>1))))
MODES=('field','fast','theta','flat','order','position','single','one','anypath')
class Reader:
    def __init__(self,lex,cell,kernels):
        self.cell=cell
        self.lex=lex
        self.kernels=kernels
        self.cache={}
        self.ref=reference_index(cell.extract())
    def lookup(self,a):
        if a not in self.cache:
            z=self.cell.paths(a)
            assert sorted(z)==sorted(reference(self.ref,a))
            self.cache[a]=z
        return self.cache[a]
    def query(self,label,modes):
        q=words(label)
        anchors=self.lex.locate(q)
        scores={k:{} for k in modes}
        paths=set()
        if not 1<=len(q)<=180:return {},0,0
        # Token offsets are evidence, entity text must not satisfy its own relation.
        @lru_cache(None)
        def spikes(j,h,r):
            best={}
            for cue,weight in CUES[r]:
                for i in range(len(q)+1-len(cue)):
                    if i<h and i+len(cue)>j:continue
                    if q[i:i+len(cue)]==cue:best[i]=max(best.get(i,0),weight)
            return [(-1,0),*sorted(best.items())]
        for j,h,a in anchors:
            for trail in self.lookup(a):
                paths.add(trail)
                length=len(trail)
                cells=[spikes(j,h,r) for _,r,_ in trail]
                if not any(len(group)>1 for group in cells):continue
                for selected in product(*cells):
                    used=[i for i,w in selected if w]
                    if not used or len(used)!=len(set(used)):continue
                    missing=length-len(used)
                    # Typical English order alternates between "X's Y" and "Y of X".
                    # The unlabelled relation path carries no question-specific hints.
                    reverse=sum(v>u for i,u in enumerate(used) for v in used[i+1:])
                    start=3072+60*min(h-j,6)-86*length-139*missing
                    base=start-48*reverse
                    # Prefer a first/outer relation near the question head, and inner
                    # relations near the anchor. No dependence on edit age or frequency.
                    for m in modes:
                        if m=='one' and length!=1:continue
                        if m not in ('one','anypath') and length<2:continue
                        if m=='single' and missing:continue
                        if m=='order' and reverse:continue
                        v=base
                        for pos,(i,w) in enumerate(selected):
                            if w==0:continue
                            dest=(2 if length==1 else round(2+(max(j,4)-2)*(1-pos/(length-1))))
                            dist=min(abs(i-dest),64)
                            if m=='flat':heat=0
                            elif m=='position':heat=max(0,1024-112*dist)
                            else:heat=self.kernels[m if m in ('theta','fast') else 'both'][dist]
                            penalty=0 if pos+1<length else 8*min(i,20)
                            old=v
                            if m=='field':
                                v=self.cell.op.match(v,w,heat,penalty)
                                assert v==old+96*w+(heat>>3)-penalty
                            else:v+=96*w+(heat>>3)-penalty
                        # The final relation must be explicitly cued in the main arms.
                        if not selected[-1][1]:continue
                        if v<=3072:continue
                        t=trail[-1][2]
                        if v>scores[m].get(t,(-1,))[0]:scores[m][t]=(v,trail)
        def best(x):
            if not x:return None
            top=max(y[0] for y in x.values())
            matching=[(v,trail) for v,(s,trail) in x.items() if s==top]
            if len(matching)!=1:return None
            v,t=matching[0]
            return (self.lex.labels[v],t)
        return {k:best(v) for k,v in scores.items()},len(anchors),len(paths)
