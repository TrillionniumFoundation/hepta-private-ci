"""Frozen route accounting; labels isolated in endpoint_grade only."""
from pathlib import Path
from collections import Counter,defaultdict
import sys,json,hashlib
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from mq_visible import load,chk,sha,PINS,walk,rows_for
from mq_prefix import language,frontier,existential,observed_curve,action_key

def ambiguity(A,rows,d,u,E,scripts):
    # Original lexical names are used exclusively to inspect the locked parser.
    sys.path.insert(0,str(scripts))
    import mq_english
    names=defaultdict(set)
    for item in A:
        t=item['orig']
        for (x,p,y),(sub,_,obj) in zip(t['triples'],t['triples_labeled'],strict=True):
            names[x].add(sub);names[y].add(obj)
    parser=mq_english.Parser(names,d,d)
    counts=Counter();out={k:Counter() for k in ('base','wide')}
    def tied(q):
        tokens=mq_english.norm(q).split()
        eligible={}
        for i in range(len(tokens)):
            for j in range(i+1,min(len(tokens),i+parser.longest)+1):
                key=' '.join(tokens[i:j])
                for src in parser.alias.get(key,()):
                    if len(key)>eligible.get(src,(0,))[0]:eligible[src]=len(key),i,j
        if not eligible:return 'no_source',set()
        ranked=[]
        for src,(n,i,j) in eligible.items():
            if n!=max(x[0] for x in eligible.values()):continue
            line=' '+' '.join(tokens[:i]+['entity']+tokens[j:])+' '
            active={}
            for k,words in parser.lex.items():
                hits=[(w,line.index(' '+t+' ')) for t,w in words if ' '+t+' ' in line]
                if hits:
                    v=max(a for a,b in hits)
                    active[k]=v,min(b for a,b in hits if a==v)
            for path in parser.options(src):
                score=-5*(len(path)-2)+sum(active.get(p,(0,0))[0] for p in set(path))
                score-=8*(len(path)-len(set(path)))
                if path[-1] in active and active[path[-1]][1]<24:score+=4
                if path[-1]=='P495' and ' country ' in line:score+=1
                ranked.append((score,src,path))
        if not ranked:return 'no_path',set()
        top=max(x[0] for x in ranked)
        ids={(src,path) for w,src,path in ranked if w==top}
        chk(len(ids)>1,'expected ambiguous')
        return 'tie',ids
    ix=iter(r for r in rows if r.arm=='english')
    for i,c in enumerate(A[600:]):
        for question in c['questions']:
            row=next(ix)
            chk(i==row.world and parser.parse(question)==row.parsed,'frozen parser changed')
            if row.parsed:
                counts['unique']+=1;continue
            reason,tasks=tied(question);counts[reason]+=1
            if not tasks:continue
            counts['tied_hypotheses']+=len(tasks)
            for key,world in [('base',d),('wide',u)]:
                cand={walk(world,E[i],q)[0] for q in tasks}
                if None in cand:out[key]['unknown']+=1
                elif len(cand)>1:out[key]['distinct_known']+=1
                else:out[key]['same_known']+=1
                if len(cand-{None})>1:out[key]['any_known_conflict']+=1
    return dict(parser=dict(counts),tie_disposition={k:dict(v) for k,v in out.items()})

def public_shape(gaps):
    # Forget identifiers, task order and relation names. Retain only a histogram
    # of canonical weighted rooted trees to recheck the whole budget curve.
    nodes,ctx,ends=language(gaps)
    roots=[];children=defaultdict(list)
    for k,t in nodes:
        if t:children[k,t[:-1]].append((k,t))
        else:roots.append((k,t))
    def form(v):
        return ends[v],tuple(sorted(form(n) for n in children[v]))
    return sorted(Counter(form(r) for r in roots).items())

def public_blocks(gain):
    # The observed prerequisite graph happens to be a matching plus singletons.
    events=Counter(gain);assigned=set();hist=Counter()
    for pair,w in events.items():
        if len(pair)==1:continue
        chk(len(pair)==2 and not assigned.intersection(pair),'not a matching')
        assigned|=pair
        a,b=sorted(events[frozenset([v])] for v in pair)
        hist[a,b,w]+=1
    for edge,w in events.items():
        if len(edge)==1 and not assigned.intersection(edge):hist[(w,)]+=1
    return sorted(hist.items())

def family(d,E,rs,graph_name,occupied):
    bad=[];ex=Counter();classes=defaultdict(list)
    fixed=[];steps=0
    for row in rs:
        y,c,k,t=walk(d,E[row.world],row.parsed)
        chk(y==getattr(row,graph_name),'sealed route')
        if k is not None:
            bad.append((k,t,E[row.world]));ex[len(t)]+=1
            steps+=1+len(t)
            classes[k,t,action_key(E[row.world],t)].append(row.world)
        else:fixed.append((row.world,y))
    coeff=frontier(bad,available=(1<<48)-2-len(occupied))
    chk(coeff['curve_exact'],'context split unidentified')
    extra=existential(d,bad)
    chk(extra['existential_tight'],'structural minimum not certified')
    stats=dict(parsed=len(rs),fixed=len(fixed),gaps=len(bad),suffix_counts=dict(ex),
               remaining_per_occurrence=steps,contexts=len(classes),
               consistent_minimum=extra,worst=coeff,anonymous_forest=public_shape(bad))
    return stats,(fixed,classes)

