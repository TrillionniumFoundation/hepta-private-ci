"""Independent post hoc scoring from the frozen indices. No source passages are exported."""
from predict import *
def norm(s):
    return tuple(t for t in words(str(s)) if t not in {'a','an','the'})
def f1(a,b):
    return 2*sum((Counter(a)&Counter(b)).values())/max(1,len(a)+len(b))
def assess(src,r):
    data,h=load(src)
    check(r['profile']==lock() and r['input']==h and r['blob']==BLOB and r['arms']==ARMS)
    check(digest(encode(r['batches']))==r['predictions'])
    groups=defaultdict(lambda:{name:Counter() for name in ARMS})
    pairs={name:Counter() for name in ARMS}
    diagnostics=Counter()
    quality=[]
    for t,(episode,block) in enumerate(zip(data,r['batches'],strict=True)):
        c=episode['conversation']
        m=Matrix(*visible(c))
        check(m.signature==block['weight_id'])
        ids=[]
        for i in sorted(int(k.split('_')[1]) for k in c if re.fullmatch(r'session_[0-9]+',k)):
            ids.extend(v['dia_id'] for v in c['session_'+str(i)])
        check(len(ids)==m.n)
        idx=set(ids)
        diagnostics.update(turns=m.n,duplicate_id=m.n-len(idx),events=m.slots,addresses=len(m.addr))
        spans=defaultdict(set)
        for i,z in enumerate(m.tokens):
            for a in range(len(z)):
                for b in range(a+1,min(len(z)+1,a+7)):
                    phrase=norm(' '.join(z[a:b]))
                    if phrase:spans[phrase].add(i)
        for q,outputs in zip(episode['qa'],block['rows'],strict=True):
            cat=int(q['category'])
            check(cat in range(1,6))
            neg=cat==5
            ref=norm(q.get('answer','')) if not neg else ()
            evidence=set(q.get('evidence',[]))
            places=spans.get(ref,set())
            diagnostics.update(positive=int(not neg),negative=int(neg),positive_empty=int(not neg and not ref),
                extractable=int(bool(places)),missing_evidence=int(not neg and not evidence),
                unresolved=int(not neg and bool(evidence-idx)))
            score={}
            for name,(order,i,a,b,yes) in zip(ARMS,outputs,strict=True):
                check(i in order and len(order)==len(set(order))==min(5,m.n) and all(type(x)==int and 0<=x<m.n for x in order))
                check(0<=a<=b<=len(m.tokens[i]) and b-a<=6 and yes in (0,1))
                got=norm(' '.join(m.tokens[i][a:b]))
                match=bool(got) and not neg and got==ref
                enough=bool(evidence) and evidence.issubset(ids[z] for z in order)
                good=int(match and yes)
                row=Counter(n=1,positive=int(not neg),negative=int(neg),admit=yes,correct=good,
                    wrong=yes-good,negative_admitted=int(neg and yes),utility=5*good-4*yes)
                if not neg:
                    row.update(forced=int(match),forced_f1=f1(got,ref),select_f1=yes*f1(got,ref),
                        coverage=int(enough),has_evidence=int(bool(evidence)),
                        evidence_exact=int(enough and good),exact_no_coverage=int(good and not enough),
                        top1_extractable=int(order[0] in places),top5_extractable=int(bool(set(order)&places)),
                        any_extractable=int(bool(places)),chosen_extractable=int(i in places))
                    check(not match or i in places)
                score[name]=row
                for key in ('all','type.'+str(cat),'chat.'+str(t)):groups[key][name].update(row)
            u=score['field']
            for name,v in score.items():
                pairs[name].update(gain=int(u['correct']>v['correct']),loss=int(v['correct']>u['correct']),
                    extra_neg=int(u['negative_admitted']>v['negative_admitted']),
                    extra_wrong=int(u['wrong']>v['wrong']),removed_wrong=int(u['wrong']<v['wrong']))
        quality.append({k:v for k,v in block.items() if k!='rows'})
    for items in groups.values():
        for z in items.values():
            check(z['admit']==z['wrong']+z['correct'])
            check(z['utility']==z['correct']-4*z['wrong'])
            if z['positive']:
                check(z['correct']<=z['forced']<=z['chosen_extractable']<=z['top5_extractable']<=z['any_extractable'])
                for key in ('forced_f1','select_f1'):z[key]=round(z[key]/z['positive'],8)
    overall=groups['all']
    main=overall['field']
    for name,v in pairs.items():check(main['correct']-overall[name]['correct']==v['gain']-v['loss'])
    passed=main['utility']>0 and all(main['correct']>overall[x]['correct'] and
              main['utility']>overall[x]['utility'] and pairs[x]['extra_neg']==0 for x in ('bm25','author','static','unit','exp'))
    return {**{k:v for k,v in r.items() if k!='batches'},'groups':dict(groups),'pairs':pairs,
            'observed':quality,'diagnostics':diagnostics,'pass':passed,'stop_utility':0}
if __name__=='__main__':
    src,result=map(Path,sys.argv[1:])
    print(json.dumps(assess(src,json.loads(result.read_bytes())),sort_keys=True,indent=1))
