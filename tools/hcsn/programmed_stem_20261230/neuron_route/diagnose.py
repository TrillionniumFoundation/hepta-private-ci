"""Post hoc ceilings, only available after the full prediction and scoring run."""
from bridge import *
import proof,front,tempfile

def replay_candidates(corpus,deps,results):
    d=lexicon()
    questions=read(corpus/'questions.json')
    need(sig(questions)==results['front']['inputs'])
    plans={k:[] for k in front.MODES}
    possible=[]
    with tempfile.TemporaryDirectory(dir=HERE) as scratch:
        op=front.Native(deps,Path(scratch))
        parser=front.Programs(d,op,read(FP/'NATIVE.json')['temporal'])
        for q in questions:
            why,r,n=parser.parse(q)
            for k in front.MODES:plans[k].append(r.get(k,front.NULL))
            anchors={a for _,_,a in d.locate(front.words(q))}
            candidates=set()
            for a,trails in parser.by_anchor.items():
                for trail in trails:
                    candidates.add(C.query(a,*(t[1] for t in trail)))
            need(len(candidates)==n)
            possible.append((anchors,candidates))
        need(op.calls['edge']==0)
    need(sig(plans)==results['front']['paths'])
    return possible,plans['field']

def stage(t,gold,names,possible,plans,current):
    vocab=set(names.values())
    ids=defaultdict(set)
    for a,label in names.items():ids[label].add(a)
    all_paths=defaultdict(set)
    typed=defaultdict(set)
    for q in C.every(t):
        a,n,*rs=q
        if n<2:continue
        _,y,_=C.reference(t,q)
        if y:
            all_paths[a].add(y)
            if tuple(rs[:n]) in front.TYPES:typed[a].add(y)
    def one(k):
        losses=Counter()
        reach=Counter()
        for (anchors,candidates),q,refs in zip(possible,plans,gold,strict=True):
            goal=set().union(*(ids[w] for w in refs[k]&vocab))
            if not goal:
                losses['name_absent']+=1
                continue
            reach['name']+=1
            if not anchors:
                losses['no_anchor']+=1
                continue
            reach['anchor']+=1
            if not any(goal & all_paths[a] for a in anchors):
                losses['no_simple_path_2_4']+=1
                continue
            reach['reachable']+=1
            if not any(goal & typed[a] for a in anchors):
                losses['type_excluded']+=1
                continue
            reach['type_compatible']+=1
            if not any(C.reference(t,p)[1] in goal for p in candidates):
                losses['cue_or_capacity']+=1
                continue
            reach['candidate_exists']+=1
            target=C.reference(t,q)[1]
            if target in goal:reach['selected']+=1
            elif q==front.NULL:losses['tie_or_low_score']+=1
            else:losses['chosen_other']+=1
        need(sum(losses.values())+reach['selected']==len(gold))
        need(reach['selected']==current['old' if k==0 else 'new']['right'])
        return dict(upper_bounds=dict(reach),first_block=dict(losses))
    return dict(old=one(0),new=one(1))

def run(corpus,deps):
    locked()
    results=read(HERE/'RESULTS.json')
    need(results['locks']['program']==sig(freeze()))
    need(all(results['locks'][k]==v for k,v in read(HERE/'FIRST.json')['sealed'].items()))
    possible,plans=replay_candidates(corpus,deps,results)
    sys.path[:0]=[str(HERE),str(FP)]
    from score import labels
    _,gold,names=labels(corpus)
    t=proof.table()
    new=proof.overlay(corpus,t)[0]
    output={'source':sha(Path(__file__).read_bytes()),'sealed_results':sig(results),'questions':len(gold)}
    for key,model in (('parent',t),('edited',new)):
        output[key]=stage(model,gold,names,possible,plans,results['metrics'][key]['numeric']['field'])
    target=HERE/'LIMITS.json'
    if target.exists():need(output==read(target))
    else:put(target,output)
    print(json.dumps(output,sort_keys=True))

if __name__=='__main__':
    need(len(sys.argv)==3)
    run(*(Path(k).resolve() for k in sys.argv[1:]))
