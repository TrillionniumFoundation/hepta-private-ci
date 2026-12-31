"""Preliminary grouped clip-grid comparison using ordinary arithmetic only."""
import numpy as np
from grid_head import temporal,write_head,hit,response
from grid_aperture import maps,compact

KINDS=('area','motion','red','symmetric','contour','spectral')
def scan(z):
    valid=z['valid'][:,1]
    a=z['meta'][valid];k=a[:,0]%5;y=a[:,2];dt=z['T'][valid]
    assert set(k.tolist())=={2,3,4}and len(z['meta'])==3300
    views=maps(z['V'][valid]);rows=[]
    for kind in KINDS:
        all_ticks=compact(*views,kind)
        for offset in (-4,-2,0,2,4):
            for bank in ('cos3','cos5'):
                x=all_ticks[:,4+offset:16+offset].astype(float)
                u=temporal(x,dt,bank)
                for reg in (.025,.25,2.):
                    scores=np.zeros((len(k),4))
                    for j in range(2,5):
                        train=k!=j
                        w=write_head(u[train],y[train],reg)
                        scores[~train]=response(w,u[~train])
                    ok=hit(scores,y)
                    rows.append(dict(kind=kind,offset=offset,bank=bank,reg=reg,total=int(ok.sum()),
                         folds=[int(ok[k==j].sum())for j in range(2,5)]))
        print(max([r for r in rows if r['kind']==kind],key=lambda r:r['total']),flush=True)
    return dict(n=len(k),candidates=sorted(rows,key=lambda r:-r['total']))
if __name__=='__main__':
    import sys
    from grid_audio_scan import save
    save(sys.argv[2],scan(np.load(sys.argv[1],allow_pickle=False)))
