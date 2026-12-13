"""Train first-second models with no 1.5 second features in the encoder."""
if 'SETS_V7' not in globals():
    from prefix import SETS_V7, select_rows
if 'Process' not in globals():
    from joint import (Process, SEEDS, GAMMA, digest, loss, summarize, torch,
                       np, Path, json, sys, train_case, nn)
    from split_control import learn


def first(root,folder,key):
    sub,bank,tag,n=SETS_V7[key]
    f=folder/(key+'.npy')
    assert digest(f)==json.loads((folder/'prefix.json').read_bytes())[key]['sha256']
    feat=torch.from_numpy(np.load(f,allow_pickle=False))
    rows=select_rows(root,key)
    e=torch.tensor([c['clocks']['1.0']['law'] for r,c in rows])
    assert feat.shape==(n,4868) and e.shape==(n,16)
    assert torch.isfinite(feat).all() and (e>=0).all() and (e.sum(1)-1).abs().max()<1e-8
    return feat,feat[:,1028:1796].reshape(-1,3,16,16),e


def reveal(root,key,idx):
    sub,bank,tag,n=SETS_V7[key]
    table={(r['speaker'],r['stem']):r for r in json.loads((root/bank/'ASR.json').read_bytes())['rows']}
    records=select_rows(root,key)
    data=[]
    for j in idx:
        r,c=records[j]
        v=table[r['speaker'],r['stem']]
        f=root/sub/'PACKETS'/r['packet']
        assert digest(f)==r['sha256']==c['packet']==v['packet_sha256']
        with np.load(f,allow_pickle=False) as z:
            im=z['public_image']/255
            feat=np.concatenate((np.eye(4)[int(z['public_tokens'][0])-1],
                 z['public_audio'].flatten(),im.flatten(),(z['public_video']/255).flatten()))
        data.append((feat,im,c['clocks']['1.0']['law'],v['joint_law']))
    return tuple(torch.from_numpy(np.stack(c)).double() for c in zip(*data))


def targets(root,key):
    sub=SETS_V7[key][0]
    rows=[]
    for r,c in select_rows(root,key):
        f=root/sub/'PACKETS'/r['packet']
        assert digest(f)==r['sha256']==c['packet']
        with np.load(f,allow_pickle=False) as z:
            rows.append((z['target_text']@[4,1],z['target_audio']/32768,
                         z['target_image']/255,z['target_video']/255))
    return tuple(torch.from_numpy(np.stack(c)) for c in zip(*rows))


def configure():
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.set_default_dtype(torch.float64)
    torch.use_deterministic_algorithms(True)


def train_prefix(root,folder):
    configure()
    out=folder/'train'
    out.mkdir(exist_ok=False)
    feat,im,e=first(root,folder,'fit')
    l=reveal(root,'fit',range(96))[3]
    x=(feat,im,e,l)
    y=targets(root,'fit')
    report=dict(updates=120*len(SEEDS),controller_steps=160*len(SEEDS),training={})
    for seed in SEEDS:
        m,meta=train_case(x,y,seed,False,out)
        params=learn(m,x,y)
        pt=out/f'policy-{seed}.pt'
        torch.save(params,pt)
        meta['policy_sha']=digest(pt)
        report['training'][f'{seed}-fixed']=meta
    (out/'results.json').write_text(json.dumps(report))
    print(json.dumps(report))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit("assertions required")
    train_prefix(*map(Path,sys.argv[1:]))
