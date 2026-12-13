"""Rebuild paired quality, index bytes, CPU and crossover estimates."""
from replay import (np,csv,json,zlib,base64,sys,Path,sha,HERE,R15,SEEDS,KNN,MODES,reference,
                    panels,archived,trial)


def report(folder,recheck=False):
    g,_,tau = archived()
    with (R15/'refit/gates.csv').open() as fd:
        hits_gate={int(r['fold']):int(r['hits']) for r in csv.DictReader(fd)
                   if r['rank']=='27' and r['scale']=='2'}
    with (folder/'runs.csv').open() as fd:
        records=list(csv.DictReader(fd))
    times={(r['task'],int(r['fold']),int(r['seed']),r['method']):r for r in records}
    assert len(times)==len(records)==630
    data=np.frombuffer(zlib.decompress(base64.b64decode((folder/'pred.z.b64').read_bytes())),dtype='u1')
    result={}
    for task,methods in MODES.items():
        x,t,groups,c,folds=panels(task)
        n=len(t)
        nseq=3*len(methods)*n
        pred=data[:nseq].reshape(len(methods),3,n)
        tie=data[nseq:nseq+2*n].reshape(2,n)
        data=data[nseq+2*n:]
        assert pred.max()<c and tie.max()<2 and np.array_equal(pred[3,0],pred[3,1]) and np.array_equal(pred[3,0],pred[3,2])
        if recheck:
            for j,seed in enumerate(SEEDS):
                for f,tr,te in folds:
                    check=reference(x,t,tr,x[te],seed)
                    assert np.array_equal(check[:4],pred[:4,j][:,te])
                    assert np.array_equal(check[4:],tie[:,te])
        total=np.bincount(groups)
        owner=len(total)
        draw=np.random.default_rng(1573).multinomial(owner,np.full(owner,1/owner),10000)
        size=draw@total
        classes=np.bincount(t)
        methods_out={}
        rates={}
        for i,mode in enumerate(methods):
            p=pred[i]
            runtimes=np.zeros((3,3),dtype='i8')
            sizes=[]
            for j,seed in enumerate(SEEDS):
                for f,tr,te in folds:
                    r=times[task,f,seed,mode]
                    assert int(r['n_train'])==len(tr) and int(r['n_test'])==len(te)
                    assert sha(p[j,te].tobytes())==r['digest']
                    if mode not in KNN:
                        if task=='gray':
                            assert g[seed,f,mode]==r['digest']
                        elif mode!='gate':
                            assert np.array_equal(tau[j,2 if mode=='cold16' else 3,te],p[j,te])
                        else:
                            assert (p[j,te]==t[te]).sum()==hits_gate[f]
                    cost=[int(r[k]) for k in ('fit_ns','single_ns','batch64_ns')]
                    assert min(cost)>0
                    runtimes[j]+=cost
                    bytes_=int(r['bytes'])
                    assert bytes_==((62 if c==10 else 9)*len(tr) if mode in KNN else 8*(62*48+110*c))
                    sizes.append(bytes_)
            fit,single,batch=np.median(runtimes,axis=0)
            rates[mode]=(fit/len(folds),single/n,batch/n)
            hits=(p==t)
            misses=np.bincount(t,weights=(~hits).mean(0),minlength=c)
            stats=dict(fit_ms=round(float(fit/1e6),4),single_us=round(float(single/n/1e3),4),
                       batch64_us=round(float(batch/n/1e3),4),
                       stored_bytes_min_max=[min(sizes),max(sizes)],
                       fit_and_batch_ms=round(float(np.median(runtimes[:,0]+runtimes[:,2])/1e6),4),
                       seed_correct=hits.sum(1).tolist(),accuracy_pct=round(100*float(hits.mean()),4),
                       disagreeing_rows=int(np.any(p!=p[0],axis=0).sum()),
                       class_error_pct=(100*misses/classes).round(4).tolist())
            if task=='tau':
                stats.update(active_hits=((t!=0)&hits).sum(1).tolist(),
                             false_send=((t==0)&(p!=0)).sum(1).tolist())
            methods_out[mode]=stats

        contrasts={}
        for left in KNN:
            for right in methods[4:]+(('inv5',) if left=='shell5' else ()):
                a,b=pred[methods.index(left)],pred[methods.index(right)]
                delta=((a==t).astype(int)-(b==t)).sum(0)
                per=np.bincount(groups,weights=delta)
                pooled=(draw@per)/size/3
                diff=(100*np.r_[delta.mean()/3,np.quantile(pooled,[.025,.975])]).round(4)
                stats=dict(hit_pp=diff.tolist(),equal_group_hit_pp=round(float(100*np.mean(per/total)/3),4),
                           group_wins_draws_losses=[int((per>0).sum()),int((per==0).sum()),int((per<0).sum())])
                if task=='tau':
                    false=((a!=0).astype(int)-(b!=0)).sum(0)*(t==0)
                    fp=np.bincount(groups,weights=false)
                    neg=np.bincount(groups,weights=(t==0).astype(int))
                    q=(draw@fp)/(draw@neg)/3
                    stats['false_send_pp']=(100*np.r_[fp.sum()/neg.sum()/3,np.quantile(q,[.025,.975])]).round(4).tolist()
                else:
                    stats['block_pp']=(100*per/total/3).round(4).tolist()
                if right not in KNN:
                    r,s=rates[left],rates[right]
                    stats['cross_single_batch']=[round(float((s[0]-r[0])/(r[h]-s[h])),1)
                        if s[0]>r[0] and r[h]>s[h] else None for h in (1,2)]
                contrasts[left+' minus '+right]=stats
        result[task]=dict(n=n,groups=owner,ties_first_fifth=tie.sum(1).tolist(),class_n=classes.tolist(),
                          methods=methods_out,paired=contrasts)
    assert not data.size
    return json.dumps(result,indent=2,sort_keys=True)+'\n'


if __name__=='__main__':
    if '--verify' in sys.argv or '--neighbors' in sys.argv:
        assert report(HERE,'--neighbors' in sys.argv)==(HERE/'results.json').read_text()
        print('OK 630 fits, held-out predictions, memory and paired outcomes')
    else:
        dest=Path(sys.argv[1]) if len(sys.argv)>1 else HERE
        trial(dest)
        (dest/'results.json').write_text(report(dest))
