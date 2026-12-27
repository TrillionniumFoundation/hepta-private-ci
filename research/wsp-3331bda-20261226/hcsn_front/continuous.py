"""In-memory reconstruction and native reloads. No labels or official split."""
from support import *
from inverse import rows,recover,Refuse


def compare(reference,value):
    a=reference;b=value
    return dict(max_features=float(np.max(abs(a[:,:8]-b[:,:8]))),
        max_logits=float(np.max(abs(a[:,8:18]-b[:,8:18]))),
        max_events=float(np.max(abs(a[:,18:26]-b[:,18:26]))),
        rmse=float(np.sqrt(np.mean((a[:,8:18]-b[:,8:18])**2))),
        changed=int(sum(a[:,8:18].argmax(1)!=b[:,8:18].argmax(1))),
        mass_error=float(np.max(abs(b[:,26]))),min_probability=float(np.min(b[:,27])))


def assess(exe,source):
    truth=front(source)
    held=check_panel()
    ref=run(exe,source,held,'summary')
    offsets=np.random.default_rng(11788213).uniform(-.4,.4,76)
    broken=replace(source,truth+offsets)
    assert np.all(front(broken)!=truth)
    result={'damaged':compare(ref,run(exe,broken,held,'summary'))}
    for name,probes in [('short',short()),('one80',calibrate()[:1]),('many80',calibrate())]:
        measurements=run(exe,source,probes,'moments')
        check=run(exe,source,probes,'states')
        diff=np.max(np.vstack([abs(rows(x,m,True)[-1]-s)for x,m,s in
                       zip(probes,measurements,check,strict=True)]),axis=0)
        result[name]=dict(check=[float(np.max(d))for d in np.split(diff,[8,16,24,32,48])],bits={})
        for bits in (None,48,40,36,32,28,24,20,16):
            v=measurements if bits is None else [np.rint(m*2.**bits)/2.**bits for m in measurements]
            buffer=bytearray(broken)
            entry={}
            try:
                estimate,summary=recover(probes,v)
                delta=abs(estimate-truth)
                buffer[:]=replace(broken,estimate)
                out=run(exe,bytes(buffer),held,'summary')
                entry=dict(ok=True,error=float(max(delta)),same_words=int(sum(delta==0)),fit=summary,
                  held=compare(ref,out))
            except Refuse:entry=dict(ok=False)
            finally:
                buffer[:]=broken
                assert bytes(buffer)==broken
            result[name]['bits'][str(bits)]=entry
        item=result[name]
        print(name,'replay',item['check'],'uncertainty',
            [(k,round(v.get('error',-1),12),v.get('held',{}).get('changed'))
             for k,v in item['bits'].items()],item['bits']['None'].get('fit'),flush=True)
    return result


def delayed(exe,source):
    x=check_panel()[:1]
    good=run(exe,source,x,'states')[0]
    indices=[int(np.flatnonzero(s>0)[0])+1 for s in good[:,8:16].T]
    cell=next(i for i in range(4,8)if indices[i]==9)
    a=front(source);a[20+cell]*=-1
    bad=replace(source,a)
    trace=run(exe,bad,x,'states')[0]
    first=run(exe,source,[x[0][:1]],'summary')
    other=run(exe,bad,[x[0][:1]],'summary')
    change=np.max(abs(first[:,8:18]-other[:,8:18]))
    assert np.array_equal(good[:8,8:16],trace[:8,8:16])
    assert good[8,8+cell]!=trace[8,8+cell] and change>0
    return dict(cell=cell,first_hit=indices,logit_gap_t1=float(change),match_first_eight=True,
                 first_difference=9)


if __name__=='__main__':
    with build('observe.rs')as exe:
        out={}
        for key in PROFILES:
            m=model(key)
            print(key,flush=True)
            out[key]=dict(fit=assess(exe,m),delay=delayed(exe,m))
            assert model(key)==m
        save('continuous.json',out)
