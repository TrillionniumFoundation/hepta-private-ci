"""Re-validate all final 12-bit masks and both point-label constructors; no optimization."""
from complete import prepare,replay
from subsets import load
from verify import read,witness
from core import json


def verify():
    report=read('complete')
    with load() as lib:
        pool,facts,prior=prepare(lib)
    assert pool.choices==report['targets']
    counts={}
    for kind,row in report['search'].items():
        replay(pool,facts,prior,row,kind)
        history=row['history']
        n=sum(e['count'] for e in history)
        assert n==4096
        counts[kind]=dict(assignments=n,proofs=len(history),extremal=row['front'])
    constructors=0
    for task in report['winners']:
        mask=task['mask']
        assert pool.labels(mask)==task['ids']
        for label in ('direct','gradient'):
            entry=task[label]
            if entry['proved']:
                witness('ball',entry,pool.population,pool.rows,facts,pool.trees,task['ids'])
                constructors+=1
    return dict(certificates=counts,constructors=constructors)


if __name__=='__main__':
    print(json.dumps(verify(),sort_keys=True))
