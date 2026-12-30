"""Write all historical controls and action tapes before scoring later payoffs."""
from line_search import *
from gradient import train
import time
SCRIPT=['circuit.py','game.py','line_search.py','gradient.py','freeze.py','protocol.json']
def certificate(U,S,ids):
    sol=lp(U)
    return dict(ids=ids[sol.ids],p=sol.p,columns=sol.cols,stress=[S[j]for j in sol.cols],d=sol.d,
                lo=sol.lo,hi=sol.hi,iterations=sol.iterations)
def guarded_winner(ids,margin,keep):
    ok=np.flatnonzero(keep);i=ok[np.argmax(margin[ok])]
    return int(ids[i])
def mute(W,keys):
    z={k:v.copy()for k,v in W.items()}
    for k in keys:z[k].fill(0.)
    return z
def choose(w,L,x,y):
    t=time.perf_counter();a=batch(x,L);ids=np.flatnonzero(valid(a,y)&(abs(a).sum(1)>0))
    v=values(x,y,a[ids],.5);U,S=matrix(x,v);z=U.min(1)
    j=(a[ids]==1).sum(1);k=(a[ids]==-1).sum(1)
    g,d,s,r,c=L.spec[ids].T
    history=L.direction[d,60:].any(1)
    masks={'finite':ids>=0,'memory':history,'instant':~history,'no_gate':g==0,'parent_gate':g==1,
           'no_cont':c==0,'both5':(j>=5)&(k>=5),'balanced':(j==k)&(j>0),'first':d==3,
           'no_reset_bias':(d!=4)&(d!=5),'no_parent_gate':(g!=1)&(g<13),'exogenous':(d!=8)&(d!=9)}
    picked={n:guarded_winner(ids,z,m)for n,m in masks.items()}
    winner=picked['finite'];assert winner==picked['instant']
    policies={n:compile_weights(w,L,i)for n,i in picked.items()};policies['parent']=w
    winners={n:policy(L,i)for n,i in picked.items()}
    winners['full_count']=L.n;winners['complete_active']=len(ids);winners['strict_active']=int((z>1.e-12).sum())
    distributions={}
    for n in ('finite','memory','instant','balanced','both5','no_cont','no_gate'):
        m=masks[n];distributions[n]=certificate(U[m],S,ids[m])
    distributions['strict_pool']=dict(ids=ids[z>1.e-12],p=np.repeat(1./(z>1.e-12).sum(),(z>1.e-12).sum()))
    raw_s=time.perf_counter()-t
    tracks=[];trains=[];timing={'finite_and_lp':raw_s}
    for wide in (False,True):
        width=67 if wide else 60
        t=time.perf_counter();sol,track=direct(x,y,w,L,winner,wide)
        tracks.extend(track);timing['axis'+str(width)]=time.perf_counter()-t
        for step,coef in sol.items():policies[f'axis{width}_{step}']=coef
        for seed in (-2,-1,1,17):
            t=time.perf_counter();grad,curve=train(x,y,w,L,winner,wide,seed)
            trains.extend(curve);timing[f'adam{width}_{seed}']=time.perf_counter()-t
            for step,coef in grad.items():policies[f'adam{width}_{seed}_{step}']=coef
    arm=policies['axis67_3']
    for n in ('gate','continuation','direction','reset','belief','price','history','flip','round32'):
        dst={k:v.copy()for k,v in arm.items()}
        if n=='gate':dst['gate_0'].fill(1);dst['gate_1'].fill(0)
        if n=='continuation':
            for q in range(4):dst[f'{q}_mean_0'].fill(.1)
        if n=='direction':
            dst['odd_1'][:60]=w['odd_1'];dst['odd_1'][60:]=0
        if n in ('price','belief','reset'):
            bits={'price':1,'reset':4,'belief':8};even=np.array([1,1,1,4,8,8]+[0]*8)
            odd=np.array([1,1,1,2]);i,j=np.triu_indices(14);a0,b0=np.triu_indices(4)
            tagE=np.r_[even,even[i]|even[j],odd[a0]|odd[b0]]
            tagH=np.r_[odd,(odd[:,None]|even).ravel(),np.zeros(7,int)]
            dst['gate_1'][(tagE&bits[n])!=0]=0;dst['odd_1'][(tagH&bits[n])!=0]=0
        if n=='history':dst['odd_1'][60:]=0
        if n=='flip':dst['odd_1']*=-1
        if n=='round32':dst={k:v.astype('f4').astype('f8')for k,v in dst.items()}
        policies['axis_ablate_'+n]=dst
    save('gradient.csv',trains);save('sweeps.csv',tracks);js('timing.json',timing)
    js('choices.json',winners);js('mixtures.json',distributions)
    return policies,distributions,picked
def votes(x,w,L,dist):
    tabs={}
    for n in ('finite','strict_pool','memory','balanced'):
        record=dist[n]
        tab=np.stack([evaluate(x,compile_weights(w,L,i))[0]for i in record['ids']])
        for cutoff in (.50,.75):
            m=np.einsum('k,kir->ir',record['p'],tab)
            tabs['vote_'+n+'_'+str(cutoff)]=np.where(abs(m)>cutoff,np.sign(m),0).astype('i1')
    return tabs
def main():
    hashes();w=parent();L=library(w)
    x=features(read('T'),w);policies,dist,picked=choose(w,L,x,payments(x))
    baseline={k:v for k,v in w.items()}
    np.savez_compressed(O/'readouts.npz',**{n+'__'+k:v for n,q in policies.items()for k,v in q.items()})
    tape={};hist={};arms=None;reports=[];aux={}
    for k in ALL:
        x=features(read(k),w);hist[k]=np.bincount(x.depth,minlength=9)
        if k!='T':assert read('T').mark.max()+311000<x.mark.min()-695000
        codes=batch(x,L);aux[k]=codes
        tabs={}
        for n,q in policies.items():
            tab,a,p,b,d=evaluate(x,q)
            tabs[n]=tab
            if n in picked:assert np.array_equal(a,codes[picked[n]])
            reports.append(dict(panel=k,arm=n,trades=abs(a).sum(),min_gate_distance=abs(p-.9).min(),
                                min_abs_margin=np.min(abs(b+abs(d)))))
        tabs.update(votes(x,w,L,dist))
        tabs.update(wait=np.zeros((x.n,2),'i1'),call_only=np.maximum(tabs['axis67_3'],0),put_only=np.minimum(tabs['axis67_3'],0))
        if arms is None:arms=list(tabs)
        assert arms==list(tabs)
        tape[k+'_table']=np.stack(list(tabs.values()));tape[k+'_acts']=execute(x,tape[k+'_table'])
    np.savez_compressed(O/'frozen.npz',**tape);np.savez_compressed(O/'family.npz',**aux)
    save('margins.csv',reports)
    seal=dict(primary='axis67_3',arms=arms,weight_arms=list(policies),history_depth=hist,anchor_checks=observed_mid(),
              sources={str(p.relative_to(ROOT)):v for p,v in PINS.items()},compiler={k:sha(D/k)for k in SCRIPT},
              files={k:sha(O/k)for k in ('readouts.npz','frozen.npz','family.npz','choices.json','mixtures.json','gradient.csv','sweeps.csv','margins.csv')})
    js('seal.json',seal);print('sealed',len(arms),len(aux),sha(O/'seal.json'))
if __name__=='__main__':main()
