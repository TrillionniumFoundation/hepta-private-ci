"""Score frozen prediction bytes, never pass evaluation labels back into the code."""
from pathlib import Path
from collections import Counter,defaultdict
import sys,json,hashlib
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from replay import construct,WORLDS
from scene import raw,pack,plain,h,marked
from questions import TESTS,fetch
def targets(folder,k):
    b=raw(folder,k)
    if k.endswith('.txt'):
        for line in b.decode().splitlines():
            q,y=line.split('\t')
            yield q,set(y.split('|')),None
    else:
        for item in json.loads(b):
            if 'gold_orig' in item:yield item['question'],set(item['gold_swap']),set(item['gold_orig'])
            else:yield item['question'],set(),set(item['gold'])
def untouched(parent,child,t):
    root,_,plan=t[:3]
    active={root}
    for r in plan:
        later=set()
        for x in active:
            a=parent.edge.get((x,r),())
            b=child.edge.get((x,r),())
            if a!=b:return False
            later.update(a)
        active=later-{root}
    return True
def assess(folder,data):
    pin=json.loads((D/'PREDICTIONS.json').read_bytes())
    with data.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==pin['log']
    assert h(pack(sum(fetch(folder),[])))==pin['input']
    graphs,state=construct(folder)
    assert all(pin[k]==v for k,v in state.items())
    dev={plain(s.split('\t')[0]) for i in (1,2,3) for s in raw(folder,f'{i}_dev.txt').decode().splitlines()}
    local=defaultdict(Counter)
    all_by={}
    n=0
    global_classes=defaultdict(Counter)
    with data.open('rb') as f:
        for j,k in enumerate(TESTS):
            d=Counter()
            stats=[Counter(),Counter()]
            groups=defaultdict(Counter)
            distinct=set()
            w=max(0,j-2)
            for q,y,previous in targets(folder,k):
                row=json.loads(f.readline())
                n+=1
                text=plain(q)
                tag=tuple(sorted(y))
                seen=(text,tag) in distinct
                distinct.add((text,tag))
                groups[text][tag]+=1
                if j<3:global_classes[text][tag]+=1
                d.update(count=1,has_marker=int(marked(q)!=None),in_dev=int(text in dev),
                         empty_target=int(not y),target_labels=len(y))
                for i,z in enumerate(stats):
                    a=row[w][i]
                    b=row[0][i]
                    p=set(a[3])
                    old=set(b[3])
                    good=p==y
                    z.update(exact=int(good),hit=int(bool(p&y)),empty=int(not p),extra=int(bool(p-y)),
                        missing=int(bool(y-p)),strict_superset=int(p>y),strict_subset=int(p<y),
                        program=int(bool(a[2])),located=int(a[0]!=None),labels=len(p),
                        true_labels=len(p&y),direct=int(good),reset=int(set(a[4])==y),rotated=int(set(a[5])==y),
                        step_one=int(set(a[6])==y),no_overlap_exact=int(good and text not in dev),
                        unique_pair_exact=int(good and not seen),parent_exact=int(old==y),
                        gained=int(old!=y and good),lost=int(old==y and not good),changed=int(old!=p),
                        parent_empty=int(not old),went_silent=int(old and not p or False))
                    if previous is not None:
                        z.update(old_consistent=int(old==previous),only_new=int(old==previous and previous!=y and good),
                            still_old=int(p==previous),overlap_old=int(bool(p&previous)),disjoint=int(not previous&y))
                    if j<3:
                        for c in (1,2,3):
                            u=row[c][i]
                            t=local[WORLDS[c]+('_marked' if i else '_plain')]
                            same=u[:3]==b[:3]
                            stable=same and untouched(graphs[0],graphs[c],b)
                            if stable:assert u[3]==b[3]
                            t.update(total=1,changed_observation=int(not same),touched=int(same and not stable),
                                protected=int(stable),no_read=int(stable and not b[2]),changed=int(u[3]!=b[3]),
                                changed_on_stable=int(stable and u[3]!=b[3]))
            d.update(unique_text=len(groups),unique_pair=len(distinct),
                     conflicting=sum(len(v)>1 for v in groups.values()),
                     majority_upper=sum(max(v.values()) for v in groups.values()))
            all_by[k]=dict(dataset=d,plain=stats[0],marked=stats[1])
        assert not f.read(1) and n==pin['count']
    summary=dict(rows=sum(sum(v.values()) for v in global_classes.values()),texts=len(global_classes),
              inconsistent=sum(len(v)>1 for v in global_classes.values()),
              upper=sum(max(v.values()) for v in global_classes.values()))
    print(json.dumps(dict(stream=pin['log'],classes=summary,results=all_by,locality=local),sort_keys=True,indent=1))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    assess(*map(Path,sys.argv[1:]))
