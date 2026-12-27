"""Exploratory balanced binary teacher contrast vs isolated heads and retuned disconnected features."""
from smallio import *
GRID=(.03,.3,3.,30.,300.)
def fit(d):
    ga,ha=mass(*d.batch(d.train('g')))
    gb,hb=mass(*d.batch(d.train('s')))
    g,h=mass(*d.batch(d.train()))
    assert np.max(np.abs(g-(ga+gb)*.5))<1e-8
    assert np.max(np.abs(h-(ha+hb)*.5))<1e-8
    heads={}
    def fixed(name,W):heads[name]=(W,W)
    choice=json.loads((D/'dev.json').read_text())['selection'][d.dm]
    fixed('gs',direct(g,h,choice['gs']))
    for t,G,H in [('g',ga,ha),('s',gb,hb)]:
        fixed(t,direct(G,H,choice[t]))
    heads['matched_single']=(heads['g'][0],heads['s'][0])
    # Same total example count as a single teacher
    two=np.array([i for i in d.train()if d.keys[i][-1]<2])
    u,v=mass(*d.batch(two))
    for ridge in GRID:fixed('balanced/'+str(ridge),direct(u,v,ridge))
    # Tune disconnected models jointly with relative weight, no covariance between blocks.
    z=192
    A={a:direct(g[:z,:z],h[:z],a)for a in GRID}
    B={b:direct(g[z:,z:],h[z:],b)for b in GRID}
    for a in GRID:
        for b in GRID:
            for c in [.125,.25,.5,1.,2.,4.,8.]:
                fixed(f'isolated/{a}/{b}/{c}',np.vstack([A[a],c*B[b]]))
    # Minimize half squared error by profile and teacher, plus common ridge and contrast ridge.
    G=np.block([[g,(ga-gb)*.5],[(ga-gb)*.5,g]])
    H=np.vstack([h,(ha-hb)*.5])
    for w in GRID:
        for k in [.01,.1,1.,10.,100.,1000.]:
            M=G.copy()
            M.flat[::len(M)+1]+=np.repeat([w,w*k],len(g))
            mean,contrast=np.split(la.solve(M,H,assume_a='pos'),2)
            heads[f'joint/{w}/{k}']=(mean+contrast,mean-contrast)
    return heads
def run():
    dev,_=dataset('dev')
    choices={};models={}
    for dm,d in dev.items():
        heads=fit(d)
        idx,U,score=d.judge('dev')
        isg=np.array([d.keys[i][1]=='g'for i in idx])[:,None]
        scalars={}
        for name,(a,b)in heads.items():
            scalars[name]=score(np.where(isg,U@a,U@b).argmax(1))['score']
        sel={t:max((k for k in scalars if k.startswith(t+'/')),key=scalars.get)for t in ['isolated','balanced','joint']}
        sel.update({k:k for k in ['gs','g','s','matched_single']})
        choices[dm]=dict(choice=sel,scores=scalars)
        models[dm]={t:heads[k] for t,k in sel.items()}
        print(dm,sel,flush=True)
        del heads
    del dev
    (D/'joint_dev.json').write_text(json.dumps(choices,sort_keys=True,indent=1)+'\n')
    test,_=dataset('test')
    out={};profiles=defaultdict(dict)
    for dm,d in test.items():
        ids,U,score=d.judge('test')
        isg=np.array([d.keys[i][1]=='g'for i in ids])[:,None]
        out[dm]={}
        for t,(a,b) in models[dm].items():
            metrics=score(np.where(isg,U@a,U@b).argmax(1))
            profiles[t].update(metrics.pop('by'))
            out[dm][t]=metrics
        frozen=json.loads((D/'transfer.json').read_text())['domains'][dm]['metrics']
        for t in ['gs','g','s']:assert abs(out[dm][t]['score']-frozen[t]['score'])<1.e-10
    rel={a+'_vs_'+b:paired(profiles[a],profiles[b])for a,b in [('gs','isolated'),('balanced','s'),('balanced','g'),('joint','matched_single'),('joint','gs')]}
    avg={t:float(np.mean(list(z.values())))for t,z in profiles.items()}
    diag=dict(details=out,score=avg,paired=rel,retention={dm:{t:out[dm]['joint']['teacher'][t]-out[dm][t]['teacher'][t]for t in 'gs'}for dm in test})
    print(avg,rel,diag['retention'])
    (D/'joint.json').write_text(json.dumps(diag,indent=1,sort_keys=True)+'\n')
if __name__=='__main__':run()
