"""Raw signal to six events, physical 0.1B v2, PERC and native HIA; no truth access."""
import sys,json,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import stem_precise as d
import phone_evaluate as ev
import phone_data as ds
import phone_manual as design
import phone_fixed as fixed
from sem_frozen import file_sha
from stem_precise import np,torch,check,save_load
LIB='42524ef75298e26bab390f4bf636dcf5cb3aa56b04b2f488256ff3496a146217'

@torch.inference_mode()
def replay(base,version,library,captured,pin,out):
    t0=time.monotonic()
    size='0.1B'
    sys.path.insert(0,str(version))
    from tools.hcsn.direct_stem_20261227 import consumer
    from tools.hcsn.direct_stem_20261227.upstream.model import affine_coefficients as affine
    check(file_sha(captured/'pin.json')==pin,'pin')
    info=json.loads((captured/'pin.json').read_bytes())
    check(ev.source()==info['source'],'acoustic program')
    for f,h in info['files'].items():check(file_sha(captured/f)==h,'sealed payload')
    with np.load(captured/'votes.npz',allow_pickle=False) as z:prior={n:z[n] for n in z.files}
    lib=fixed.native(library,LIB)
    q=json.loads((Path(__file__).parent/'weights'/'phone_q24.json').read_bytes())
    check(np.array_equal(fixed.quantize(fixed.weights()),q['rows']),'published integers')
    corpus,splits,meta=ds.partition(base)
    check(meta==info['data'],'partitions')
    keys=ev.GROUPS[info['group']]
    out.mkdir(mode=0o700)
    m,receipt=consumer.load_direct_stem(version/size)
    manifest=json.loads((version/size/'manifest.json').read_bytes())
    ident=d.payload(m,manifest)
    call=consumer.forward_checked
    updates,_,curve=d.body(m,affine)
    # Analytic feature norm <= sqrt(28.4561), so after /8 there is room for pre-emphasis.
    w,b=design.rows()
    pg=save_load(out,'acoustic',**d.make_page(m,4*w,b))
    params=dict(m.named_parameters())
    before={k:params[k][:len(v)].numpy().copy() for k,v in updates.items()}
    for k in ('heads.PERC.weight','heads.PERC.bias'):before[k]=params[k].numpy().copy()
    old=save_load(out,'base',**before)
    test=torch.zeros((2,6,32))
    test[1,:5,1]=.5
    parent=call(m,test)
    n=d.write(m,save_load(out,'body',**updates))
    results={}
    for key in keys:
        waves=ds.signals(corpus,splits[key])
        for mode in ('prefix','full'):
            start=time.monotonic()
            raw=ev.features(waves if mode=='full' else ds.packet(waves))
            feat_time=time.monotonic()-start
            check(float(np.sum(raw*raw,axis=1).max())<=28.4561000001,'bound')
            seq=d.stream(raw/4,curve)
            states=[]
            resumed=[]
            begin=time.monotonic()
            for part in seq.split(64):
                states.append(call(m,part)['hidden'][:,-1].clone())
            h=torch.cat(states)
            physical=d.use_page(m,h,pg)
            width_time=time.monotonic()-begin
            for part in seq.split(64):
                snap=call(m,part[:,:3])['state']
                # Clone states so the resume does not depend on any saved hidden tensor.
                restored=[tuple(z.clone() for z in pair) for pair in snap]
                resumed.append(call(m,part[:,3:],restored)['hidden'][:,-1].clone())
            hr=torch.cat(resumed)
            live=h[:,:120].double().numpy()*4
            begin=time.monotonic()
            check1,v1=fixed.evaluate(lib,raw)
            check2,v2=fixed.evaluate(lib,live)
            hia_time=time.monotonic()-begin
            ref=raw@w.T+b
            frozen=prior[key+'_'+mode]
            check(np.array_equal(ref.argmax(1),frozen),'frozen decision')
            delta=np.abs(physical-ref)
            order=np.sort(ref,axis=1)
            margin=order[:,-1]-order[:,-2]
            radius=np.abs(live-raw)@np.abs(w).T
            expected=live@w.T+b
            bound=radius+np.abs(physical-expected)+1e-10
            check(np.all(delta<=bound),'measured decomposition')
            stable=margin>2*bound.max(axis=1)
            controls={'PERC':physical.argmax(1),'HIA_from_input':v1,'HIA_after_stem':v2,
                'resumed_PERC':d.use_page(m,hr,pg).argmax(1)}
            check(not ((controls['PERC']!=frozen)&stable).any(),'measured margin')
            diffs={k:int((v!=frozen).sum()) for k,v in controls.items()}
            same=d.counts(physical,d.use_page(m,hr,pg))==0
            results[key+'_'+mode]=dict(n=len(raw),changed=differences(diffs),differences=diffs,
                all_stems_same_after_resume=bool(torch.equal(h,hr)),decisions_equal_after_resume=same,
                observed_margin_rows=int(stable.sum()),max_feature_error=float(np.max(abs(live-raw))),
                max_logit_error=float(delta.max()),native_input=check1,native_after_stem=check2,
                timings=dict(features=feat_time,full_and_page=width_time,native_and_two_audits=hia_time))
    d.write(m,old)
    check(d.payload(m,manifest)==ident and d.same(parent,call(m,test)),'rollback')
    return dict(original_payload=ident,params=receipt['assigned_scalars'],body_changes=n,seal=pin,
        cpu_only=True,rollback=True,training_steps=0,labels_used_by_model=0,native_library=LIB,
        routes=results,passes=all(not v['changed'] for v in results.values()),elapsed=time.monotonic()-t0)

def differences(diffs):
    return bool(any(diffs.values()))
if __name__=='__main__':
    torch.set_num_threads(5)
    check(torch.version.cuda is None and not torch.cuda.is_available(),'CPU only')
    result=replay(*(Path(p).resolve() for p in sys.argv[1:5]),sys.argv[5],Path(sys.argv[6]).resolve())
    print(json.dumps(result,sort_keys=True,indent=2,allow_nan=False))
