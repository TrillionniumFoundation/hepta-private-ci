"""Post-prediction scoring. No question labels or feedback go back to the reader."""
from predict import *
from collections import Counter,defaultdict
def score(path,b):
    k=b['dataset']
    check(b['source']==FILES[k][1] and b['arms']==list(ARMS) and b['profile']==lock())
    check(identity(b['rows'])==b['decisions'])
    rows=b['rows']
    groups=defaultdict(lambda:{s:Counter() for s in ARMS})
    comparisons={a:Counter() for a in ARMS}
    stats=Counter()
    ids=set()
    for z,arms in zip(stream(k,path),rows,strict=True):
        check(z['question_id'] not in ids)
        ids.add(z['question_id'])
        pool=z['haystack_session_ids']
        check(len(pool)==len(z['haystack_sessions']))
        gold=set(z['answer_session_ids'])
        negative=z['question_id'].endswith('_abs')
        stats.update(total=1,negative=int(negative),positive=int(not negative),repeated_candidate_ids=int(len(set(pool))!=len(pool)),
           absent_positive=int(not negative and (not gold or not gold.issubset(pool))),
           one_source=int(not negative and len(gold)==1),several_sources=int(not negative and len(gold)>1))
        scores={}
        for name,(order,admit) in zip(ARMS,arms,strict=True):
            check(len(order)==min(10,len(pool))==len(set(order)) and all(type(i)==int and 0<=i<len(pool) for i in order))
            check(admit in (0,1))
            c=Counter(n=1,admitted=admit,positive=int(not negative),negative=int(negative),negative_accepted=int(negative and admit))
            if not negative:
                for t in (1,5,10):
                    got=gold.intersection(pool[i] for i in order[:t])
                    c['all'+str(t)]+=int(bool(gold) and gold==got)
                    c['any'+str(t)]+=int(bool(got))
                    c['recall'+str(t)]+=len(got)/max(len(gold),1)
            c['correct']=int(admit and c['all5'])
            c['wrong']=admit-c['correct']
            c['utility']=c['correct']-4*c['wrong']
            scores[name]=c
            for group in ('overall','negative' if negative else 'pos.'+z['question_type']):groups[group][name].update(c)
        m=scores['field']
        for name,c in scores.items():
            comparisons[name].update(gain5=int(m['all5']>c['all5']),loss5=int(m['all5']<c['all5']),
                new_negative=int(m['negative_accepted']>c['negative_accepted']),
                added_correct=int(m['correct']>c['correct']),lost_correct=int(m['correct']<c['correct']),
                added_wrong=int(m['wrong']>c['wrong']),lost_wrong=int(m['wrong']<c['wrong']))
    for group,items in groups.items():
        for c in items.values():
            check(c['correct']+c['wrong']==c['admitted'] and c['utility']==c['correct']-4*c['wrong'])
            if c['positive']:
                for t in (1,5,10):
                    f='recall'+str(t)
                    c[f]=round(c[f]/c['positive'],9)
    overall=groups['overall']
    for name,c in comparisons.items():
        check(c['gain5']-c['loss5']==overall['field']['all5']-overall[name]['all5'])
    m=overall['field']
    passed=m['utility']>0 and all(m['all5']>overall[a]['all5'] and m['utility']>overall[a]['utility']
                and comparisons[a]['new_negative']==0 for a in ('bm25','static'))
    return {**{k:v for k,v in b.items() if k!='rows'},'stats':stats,'groups':dict(groups),
            'pairs':comparisons,'joint':passed}
if __name__=='__main__':
    path,rows=sys.argv[1:]
    b=json.loads(Path(rows).read_bytes())
    print(json.dumps(score(Path(path),b),sort_keys=True,indent=1))
