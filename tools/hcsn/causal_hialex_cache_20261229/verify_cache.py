"""Validate original corpus.build arrays, including role order and target probabilities."""
import hashlib,json,math,sys
from pathlib import Path
import numpy as np
from bounds import HERE,SOURCE,EXPERTS,need,FADING,check_ledger
from local import ROLES
from editor import METHODS,score


def consume(roles,p):
    n=len(p)
    need(p.shape==(n,320,2,9) and p.dtype==np.float64 and roles.shape==(n,320)
         and roles.dtype==np.uint8 and np.all(roles<len(ROLES)) and
         np.isfinite(p).all() and np.all((0<p)&(p<=1)),'valid cache')
    matrix=np.zeros((len(ROLES),2,9))
    min_weight=0.
    max_span=0.
    min_term=np.ones((2,9))
    for r,ly in zip(roles.ravel(),np.log(p).reshape((-1,2,9)),strict=True):
        # Use previous evidence only. r came from the currently visible prefix.
        row=matrix[r]
        shifted=row-row.max(1,keepdims=True)
        max_span=max(max_span,float(-shifted.min()))
        coef=np.exp(shifted)
        min_term=np.minimum(min_term,coef/coef.sum(1,keepdims=True))
        matrix[r]=FADING*row+ly
        min_weight=min(min_weight,float(matrix[r].min()))
    return min_weight,max_span,min_term


def verify(temp,ledger):
    check_ledger(SOURCE,SOURCE/'SHA256SUMS')
    original=json.loads((SOURCE/'RESULTS.json').read_bytes())['groups']
    expected=[(g,f) for g in ('development','HeptaBao','HeptaKernel') for f in original[g]['files']]
    need(len(expected)==len(ledger['files'])==51 and not temp.is_symlink(),'file count')
    need({f.name for f in temp.iterdir()}=={f'{i:02}.npz' for i in range(51)},'exact cache inventory')
    minimum=0.
    span=0.
    coef=np.ones((2,9))
    difference=0.
    for i,((group,record),receipt) in enumerate(zip(expected,ledger['files'],strict=True)):
        target=temp/f'{i:02}.npz'
        need(not target.is_symlink() and target.is_file(),'regular cache')
        with np.load(target,allow_pickle=False) as block:
            need(set(block.files)=={'roles','p','blob','group'} and len(block.files)==4,'keys')
            need(str(block['blob'])==record['blob']==receipt['blob'] and
                 str(block['group'])==group==receipt['group'] and receipt['index']==i,'identity')
            r=block['roles']
            p=block['p']
        need(len(p)==receipt['windows']==record['pilot_windows']+record['test_windows'],'windows')
        need(hashlib.sha256(r.tobytes()).hexdigest()==receipt['roles'] and
             hashlib.sha256(p.astype('<f8').tobytes()).hexdigest()==receipt['likelihood'],'evidence order')
        low,gap,small=consume(r,p)
        minimum=min(minimum,low)
        span=max(span,gap)
        coef=np.minimum(coef,small)
        loss,_=score(r,p)
        difference=max(difference,float(np.max(abs(loss.mean((0,1))-record['whole']))))
    need(minimum>-2344.17 and difference<1e-11,'replay')
    return dict(n_files=len(expected),n_bytes=sum(f.stat().st_size for f in temp.iterdir()),
                total_updates_each_path=ledger['samples'],max_prior_result_difference=difference,
                lowest_written_log_evidence=minimum,largest_pre_prediction_log_span=span,
                minimum_attention_by_expert={n:dict(physical=coef[0,j],authored=coef[1,j])
                                               for j,n in enumerate(EXPERTS)})


if __name__=='__main__':
    expected=json.loads((HERE/'BOUNDS.json').read_bytes())
    print(json.dumps(verify(Path(sys.argv[1]),expected),indent=2,allow_nan=False,sort_keys=True))
