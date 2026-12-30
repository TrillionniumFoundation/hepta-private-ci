"""Uniform finite-roster abstention frontier, no example data."""
from collections import Counter
from pathlib import Path
import json,sys


def frontier(aliases,graphs):
    observed=aliases['raw']['ambiguous_profile']
    if observed!=aliases['trimmed']['ambiguous_profile']:
        raise ValueError('changed pooling')
    total=graphs['total']['whole']['nonempty']
    loss=sum(row['cells']*row['minimum_errors'] for row in observed)
    max_reject=sum(row['cells']*row['size'] for row in observed)
    DP=[0]*(max_reject+1)
    prompts=worst=0
    for row in observed:
        c,k,e=(row[s] for s in ('cells','size','minimum_errors'))
        if k-e!=1:raise ValueError('distinct outcomes required')
        # Balanced binary tree, uniform leaves. Last level initially unfilled.
        depth=(k-1).bit_length()
        worst=max(depth,worst)
        prompts+=c*(k*depth-((1<<depth)-k))
        for _ in range(c):
            for b in range(len(DP)-1,k-1,-1):
                DP[b]=max(DP[b],DP[b-k]+e)
    for b,value in enumerate(DP):
        if value!=max(2*j+min(555,(b-3*j)//2) for j in range(1+min(3,b//3))):
            raise ValueError('closed form')
    if loss!=aliases['raw']['forced_output_errors'] or DP[-1]!=loss:raise ValueError('counts')
    return dict(nonempty_total=total,reject_for_zero_error=max_reject,zero_error_kept=total-max_reject,
                worst_per_query_bits=worst,disambiguation_binary_total=prompts,
                budgets_verified=len(DP),loss_at_budget={
                    b:loss-DP[b] for b in (0,1,2,3,5,6,9,100,500,1000,max_reject)})


if __name__=='__main__':
    print(json.dumps(frontier(*[json.loads(Path(p).read_text()) for p in sys.argv[1:]]),indent=2,sort_keys=True))
