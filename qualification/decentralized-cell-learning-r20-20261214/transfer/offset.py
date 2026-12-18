"""Construct a common negative offset in the actual tied output embedding."""
from experiment import *
from tiny import new_input

REF=257
ALL=np.r_[IDS,REF]

def bounds(t,weights):
    g=t.w['ln_f.weight']
    b=t.w['ln_f.bias']
    v=g*weights
    band=np.sqrt(len(g))*np.linalg.norm(v-v.mean(1,keepdims=True),axis=1)
    center=weights@b
    return center-band,center+band

def move(t,w,slack=1.01):
    keep=np.delete(t.embedding,ALL,0)
    lower=float(bounds(t,keep)[0].max())
    upper=float(bounds(t,w)[1].max())
    n=1/t.w['ln_f.weight']
    n=n/(t.w['ln_f.bias']@n)
    c=(max(0,upper)-lower+1)*slack
    direct=np.vstack([w,np.zeros(32)])-c*n
    val=direct.astype('<f4').astype(float)
    shifted=float(bounds(t,val)[1].max())
    assert shifted<lower
    info=dict(common=c,lower_survivor=lower,max_before=upper,max_after=shifted,
              write_l2=float(np.linalg.norm(val-t.embedding[ALL])))
    pos=t.table['transformer.wte.weight']['data_offsets'][0]+t.offset+32*4*int(IDS[0])
    a=val.astype('<f4').tobytes()
    return t.raw[:pos]+a+t.raw[pos+len(a):],info

def old_tests(t,new):
    stats=Counter()
    for z in product(('Give','Write','Send','Output'),('the','one','only','a'),('digit zero.','zero.','number 0.','0.')):
        inp=t.ids(legacy(' '.join(z)))
        assert not set(inp)&set(ALL)
        a,b=[],[]
        for add in ([],[18]):
            base=t.features([inp+add])
            post=new.features([inp+add])
            assert np.array_equal(base,post)
            a.append(int((base@t.embedding.T).argmax()))
            b.append(int((post@new.embedding.T).argmax()))
        stats.update(total=1,parent=int(a==[18,1]),child=int(b==[18,1]),changed=int(a!=b),broken=int(a==[18,1] and b!=a))
    probes=[[j,4]for j in ALL]
    stats.update(tied_features_changed=int((abs(t.features(probes)-new.features(probes)).max(1)>1e-12).sum()))
    return stats

def transfer(t,basis,w,target):
    h=axes(basis)
    err=h@w-target
    low=err[-1]+np.minimum(0,err[:-1]).sum(0)
    high=err[-1]+np.maximum(0,err[:-1]).sum(0)
    return float(max(np.abs(low).max(),np.abs(high).max()))

def run_check(root,path,emit):
    prior=json.loads((D/'results.json').read_bytes())
    target=np.array(json.loads((D.parent/'telecom/evidence/consensus.json').read_bytes())['full'])/2
    demo=np.vstack([np.zeros(21,int),np.eye(21,dtype=int)])
    out={}
    for arm in ('parent','candidate'):
        t=Tiny(root,arm)
        basis=t.encode(demo)
        for key in ('basis','train205','random'):
            edited=(path/(arm+'_'+key+'.safetensors')).read_bytes()
            assert sha(edited)==prior['transfers'][arm+'_'+key]['checkpoint_sha256']
            parent=Tiny(root,arm,edited)
            raw,info=move(t,parent.embedding[IDS])
            new=Tiny(root,arm,raw)
            w=new.embedding[IDS]-new.embedding[REF]
            info.update(checkpoint_sha256=sha(raw),drift=old_tests(t,new),
                old_choices=(new.old()@new.embedding.T).argmax(1).tolist(),
                offset_residual=float(np.max(abs(w-parent.embedding[IDS]))),
                peer_shares_input=bool(np.array_equal(new.encode(demo),basis)))
            if key!='train205':
                h=basis if key=='basis' else np.random.default_rng(301).normal(size=basis.shape)
                info.update(absolute_error=transfer(t,h,new.embedding[IDS].T,target),
                            relative_error=transfer(t,h,w.T,target))
            out[arm+'_'+key]=info
            if emit:
                emit.mkdir(exist_ok=True,parents=True)
                with (emit/(arm+'_'+key+'.safetensors')).open('xb') as f:f.write(raw)
            print(arm,key,info.get('relative_error'),info['drift']['broken'],info['max_after'],flush=True)
    return out
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('path',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--emit',type=Path)
    a=p.parse_args()
    a.out.write_text(json.dumps(run_check(a.root,a.path,a.emit),sort_keys=True,indent=2)+'\n')
