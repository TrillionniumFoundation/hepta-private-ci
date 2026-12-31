"""Offline analysis of fixed, independently rolled-out SQA training predictions.
No learned policy or examples are emitted.
"""
from collections import Counter,defaultdict
from pathlib import Path
import hashlib,itertools,json,sys

HASHES=[
 '79ac61326e8dfecbf8127e2b29e40f847f0d110245f369bd3873c6b900df50c2',
 'ff4c5d32025e337c4d5e4b34b4594082a73eed8a7038f807a8c14acdd0844c28',
 'b5af053383f648af99b6ba5194eedd4fcca514e5ae41c9c8bdfb36f3881c6fcc',
 '650853a853472114838d4c3eb182a10d503e86e898868a5724b342f50c9b479e']
def need(x):
    if not x:raise ValueError('audit')
def load(p,h):
    b=Path(p).read_bytes()
    need(hashlib.sha256(b).hexdigest()==h)
    return [json.loads(x)for x in b.split(b'\n')[:-1]]
def curve(items):
    # Knapsack of diagnostic-only group-level upper bounds. Zero-cost groups count once.
    states={0:0}
    for win,loss,_ in items:
        for k,v in list(states.items()):
            states[k+loss]=max(states.get(k+loss,0),v+win)
    top=0;out=[]
    for k in range(sum(x[1]for x in items)+1):
        top=max(top,states.get(k,0));out.append(top)
    return out
def tests():
    n=0
    for t in range(7):
        for a in itertools.product(((0,0,1),(1,2,0),(2,1,0),(3,0,0)),repeat=t):
            costs=curve(a)
            best=[0]*len(costs)
            for z in itertools.product((0,1),repeat=t):
                loss=sum(w[1]*x for w,x in zip(a,z));win=sum(w[0]*x for w,x in zip(a,z))
                best[loss]=max(win,best[loss])
            need(list(itertools.accumulate(best,max))==costs);n+=1
    return n
def relation(a,b):
    return '=' if a==b else '<'if a<b else '>'if a>b else '&'if a&b else '!'
def signatures(p,y,table):
    a,b=({r for r,c in x}for x in (p,y))
    l,r=({c for z,c in x}for x in (p,y))
    empty=(bool(p),bool(y));count=(len(p),len(y))
    role=(empty,relation(a,b),relation(l,r))
    text=tuple(tuple(sorted(table[i+1][j]for i,j in x))for x in (p,y))
    return dict(constant=0,nonempty=empty,row_column=role,counts=count,
                counts_and_role=(role,count),coord=(p,y),display=text)
class Audit:
    def __init__(self):
        self.a=defaultdict(lambda:defaultdict(lambda:[0,0,0]))
    def add(self,info,initial,child):
        need(not(initial and child))
        for k,x in info.items():
            self.a[k][x][0 if child else 1 if initial else 2]+=1
    def result(self):
        out={}
        for k,d in self.a.items():
            groups=list(d.values());values=curve(groups)
            out[k]=dict(groups=len(d),mixed_groups=sum(x>0 and y>0 for x,y,z in groups),
                changes_in_mixed_groups=sum(x+y+z for x,y,z in groups if x and y),
                full_gain_min_loss=values.index(values[-1]),gains_by_loss_budget=values)
        return out
def run(files):
    need(len(files)==4)
    inputs,key,base,new=(load(p,h)for p,h in zip(files,HASHES))
    need(len(inputs)==len(key)==len(base)==len(new)==4257)
    def encode(a):
        return frozenset((r,c)for r,c in a)
    d=Audit();t=Audit();c=Counter()
    for (table,q),ref,parent,child in zip(inputs,key,base,new):
        need(len(q)==len(ref)==len(parent)==len(child))
        ia=ib=both=True
        same=True;loss=False;gain=False
        info=defaultdict(list)
        for raw,y,z in zip(ref,parent,child):
            truth,p,h=map(encode,(raw,y,z))
            A=p==truth;B=h==truth
            ia&=A;ib&=B;both&=A or B
            c.update(turns=1,turn_a=A,turn_b=B,turn_union=A or B)
            if p!=h:
                k=signatures(p,h,table)
                t.add(k,A,B)
                same=False;loss|=A;gain|=B
                c['turn_changed']+=1
                for j,v in k.items():info[j].append(v)
        c.update(dialogues=1,dialog_a=ia,dialog_b=ib,dialog_union=ia or ib,
                 possible_by_turn=both,mixed_only=both and not (ia or ib),
                 any_changed=not same,any_loss=loss,any_gain=gain,
                 whole_new_with_turn_loss=ib and loss,
                 whole_gain_under_no_turn_loss=ib and not ia and not loss)
        if not same:
            ds={j:tuple(v) for j,v in info.items()}
            ds['constant']=0
            d.add(ds,ia,ib)
    need(c['turns']==12276 and c['turn_changed']==501 and c['any_changed']==390)
    need(c['turn_a']==5033 and c['turn_b']==5167 and c['turn_union']==5194)
    need(c['dialog_union']==664)
    return dict(counters=dict(c),turn=t.result(),whole_by_sequence=d.result(),
                exhaustive_synthetic=tests(),scope='training only, post hoc, two independent fixed arms')
if __name__=='__main__':print(json.dumps(run(sys.argv[1:]),sort_keys=True,separators=(',',':')))
