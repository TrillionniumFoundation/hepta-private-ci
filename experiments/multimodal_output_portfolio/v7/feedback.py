"""Censored online-choice replay: identical first allocation, compare when the second is made."""
if 'fit_ridge' not in globals():
    from portfolio import (read_pair,public_order,estimate,fit_ridge,visible,entropy,
                           select_rows,first,targets,reveal,configure,SEEDS,torch,
                           np,json,sys,Path,summarize,loss)


def rank(z,allowed,k):
    mat=z.masked_fill(~allowed,-torch.inf).reshape(-1,16)
    ids=mat.argsort(dim=1,descending=True,stable=True)[:,:k]
    chosen=torch.zeros_like(mat,dtype=torch.bool).scatter_(1,ids,True).flatten()
    assert not (chosen & ~allowed).any() and chosen.sum()==k*len(z)//16
    return chosen


def mid(root,key,ids):
    rows=select_rows(root,key)
    p=torch.tensor([rows[j][1]['clocks']['1.25']['law'] for j in ids])
    assert (p>=0).all() and (p.sum(1)-1).abs().max()<1e-8
    return p


def three(m,x,pm,pl,y):
    feat,im,early=x
    state,_=m.init(feat,early)
    t,*media=m.emit(state,im,early,0)
    vals=[]
    for p in (t,m.emit(state,im,pm,1)[0],m.emit(state,im,pl,1)[0]):
        vals.append(loss((p,*media),y))
    return torch.stack(vals,dim=1)


def after(f,e,m):
    return torch.column_stack((visible(f,e),visible(f,m)[:,:4],
                               (m*e).sum(1),(m-e).abs().sum(1)))


def train_gains(root,folder,model):
    x=first(root,folder,'fit')
    pm=mid(root,'fit',range(96))
    pl=reveal(root,'fit',range(96))[3]
    z=three(model,x,pm,pl,targets(root,'fit'))[:,:,0]
    g=z[:,1]-z[:,2]
    return (fit_ridge(visible(x[0],x[2]),g),fit_ridge(after(x[0],x[2],pm),g))


def plan(f,e,read,pre,post):
    all_rows=torch.ones(len(e),dtype=torch.bool)
    initial=1-e.max(1).values
    buy=rank(initial,all_rows,8)
    rows=buy.nonzero().flatten()
    initial_plans={'pre_max':rank(initial,buy,4),'pre_entropy':rank(entropy(e),buy,4),
                   'pre_ridge':rank(estimate(pre,visible(f,e)),buy,4)}
    pm=read(rows)
    def choose(z):
        out=torch.zeros(len(f))
        out[rows]=z
        return rank(out,buy,4)
    dynamic={'post_max':choose(1-pm.max(1).values),'post_entropy':choose(entropy(pm)),
             'post_ridge':choose(estimate(post,after(f[rows],e[rows],pm)))}
    assert all(((p<=buy).all() and p.sum()*4==buy.sum()*2==len(f))
               for p in (*initial_plans.values(),*dynamic.values()))
    return buy,dict(**initial_plans,**dynamic)


def compare(root,folder,key,pair):
    model=pair[0]
    regs=train_gains(root,folder,model)
    x=first(root,folder,key)
    who=np.array([r['speaker'] for r,c in select_rows(root,key)])
    n=len(who)
    # Blocks respect speaker boundaries only to keep within-speaker comparisons
    # paired. Scores and order depend only on information available at 1 second.
    order=[]
    for speaker in sorted(set(who)):
        ids=torch.tensor(np.where(who==speaker)[0])
        assert len(ids)%16==0
        order.extend(ids[public_order(x[0][ids],True)].tolist())
    o=torch.tensor(order)
    buy,plans=plan(x[0][o],x[2][o],lambda idx:mid(root,key,o[idx].tolist()),*regs)
    # Complete potential outcomes are accessed for scoring only.
    z=three(model,x,mid(root,key,range(n)),reveal(root,key,range(n))[3],targets(root,key))[o]
    w=who[order]
    data={}
    for k,p in plans.items():
        score=z[torch.arange(n),buy.long()+p.long()]
        data[k]=dict(summary=summarize(score),changed_from_max=int((p&~plans['pre_max']).sum()),
                     moments=[round(score[w==s,0].mean().item(),10) for s in sorted(set(w))])
    assert len({tuple(v['summary'][2:]) for v in data.values()})==1
    # Same total duration purchased. Different numbers of ASR calls.
    direct=rank(1-x[2][o].max(1).values,torch.ones(n,dtype=torch.bool),6)
    data['direct_duration_only']=summarize(z[torch.arange(n),2*direct.long()])
    return data


@torch.no_grad()
def feedback(root,folder):
    configure()
    output={}
    for seed in SEEDS:
        pair=read_pair(root,folder,seed)
        output[seed]={k:compare(root,folder,k,pair) for k in ('evaluation','external','replica')}
    print(json.dumps(output,separators=(',',':')))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    feedback(*map(Path,sys.argv[1:]))
