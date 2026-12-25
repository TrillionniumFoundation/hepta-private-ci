"""Audit which events were actually lost by 10-second historical thinning."""
import io,sys,json,base64,zlib
from pathlib import Path
import numpy as np
from run import SOURCE,sha
from dense import recover
from dense_encoding import dense_features
from state import state

def main():
    cfg=json.load(sys.stdin);raw=(Path(cfg['workspace'])/'private.npz').read_bytes();assert sha(raw)==SOURCE
    a=np.load(io.BytesIO(raw),allow_pickle=False);merged=Path(cfg['cache'])/'merged'
    histories,receipts=recover(merged,merged/'public_tick_contract.py',a['raw'],a['anchor'])
    g=state(a['raw'],a['anchor'],a['ix']%4)
    features=[dense_features(p)for p in histories];v={k:np.stack([x[k]for x in features])for k in features[0]}
    result={}
    for part in 'BCF':
        mask=a['part']==part;rows=[]
        for j,barrier in enumerate([.25,.5,1.,2.]):
            old=g['first'][1][:,j*2];new=v['first'][:,j*2]
            oldcount=np.expm1(g['reset_even'][1][:,j*3]);newcount=v['counts'][:,j]
            rows.append(dict(barrier_bp=barrier,changed_first_side=int((old[mask]!=new[mask]).sum()),
                old_no_crossing_became_crossing=int(((old[mask]==0)&(new[mask]!=0)).sum()),
                opposite_first_side=int((old[mask]*new[mask]<0).sum()),
                changed_reset_last_side=int((g['reset_odd'][1][mask,j*2]!=v['reset_odd'][mask,j*2]).sum()),
                sparse_mean_reset_count=float(oldcount[mask].mean()),dense_mean_reset_count=float(newcount[mask].mean())))
        oldvar=np.expm1(g['belief_even'][1][:,0])/300;newvar=np.expm1(v['belief_even'][:,0])/300
        result[part]=dict(rows=int(mask.sum()),barriers=rows,
            dense_to_sparse_variance_ratio_quantiles=np.quantile(newvar[mask]/oldvar[mask],[.1,.5,.9]).tolist())
    blob=json.dumps(dict(source=SOURCE,same_window=True,all_sparse_rows_reproduced=len(histories),parts=result),separators=(',',':'),allow_nan=False).encode()
    out=Path(cfg['output']);out.mkdir(parents=True,exist_ok=False,mode=0o700);(out/'information.json').write_bytes(blob)
    print('RESULT',sha(blob),base64.b64encode(zlib.compress(blob,9)).decode())

if __name__=='__main__':main()
