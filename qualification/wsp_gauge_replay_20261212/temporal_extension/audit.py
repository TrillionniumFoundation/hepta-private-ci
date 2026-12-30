"""Verify refits with the original price archive inaccessible to the numerical workers."""
import walk as a
from walk import np,e,OUT,DAY,TEST,ALL,BASEMODELS,Box
from pathlib import Path
from fractions import Fraction as Q
import csv,json,itertools,io
def csvread(name):return list(csv.DictReader((OUT/(name+'.csv')).open()))
def direct_packet(db,d):
    train={};ask={}
    for k in 'T'+TEST:
        b='A' if k in 'ND' else k
        time=db[b+'_t'];ix=db[b+'_ix']
        stamp=time//DAY
        split=(stamp<20788 if k=='N' else stamp>=20788 if k=='D' else np.ones(len(time),bool))
        for key,mask in [('hist',(stamp<=d-2)if k!='T' else np.ones(len(time),bool)),('query',stamp==d)]:
            used=mask&split
            if not used.any():continue
            seq=np.flatnonzero(used)
            i=used[ix];newix=np.searchsorted(seq,ix[i]);assert np.array_equal(time[seq][newix],time[ix[i]])
            side=train if key=='hist' else ask
            for name in ('code','cost','post','age','z'):side[k+'_'+name]=db[b+'_'+name][i]
            side[k+'_time']=time[seq];side[k+'_ix']=newix
            if key=='hist':side[k+'_pay']=db[b+'_pay'][seq]
    assert all('pay' not in k for k in ask)
    assert max(int(v.max())for k,v in train.items()if k.endswith('_time'))+1006000<min(v.min()for k,v in ask.items()if k.endswith('_time'))
    return a.encode(train),a.encode(ask)
def gated_rerun():
    # All packed days made by an independent slicing route. During refits no file-backed np.load is permitted.
    packets=[(row,*direct_packet(dbase,int(row['day'])))for row in csvread('folds')]
    a.BASE=a.source()
    real=np.load
    def detached(name,*args,**kwargs):
        if not isinstance(name,io.BytesIO):raise ValueError('detached rerun rejected a file-backed load')
        return real(name,*args,**kwargs)
    count=0;words=0
    try:
        np.load=detached
        train=a.decode_arrays(packets[0][1],a.DATA_FIELDS+('pay',))
        assert set(train)=={'T'}
        static=a.train(a.roster(train),'full_joint')[0]
        past={}
        for row,tr,qr in packets:
            assert a.sha(tr)==row['training_sha'] and a.sha(qr)==row['query_sha']
            d=int(row['day'])
            arm,strict,_,_,_=a.selector(tr,past)
            table,bank,_=a.worker(tr,qr,d,static)
            assert a.sha(a.encode(bank))==row['changed_parameters_sha']
            for n,p in bank.items():assert np.array_equal(p,stored[n])
            words+=sum(x.size for x in bank.values())
            for (k,n),v in table.items():
                assert np.array_equal(v,decisions[f'{d}_{k}_{n}'])
                past[d,k,n]=v.copy();count+=len(v)
                for key,selected in [('prefix_choice',arm),('positive_only',strict)]:
                    chosen=np.zeros_like(v)if selected=='wait' else table[k,selected]
                    assert np.array_equal(chosen,decisions[f'{d}_{k}_{key}'])
    finally:
        np.load=real
    return dict(recompiled_dates=len(packets),array_elements_checked=words,action_slots_checked=count,
                all_masks_equal=True,all_prefix_weights_equal=True,file_backed_numpy_loads_in_refits=0)
def individual(x,w):
    # Evaluate all named counterfactual branches, one state at a time.
    tab=np.zeros((len(x.time),2),np.int8)
    for i,j in enumerate(x.j):
        z=x.z[i]-x.z[i].mean()
        left,right=z[:3],z[6:3:-1]
        cyc=x.mark[i]%DAY/DAY*(np.pi*2);slot=j*(.5*np.pi)
        E=np.r_[.5*(left+right),x.code[i]//2,x.post[i,0],np.log(max(x.post[i,2],1e-12)),
            x.cost[i],np.log1p(x.age[i]),np.cos(cyc),np.sin(cyc),np.cos(2*cyc),np.sin(2*cyc),np.cos(slot),np.sin(slot)]
        O=np.r_[.5*(right-left),2.*(x.code[i]%2)-1.]
        E=((E-w['mu'])/w['s']).clip(-4.,4.);O=(O/w['r']).clip(-4.,4.)
        sq=lambda h:np.outer(h,h)[np.triu_indices(len(h))]/np.sqrt(18.)
        even=np.r_[E,sq(E),sq(O)]
        odd=np.r_[O,np.outer(O,E).ravel()/np.sqrt(18.)]
        def h(key,feat=even):return w[key+'_0']+feat@w[key+'_1']
        p=float(h('gate')[0].clip(.001,.999))
        if p<.90:continue
        tag=str(j)+'_';b=h('even')[0]-x.cost[i]-.10+h(tag+'mean')
        common=p*b+(1.-p)*h(tag+'hole').clip(-8.,0.)
        sign=p*(h('odd',odd)[0]+h(tag+'diff',odd))
        for r in (0,1):
            tab[x.ix[i],r]=[0,1,-1][np.argmax([0.,common[r]+sign[r],common[r]-sign[r]])]
    return tab
