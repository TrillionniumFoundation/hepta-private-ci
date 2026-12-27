"""Control-only training on frozen four-head models. Uses precomputed prefix posteriors."""
if 'Process' not in globals():
    from joint import (Budget, Process, cases, loss, summarize, SEEDS, GAMMA,
                       digest, nn, torch, F, json, np, Path, sys)

N = 32


def scores(model,x,y):
    with torch.no_grad():
        feat,im,e,l = x
        s,_ = model.init(feat,e)
        pred0 = model.emit(s,im,e,0)
        pred1 = model.emit(s,im,l,1)
        a = loss(pred0,y)
        full = loss(pred1,y)
        locked = loss((pred1[0],*pred0[1:]),y)
        assert torch.equal(a[:,2:],locked[:,2:])
        return a,full,locked


def signal(model,feat,early):
    with torch.no_grad():
        p = early
        u = p.topk(2,1).values
        c = model.init(feat,p)[0][0]
        # No access to future signal, reference or row index.
        return torch.cat((u,-(p*p.clamp_min(1.e-30).log()).sum(1,True),c),1)


def learn(model,x,y):
    a,_,b = scores(model,x,y)
    h = signal(model,x[0],x[2])
    center = h.mean(0)
    scale = h.std(0).clamp_min(.1)
    H = (h-center)/scale
    theta = torch.zeros(h.shape[1],requires_grad=True)
    opt=torch.optim.Adam([theta],lr=.03)
    for _ in range(160):
        opt.zero_grad()
        w=Budget.apply(6*torch.tanh(H@theta/6))
        f=(a[:,0]+w*(b[:,0]-a[:,0])).mean().log()/GAMMA+.003*theta.square().sum()
        f.backward()
        opt.step()
    return dict(center=center,scale=scale,theta=theta.detach())


def route(model, params, feat, early):
    H=(signal(model,feat,early)-params['center'])/params['scale']
    return Budget.apply(6*torch.tanh(H@params['theta']/6))


def top(v):
    out=torch.zeros_like(v.view(-1,N))
    out.scatter_(1,v.view(-1,N).topk(N//2,1).indices,1.)
    return out.flatten()


def evaluate(m,params,x,y,speakers):
    a,b,c=scores(m,x,y)
    w=route(m,params,x[0],x[2])
    entropy=-(x[2]*x[2].clamp_min(1.e-30).log()).sum(1)
    half=torch.full_like(w,.5)
    def mix(v,late=c):
        z=a+v[:,None]*(late-a)
        return summarize(z)
    pred=a+w[:,None]*(c-a)
    base=.5*(a+c)
    e=a+top(entropy)[:,None]*(c-a)
    ceiling=top(a[:,0]-c[:,0])
    return dict(fixed_full=mix(half,b),policy_full=mix(w,b),fixed_locked=mix(half),
                policy_locked=summarize(pred),entropy_locked=summarize(e),
                permuted_locked=mix(w.view(-1,N).roll(16,1).flatten()),
                perfect_information_locked=mix(ceiling),
                paired_mean_moment_delta_by_speaker=[
                    round(float((pred-base)[np.array(speakers)==s,0].mean()),9)
                    for s in sorted(set(speakers))])


def load_fixed(folder,meta,seed):
    pt=folder/f'net-{seed}-0.pt'
    assert digest(pt)==meta['training'][f'{seed}-fixed']['sha']
    m=Process()
    m.load_state_dict(torch.load(pt,map_location='cpu',weights_only=True)['model'])
    return m.eval().requires_grad_(False)


def control(root,folder):
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.set_default_dtype(torch.float64)
    torch.use_deterministic_algorithms(True)
    path=folder/'control'
    path.mkdir(exist_ok=False)
    meta=json.loads((folder/'results.json').read_text())
    x,y,_=cases(root,'fit')
    models={}
    report=dict(controller_updates=160*len(SEEDS),fields=meta['fields'],artifacts={})
    for seed in SEEDS:
        m=load_fixed(folder,meta,seed)
        f=path/f'control-{seed}.pt'
        torch.save(learn(m,x,y),f)
        models[seed]=(m,torch.load(f,map_location='cpu',weights_only=True))
        report['artifacts'][seed]=digest(f)
    for split in ('fit','external','replica'):
        x,y,people=cases(root,split)
        report[split]={seed:evaluate(*models[seed],x,y,people) for seed in SEEDS}
    (path/'results.json').write_text(json.dumps(report))
    print(json.dumps(report,separators=(',',':')))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit("assertions required")
    control(*map(Path,sys.argv[1:]))
