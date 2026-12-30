"""Label-dependent diagnostics after prediction, and a controlled ablation of new anchor names."""
from bridge import *
import front,tempfile
from types import SimpleNamespace

def candidates(corpus,deps,d,primary):
    from graph import Dictionary,manual
    small=Dictionary(list(manual()))
    convert={i:d.ids[k] for k,i in small.ids.items()}
    restricted=SimpleNamespace(locate=lambda q:[(j,h,convert[a]) for j,h,a in small.locate(q)])
    questions=read(corpus/'questions.json')
    need(sig(questions)==primary['front']['inputs'])
    full={k:[] for k in front.MODES}
    control=[]
    possible=[]
    with tempfile.TemporaryDirectory(dir=HERE) as td:
        op=front.Native(deps,Path(td))
        kernels=read(FP/'NATIVE.json')['temporal']
        reader=front.Programs(d,op,kernels)
        thin=front.Programs(restricted,op,kernels)
        for text in questions:
            _,routes,n=reader.parse(text)
            for name in full:full[name].append(routes.get(name,NULL))
            _,other,_=thin.parse(text)
            control.append(other.get('field',NULL))
            anchors={a for j,h,a in d.locate(front.words(text))}
            available={C.query(a,*(r for _,r,_ in trail)) for a,group in reader.by_anchor.items() for trail in group}
            need(len(available)==n)
            possible.append((anchors,available))
        need(op.calls['edge']==0)
    need(sig(full)==primary['locks']['modes'])
    return control,possible,full['field']

def coverage(graph,truth,names,eligible,full,control,k,summary):
    arcs=defaultdict(list)
    for (a,r),v in graph.items():
        if len(v)==1:arcs[a].append((r,v[0]))
    by_name=defaultdict(set)
    for a,s in names.items():by_name[s].add(a)
    any_path=defaultdict(set)
    typed=defaultdict(set)
    def walk(path,kind,good):
        if len(path)==5:return
        for r,y in arcs.get(path[-1],()):
            if y in path:continue
            src,dst=front.SIG[r]
            ok=good and (kind is None or kind in src)
            if len(path)>=2:
                any_path[path[0]].add(y)
                if ok:typed[path[0]].add(y)
            walk(path+(y,),dst,ok)
    for a in list(arcs):walk((a,),None,True)
    counts=Counter()
    diff=Counter()
    def vote(y,goal):return 'silent' if not y else 'right' if y in goal else 'wrong'
    for (anchors,pool),refs,q,old in zip(eligible,truth,full,control,strict=True):
        goal=set().union(*(by_name.get(s,set()) for s in refs[k]))
        y=reference(graph,q)[1]
        z=reference(graph,old)[1]
        diff[vote(z,goal)+'->'+vote(y,goal)]+=1
        if not goal:continue
        counts['name']+=1
        if not anchors:continue
        counts['anchor']+=1
        if not any(goal & any_path[a] for a in anchors):continue
        counts['reachable']+=1
        if not any(goal & typed[a] for a in anchors):continue
        counts['typed']+=1
        if not any(reference(graph,p)[1] in goal for p in pool):continue
        counts['candidate']+=1
        if y in goal:counts['selected']+=1
    need(counts['selected']==summary['right'])
    narrow={s:sum(v for key,v in diff.items() if key.startswith(s+'-')) for s in ('right','silent','wrong')}
    return dict(upper=dict(counts),limited_anchor=narrow,to_full_anchor=dict(diff))
def main(corpus,deps):
    locked()
    primary=read(HERE/'RESULTS.json')
    need(primary['locks']['program']==sig(freeze()))
    d,p,u=cut(corpus)
    control,eligible,full=candidates(corpus,deps,d,primary)
    sys.path[:0]=[str(HERE),str(FP)]
    from score import labels
    groups,truth,names=labels(corpus,d)
    out={'source':sha(Path(__file__).read_bytes()),'primary':sig(primary),'n':len(truth),
         'limited_routes':len(control)-control.count(NULL),'full_routes':len(full)-full.count(NULL)}
    for name,t in [('parent',p),('edited',{**p,**u}),('request_only',u)]:
        out[name]={}
        for i,task in enumerate(('old','new')):
            out[name][task]=coverage(t,truth,names,eligible,full,control,i,primary['metrics'][name]['numeric']['field'][task])
    target=HERE/'LIMITS.json'
    if target.exists():need(read(target)==out)
    else:put(target,out)
    print(sha(target.read_bytes()),flush=True)
if __name__=='__main__':
    need(len(sys.argv)==3)
    main(*(Path(x).resolve() for x in sys.argv[1:]))
