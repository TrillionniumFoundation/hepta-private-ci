"""Head-only update cost with the prefix representations already available."""
import sys
sys.dont_write_bytecode=True
from online import (np, time, SEEDS, WARM, POOL, K, G, LAMBDA, load, initial, forward,
                    stats, woodbury, save, threadpool_limits, train_test_split, Path, argparse)


def update(w,gs,p,z,y,start,end,kind):
    a,b=z[start:end],y[start:end]
    if kind=='full':
        w,_,_=stats(z[:end],y[:end],2)
    elif kind=='gram':
        w,gs,_=stats(a,b,2,gs)
    elif kind=='woodbury':
        if len(a)==1:
            u=p@a[0]
            k=u/(1+a[0]@u)
            w=w+np.outer(k,b[0]-a[0]@w)
            p=p-np.outer(k,u)
        else:
            w,p=woodbury(w,p,a,b)
    elif kind=='adam':
        # Gradient of minibatch MSE plus the current prefix penalty per row.
        m,v,it=gs
        grad=a.T@(a@w-b)/len(a)
        grad[:-1]+=(WARM*LAMBDA/end)*w[:-1]
        m=.9*m+.1*grad
        v=.999*v+.001*grad**2
        it+=1
        w=w-.0003*(m/(1-.9**it))/(np.sqrt(v/(1-.999**it))+1.e-8)
        gs=(m,v,it)
    return w,gs,p


def run(seed):
    x,y,_,n,t=load('.', 'digits',seed)
    init,stream=train_test_split(np.arange(n),train_size=WARM,stratify=y[:n].argmax(1),random_state=seed+908)
    ids=np.r_[init,stream]
    tr=x[ids]
    labels=y[ids]
    _,w,gs,p,_=initial(tr[:WARM],labels[:WARM],seed)
    z=forward(tr,w,K,G,POOL)[1][1]
    zval=forward(x[n:t],w,K,G,POOL)[1][1]
    ztest=forward(x[t:],w,K,G,POOL)[1][1]
    exact=stats(z,labels,2)[0]
    configs=[(b,m) for b in (1,4,17,102) for m in ('gram','woodbury','adam','full')]
    np.random.default_rng(seed+667).shuffle(configs)
    out=[]
    for size,method in configs:
        head=w[2]
        matrix=gs[2] if method!='adam' else (0.,0.,0)
        inv=p
        tic=time.perf_counter()
        tc=time.process_time()
        for first in range(WARM,n,size):
            head,matrix,inv=update(head,matrix,inv,z,labels,first,first+size,method)
        cpu_ms=(time.process_time()-tc)*1000
        ms=(time.perf_counter()-tic)*1000
        err=np.linalg.norm(head-exact)/np.linalg.norm(exact)
        if method!='adam' and err>=1e-7:
            raise ArithmeticError((seed,size,method,err))
        out.append(dict(seed=seed,batch=size,updates=(n-WARM)//size,method=method,
                       wall_ms=ms,cpu_ms=cpu_ms,rel_head=err,
                       val_mse=np.mean(np.sum((zval@head-y[n:t])**2,axis=1)),
                       test_mse=np.mean(np.sum((ztest@head-y[t:])**2,axis=1)),
                       test_acc=np.mean((ztest@head).argmax(1)==y[t:].argmax(1))))
    return out


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',type=Path,default=Path(__file__).parent)
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    with threadpool_limits(limits=1):
        rows=[]
        for s in SEEDS:
            rows.extend(run(s))
            save(rows,args.out/'rank.csv')
            print(s,flush=True)
