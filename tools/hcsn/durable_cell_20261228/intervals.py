"""Post-hoc update frequency and two-feature native readout, using fixed historical states."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import tempfile

import numpy as np

from .review import aggregate,controls
from .store import check
from ..online_cell_20261228.audit_online import NativeAffine,native_rows
from ..online_cell_20261228.replay import SIZES


def gated(y,parent,dynamic,span):
    if type(span)!=int or span<=0 or len(y)!=len(parent) or len(y)!=len(dynamic):
        raise ValueError("segment dimensions")
    result = np.empty(len(y))
    live = True
    for j in range(0,len(y),span):
        s = slice(j,j+span)
        result[s] = dynamic[s] if live else parent[s]
        live = np.sum((dynamic[s]-y[s])**2)<np.sum((parent[s]-y[s])**2)
    return result


def factors(mass,bias):
    # alpha_fast * (MEM + LEARN)/2 + alpha_slow * MEM/2.
    if mass.shape!=(len(bias),2) or not np.isfinite(mass).all() or not np.isfinite(bias).all():
        raise ValueError('bad shape or nonfinite')
    return np.column_stack((mass.sum(axis=1)*.5,mass[:,0]*.5,bias)).astype('<f4')


def test(replays,panel_file,size,core,artifacts):
    manifest = json.loads((replays/(size+'.json')).read_bytes())
    check(manifest['panel']==sha256(panel_file.read_bytes()).hexdigest(),'panel mismatch')
    panel = json.loads(panel_file.read_bytes())
    with np.load(replays/(size+'.npz'),allow_pickle=False) as z:
        saved = {k:z[k] for k in ('h','mass','weight','bias','mem','learn','base','inside')}
    for k,v in saved.items():
        check(sha256(v.tobytes()).hexdigest()==manifest['outputs'][k],'input changed')
    width = saved['h'].shape[-1]
    ptr,scored = 0,0
    members = {span:[] for span in (1,2,4,8,16,32,64,128)}
    records = []
    core.reset()
    for i,p in enumerate(panel):
        lane = i%4
        obs = np.array(p['y'])
        n = len(obs)-1
        gold = obs[8:]
        s = slice(ptr,ptr+n)
        mem,learn = saved['mem'][lane],saved['learn'][lane]
        h = saved['h'][i,:n]
        basis = np.stack([mem,learn])
        z = core.linear(h[None],basis,np.zeros(2,'<f4'))[0]
        compact = factors(saved['mass'][s],saved['bias'][s])
        pred = native_rows(core,z,compact[:,:2],compact[:,2])[0]
        direct = np.sum(h*saved['weight'][s],axis=1)+saved['bias'][s]
        check(np.array_equal(direct[7:].clip(0,1),saved['inside'][scored:scored+n-7]),'reference')
        records.append(dict(max_error=float(abs(pred-direct).max()),
                    flips=int(((pred[7:]>=.5)!=(direct[7:]>=.5)).sum())))
        scored += n-7
        ptr += n
        # Keep forecast indices t=7..N-2. The next result is at index t+1.
        hidden = h[7:]
        row,offset = saved['weight'][s][7:],saved['bias'][s][7:]
        parent = saved['base'][i,7:n,lane].astype(float).clip(0,1)
        full = direct[7:].clip(0,1)
        six,pair,p_six,p_all = controls(obs[:-1])
        for span,collection in members.items():
            first = np.arange(len(gold))//span*span
            j = first+7
            held = np.sum(hidden*row[first],axis=1)
            live = np.sum(hidden*row,axis=1)
            fixed = (held+offset[first]).clip(0,1)
            simple = np.sum(six[j]*p_all[j,:6],axis=1)+np.sum(pair[7:]*p_all[j,6:],axis=1)
            flat = np.sum(six[j]*p_six[j],axis=1)
            scores = dict(always=fixed,parent=parent,all_live=full,offset_live=held+offset,
                         row_live=live+offset[first],gated=gated(gold,parent,fixed,span),
                         compact=simple,no_stem=flat,native3=pred[7:])
            loss = {k:float(np.mean((gold-v.astype(float).clip(0,1))**2)) for k,v in scores.items()}
            collection.append(dict(repo=p['repo'],n=len(gold),loss=loss))
    scalars = factors(saved['mass'],saved['bias'])
    check(core.rows==3*ptr and core.macs==ptr*(width*2+2) and scored==1805,'native coverage')
    out = artifacts/(size+'.npy')
    np.save(out,scalars,allow_pickle=False)
    summary = {}
    for span,r in members.items():
        a = aggregate(r)
        f = {k:v['macro'] for k,v in a.items()}
        # Average the two possible orders in which the row and intercept can be refreshed.
        d = f['always']-f['all_live']
        u = .5*((f['always']-f['offset_live'])+(f['row_live']-f['all_live']))
        summary[span] = dict(loss=f,stale_minus_live=d,bias_contribution=u,row_contribution=d-u,
                             gated_minus_always=f['gated']-f['always'])
    return dict(size=size,positions=ptr,scored=scored,
        native_rows=core.rows,native_products=core.macs,new_width=3,full_width=width+1,
        coefficient_bytes=scalars.nbytes,old_bytes=ptr*(width+1)*4,
        max_error=max(r['max_error'] for r in records),flips=sum(r['flips'] for r in records),
        digest=sha256(out.read_bytes()).hexdigest(),intervals=summary)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    for key in ('replay','panel','out'):
        parser.add_argument(key,type=Path)
    parser.add_argument('sizes',choices=SIZES,nargs='+')
    a = parser.parse_args()
    a.out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        core = NativeAffine(tmp)
        for size in a.sizes:
            r = test(a.replay,a.panel,size,core,a.out)
            (a.out/(size+'.json')).write_text(json.dumps(r,indent=2,allow_nan=False)+'\n')
            print(size,r['max_error'],r['flips'],r['intervals'][16],flush=True)
