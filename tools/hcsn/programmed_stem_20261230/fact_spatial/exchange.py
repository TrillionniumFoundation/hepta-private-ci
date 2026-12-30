"""Constructive impossibility and recovery through the original Journal."""
from pathlib import Path
import sys,json
from collections import Counter,defaultdict
from itertools import permutations
sys.path.insert(0,str(Path(__file__).resolve().parent))
from bridge import F,need
from routes import Graph,DIR,V,Domain
from two import fixed


def vector(e):
    i,d,j=e
    return j,i,*V[d]


def from_items(items):
    return [(i,V.index((x,y)),j) for _,(j,i,x,y) in items]


def read_route(journal):
    g=Graph.make(4,from_items(journal.items))
    try:return g.shortest(0,3)
    except Domain as exc:return str(exc)


def experiment():
    initial=[(0,1,1),(1,0,3),(3,3,2)]
    new=(0,0,2)
    j=F.Journal()
    for key,e in enumerate(initial):
        j.apply(j.stamp(),'add',str(key),vector(e))
    first=j.stamp()
    states=[]
    def save():
        states.append(dict(epoch=j.epoch,field=j.field.digest(),route=read_route(j),support=j.stamp()[1]))
    save()
    j.apply(first,'add','new',vector(new))
    save()
    stamp=j.stamp()
    j.apply(stamp,'withdraw','0')
    save()
    third=j.stamp()
    try:
        j.apply(first,'withdraw','new')
        raise AssertionError('stale acceptance')
    except ValueError:
        need(j.stamp()==third,'failed write changed state')
    j.apply(j.stamp(),'undo')
    save()
    need(j.stamp()[1:]==stamp[1:],'first undo')
    j.apply(j.stamp(),'undo')
    save()
    need(j.stamp()[1:]==first[1:],'second undo')
    need([v['route'] for v in states]==['e,n','multiple','n,e','multiple','e,n'],'route')
    need(len({v['field'] for v in states})==1 and len({v['support'] for v in states})==3,
         'inequivalent supports in same coordinate field')
    # Every connected spanning subgraph of the fixed 2 x 3 grid shares one coordinate
    # matrix. This stronger check uses exact lists, not the equality of their digests.
    points=[(i%3,i//3) for i in range(6)]
    edges=[(i,d,points.index((x+a,y+b))) for i,(x,y) in enumerate(points)
               for d,(a,b) in enumerate(V[:2]) if (x+a,y+b) in points]
    connected=same=0
    groups=defaultdict(Counter)
    fields=[]
    words=Counter()
    for mask in range(128):
        present=[e for i,e in enumerate(edges) if mask>>i&1]
        f=F.compile_field(vector(e) for e in present)
        if not all(f.r[0][:6]):continue
        connected+=1
        snap=[f.r,f.x,f.y,f.bad]
        if fields:
            need(fields==snap,'equality of reachable pairs and all offsets')
            same+=1
        else:fields=snap
        graph=Graph.make(6,present)
        for a,b in permutations(range(6),2):
            z=f.offset(b,a)
            need(z==(points[b][0]-points[a][0],points[b][1]-points[a][1]),'orientation')
            try:w=graph.shortest(a,b)
            except Domain as err:
                need(str(err)=='multiple','unexpected disconnection')
                words['tied']+=1
                continue
            try:
                outcome=fixed(6,present,a,b)
            except Domain:
                outcome=None
            size=len(w.split(','))
            words['steps_'+str(size)]+=1
            if size==2:need(outcome==w,'two-edge recovery')
            if outcome is not None:
                words['two_correct' if w==outcome else 'two_incorrect']+=1
            else:words['two_abstained']+=1
            groups[a,b][w]+=1
            words['unique']+=1
    cap=sum(max(c.values()) for c in groups.values())
    need(cap==400 and words['unique']==624 and connected==23,'grid cross-check')
    return dict(history=states,stale_rejected=True,connected=connected,
                equal_to_first=same,oracle=cap,rows=words)


if __name__=='__main__':
    report=experiment()
    with Path(sys.argv[1]).open('x') as f:
        f.write(json.dumps(report,indent=1,sort_keys=True)+'\n')
    print(report)
