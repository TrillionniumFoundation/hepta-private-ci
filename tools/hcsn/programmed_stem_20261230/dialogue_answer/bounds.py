"""Answer-aware upper bounds. For analysis only. Never imported from the model."""
from score import *
def language(words_by_turn):
    """Index every normalized n-gram from at most six adjacent surface words."""
    bank=defaultdict(set)
    broad=defaultdict(list)
    for i,doc in enumerate(words_by_turn):
        seq=tuple(x.lower() for x in doc)
        full=norm(' '.join(seq))
        for a,t in enumerate(full):broad[t].append((full,a))
        for a in range(len(doc)):
            key=()
            for x in seq[a:a+6]:
                if x not in ('the','a','an'):key+=x,
                if key:bank[key].add(i)
    def longer(phrase):
        return any(doc[start:start+len(phrase)]==phrase for doc,start in broad[phrase[0]])
    return bank,longer

def pieces(target,bank,scope=None):
    # Fragments may be reordered or reused. Infinite cost encoded by n+4.
    n=len(target)
    dp=[0]+[n+4]*n
    for end in range(1,n+1):
        for start in range(max(0,end-6),end):
            addr=bank.get(target[start:end])
            if addr and (scope is None or addr&scope):
                dp[end]=min(dp[end],dp[start]+1)
    return dp[-1]
def bounds(src,out,original):
    data,h=load(src)
    raw=json.loads(out.read_bytes())
    first=json.loads(original.read_bytes())
    check(h==raw['input']==first['input'] and first['predictions']==raw['predictions']==digest(encode(raw['batches'])))
    check(raw['profile']==first['profile']==lock())
    results=defaultdict(Counter)
    for j,(e,batch) in enumerate(zip(data,raw['batches'],strict=True)):
        c=e['conversation']
        m=Matrix(*visible(c))
        check(m.signature==batch['weight_id'])
        bank,longer=language(m.tokens)
        names=set().union(*(norm(n) for n in m.names))
        stamps=set().union(*(norm(t) for k,t in c.items() if k.endswith('_date_time')))
        for q,row in zip(e['qa'],batch['rows'],strict=True):
            cat=q['category']
            if cat==5:continue
            gold=norm(q['answer'])
            check(len(gold)>0)
            order,i,a,b,y=row[ARMS.index('field')]
            chosen=gold in bank and i in bank[gold]
            exact=norm(' '.join(m.tokens[i][a:b]))==gold
            single=gold in bank
            anylen=longer(gold)
            n=pieces(gold,bank)
            k=pieces(gold,bank,set(order))
            missing={t for t in gold if (t,) not in bank}
            check((n==1)==single and (n>len(gold))==bool(missing) and (anylen or not single))
            check(not exact or chosen)
            score=Counter(total=1,one6=single,one_no_limit=anylen,two6=(n<=2),three6=(n<=3),
                any_parts=int(not missing),head5=(k==1),head5_two=(k<=2),head5_any=(k<=len(gold)),
                all_vocabulary_names=int(not (missing-names)),
                all_vocabulary_stamps=int(not (missing-names-stamps)),missing_numeric=int(any(t.isdigit() for t in missing)),
                chosen=chosen,forced=exact,correct=(exact and y),long_gold=int(len(gold)>6))
            for sub in ('all','type.'+str(cat),'chat.'+str(j)):results[sub].update(score)
    for key,c in results.items():
        r=first['groups'][key]['field']
        for a,b in [('total','positive'),('one6','any_extractable'),('head5','top5_extractable'),('chosen','chosen_extractable'),('forced','forced'),('correct','correct')]:
            check(c[a]==r[b])
        check(c['total']>=c['all_vocabulary_stamps']>=c['all_vocabulary_names']>=c['any_parts']>=c['three6']>=c['two6']>=c['one6']>=c['head5']>=c['chosen']>=c['forced']>=c['correct'])
        check(c['one6']<=c['one_no_limit']<=c['any_parts'])
    return dict(profile=lock(),predictions=raw['predictions'],program=digest(Path(__file__).read_bytes()),groups=dict(results))
if __name__=='__main__':
    print(json.dumps(bounds(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
