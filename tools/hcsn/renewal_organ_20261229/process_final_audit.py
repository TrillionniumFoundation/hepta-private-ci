"""Check precommitted outcomes from test aggregates, without labels or predictions."""
from pathlib import Path
import json,hashlib,sys
def check(x):
    if not x:raise ValueError('inconsistent report')
def audit(source,folder):
    get=lambda p:json.loads(p.read_bytes())
    plan=get(source/'process_test_plan.json')
    first=get(source/'process_test_prediction.json')
    seal=source/'process_test_seal.json'
    score=get(folder/'propara_test_primary.json')
    other=get(folder/'propara_test_second.json')
    check(hashlib.sha256(seal.read_bytes()).hexdigest()==first['seal']==score['seal'])
    record=get(seal)
    check(first['capture']==record=={k:score[k]for k in ('program','outputs','input')})
    check(plan['program']==record['program'] and plan['input']==record['input'])
    check(set(plan['models'])==set(record['outputs'])==set(score['arms'])and len(plan['models'])==42)
    check(plan['comparisons']==first['comparisons'] and plan['triads']==first['triads'])
    check(len(set(plan['triads']))==7 and len(set(plan['comparisons']))==66 and set(plan['comparisons'])==set(score['comparisons']))
    check(all(first[k]==plan[k]for k in ('counts','vote','proposal','guard','banks','search')))
    check(all(first['files'][k]==plan['deps'][k]['sha256']for k in first['files']))
    check(first['checked']==first['post']==1483 and first['paragraphs']==50 and first['entities']==214)
    check(other['split']==score['split']=='test'and other['verified']and other['arms']==42 and other['measures']==17 and other['contrasts']==66)
    check(other['tag_and_event_tables']and other['paired_numerators']and other['raw_input_reconstruction'])
    ids=record['outputs']
    for a,b in [('policy','host'),('muted','short'),('online','short'),('guarded','directguard'),('live','directlive')]:
        check(ids[a]==ids[b])
    pairs=score['comparisons']
    N=0
    for name,metrics in pairs.items():
        a,b=name.split('/')
        check(len(metrics)==17)
        for k,item in metrics.items():
            v,w=[score['arms'][x]['scores'][k]for x in (a,b)]
            check(v['n']==w['n']==item['n'])
            check(v['correct']==item['gain']+item['both_correct'] and w['correct']==item['loss']+item['both_correct'])
            check(item['delta']==item['gain']-item['loss']==v['correct']-w['correct'])
            check(0<=item['both_correct']<=min(v['correct'],w['correct']))
            check(item['both_correct']+item['gain']+item['loss']<=item['n'])
            N+=1
    tests={}
    def compare(group,a,rivals,metrics='post',mode='up'):
        for r in rivals.split():
            key=a+'/'+r
            for k in metrics.split():
                p=pairs[key][k]
                ok=dict(up=p['delta']>0,hold=p['delta']>=0,retain=p['loss']==0)[mode]
                n=' '.join((key,k,mode))
                table=tests.setdefault(group,{})
                check(n not in table)
                table[n]=ok
    compare('previous','policy','seed short selfedit retrieval blend')
    compare('previous','policy','seed','named_location changed_event')
    compare('previous_retention','policy','seed',mode='retain')
    compare('self','selfedit','seed greedy')
    compare('self','selfedit','seed','named_location changed_event')
    compare('self_retention','selfedit','seed',mode='retain')
    compare('oldonline','online','short causal')
    compare('local','guarded','online bare causal')
    compare('local','guarded','online','named_location changed_event')
    compare('local_retention','guarded','online',mode='retain')
    compare('paragraph','live','initial policy short selfedit retrieval blend')
    compare('paragraph','live','policy','named_location changed_event')
    compare('paragraph_retention','live','policy seed',mode='retain')
    compare('prefix','causal_live','guarded short causal')
    compare('prefix_retention','causal_live','short',mode='retain')
    compare('donor','window','owner shuffle delayed local')
    compare('donor','window','owner','named_location')
    compare('donor','window','owner','terminal trajectory','hold')
    compare('coupling','live','isolated alternate relayed')
    compare('coupling','live','isolated','terminal trajectory','hold')
    allowed={k:all(v.values())for k,v in tests.items()}
    new='local local_retention paragraph paragraph_retention prefix prefix_retention donor coupling'.split()
    return dict(seal=first['seal'],pair_checks=N,checks=tests,passed=allowed,
        new_model_conditions=all(allowed[k]for k in new),unique_predictions=len(set(ids.values())),
        identity=True,code=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
if __name__=='__main__':print(json.dumps(audit(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