def reroute(x,table):
    out=[]
    for ss in range(0,len(x.time),4):
        r=2
        for j in range(4):
            z=table[ss+j,r-1]if r else 0
            out.append(z);r-=abs(z)
    return np.array(out)
def reach(k):
    x=e.read(k);menu=np.zeros((len(x.time),2,3),bool);menu[:,:,0]=True
    for day in sorted(set(x.day)):
        take=x.time//DAY==day
        ask=a.obs(k,a.slice_panel(x,x.h==day))
        for name in BASEMODELS:
            w=dict(a.BASE)
            pre=str(day)+'_'+name+'__'
            w.update({n[len(pre):]:q for n,q in stored.items()if n.startswith(pre)})
            tab=individual(ask,w)
            assert np.array_equal(reroute(ask,tab),decisions[f'{day}_{k}_{name}'])
            for j,v in enumerate([0,1,-1]):menu[take,:,j]|=tab==v
    # Every model is allowed even if previously rejected. Switching with knowledge of
    # all future cash flows is permitted independently at every slot and remaining right.
    Y=e.pay(x);out=[];upper=[]
    for scenario,lag,fee in [('nominal',1,Q(float(.1))),('no_fee',1,Q(0)),('stress',1,Q(1,2))]:
        for day in sorted(set(x.h)):
            cash=Q(0);utility=Q(0);positive=0;offered=0
            for start in np.flatnonzero(x.h==day)*4:
                c=[Q(0)]*3;v=[Q(0)]*3
                for h in [3,2,1,0]:
                    j=start+h;after_c=c;after_v=v;c=[Q(0)];v=[Q(0)]
                    for r in [1,2]:
                        options=[(Q(0),r)]
                        if np.isfinite(Y[j]).all():
                            gross,cost=map(Q,Y[j,lag])
                            for u in [1,-1]:
                                if menu[j,r-1,u]:
                                    price=u*gross-cost-fee;options.append((price,r-1))
                                    positive+=int(price>0);offered+=1
                        c.append(max(reward+after_c[left]for reward,left in options))
                        v.append(max(max(-4,min(4,reward+Q(15,16)*after_v[left]))for reward,left in options))
                cash+=c[2];utility+=v[2]
            out.append(dict(panel=k,case=scenario,day=day,rights_options=offered,positive=positive,
                      cash_upper=float(cash),utility_upper=float(utility),hours=np.sum(x.h==day)))
            if k=='D'and scenario=='nominal':assert cash==utility==0
    return out
def stress():
    tapes={}
    for k in TEST:
        x=e.read(k);y=e.pay(x);ds=np.unique(x.h)
        keep=np.array([~np.isin(x.h,z)for z in itertools.combinations(ds,2)])
        for n in ALL:
            z=np.concatenate([decisions[f'{day}_{k}_{n}']for day in ds])
            tapes[k,n]=z
            assert np.all(abs(z.reshape(-1,4)).sum(1)<=2)
    err=0.
    for row in csvread('stress'):
        k,n=row['panel'],row['arm'];t=tapes[k,n];x=e.read(k);y=e.pay(x)
        lag=[1,250,1000].index(int(row['delay']));fee=float(row['fee'])
        g,c=y[:,lag].T
        pnl=np.where(t!=0,t*g-c-fee,0.)
        assert int(row['holes'])==np.sum(~np.isfinite(pnl))
        v=np.zeros(x.hr)
        for j in [3,2,1,0]:v=np.fmax(-4,np.minimum(4,pnl[j::4]+15*v/16))
        m=np.nansum(pnl.reshape(-1,4),1)
        keep=np.array([~np.isin(x.h,z)for z in itertools.combinations(np.unique(x.h),2)])
        cu=np.min(keep@m/keep.sum(1));vu=np.min(keep@v/keep.sum(1))
        assert (cu>0 and vu>0 and int(row['holes'])==0)==bool(int(row['passed']))
        err=max(err,abs(cu-float(row['known_cash_floor'])),abs(vu-float(row['utility_floor'])))
    assert err<1.e-10
    return err
if __name__=='__main__':
    a.pinned();p=json.loads((OUT/'manifest.json').read_text())
    assert p['words']==e.sha(OUT/'words.npz')and p['actions']==e.sha(OUT/'decisions.npz')
    dbase=dict(np.load(a.INP));stored=dict(np.load(OUT/'words.npz'));decisions=dict(np.load(OUT/'decisions.npz'))
    proof=gated_rerun();print(proof,flush=True)
    menus=[r for k in TEST for r in reach(k)];e.save('switch_upper',menus)
    proof.update(counterfactual_rows=sum(e.read(k).nt for k in TEST)*len(BASEMODELS),
                 max_score_error=stress(),cells=len(csvread('stress')),validator=e.sha(__file__))
    print(proof);e.report('verified',proof)
