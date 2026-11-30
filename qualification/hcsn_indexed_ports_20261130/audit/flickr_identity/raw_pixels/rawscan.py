"""Immutable two-aperture image acquisition and true finite-bond conditioning on source JPEGs."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile

import numpy as np
from PIL import Image
from scipy.integrate import cumulative_simpson
from scipy.interpolate import CubicHermiteSpline, PchipInterpolator
from scipy.special import expit, ndtr


ARMS=('original','without_equity','without_credit','brownian','logistic',
      'without_feedback','direct_mean','direct_halves')
ELIGIBLE=('brownian','logistic','direct_mean','direct_halves')
GAMMAS=(1.,.70,1.40)
NTRAIN=6000
REG=.10


def sha_file(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for x in iter(lambda:f.read(1048576),b''):h.update(x)
    return h.hexdigest()


def acquire(archive,files):
    name_to_member={}
    hashes=[]
    out=np.empty((len(files),len(GAMMAS),384,2),dtype='f4')
    with zipfile.ZipFile(archive) as z:
        for f in z.infolist():
            name=Path(f.filename).name
            if name.endswith('.jpg') and not name.startswith('._') and '__MACOSX' not in f.filename:
                if name in name_to_member:raise ValueError('duplicate release JPEG')
                name_to_member[name]=f
        for i,name in enumerate(files):
            body=z.read(name_to_member[name]);hashes.append(hashlib.sha256(body).hexdigest())
            with Image.open(io.BytesIO(body)) as im:
                img=np.asarray(im.convert('RGB').resize((64,64),Image.Resampling.BILINEAR),dtype='f8')/255.
            for a,gamma in enumerate(GAMMAS):
                # Transform all sensor pixels before reducing each aperture to a single intensity.
                tiles=(img**gamma).reshape(8,8,8,8,3).transpose(0,2,1,3,4)
                left=tiles[:,:,:,:4].mean(axis=(2,3))
                right=tiles[:,:,:,4:].mean(axis=(2,3))
                upper=tiles[:,:,:4,:].mean(axis=(2,3))
                lower=tiles[:,:,4:,:].mean(axis=(2,3))
                out[i,a]=np.stack([np.stack([left,right],axis=-1),
                                     np.stack([upper,lower],axis=-1)],axis=2).reshape(384,2)
    return out,hashes


def hitting(z):
    mu=-.25
    return ndtr(-z-mu)+np.exp(-2*mu*z)*ndtr(mu-z)


def physical_models(table):
    knots=table['knots'];x=np.linspace(0,1.10,12289)
    equity=CubicHermiteSpline(knots,table['equity'],table['equity_slope'])(x)
    debt=CubicHermiteSpline(knots,table['credit'],table['credit_slope'])(x)
    assert np.min(equity)>-1.e-9 and np.min(debt)>0
    transforms={}
    for arm,ke,kl in [('original',.025,.018),('without_equity',0,.018),('without_credit',.025,0),('brownian',0,0)]:
        variance=.22**2+4*(ke*equity+kl*debt)
        y=cumulative_simpson(1/np.sqrt(variance),x=x,initial=0.)
        transforms[arm]=PchipInterpolator(x,y,extrapolate=False)
    target=transforms['original'](.38)
    curves={}
    for arm,z in transforms.items():
        scale=target/z(.38)
        curves[arm]=lambda margin,z=z,scale=scale:hitting(z(margin)*scale)
    h=curves['original'];at=float(h(.38));delta=1.e-5
    deriv=float((h(.38+delta)-h(.38-delta))/(2*delta))
    slope=deriv/(at*(1-at))
    offset=np.log(at/(1-at))
    curves['logistic']=lambda v: expit(offset+slope*(v-.38))
    return curves,dict(asset_wall=table['boundary'],strict_debt_wall_slopes=[table['compatibility']['bond_active_log_derivative'],
                    table['compatibility']['bond_default_log_derivative']],base_q=at,
                    base_derivative=deriv,logistic_slope=slope,all_arm_reference_probabilities={k:float(v(.38)) for k,v in curves.items()})


def represent(halves,arm,curves,reverse=False):
    s1=halves[:,:,int(reverse)];s2=halves[:,:,1-int(reverse)]
    if arm=='direct_mean':return (.5*(s1+s2)).astype('f8')
    if arm=='direct_halves':return np.concatenate((s1,s2),axis=1).astype('f8')
    x1=.38+.22*(2*s1.astype('f8')-1);x2=.38+.22*(2*s2.astype('f8')-1)
    if arm=='without_feedback':return curves['original'](x2)
    h=curves[arm]
    prior=h(x1)
    no=(1+x2)*np.exp(.06)-1;yes=(1+x2)*np.exp(-.06)-1
    if yes.min()<0:raise ValueError('aperture support crossed before its start')
    return (1-prior)*h(no)+prior*h(yes)


def normalization(x):
    return x.mean(0),np.maximum(x.std(0),1.e-7)


def inverse(cov):
    val,vec=np.linalg.eigh(cov)
    return (vec/np.sqrt(np.maximum(val,0)+REG))@vec.T


def language(y):
    mean,sd=normalization(y)
    y=(y-mean)/sd
    white=inverse(y.T@y/len(y))
    return mean,sd,white,y


def estimate(image,text_state):
    mean,sd=normalization(image)
    x=(image-mean)/sd
    ym,ys,b,y=text_state
    a=inverse(x.T@x/len(x))
    cross=x.T@y.reshape(len(x),5,-1).mean(axis=1)/len(x)
    u,s,vt=np.linalg.svd(a@cross@b,full_matrices=False)
    wi=a@u[:,:32];wt=b@vt[:32].T
    im,isd=normalization(x@wi);tm,tsd=normalization(y@wt)
    return dict(x_mean=mean,x_sd=sd,y_mean=ym,y_sd=ys,wi=wi,wt=wt,
                im_mean=im,im_sd=isd,te_mean=tm,te_sd=tsd,spectrum=s[:32])


def project(x,y,w):
    img=(((x-w['x_mean'])/w['x_sd'])@w['wi']-w['im_mean'])/w['im_sd']
    txt=(((y-w['y_mean'])/w['y_sd'])@w['wt']-w['te_mean'])/w['te_sd']
    return img,txt


def write_info(path,body):
    encoded=(json.dumps(body,sort_keys=True,indent=2,ensure_ascii=False)+'\n').encode()
    if not path.exists():path.write_bytes(encoded)
    if path.read_bytes()!=encoded:raise ValueError('immutable result changed')


def run(opt):
    root=opt.root;sys.path.insert(0,str(root));import paired
    dest=opt.output;dest.mkdir(parents=True,exist_ok=True)
    names=(root/'names.txt').read_text().splitlines()
    if len(names)!=8000 or len(set(names))!=8000:raise ValueError('source identity')
    table=json.loads(opt.table.read_bytes());curves,physics=physical_models(table)
    src_hash=sha_file(Path(__file__));inputs=dict(code=src_hash,table=sha_file(opt.table),names=sha_file(root/'names.txt'),
                      captions=sha_file(opt.words),archive=sha_file(opt.archive))
    if inputs['table']!=opt.expected_table_sha256:raise ValueError('strict financial reference table changed')
    y=paired.lexical(root/'names.txt',opt.words)
    if opt.mode=='fit':
        feat,dig=acquire(opt.archive,names[:7000]);lang=language(y[:30000]);valid={}
        for arm in ARMS:
            train=represent(feat[:6000,0],arm,curves)
            weights=estimate(train,lang)
            wf=dest/(arm+'.npz')
            np.savez_compressed(wf,**weights)
            candidates=[]
            for i,g in enumerate(GAMMAS):
                q=represent(feat[6000:,i],arm,curves)
                met,_=paired.ranks(*project(q,y[30000:35000],weights))
                candidates.append(met)
            valid[arm]=dict(weights=sha_file(wf),image_dim=train.shape[1],dev=candidates,average_r5=np.mean([m['5']['mean'] for m in candidates]))
            print('fitted',arm,valid[arm]['average_r5'],flush=True)
        chosen=max(ELIGIBLE,key=lambda arm:valid[arm]['average_r5'])
        write_info(dest/'selection.json',dict(inputs=inputs,physics=physics,selected_nonprice=chosen,arms=valid,
                    train_names_sha256=hashlib.sha256(('\n'.join(names[:6000])+'\n').encode()).hexdigest(),
                    fit_dev_source_pixel_sha256=hashlib.sha256(('\n'.join(dig)+'\n').encode()).hexdigest()))
        return
    sel=json.loads((dest/'selection.json').read_bytes());assert inputs==sel['inputs'] and sha_file(dest/'selection.json')==opt.seal
    feat,dig=acquire(opt.archive,names[7000:])
    by={};scores={}
    for arm in ARMS:
        wf=dest/(arm+'.npz');assert sha_file(wf)==sel['arms'][arm]['weights'];w=np.load(wf)
        for i,g in enumerate(GAMMAS):
            k=arm+'_'+str(g);vec=represent(feat[:,i],arm,curves);m,per=paired.ranks(*project(vec,y[35000:],w));scores[k]=m;by[k]=per
        vr=represent(feat[:,0],arm,curves,True)
        m,per=paired.ranks(*project(vr,y[35000:],w));scores[arm+'_reverse']=m;by[arm+'_reverse']=per
        by[arm+'_exposures']=np.mean([by[arm+'_'+str(g)] for g in GAMMAS],axis=0)
    boot=np.random.default_rng(81306).integers(0,1000,(5000,1000))
    comparisons={}
    for arm in ARMS:
        d=by['original_exposures'][:,1]-by[arm+'_exposures'][:,1]
        diff=(by['original_1.0'][:,1]-by['original_reverse'][:,1])-(by[arm+'_1.0'][:,1]-by[arm+'_reverse'][:,1])
        comparisons[arm]=dict(difference=float(d.mean()),bootstrap95=np.quantile(d[boot].mean(1),[.025,.975]).tolist(),
                       reversal_interaction=float(diff.mean()),reversal_bootstrap95=np.quantile(diff[boot].mean(1),[.025,.975]).tolist())
    best=sel['selected_nonprice'];primary=comparisons[best]
    per=dest/'test-per-image.npz';np.savez_compressed(per,**by)
    write_info(dest/'test.json',dict(selection_seal=opt.seal,inputs=inputs,metrics=scores,average_held_r5={a:float(by[a+'_exposures'][:,1].mean()) for a in ARMS},
                    paired_against_original=comparisons,primary_comparator=best,primary=primary,primary_pass=bool(primary['difference']>=.0025 and primary['bootstrap95'][0]>0),
                    test_pixel_source_sha256=hashlib.sha256(('\n'.join(dig)+'\n').encode()).hexdigest(),
                    per_image_sha256=sha_file(per)))
    print('held',best,primary,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('root','archive','words','table','output'):p.add_argument(name,type=Path)
    p.add_argument('mode',choices=('fit','test'));p.add_argument('--expected-table-sha256',required=True);p.add_argument('--seal',default='')
    run(p.parse_args())
