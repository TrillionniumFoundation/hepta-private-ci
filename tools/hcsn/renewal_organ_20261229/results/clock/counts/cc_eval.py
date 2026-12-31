"""New synthetic paired draws. No environment truth reaches either decision rule."""
from pathlib import Path
import hashlib,json,sys,math
ROOT=Path(sys.argv[1]).resolve()
sys.path[:0]=[str(Path(__file__).resolve().parent),str(ROOT),str(ROOT.parent)]
import cc_audit as audit
import cc_field as ct
from cc_freeze import frame
import numpy as np
from clock_draw import draw,rows
from clock_bayes import _integer

SEED=831780346597
BATCHES=96
SIZE=2048
LOCK='b6ae72208f2fd221586e198e531f354fbf35c9a1cffcb42833bc9beefcad22be'

def decide(x,restarts):
    old,base,fee,can,u,v=frame(x)
    P=u.sum(1);N=v.sum(1)
    opp=np.where(base>0,N,P)
    same=np.where(base>0,P,N)
    benefit=(opp-same)/(opp+same)
    out=np.zeros((3,len(x)),dtype='?')
    # Fast filter is only a nomination. Every acceptance, including E512, uses exact integers.
    nominee=(base*x.sum(1)>0)&(64*(opp-same)>=fee*same-1e-10*(opp+same))
    for ix in np.flatnonzero(nominee):
        row=x[ix];n=len(row)
        gate=ct.Gate(n)
        test=restarts[n]<96
        split=(restarts[n]*17)%(n+1)
        for t,s in enumerate(row):
            if test and t==split:gate=ct.Gate.resume(gate.snapshot())
            gate.feed(int(s))
        out[:,ix]=gate.detail(int(base[ix]),int(fee[ix]))
        if test:
            actual=_integer(row)
            alt=ct.Gate.resume(gate.snapshot())
            ct.check(actual==(alt.circuit.positive,alt.circuit.negative))
            ct.check(alt.detail(int(base[ix]),int(fee[ix]))==tuple(out[:,ix]))
            b=ct.Gate(n)
            for s in row:b.feed(int(s))
            ct.check(b.snapshot()==gate.snapshot())
            restarts[n]+=1
    return old,base,out,benefit

def score(out):
    ct.check(ct.rules()[0]==LOCK)
    rng=np.random.default_rng(SEED)
    chunks=[];counts={32:0,96:0};witnesses={}
    for batch in range(BATCHES):
        data=draw(rng,SIZE)
        for n in (32,96):
            ix,x=rows(data,n)
            old,base,masks,benefit=decide(x,counts)
            world=data[0][ix].repeat(2)
            truth=np.column_stack([data[3][ix],-data[3][ix]]).ravel()
            guard=base==truth
            gains=masks*(1-2*guard.astype('i1'))
            if n not in witnesses and masks[0].any():
                row=int(np.flatnonzero(masks[0])[0])
                pattern=sum(1<<j for j,val in enumerate(x[row]) if val>0)
                witnesses[n]=dict(n=n,positive_mask=pattern,static_truth=int(base[row]))
            chunks.append(np.column_stack((world,np.full(len(x),n),old==truth,guard,
                   gains.T,benefit*masks[0],benefit*masks[1])))
        if batch%24==23:print('finished',batch+1,flush=True)
    dev=np.vstack(chunks)
    report=dict(rule_sha=LOCK,seed=SEED,blocks=BATCHES,block_size=SIZE,restart_checks=counts,
                nonexchangeable_failure=witnesses)
    for sel in (32,96,0):
        a=dev[dev[:,1]==sel] if sel else dev
        row=dict(rows=len(a),pairs=len(a)//2,parent=int(a[:,2].sum()),guard=int(a[:,3].sum()))
        for j,name in ((4,'proposed'),(5,'E512'),(6,'adaptive_fine96')):
            delta=a[:,j]
            pair=delta.reshape(-1,2).mean(1)
            row[name]=dict(net=int(delta.sum()),gained=int(sum(delta>0)),lost=int(sum(delta<0)),
                lift=float(delta.mean()),exceeds_1_512=bool(delta.sum()*512>len(a)),
                pair_standard_error=float(pair.std(ddof=1)/math.sqrt(len(pair))))
        row['observed_posterior_expected_lift']=float(a[:,7].mean())
        row['observed_posterior_E512']=float(a[:,8].mean())
        row['relative_to_E512']=float((a[:,4]-a[:,5]).mean())
        report[str(sel)]=row
        print(sel,row,flush=True)
    by={}
    for j in range(24):
        a=dev[dev[:,0]==j]
        by[j]=dict(rows=len(a),net=int(a[:,4].sum()),gained=int(sum(a[:,4]>0)),lost=int(sum(a[:,4]<0)))
    report['by_world']=by
    data=(json.dumps(report,sort_keys=True,indent=1)+'\n').encode()
    (out/'cc_score.json').write_bytes(data)
    print(len(data),hashlib.sha256(data).hexdigest())
if __name__=='__main__':score(Path(sys.argv[2]))
