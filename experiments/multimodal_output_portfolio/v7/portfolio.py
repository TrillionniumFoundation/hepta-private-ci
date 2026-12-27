"""Two physical observation times, exact purchase quota and 16 four-head update masks."""
import hashlib
if 'configure' not in globals():
    from prefix_train import (first,reveal,targets,select_rows,configure,SEEDS,
                              torch, np, Path, json, sys, loss, summarize, digest)
    from split_control import load_fixed, route, top


def entropy(p):
    return (-p*p.clamp_min(1e-30).log()).sum(1)


def visible(f,e):
    a=e.topk(2,1).values
    vid=f[:,1796:].reshape(-1,4,768)
    return torch.column_stack((entropy(e), a, (e*e).sum(1),
                               f[:,4:1028].mean(1),f[:,4:1028].std(1),
                               (vid[:,2]-vid[:,1]).abs().mean(1),
                               (vid[:,1]-vid[:,0]).abs().mean(1)))


def updated(h,o,p):
    vals=[h,entropy(o[0]),entropy(p[0]),(o[0]*p[0]).sum(1)]
    for a,b in zip(o,p,strict=True):
        vals.append((a-b).square().flatten(1).mean(1).sqrt())
    return torch.column_stack(vals)


def fit_ridge(x,y):
    # Fixed penalty, unpenalized intercept. Matrix of conditional moment gains.
    m=x.mean(0)
    std=x.std(0).clamp_min(.0001)
    z=(x-m)/std
    b=y.mean(0)
    return (m,std,b,torch.linalg.solve(z.T@z+32*torch.eye(x.shape[1]),z.T@(y-b)))


def estimate(params,x):
    m,std,b,w=params
    return (x-m)/std@w+b


def all_masks(a,b,y):
    return torch.stack([loss(tuple((b if mask&(1<<i) else a)[i] for i in range(4)),y)
                        for mask in range(16)],dim=1)


def read_pair(root,folder,seed):
    load=lambda f,k: json.loads((f/k).read_bytes())
    a=load_fixed(folder/'train',load(folder/'train','results.json'),seed)
    b=load_fixed(folder.parent,load(folder.parent,'results.json'),seed)
    pt=folder/'train'/f'policy-{seed}.pt'
    assert digest(pt)==load(folder/'train','results.json')['training'][f'{seed}-fixed']['policy_sha']
    return a,b,torch.load(pt,map_location='cpu',weights_only=True)


def proposal(m,x):
    f,im,e,*late=x
    s,_=m.init(f,e)
    return m.emit(s,im,late[0] if late else e,len(late))


def fit_portfolio(root,folder,pair):
    x=first(root,folder,'fit')
    a=proposal(pair[0],x)
    b=proposal(pair[1],reveal(root,'fit',range(96)))
    v=all_masks(a,b,targets(root,'fit'))[:,:,0]
    g=v[:,[0]]-v
    h=visible(x[0],x[2])
    post=fit_ridge(updated(h,a,b),g)
    # Request gain from switching all heads, chosen before seeing the next signal.
    pre=fit_ridge(h,g[:,15])
    return pre,post


def public_order(x,shuffle):
    if not shuffle:
        return torch.arange(len(x))
    keys=[hashlib.sha256(row.numpy().tobytes()).digest() for row in x]
    assert len(set(keys))==len(keys)
    return torch.tensor(sorted(range(len(x)),key=keys.__getitem__))


def purchases(x,pair,pre,shuffle):
    f,_,e=x
    idx=public_order(f,shuffle)
    h=visible(f,e)
    probs=route(pair[0],pair[2],f[idx],e[idx])
    orders={'entropy':entropy(e)[idx], 'learned':probs,
            'uncertain':1-e[idx].max(1).values,'margin':h[idx,2]-h[idx,1],
            'gain':estimate(pre,h)[idx]}
    out={k:top(s) for k,s in orders.items()}
    out['soft']=probs
    out['uniform']=torch.full_like(probs,.5)
    for w in out.values():
        assert (w.view(-1,32).sum(1)-16).abs().max()<1e-9
    return {k:w[idx.argsort()] for k,w in out.items()}


def late_masks(h,a,b,post):
    pred=estimate(post,updated(h,a,b))
    assert pred[:,0].abs().max()<1e-12
    return pred.argmax(1)


def evaluate_portfolio(root,folder,key,pair,reg):
    x=first(root,folder,key)
    n=len(x[0])
    a=proposal(pair[0],x)
    policies=[purchases(x,pair,reg[0],shuffle) for shuffle in (False,True)]
    # All potential outcomes are evaluated offline after both schedules are fixed.
    # Mask prediction uses only row-local inputs. The live path loads selected rows only.
    b=proposal(pair[1],reveal(root,key,range(n)))
    h=visible(x[0],x[2])
    masks=late_masks(h,a,b,reg[1])
    v=all_masks(a,b,targets(root,key))
    base=v[:,0]
    method={'text':v[:,1],'all':v[:,15],'choose':v[torch.arange(n),masks]}
    people=[r['speaker'] for r,c in select_rows(root,key)]
    answers={}
    for order,pol in zip(('packet','hash'),policies,strict=True):
        rows={}
        for k,w in pol.items():
            rows[k]={}
            for l,z in method.items():
                r=base+w[:,None]*(z-base)
                rows[k][l]=summarize(r)
        d=(pol['gain']-pol['entropy'])*(method['all'][:,0]-base[:,0])
        rows['gain_minus_entropy_moment_by_speaker_all']=[
            round(d[np.array(people)==p].mean().item(),9) for p in sorted(set(people))]
        rows['purchased_mask_counts']={k:torch.bincount(masks[w.bool()],minlength=16).tolist()
                               for k,w in pol.items() if k not in ('soft','uniform')}
        answers[order]=rows
    answers['no_purchase']=summarize(base)
    answers['unlimited_all']=summarize(v[:,15])
    return answers


@torch.no_grad()
def study_portfolio(root,folder):
    configure()
    report={'fields':['loss','paired_probability','audio','image','video','difference'],
            'cohorts':{key:{} for key in ('evaluation','external','replica')}}
    selected=set()
    for key in ('fit',*report['cohorts']):
        ppl={r['speaker'] for r,c in select_rows(root,key)}
        assert not selected.intersection(ppl)
        selected.update(ppl)
    for seed in SEEDS:
        pair=read_pair(root,folder,seed)
        reg=fit_portfolio(root,folder,pair)
        for key,obj in report['cohorts'].items():
            obj[seed]=evaluate_portfolio(root,folder,key,pair,reg)
    print(json.dumps(report,separators=(',',':')))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit("assertions required")
    study_portfolio(*map(Path,sys.argv[1:]))
