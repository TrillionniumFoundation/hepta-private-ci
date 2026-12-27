"""Post-hoc attribute timing, side and timing/side upper bounds on one UTC day."""
from rectangles import *
import bi5_r13 as source
from datetime import date
from dataclasses import replace


def report(x, z):
    v=totals(x,z[None])[0].sum(0)
    return {'passed':int(((v[:,2]>=v[:,1])&(v[:,3]==0)&(v[:,0]>0)&(v[:,1]>0)).sum()),
            'cash':float(v[5,0]),'utility':float(v[5,1]),'max_holes':int(v[:,3].max()),
            'trades':int(abs(z[:,:,5]).sum()),'double':int((abs(z[:,:,5]).sum(1)==2).sum()),
            'min_cash_known':float(v[:,0].min()), 'min_lower':float(v[:,1].min())}


def denser(ticks,x):
    # Keep the first and last samples of the original window and recompute
    # just the two event bits on every unambiguous timestamp group inside it.
    day0=(date(2026,12,14)-date(1970,1,1)).days*86400000
    groups=[]
    for h in range(5,16):
        files=[p for p in (ticks/f'{h:02}h_ticks.bi5',ticks/f'2026-12-14-{h:02}.bi5') if p.is_file()]
        check(len(files)==1)
        groups.extend(source.decode(files[0].read_bytes(),day0+h*3600000)[0])
    t=np.array([g[0] for g in groups])
    bits=[]
    for n,at in enumerate(x.time[x.idx]):
        short=source.history(groups[t.searchsorted(at-900000):t.searchsorted(at,side='right')],at)
        check(source.features(short)[0]==x.code[n])
        dense=groups[t.searchsorted(short[0][0]):t.searchsorted(short[-1][0],side='right')]
        check(all(s[1]>0 for s in dense))
        bits.append(source.features(dense)[0])
    return np.array(bits)


def free_selection(ob, book, free_side):
    # Independent perfect hindsight per hour and scenario. Maximize each metric
    # separately. No deployment claim and no parameter fit.
    _,live,premium,cost=ob
    _,first,_,_,second,_,_=book
    h=len(first)
    cash=np.zeros((h,12))
    nd=np.zeros_like(cash)
    for i in range(4):
        p1=(abs(premium[:,i]) if free_side else first[:,i,None]*premium[:,i])-cost[:,i]-FEES
        p1=np.where(live[:,i,None] & np.isfinite(p1),p1,-np.inf)
        cash=np.maximum(cash,p1)
        nd=np.maximum(nd,G**i*p1.clip(-4,4))
        for j in range(i+1,4):
            p2=(abs(premium[:,j]) if free_side else second[:,i,j]*premium[:,j])-cost[:,j]-FEES
            ok=live[:,j,None]&np.isfinite(p2)&np.isfinite(p1)
            if not free_side:
                ok&=second[:,i,j]!=0
            cash=np.maximum(cash,np.where(ok,p1+p2,0))
            value=G**i*(p1+G**(j-i)*p2.clip(-4,4)).clip(-4,4)
            nd=np.maximum(nd,np.where(ok,value,0))
    return {'nominal_cash':float(cash[:,5].sum()),'nominal_utility':float(nd[:,5].sum()),
            'worst_scenario_cash':float(cash.sum(0).min()),'worst_scenario_utility':float(nd.sum(0).min())}


def run(archive,ticks):
    model,p,record=load(archive,ticks)
    result={}
    for k in CLOCKS:
        x=p['N'+k]
        ob=observe(x,model)
        tab,live,g,c=ob
        book=tables(ob,-1,-1)
        z=fr.forward(x,tab.reshape(-1,258,2),'transfer')
        first=z*(np.cumsum(abs(z),axis=1)==1)
        # A higher reward weakly improves every ancestor utility in a fixed schedule.
        # Preserve positions with an exact gross tie; no fee-free disappearance.
        free=np.where(z==0,0,np.where(g>0,1,np.where(g<0,-1,z)))
        costs=fr.forward(x,tab.reshape(-1,258,2),'no_credit')
        controls={a:report(x,v) for a,v in [('locked',z),('first_only',first),
                    ('credit_off',costs),('ex_post_side_at_same_times',free),
                    ('reverse_all_at_same_times',-z)]}
        check(controls['locked']['passed']==record['clocks'][k]['arms']['transfer']['passed'])
        dense=denser(ticks,x)
        for name,bits in [('dense_first',1),('dense_reset',2),('dense_both',3)]:
            local=replace(x,code=(dense&bits)|(x.code&(3^bits)))
            move=fr.forward(local,fr.evaluate_features(local,model),'transfer')
            controls[name]=dict(report(local,move),changed_slots=int((move!=z).sum()))
        matching={}
        for name,mask in [('all',live), ('open',z[:,:,5]!=0)]:
            mask=mask & np.isfinite(g[:,:,5]) & (g[:,:,5]!=0)
            proxy=np.zeros(live.size)
            proxy[x.idx]=2*(x.code%2)-1
            proxy=proxy.reshape(live.shape)
            matching[name]={'priced_nonzero':int(mask.sum()),
                            'side_correct':int(((proxy*g[:,:,5]>0)&mask).sum())}
        gate=book[0]+fr.TRANSFER[0]
        result[k]={'observed':int(live.sum()),'dense_first_changes':int(((x.code^dense)&1).sum()),
                   'dense_reset_changes':int(((x.code^dense)>>1).sum()),'gate_possible':int((gate>0).sum()),
                   'gate_best_margin':float(gate.max()),'side_proxy':matching,'controls':controls,
                   'ex_post_timing':free_selection(ob,book,False),
                   'ex_post_timing_and_side':free_selection(ob,book,True)}
    return result


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2])),indent=1,allow_nan=False))
