"""Order checks and deliberate counterfactuals, using no extra teacher calls."""
from evaluate import *
import copy

def changes(raw):
    # Try to reuse a final model or the next cohort in a prefix.
    q=copy.deepcopy(raw)
    q['arrival'][1]['prior']['model']=raw['full']['model']
    yield 'final_model_in_prefix',q
    q=copy.deepcopy(raw)
    q['arrival'][2]['prior']=raw['arrival'][3]['prior']
    yield 'future_snapshot',q
    q=copy.deepcopy(raw)
    q['arrival'][4]['prior']['terminals'][0][1]+=1
    yield 'future_label',q
    q=copy.deepcopy(raw)
    q['arrival'][1]['tasks'][0]=raw['arrival'][0]['tasks'][0]
    yield 'task_replayed_as_new',q
    q=copy.deepcopy(raw)
    p=q['arrival'][8]['prior']['pred'][0]
    q['arrival'][8]['prior']['pred'][0]=str(1-int(p[0]))+p[1:]
    yield 'replaced_prediction',q
    q=copy.deepcopy(raw)
    q['audit']['sources'][2]['cut']['model']=raw['full']['model']
    yield 'withdrawal_not_reflected',q
    q=copy.deepcopy(raw)
    q['schema']='f'*64
    yield 'wrong_vocabulary',q

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    parser=argparse.ArgumentParser()
    parser.add_argument('--repo',required=True,type=Path)
    a=parser.parse_args()
    _,x,xt,batches,shards=dataset(a.repo)
    rejected={}
    for mode in ('all','won'):
        raw=read(mode)
        verify(raw,x,xt,batches,shards)
        rejected[mode]=[]
        for name,edit in changes(raw):
            try:verify(edit,x,xt,batches,shards)
            except AssertionError:rejected[mode].append(name)
            else:raise RuntimeError('incorrect acceptance of '+name)
    print(json.dumps(rejected,sort_keys=True,indent=2))
