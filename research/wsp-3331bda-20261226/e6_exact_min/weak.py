"""Previous terminal and submission-only witnesses verified by exact intervals."""
from fixed import finite_scores
from proof_read import M,base_data,prediction,altered,DIGITS
from source import *


def restricted(key,item,mode):
    p,t,c,*_=sample(key)
    states,actions,labels=check(p,t)
    terminal=np.array([k in labels for k in states])[c.index]
    only_zero=terminal&(np.abs(c.competition[:,:3]).sum(1)==0)
    subset={'sign':only_zero,'submit':terminal,'except_repair3':c.index!=3}[mode]
    case=c._replace(index=c.index[subset],competition=c.competition[subset])
    ids=[i*86+j for i,j in item['hidden']]
    delta=solve_hidden(case,ids,item['delta'])[0]
    words,moves,cost=altered(delta)
    assert cost<=RAD**2
    actor,proof=joint_read(delta)
    assert proof==item['direct']['receipt'] and len(ids)==sum(i>=196 for i in moves)
    W=array(words[:196].reshape(4,49))
    Hnew=array(words[196:].reshape(48,86))
    bounds=[]
    grids=[17,18,24,36]
    min_scores={k:1<<k for k in grids}
    scores=[]
    for i,(x,old,mask,a,state) in enumerate(base_data(key)[2]):
        if (a<4 and mode in ('sign','submit'))or(i==3 and mode=='except_repair3'):
            continue
        pre=[sum(q*r for q,r in zip(x,w,strict=True))for w in Hnew]
        bins=prediction(pre,W)
        q=actor.predict(p,state)['q']
        competitors=[0] if mode=='sign' else [j for j,v in enumerate(mask) if v and j!=a]
        scores.append(q[a]-max(q[j]for j in competitors))
        bounds.append(bins[a][0]-max(bins[j][1]for j in competitors))
        for k in grids:
            finite=finite_scores(bins,k)
            min_scores[k]=min(min_scores[k],finite[a]-max(finite[j]for j in competitors))
    assert min(scores)>=float(M) and min(bounds)>=M
    assert present(p,actor)!=t
    return dict(hidden=len(ids),constrained=len(bounds),rational_min_times_1e15=floor(min(bounds)*DIGITS),
                finite_min=min_scores,cpu_min=min(scores),full_tree=False,archive=proof['archive'])


def main():
    prior=json.loads((OLD/'localize.json').read_bytes())
    results={}
    for key in ('627','10'):
        results[key]={m:restricted(key,prior[key][m],m) for m in ('sign','submit','except_repair3')}
    return dict(results=results,source={f:digest(HERE/f)for f in (
                'fixed.py','weak.py','proof_read.py','../e6_minimum/localize.json')})


if __name__=='__main__':
    print(json.dumps(main(),indent=2,sort_keys=True))
