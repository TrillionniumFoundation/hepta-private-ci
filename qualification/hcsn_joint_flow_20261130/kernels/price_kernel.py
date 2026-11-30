"""Price-derived finite feature maps and a raw equity Gram counterexample."""
import argparse
import hashlib
import io
import itertools
import json
from pathlib import Path
import sys
import time
import zipfile

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.linalg import cho_factor,cho_solve
from scipy.optimize import brentq
from scipy.spatial.distance import cdist,pdist

HERE=Path(__file__).resolve().parent
UP=HERE.parents[1]/'hcsn_reachable_rate_20261130'
sys.path.insert(0,str(UP/'state'))
sys.path.insert(0,str(UP/'dual'))
sys.path.insert(0,str(HERE.parent/'runtime/src/hepta_continuous_spiking'))
from pricing import Contract,Prices
from put_pricing import common_wall_put
from score import direction,normalize

HASHES={'speech':'3c8c83404289c49631605421830872be337d92d887e61798385aacbe9423010d',
        'image':'0d7b054fea010270e9b3f06411c654c5e59547732ad626381980baffe0a23fb0'}
NAMES=['put','gaussian','equity','cubic']

def load_archives(paths):
    data={}
    for mode,path in paths.items():
        if hashlib.sha256(path.read_bytes()).hexdigest()!=HASHES[mode]:
            raise ValueError('source mismatch '+str(path))
        with zipfile.ZipFile(path) as z:
            if mode=='image':
                rows=[np.loadtxt(z.open('optdigits.'+part),delimiter=',') for part in ('tra','tes')]
                tr,y=rows[0][:,:64],rows[0][:,-1].astype(int)
                te,v=rows[1][:,:64],rows[1][:,-1].astype(int)
            else:
                def read(name,n):
                    member=next(k for k in z.namelist() if Path(k).name==name)
                    blocks=[];current=[]
                    for line in z.read(member).splitlines()+[b'']:
                        if line.strip():
                            current.append(line)
                        elif current:
                            seq=np.loadtxt(io.BytesIO(b'\n'.join(current)),ndmin=2)
                            pos=np.linspace(0,len(seq)-1,8);left=pos.astype(int);right=np.minimum(left+1,len(seq)-1)
                            f=(pos-left)[:,None]
                            blocks.append(((1-f)*seq[left]+f*seq[right]).ravel());current=[]
                    if len(blocks)!=n:
                        raise ValueError('incorrect speech group count')
                    return np.stack(blocks),np.repeat(np.arange(10),n//10)
                tr,y=read('Train_Arabic_Digit.txt',6600);te,v=read('Test_Arabic_Digit.txt',2200)
        mean,scale=tr.mean(0),np.maximum(tr.std(0),1e-6)
        data[mode]=((tr-mean)/scale,y,(te-mean)/scale,v)
    return data

def main():
    ap=argparse.ArgumentParser();ap.add_argument('speech_archive',type=Path);ap.add_argument('image_archive',type=Path)
    args=ap.parse_args()
    start=time.perf_counter()
    law=Prices(Contract())
    peak=.4;high=law.equity(peak)
    grid=np.linspace(0,peak,1025);tab=PchipInterpolator(grid,[law.equity(x)/high for x in grid])
    checks=(grid[1:]+grid[:-1:])/2
    spline_err=np.max(abs(tab(checks)-[law.equity(x)/high for x in checks]))
    half=brentq(lambda x:law.equity(x)/high-.5,0,peak)
    build_seconds=time.perf_counter()-start
    edge=law.equity(.5*peak)/high
    d=int(np.floor(1/edge))+1
    cube=np.asarray(list(itertools.product((0.,1.),repeat=d)))
    dist=cdist(cube,cube,'sqeuclidean')
    # At squared Hamming distance >=2 the raw equity gate has zero support.
    eq=tab(peak*np.maximum(0,1-.5*dist))
    parity=(-1.)**cube.sum(1)
    put=common_wall_put(dist,law.boundary,law.gamma)/(law.boundary/law.gamma)
    exact=1-d*edge
    assert abs(np.linalg.eigvalsh(eq)[0]-exact)<1e-11
    cube_rec=dict(dimension=d,vertices=len(cube),edge_similarity=edge,formula_min=exact,
        explicit_min=float(np.linalg.eigvalsh(eq)[0]),parity_min=float(parity@eq@parity/len(cube)),
        put_min=float(np.linalg.eigvalsh(put)[0]),put_analytic_min=float((1-np.exp(-law.gamma))**d),
        squared_feature_min=float(np.linalg.eigvalsh(eq@eq.T)[0]))
    start=time.perf_counter(); data=load_archives({'speech':args.speech_archive,'image':args.image_archive})
    parsing=time.perf_counter()-start;results=[];saved={}
    for seed in [71,137,263]:
        row={'seed':seed,'modalities':{},'retrieval':{}}
        for mode,(tr,y,te,v) in data.items():
            start=time.perf_counter()
            center_ids=np.random.default_rng(seed).choice(len(tr),512,replace=False)
            center=tr[center_ids];distances=pdist(center,'sqeuclidean');median=np.median(distances[distances>0])
            ds=cdist(tr,center,'sqeuclidean')/median;dt=cdist(te,center,'sqeuclidean')/median
            ds_secs=time.perf_counter()-start
            modal=dict(median=median,distance_seconds=ds_secs,methods={})
            band=np.log(2)/law.gamma
            for name in NAMES:
                def encode(z):
                    if name=='put':
                        return common_wall_put(band*z,law.boundary,law.gamma)/(law.boundary/law.gamma)
                    if name=='gaussian':
                        return np.exp(-np.log(2)*z)
                    if name=='equity':
                        return tab(peak*np.maximum(0,1-z*(1-half/peak)))
                    f=np.maximum(0,1-z/2)
                    return f*f*(3-2*f)
                start=time.perf_counter();design=encode(ds);feature_s=time.perf_counter()-start
                start=time.perf_counter()
                mean=design.mean(0);design-=mean
                target=np.eye(10)[y];prior=target.mean(0)
                gram=design.T@design
                ridge=.001*np.trace(gram)/len(gram);gram.flat[::len(gram)+1]+=ridge
                coef=cho_solve(cho_factor(gram),design.T@(target-prior))
                fit_s=time.perf_counter()-start
                start=time.perf_counter();score=(encode(dt)-mean)@coef+prior
                eval_s=time.perf_counter()-start
                saved[f'{mode}_{name}_{seed}']=score
                modal['methods'][name]=dict(acc=float(np.mean(score.argmax(1)==v)),
                    train_features_s=feature_s,head_s=fit_s,eval_s=eval_s,ridge=ridge)
                if name=='gaussian':
                    modal['put_equal_scores_max']=float(abs(score-saved[f'{mode}_put_{seed}']).max())
                    assert modal['put_equal_scores_max']<1e-10
            row['modalities'][mode]=modal
        # Recompute both rankings to expose numerical tie sensitivity at deployment.
        for name in NAMES:
            sim=normalize(saved[f'speech_{name}_{seed}'])@normalize(saved[f'image_{name}_{seed}']).T
            a=direction(sim,data['speech'][3],data['image'][3])
            b=direction(sim.T,data['image'][3],data['speech'][3])
            row['retrieval'][name]=dict(speech_image=a,image_speech=b,macro_ap=(a['macro_ap']+b['macro_ap'])/2)
        results.append(row)
        print(seed,[(n,row['retrieval'][n]['macro_ap']) for n in NAMES],flush=True)
    doc=dict(source=HASHES,ridge_fraction=.001,centers=512,finance_setup_seconds=build_seconds,
             input_seconds=parsing,interp_max_error=float(spline_err),cube=cube_rec,
             results=results)
    (HERE/'results.json').write_text(json.dumps(doc,indent=2)+'\n')
    print(cube_rec)
if __name__=='__main__':
    main()
