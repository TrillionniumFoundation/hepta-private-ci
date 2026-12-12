"""Freeze deployment before scoring, retain every control and all profile-level errors."""
from learner import *
from sklearn.preprocessing import normalize
assert sha((D/'learner.py').read_bytes())=='20a65ef9440d0efb6f2115bef2425eefe9378e8f50e5a7db05faef5e62632745'
assert sha((D/'dev.json').read_bytes())=='700d148ad1b86fb623e23b69b049557042a9a575d6844e6cac91a51090c344cf'
assert sha((D/'traces.py').read_bytes())=='4441c76f5933a01fc2139bfcc3c362ecee4747e6d52c107498a8adb7dbf5ab32'
def evaldom(dm,d,c):
    ids,U,score=d.judge('test')
    out={};heads={}; diag={}
    fit=d.train()
    def predict(name,W):
        heads[name]=W
        out[name]=score((U@W).argmax(1))
    def estimate(name,mask,ridge):
        A,Y,w=d.batch(mask)
        G,H=mass(A,Y,w)
        W=direct(G,H,ridge)
        predict(name,W)
        return G,H,W
    for src in ['g','s','gs']:
        G,H,W=estimate(src,d.train(src),c[src])
    reg=c['gs'];A,Y,w=d.batch(fit)
    s0=perf_counter()
    L,report=empirical(A,Y,w,c['logistic'],kind='logistic')
    diag['logistic']=dict(seconds=perf_counter()-s0,**report)
    predict('logistic',L)
    s0=perf_counter()
    R,report=empirical(A,Y,w,reg,kind='ridge',niter=1200)
    same=(U@W).argmax(1)==(U@R).argmax(1)
    diag['iterative_mse']=dict(seconds=perf_counter()-s0,changed=int((~same).sum()),maxabs=float(abs(W-R).max()),**report)
    predict('iterative_mse',R)
    s0=perf_counter();K,T=mass(A,Y,w);direct(K,T,reg)
    diag['direct_seconds_single']=perf_counter()-s0
    estimate('two_plus_two',np.array([i for i in fit if d.keys[i][-1]<2]),reg)
    estimate('all_trials',d.train(full=True),reg)
    estimate('one_profile',d.train(frac=0),reg)
    estimate('quarter',d.train(frac=.25),reg)
    estimate('half',d.train(frac=.5),reg)
    predict('avg',(heads['g']+heads['s'])/2)
    for name,slice_ in [('structure',slice(0,192)),('text',slice(192,None))]:
        wc=np.zeros_like(W)
        wc[slice_]=direct(G[slice_,slice_],H[slice_],reg)
        predict(name,wc)
    predict('disconnected',heads['structure']+heads['text'])
    out['reply']=score(np.full(len(ids),d.acts.index('reply')))
    out['trie']=score(d.trie(fit,ids))
    nearest=[]
    tmpl=normalize(A).T
    for i in range(0,len(ids),192):
        winners=np.asarray((normalize(U[i:i+192])@tmpl).argmax(axis=1)).ravel()
        nearest.extend(d.y[fit[winners]])
    out['retrieval']=score(np.array(nearest))
    q24=lambda a:np.rint(np.asarray(a)*2**24).astype(np.int64)
    pre=((U*2**24).rint().astype(np.int64)@q24(W))
    post=pre.argmax(1)
    base=(U@W).argmax(1)
    diag['q24_flips']=int((base!=post).sum())
    diag['q24_bound']=int(np.max(abs(pre)))
    diag['weights_sha']=sha(q24(W).astype('<i8').tobytes())
    diag['decisions_sha']=sha(post.astype('<i8').tobytes())
    diag['q24_dot_upper']=int(768*int(abs(U.data).max()*2**24+1)*int(np.max(abs(q24(W)))))
    assert diag['q24_dot_upper']<2**63
    out['q24']=score(post)
    return dict(metrics=out,compare={k:paired(out['gs']['by'],v['by'])for k,v in out.items()},diag=diag,locked=c)

def run():
    chosen=json.loads((D/'dev.json').read_text())['selection']
    data,audit=dataset('test')
    out={dm:evaldom(dm,d,chosen[dm])for dm,d in data.items()}
    def means(name):
        return {p:v for z in out.values() for p,v in z['metrics'][z['locked']['baseline'] if name=='selected_single' else name]['by'].items()}
    comp={name:paired(means('gs'),means(name)) for name in [*out['airline']['metrics'],'selected_single']}
    scores={k:float(np.mean(list(means(k).values())))for k in comp}
    stats=dict(domains=out,combined=comp,scores=scores,test_and_fit_audit=audit)
    (D/'transfer.json').write_text(json.dumps(stats,indent=1,sort_keys=True)+'\n')
    print(scores,comp['selected_single'],audit)
if __name__=='__main__':run()