def observed(rs,d,u,E):
    gain=[];required=set();earlier=Counter()
    for row in rs:
        e=E[row.world]
        y0,c0,k0,z0=walk(d,e,row.parsed)
        y1,c1,k1,z1=walk(u,e,row.parsed)
        chk(c1[:len(c0)]==c0 and (y0 is None or y0==y1),'prior extension')
        changed=frozenset(k for k in c1 if k not in d and k not in e)
        required|=changed
        if y0 is None and y1 is not None:
            chk(bool(changed),'no new action')
            gain.append(changed)
        elif y0 is None and k0!=k1:earlier['advanced_still_missing']+=1
    return dict(all_trace_support=len(required),newly_complete=len(gain),
                requirements_by_size=dict(Counter(map(len,gain))),steps=dict(earlier),
                subset_optimum=observed_curve(gain),anonymous_blocks=public_blocks(gain))

def permitted_outputs(d,rows,E,ids):
    # The registered three diagnostic policies: untouched, final-step only, full.
    # All three are evaluated without consulting endpoint labels.
    result=[]
    for row in rows:
        e=E[row.world];q=row.parsed
        before=walk(d,{},q)[0]
        after=walk(d,e,q)[0]
        x,word=q
        mid=walk(d,{},(x,word[:-1]))[0]
        last=walk(d,e,(mid,word[-1:]))[0] if mid is not None else None
        chk((before,last,after)==ids[row.arm][len(result)],'sealed policy')
        result.append((row.world,before,last,after))
    return result

def action_evidence(path):
    en=[];st=[]
    for line in path.read_bytes().splitlines():
        z=json.loads(line)
        st.append(tuple(x[0] for x in z['structured']))
        en.extend(tuple(v[0] for v in x['votes']) for x in z['english'] if x['parse'] is not None)
    return dict(english=en,structured=st)

def endpoint_grade(instances,labels):
    # Scoring only. No source IDs, actions, paths or thresholds are generated here.
    answer={}
    for name,((fixed,classes),actions) in instances.items():
        current=sum(labels[i]==x for i,x in fixed)
        hist=[Counter(labels[i] for i in ids) for ids in classes.values()]
        free=sum(max(v.values()) for v in hist)
        mixed=[v for v in hist if len(v)>1]
        gaps=sum(len(x) for x in classes.values())
        counts=Counter()
        for i,b,t,f in actions:
            y=labels[i]
            counts['parent']+=b==y
            counts['terminal']+=t==y
            counts['full']+=f==y
            counts['any_registered']+=y in (b,t,f)
        chk(counts['full']==current,'endpoints')
        answer[name]=dict(known_correct=current,known_wrong=len(fixed)-current,
                        missing=gaps,completion_upper=current+free,
                        forced_conflict_lower=gaps-free,mixed_classes=len(mixed),
                        mixed_rows=sum(sum(v.values()) for v in mixed),
                        three_actions=dict(counts))
    return answer

def main(base,wide,source1,source2,scripts):
    a,d,u,E,rows=load(base,wide,source1,source2,scripts)
    # The identifier universe excludes 0 and the all-ones sentinel.
    all_ids={x for x,p in u}|set(u.values())
    for e in E.values():all_ids.update(x for x,p in e);all_ids.update(e.values())
    chk(all(s.startswith('Q') and 0<int(s[1:])<(1<<48)-1 for s in all_ids),'48-bit')
    sinks=set(u.values())-{x for x,p in u}
    for e in E.values():sinks.difference_update(x for x,p in e)
    proof=dict(pins=PINS,parse=ambiguity(a,rows,d,u,E,scripts),keys=[len(d),len(u)],
               fresh_budget_base=(1<<48)-2-len(all_ids),known_sink_count=len(sinks))
    references={'old':action_evidence(source1/'predictions.jsonl'),'new':action_evidence(source2/'answers.jsonl')}
    instances={}
    for tag in ['english','structured','combined']:
        rs=rows_for(rows,tag) if tag!='combined' else [r for r in rows if r.parsed]
        proof[tag]=dict(expansion=observed(rs,d,u,E))
        for k,g in [('old',d),('new',u)]:
            x,partition=family(g,E,rs,k,all_ids)
            proof[tag][k]=x
            if tag!='combined':
                choices=permitted_outputs(g,rs,E,references[k])
                instances[tag+'/'+k]=partition,choices
    frozen=sha(json.dumps(proof,sort_keys=True,separators=(',',':')).encode())
    # The only use of the counterfactual gold record is its scalar final ID below,
    # after every graph, agenda, bound and decision has been computed.
    labels=tuple(c['orig']['new_triples'][-1][2] for c in a[600:])
    scores=endpoint_grade(instances,labels)
    return dict(before_grade_sha256=frozen,proof=proof,endpoint_scores=scores)

if __name__=='__main__':
    try:
        out=main(*map(Path,sys.argv[1:]))
    except Exception as exc:
        t=exc.__traceback__;loc=[]
        while t:
            loc.append((Path(t.tb_frame.f_code.co_filename).name,t.tb_lineno));t=t.tb_next
        print(json.dumps(dict(error=type(exc).__name__,locations=loc)),file=sys.stderr)
        raise SystemExit(2) from None
    print(json.dumps(out,separators=(',',':'),sort_keys=True))
