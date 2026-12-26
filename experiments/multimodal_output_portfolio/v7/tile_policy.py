"""Constrained joint revisions. Only inputs and ASR laws are visible before head selection."""
if 'fit_ridge' not in globals():
    from portfolio import (np,torch,sys,json,Path,configure,first,read_pair,SEEDS,proposal,
        visible,estimate,fit_ridge,public_order,reveal,targets,loss,all_masks,summarize)
    from split_control import top
    from tiles import optimize,COST

QUOTA=193


def event_features(x,z):
    f,im,e=x
    g,j,_,l=z
    shift=(im-j).flatten(1)
    return torch.column_stack((visible(f,e),visible(g,l),(e*l).sum(1),
        shift.abs().mean(1),shift.square().mean(1),shift.abs().max(1).values))


def restrict(x,k):
    return tuple(u[k] for u in x)


def inputs(root,folder,key,pair):
    raw=first(root,folder,key)
    x=restrict(raw,public_order(raw[0],True))
    o=public_order(raw[0],True)
    ids=top(1-x[2].max(1).values).bool().nonzero().flatten()
    assert torch.equal(ids//32,torch.arange(len(ids))//16)
    z=reveal(root,key,o[ids].tolist())
    h=event_features(restrict(x,ids),z)
    return x,z,o,ids,h


def encode_late(model,z):
    # The ASR purchase is already made. Do not invoke a second quota layer.
    c=model.encode(z[0])
    return model.step(c,torch.zeros_like(c),torch.zeros_like(c),z[2])


def complete(model,z):
    return model.emit(encode_late(model,z),z[1],z[3],1)


def train_tiles(root,folder,pair):
    x,z,o,ids,h=inputs(root,folder,'fit',pair)
    a=proposal(pair[0],x)
    b=complete(pair[1],z)
    score=all_masks(restrict(a,ids),b,restrict(targets(root,'fit'),o[ids]))[:,:,0]
    gain=score[:,[0]]-score
    valid=np.where(COST<=QUOTA)[0]
    const=int(valid[gain[:,valid].mean(0).argmax()])
    return fit_ridge(h,gain),const


def batches(g):
    return np.concatenate([optimize(v,16*QUOTA) for v in g.reshape(-1,16,16)])


def sparse_decode(model,z,a,masks):
    state=encode_late(model,z)
    c,_,_=model.step(*state,z[3])
    out=[]
    calls=0
    for j,head in enumerate(model.heads):
        keep=a[j].clone()
        take=np.where(masks&(1<<j))[0]
        if len(take):
            raw=head(c[take])
            calls+=raw.numel()*32
            if j==0:
                tau=(np.log(2)*model.temp[1].tanh()).exp()
                q=(z[3][take].clamp_min(1e-9).log()/tau+.6*raw).softmax(1)
            elif j==1:
                q=.25*raw.tanh()
            else:
                img=z[1][take]
                if j==3:
                    img=img[:,None]
                q=(img+.06*raw.tanh().view_as(keep[take])).clamp(0,1)
            keep[take]=q
        out.append(keep)
    assert calls==512*COST[masks].sum()
    return tuple(out)


def panel(root,folder,key,pair,reg,const):
    x,z,o,ids,h=inputs(root,folder,key,pair)
    a=proposal(pair[0],x)
    g=estimate(reg,h).numpy()
    choices={'fit_fixed':np.full(len(ids),const),'per_row':np.where(COST<=QUOTA,g,-np.inf).argmax(1),
             'batch':batches(g), 'text_video':np.full(len(ids),9),'text_audio_image':np.full(len(ids),7)}
    # Post hoc constraint: always refresh the cheap language head after a purchase.
    # A row's common text gain cancels. Each invalid mask is dominated in every
    # feasible solution because all-text is feasible and beats any penalized combination.
    bounded=g.copy()
    bounded[:,::2]=-(1+32*np.abs(g).max())
    choices['text_required']=batches(bounded)
    assert np.all(choices['text_required']&1)
    # Exchangeable baseline. The training intercept is the average moment gain.
    choices['pooled_fixed']=batches(np.tile(reg[2].numpy(),(len(ids),1)))
    selected=restrict(a,ids)
    sparse=sparse_decode(pair[1],z,selected,choices['batch'])
    sparse_text=sparse_decode(pair[1],z,selected,choices['text_required'])
    # First use of target labels or unselected late heads below this point.
    y=restrict(targets(root,key),o)
    base=loss(a,y)
    v=all_masks(selected,complete(pair[1],z),restrict(y,ids))
    assert (loss(sparse,restrict(y,ids))-v[np.arange(len(ids)),choices['batch']]).abs().max()<1e-11
    assert (loss(sparse_text,restrict(y,ids))-v[np.arange(len(ids)),choices['text_required']]).abs().max()<1e-11
    choices['oracle']=batches((v[:,[0],0]-v[:,:,0]).numpy())
    report={}
    for k,m in choices.items():
        spend=COST[m].reshape(-1,16).sum(1)*512
        assert np.all(spend<=QUOTA*16*512)
        r=base.clone()
        r[ids]=v[np.arange(len(m)),m]
        report[k]=dict(quality=summarize(r),masks=np.bincount(m,minlength=16).tolist(),
                       late_decoder_macs=spend.tolist())
    # All 16 cyclic shifts preserve the same price and mask frequencies in each
    # batch. Average the moments (not the logs) for an exact random shift.
    def rotate(m):
        return [np.roll(m.reshape(-1,16),i,axis=1).flatten() for i in range(16)]
    for policy in ('text_required','pooled_fixed'):
        rows=[]
        for m in rotate(choices[policy]):
            r=base.clone()
            r[ids]=v[np.arange(len(m)),m]
            rows.append(r)
        report[policy]['random_shift']=summarize(torch.stack(rows).mean(0))
        report[policy]['loss_by_shift']=[summarize(r)[0] for r in rows]
    return report


@torch.no_grad()
def tile_study(root,folder):
    configure()
    out={}
    for seed in SEEDS:
        pair=read_pair(root,folder,seed)
        reg,const=train_tiles(root,folder,pair)
        out[seed]={k:panel(root,folder,k,pair,reg,const) for k in ('evaluation','external','replica')}
    print(json.dumps(out,separators=(',',':')))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    tile_study(*map(Path,sys.argv[1:]))
