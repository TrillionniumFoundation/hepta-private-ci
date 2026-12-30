"""Exact counterfactual error attribution. Each state has unit mass before conditioning."""
from core import *
TERMS=('mse','paid_piece','hole_piece','level','odd_now','odd_future','cross',
       'level_paid','level_hole','odd_paid','odd_hole','odd_scale','odd_wrong_sign',
       'blind_risk','even_blind_risk','now_path','later_path','mixed_path','off_path',
       'energy','alignment2','complete_piece','incomplete_piece',
       'paid_mse','all3_mse','live_all3_mse','immediate_mse','immediate_even','immediate_odd')
REF={'T_paid':'T_paid_constant','T_paid_constant':'T_paid_constant','T_direct':'T_constant','T_constant':'T_constant'}
REF.update({n:'T_constant' for n in FACTOR})
def surface(t,f,bank):
    X=matrix(t,f)
    names=list(bank)+list(REF)
    res={name:{k:np.zeros(f.n)for k in TERMS}for name in names}
    masses={k:np.zeros(f.n)for k in ('paid','all3','live_all3','live','off','hole')}
    details=[];raw={};sumY=0
    for j in range(4):
        count=len(ordered(j))-1
        for b in bundles(j):
            a=path(t,b);c=path(f,b);sizes=len(b.ids);r=c.r;w=sizes/count
            truth=walsh(c.y,b);sumY+=c.y.size
            q={n:arm['q'+str(j)].reshape(len(r),-1,3)[:,b.ids]*4 for n,arm in bank.items()}
            q.update(fit_q(X,a,c));q.update(factor(X,a,c,q))
            paid=c.good;live=c.live.any(1)
            valid=c.complete[:,None]&c.live.all(1)[:,None]
            gates=dict(paid=paid,all3=c.complete[:,None],live_all3=valid,live=live[:,None],off=~live[:,None],hole=~paid)
            for k,mask in gates.items():masses[k][r]+=mask.mean(1)*w
            immediate=b.pos==(0,)
            for n,v in q.items():
                z=walsh(v,b);e=(z-truth)**2;base=q[REF.get(n,'constant')]
                odd=e[:,1:1+len(b.pos)].sum(1);level=e[:,0]
                raw_err=(v-c.y)**2;err=raw_err.mean(1)
                assert abs(err-e.sum(1)).max()<1e-11
                slope=truth[:,1:1+len(b.pos)]
                estimate=z[:,1:1+len(b.pos)]
                scale=((abs(estimate)-abs(slope))**2).sum(1)
                sign=4*np.maximum(0,-estimate*slope).sum(1)
                assert abs(scale+sign-odd).max()<1e-11
                q0=e[:,1] if b.pos[0]==0 else 0*odd
                blind=(slope*slope).sum(1)
                no_sign=(truth[:,1:]**2).sum(1)
                values=dict(mse=err,paid_piece=err*paid,hole_piece=err*~paid,level=level,
                            odd_now=q0,odd_future=odd-q0,cross=e[:,3:].sum(1),
                            level_paid=level*paid,level_hole=level*~paid,odd_paid=odd*paid,odd_hole=odd*~paid,
                            odd_scale=scale,odd_wrong_sign=sign,blind_risk=blind,even_blind_risk=no_sign,
                            now_path=err*immediate,later_path=err*(b.pos[0]!=0),mixed_path=err*(b.pos[0]==0 and not immediate),
                            off_path=err*~live[:,None],energy=((v-base)**2).mean(1),
                            alignment2=(2*(c.y-base)*(v-base)).mean(1),complete_piece=err*c.complete[:,None],
                            incomplete_piece=err*~c.complete[:,None],paid_mse=err*paid,all3_mse=err*c.complete[:,None],
                            live_all3_mse=err*valid,immediate_mse=err*immediate,immediate_even=level*immediate,immediate_odd=odd*immediate)
                for k,elem in values.items():
                    res[n][k][r]+=elem.mean(1)*(1 if k.startswith('immediate_')else w)
                raw[n+'__'+str(j)+'_'+''.join(map(str,b.pos))]=v.copy()
            raw['target__'+str(j)+'_'+''.join(map(str,b.pos))]=c.y
            details.append(dict(j=j,positions=' '.join(map(str,b.pos)),T_states=len(a.r),
                                T_complete=int(a.complete.sum()),F_states=len(c.r),F_complete=int(c.complete.sum()),
                                F_after_T_complete=int((c.complete&f.after[r]).sum())))
    assert sumY+3*f.n==23556
    assert abs(masses['hole']+masses['paid']-1).max()<1e-12
    for n,v in res.items():
        for k,denom in [('paid_mse','paid'),('all3_mse','all3'),('live_all3_mse','live_all3')]:
            mass=masses[denom];v[k]=np.divide(v[k],mass,out=np.full(f.n,np.nan),where=mass>0)
        for keys in [('paid_piece','hole_piece'),('complete_piece','incomplete_piece'),
                     ('level','odd_now','odd_future','cross'),('now_path','later_path','mixed_path')]:
            assert abs(sum(v[k]for k in keys)-v['mse']).max()<1e-11
        b=res[REF.get(n,'constant')]['mse']
        assert abs(v['mse']-b-v['energy']+v['alignment2']).max()<1e-11
        assert abs(v['immediate_mse']-v['immediate_even']-v['immediate_odd']).max()<1e-11
    with (SRC/'F_forecasts.csv').open()as stream:
        for row in csv.DictReader(stream):
            if row['group']not in ('all','later_UTC'):continue
            mask=f.after if row['group']=='later_UTC'else np.ones(f.n,bool)
            for k,col in [('mse','q_error'),('paid_mse','q_complete')]:
                assert abs(avg(res[row['arm']][k][mask])-float(row[col]))<1e-11
    rows=[];support=[]
    for stage,mask in strata(f).items():
        support.append(dict(stage=stage,states=mask.sum(),dates=np.unique(f.day[mask]).size,
                            hours=np.unique(f.ix[mask]//4).size,
                            paid_states=(mask&(masses['paid']>0)).sum(),all3_states=(mask&(masses['all3']>0)).sum(),
                            live_all3_states=(mask&(masses['live_all3']>0)).sum(),**{k:avg(x[mask])for k,x in masses.items()}))
        for n,m in res.items():
            rows.append(dict(stage=stage,arm=n,states=mask.sum(),**{k:avg(v[mask])for k,v in m.items()}))
    save('support',support);save('surface',rows);save('design',details)
    np.savez_compressed(DST/'q.npz',**raw)
    return res
if __name__=='__main__':
    t,f=inputs();surface(t,f,archive())
