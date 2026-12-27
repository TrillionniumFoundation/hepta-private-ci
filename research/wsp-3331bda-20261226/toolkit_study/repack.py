"""Search the largest certified grid dose of each frozen rank-one direction."""
from hard_radius import certify,encode,decode,squared,DEN
import transfer as t
from transfer import HOME,ARMS,start,arr,payload,capture,propose,headroom,clock,pack,sha,Path,tx
from transfer import patch,store,core,THINK_END,sys,json,np
PIN='d235fba603fe5dc83285021f7a7d4f97c086efd9d54942988577724a1d3490e8'
ALT=Path('rank1-tight-v1')
def sources():
    return {f:sha((t.HERE/f).read_bytes()) for f in ('hard_radius.py','repack.py')}
def fit():
    import torch
    blob=(HOME/'sealed.json').read_bytes()
    assert sha(blob)==PIN and not (ALT/'sealed.json').exists()
    prior=json.loads(blob)
    net,tok,b,w,cfg=start()
    assert prior['config']==sha(pack(cfg))
    store(ALT/'config.json',cfg)
    obs,digest,seconds=capture(net,b,tok)
    assert digest==prior['inputs'] and {key:sha(v.tobytes()) for key,v in obs.items()}==prior['observations']
    base=np.frombuffer(payload(w),'<u2').reshape(tuple(w.shape))
    h,x,act=(obs[k] for k in ('h','x','a'))
    norm=arr(b.post_attention_layernorm.weight)
    gate,up,down=[arr(q.weight) for q in (b.mlp.gate_proj,b.mlp.up_proj,b.mlp.down_proj)]
    assert np.array_equal(up,decode(base))
    direction=arr(net.get_output_embeddings().weight[THINK_END])
    target=direction/np.linalg.norm(direction)
    out={}
    for arm in ARMS[1:]:
        headroom()
        r=prior['readouts'][arm]
        u,v,m=propose(h,norm,gate,up,down,direction,x,act,arm)
        d=np.outer(u,v).astype('f4')
        assert float(np.linalg.norm(d.astype('d')))==r['proposed']
        old=encode(up+d.astype('d')*(r['radius']/r['proposed']))
        assert sha(old.tobytes())==r['after'] and (HOME/(arm+'.u16')).read_bytes()==old.tobytes()
        old_err,old_size=squared(base,old)
        assert old_err*2500>old_size
        stamp=clock()
        words,cert=certify(base,d,r['radius'])
        duration=(clock()-stamp)/1e9
        assert old_size==cert['base_squared']
        trial=up+d.astype('d')*(cert['numerator']/DEN)
        ref=torch.from_numpy(trial.astype('f4')).to(torch.bfloat16)
        raw=words.tobytes()
        assert payload(ref)==raw
        p=ALT/(arm+'.u16')
        tx(p,raw)
        info=dict(base=cfg['base'],after=sha(raw),old=r['after'],old_delta_squared=old_err,certificate=cert,
                  changed=int(np.count_nonzero(words!=base)),vs_prior=int(np.count_nonzero(words!=old)),
                  search_s=duration,solve_ms=m['solve_ms'])
        with patch(w,p.read_bytes(),info):
            assert payload(w)==raw
            delta=arr(w)-up
            projections=((x@delta.T)*act)@(down.T@target)
            info['projection']=[float(a.mean()) for a in np.split(projections,3)]
        assert payload(w)==base.tobytes()
        out[arm]=info
        print('verified',arm,cert['numerator'],flush=True)
    core.verify_assets()
    record=dict(prior=PIN,capture_s=seconds,readouts=out,inputs=digest,config=sha(pack(cfg)),
                code=sources(),active=False,restored=True)
    store(ALT/'sealed.json',record)
    print(json.dumps(dict(tight=sha(pack(record)),heads=4)),flush=True)
def assess(pin):
    data=(ALT/'sealed.json').read_bytes()
    assert sha(data)==pin
    record=json.loads(data)
    assert record['prior']==PIN and record['code']==sources()
    t.HOME=ALT
    t.evaluate(pin)
if __name__=='__main__':
    assert __debug__
    if sys.argv[1:]==['fit']:fit()
    elif len(sys.argv)==3 and sys.argv[1]=='evaluate':assess(sys.argv[2])
    else:raise ValueError('fit or evaluate SHA')
