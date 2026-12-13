"""Hindsight-only bounds. No training and no selection for later use."""
from score import *
from freeze import certificate
def posthoc():
    s=sealed();f=np.load(O/'family.npz',allow_pickle=False);L=library(parent())
    active=[];complete=[];pass_count=[];floors=[];flips=[]
    for k in ALL:
        x=read(k);a=f[k];y=payments(x);ok=valid(a,y);on=abs(a).sum(1)>0
        active.append(on);complete.append(ok)
        passes=np.zeros(len(a),int);mins=np.zeros(len(a))
        for j in range(0,len(a),2048):
            h=slice(j,j+2048)
            for fee in FEES:
                v=values(x,y,a[h],fee);lo,cell=drift(v,x);passes[h]+=cell.sum(1)
                if fee==.5:mins[h]=lo.min((1,2))
        assert np.array_equal((passes==12),ok&(mins>1e-12))
        floors.append(mins);pass_count.append(passes)
        print(k,ok.sum(),on.sum(),(passes==12).sum(),flush=True)
        if k=='T':
            ids=np.flatnonzero(ok&on&~np.isin(L.spec[:,1],[8,9]))
            up=values(x,y,a[ids],.5);down=values(x,y,-a[ids],.5)
            days=np.unique(x.mark//DAY);assert len(days)==8
            for signals in product((-1,1),repeat=len(days)):
                sign=np.ones(len(x.days),int);sign[np.searchsorted(x.days,days)]=signals
                v=np.where(sign[None,:,None,None]==1,up,down)
                z=matrix(x,v)[0].min(1);i=int(z.argmax())
                flips.append(dict(signs=''.join('+'if j>0 else '-'for j in signals),objective=z[i],positive=int((z>1e-12).sum()),winner=ids[i]))
            save('fixed_sign_stress.csv',flips)
    active=np.array(active);complete=np.array(complete);passed=np.array(pass_count);floor=np.array(floors)
    np.savez_compressed(O/'capacity.npz',complete=complete,active=active,passed=passed,floor=floor)
    stats={};post=passed[1:].sum(0)
    for n,sel in [('all',post>=0),('T_complete_active',complete[0]&active[0]),('T_positive',passed[0]==12),
                  ('T_positive_both5',np.isin(np.arange(L.n),np.flatnonzero((passed[0]==12)&((f['T']==1).sum(1)>=5)&((f['T']==-1).sum(1)>=5))))]:
        stats[n]=dict(size=int(sel.sum()),post_max=int(post[sel].max()),post_positive_panels=(passed[1:,sel]==12).sum(1),
                      post_max_panels=int((passed[1:,sel]==12).sum(0).max()),eligible=int((sel&complete[1:].all(0)).sum()),
                      eligible_active_all=int((sel&complete[1:].all(0)&active[1:].all(0)).sum()),
                      histogram=np.bincount(post[sel],minlength=73))
    stats['sign_fixed']=dict(trials=len(flips),achieve=sum(z['objective']+1e-11>=flips[-1]['objective']for z in flips),
                             observed=flips[-1]['objective'],median=float(np.median([z['objective']for z in flips])))
    js('capacity.json',stats)
    games={}
    for tag,panels in [('joint',ALL),('post',TEST)]:
        off=int(tag=='post');keep=complete[off:].all(0)&active[off:].any(0)
        ids=np.flatnonzero(keep);U=[];S=[]
        for k in panels:
            x=read(k);y=payments(x)
            u,spec=matrix(x,values(x,y,f[k][ids],.5))
            U.append(u);S.extend(spec)
        U=np.concatenate(U,1)
        masks={'all':np.ones(len(ids),bool),'T_complete_active':complete[0,ids]&active[0,ids],
               'T_positive':passed[0,ids]==12,'T_lp_support':np.isin(ids,get('mixtures.json')['finite']['ids']),
               'all_active':active[off:,ids].all(0),'instant':~L.direction[L.spec[ids,1],60:].any(1),
               'memory':L.direction[L.spec[ids,1],60:].any(1)}
        for n,m in masks.items():
            if not m.any():
                games[tag+'_'+n]=dict(count=0);continue
            sys=certificate(U[m],S,ids[m])
            pure=U[m].min(1)
            games[tag+'_'+n]=dict(count=int(m.sum()),pure=float(pure.max()),pure_id=int(ids[m][pure.argmax()]),**sys)
            print(tag,n,m.sum(),pure.max(),sys['lo'],sys['hi'],len(sys['p']),len(sys['d']),flush=True)
        js('games.json',games)
if __name__=='__main__':posthoc()
