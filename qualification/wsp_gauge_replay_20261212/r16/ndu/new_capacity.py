"""Post-release diagnostics on the frozen family. No choice or model refitting."""
from supplement import *
from game import valid,values,drift,matrix
from freeze import certificate
from audit import verify_family
def exposure(device):
    new=get('new_seal.json');v=device/'new.npz';settled=device/'settlements.npz'
    assert sha(v)==new['inputs'] and sha(settled)==get('new_verified.json')['payout']
    f=np.load(O/'new_family.npz',allow_pickle=False);u=np.load(v,allow_pickle=False);y=np.load(settled,allow_pickle=False)
    inputs={};pays={};forecasts={}
    for k in 'BCF':
        x=extract(k,u);p=y[k+'_pay'];sample=np.load(device/(k+'.npz'),allow_pickle=False)
        assert np.array_equal(p,sample[k+'_pay'],equal_nan=True)
        assert np.array_equal(y[k+'_missing'],sample[k+'_missing']) and np.array_equal(y[k+'_outcome'],sample[k+'_outcome'])
        inputs[k]=x;pays[k]=p;forecasts[k]=f[k]
    return inputs,pays,forecasts
def partial(x,y,a):
    passes=np.zeros(len(a),int);floors=np.zeros((len(a),2));ok=valid(a,y)
    for j in range(0,len(a),2048):
        h=slice(j,j+2048)
        for fee in FEES:
            v=values(x,y,a[h],fee);floor,b=drift(v,x)
            passes[h]+=b.sum(1)
            if fee==.5:floors[h]=floor.min(1)
    assert np.array_equal(passes==12,ok&(floors>1.e-12).all(1))
    return dict(passes=passes,active=abs(a).sum(1)>0,trades=abs(a).sum(1),complete=ok,margin=floors.min(1))
def all90():
    raw=[r for f in ('new_strata.csv','new_dual_panel.csv')for r in csv.DictReader((O/f).open())]
    summary=[];pos=[]
    for k in 'BCF':
        for group in sorted({q['stratum']for q in raw if q['panel']==k}):
            items=[r for r in raw if r['panel']==k and r['stratum']==group]
            assert len(items)==90 and len({r['arm']for r in items})==90
            ok=[r for r in items if r['passed']!=''];counts=np.array([int(r['passed'])for r in ok])
            summary.append(dict(panel=k,stratum=group,arms=len(items),applicable=len(ok),any_pass=int((counts>0).sum()),
                           all_pass=int((counts==12).sum()),cells_pass=int(counts.sum()),best=int(counts.max(initial=0))))
            pos.extend(r for r in ok if int(r['passed'])>0)
    save('new_90_arms.csv',raw);save('new_90_summary.csv',summary)
    if pos:save('new_90_positive.csv',pos)
    print([t for t in summary if t['stratum']=='all'],flush=True)
def main(device):
    sealed();xs,yp,f=exposure(device);all90()
    for k in 'BCF':verify_family(xs[k],f[k])
    capacity=np.load(O/'capacity.npz',allow_pickle=False);pos=capacity['passed'][0]==12
    eligible=capacity['complete'][0]&capacity['active'][0]
    scans={};doc=[];flags={}
    for k in 'BCF':
        x=xs[k];y=yp[k];a=f[k]
        variants={'all':np.ones(x.hr,bool)}
        if k=='F':
            variants.update(later_UTC=x.h>20776,from_december=x.h>=20788,before_december=x.h<20788,fresh=x.fresh)
        for n,keep in variants.items():
            b=B(key=k,h=x.h[keep],hr=int(keep.sum()),days=np.unique(x.h[keep]));slots=np.repeat(keep,4)
            stats=partial(b,y[slots],a[:,slots]);tag=k+'__'+n
            flags[tag]=stats['passes']==12
            for j,v in stats.items():scans[tag+'__'+j]=v
            for group,mask in [('all',pos|~pos),('T_active_complete',eligible),('T_pass',pos)]:
                p=stats['passes'][mask];complete=stats['complete'][mask];positive=p==12
                best=float(stats['margin'][mask][complete].max())if complete.any()else None
                doc.append(dict(panel=k,stratum=n,family=group,programs=len(p),complete=int(complete.sum()),
                           any_pass=int((p>0).sum()),all_pass=int(positive.sum()),best_cells=int(p.max()),best_margin=best,
                           both_directions=int(((p==12)&(a[mask][:,slots]==1).any(1)&(a[mask][:,slots]==-1).any(1)).sum())))
            print(tag,doc[-3],flush=True)
    save('new_capacity.csv',doc);np.savez_compressed(O/'new_capacity.npz',**scans)
    tests={};groups={'F_all':['F__all'],'F_time':['F__before_december','F__from_december'],
        'F_fresh':['F__all','F__fresh'],'BCF':['B__all','C__all','F__all'],'all_F':['F__all','F__later_UTC','F__from_december','F__before_december','F__fresh']}
    for name,names in groups.items():
        z=np.logical_and.reduce([flags[k]for k in names])
        tests[name]=dict(all=int(z.sum()),T_pass=int((z&pos).sum()),T_complete_active=int((z&eligible).sum()))
    js('new_overlap.json',tests)
    print('overlap',tests,flush=True)
    x=xs['F'];y=yp['F'];a=f['F']
    ids=np.flatnonzero(valid(a,y)&(abs(a).sum(1)>0))
    U,S=matrix(x,values(x,y,a[ids],.5));games={}
    for name,mask in [('F_all',ids>=0),('F_T_complete',eligible[ids]),('F_T_pass',pos[ids])]:
        if not mask.any():continue
        z=certificate(U[mask],S,ids[mask]);z['pure']=float(U[mask].min(1).max())
        games[name]=z;print('F oracle',name,z['pure'],z['lo'],z['hi'],flush=True)
    js('new_games.json',games)
if __name__=='__main__':
    parser=ArgumentParser();parser.add_argument('device',type=Path);main(parser.parse_args().device)
