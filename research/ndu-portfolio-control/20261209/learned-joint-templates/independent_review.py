"""Complete audit of group exclusion, source draws, deployed integer laws, delivery and full-joint scoring.
No imports from the study implementation; no refit or generated output.
"""
import csv
import gzip
import hashlib
import json
import math
import re
import wave
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path

import numpy as np
from PIL import Image

B=Path('/home/qian-qi/HeptaRuntimeTasks/ndu-portfolio-audit-20261208-456586')
R=B/'conditional-joint-template-delivery-v1';original=Path('/home/qian-qi/HeptaRuntimeTasks/ndu-output-portfolio-456586c72ec9/proper-learning-kaggle-qualification-readback-v1/retained/original-data/qualification')
U=2**48; KD=3*2**192;arms=('fit_prior','initial_32','initial_40','final_32','final_40')
def ck(v,t):
    if not v:raise ValueError(t)
def hdat(b):return hashlib.sha256(b).hexdigest()
def j(p):return json.loads(p.read_bytes())
def frac(p):return Q(int(p[0]),int(p[1]))
def sample(n,keys):
    for attempt in range(256):
        digest=hashlib.sha256(json.dumps(['hepta-joint-template-delivery-v1',*keys,attempt],separators=(',',':'),ensure_ascii=True).encode()).digest()
        x=int(digest.hex(),16)
        if x<2**256-(2**256%n):return x%n
    raise ValueError('No accepted deterministic uniform sample')
def observed_sample(w,v):
    total=0
    for k,p in enumerate(w):
        total+=int(p)
        if v<total:return k
    raise ValueError('Sample outside support')
def array_sha(path):return hdat(path.read_bytes())

def source_roles(groups):
    pub=R/'allowed-inputs'
    seen=set();splits=[None]*560
    for m in range(1,16):
        ids=[k for k,g in enumerate(groups) if g['mask']==m]
        order=sorted(ids,key=lambda i:(hdat(('hepta-template-split-v1/'+groups[i]['public_sha256']).encode()),groups[i]['public_sha256']))
        for rank,i in enumerate(order):
            ck(groups[i]['public_sha256'] not in seen,'Public tensor appears in multiple groups');seen.add(groups[i]['public_sha256']);splits[i]=(m+rank)%5
    expected=j(pub/'PUBLIC_GROUPS.json');ck(splits==[x['fold'] for x in expected],'Public split does not reproduce')
    bindings=j(pub/'INPUT_MANIFEST.json')
    ck(array_sha(pub/'PUBLIC_GROUPS.json')==bindings['split_sha256'] and len(bindings['files'])==46,'Input manifest changed')
    for n,item in bindings['files'].items():ck(array_sha(pub/n)==item['sha256'],'Input changed '+n)
    ids={x['group_id']:i for i,x in enumerate(groups)}
    projection=j(original/'POSTERIOR.json')['projections']
    proj=j(pub/'PROJECTED_INPUT_FOLDS.json')
    ck(len(proj)==960 and all(row=={'mask':old['mask'],'group':ids[old['group_id']],'outer_test_fold':splits[ids[old['group_id']]]} for row,old in zip(proj,projection)),'One or more original projections leaked scopes')
    samples=0;fit_support={};observed={}
    for rep in range(4):
        for fold in range(5):
            for role in ('FIT','DEV'):
                rows=j(pub/f'{role}-{fold}-{rep}.json')
                permitted=[i for i,z in enumerate(splits) if ((z not in (fold,(fold+1)%5)) if role=='FIT' else z==(fold+1)%5)]
                ck([r['group'] for r in rows]==permitted,'Group leakage in labels')
                exposed=set()
                for row in rows:
                    i=row['group'];g=groups[i];weights=[Q(0)]*64
                    for a in g['observable_law']:weights[a['representative_config_id']]=frac(a['weight'])
                    den=math.lcm(*(v.denominator for v in weights))
                    counts=[int(v*den) for v in weights]
                    target=[observed_sample(counts,sample(den,['label',fold,rep,role,g['public_sha256'],k])) for k in range(16)]
                    ck(row['draws']==target and row['counts']==[target.count(x) for x in range(64)],'Incorrect or leaked label panel')
                    samples+=16;exposed.update(target)
                observed[rep,fold,role]=rows
                if role=='FIT':fit_support[rep,fold]=exposed
    ck(samples==143360,'Incomplete labels')
    return splits,fit_support,observed

def forecast_audit(splits,observed,integer,groups):
    # All FIT sets contain all nine public views, hence their affine projection preserves every observed raw audio distance.
    # This is tested before using the independent raw-feature evaluator.
    pub=R/'allowed-inputs';pred=R/'frozen-predictions'
    data=j(pub/'PUBLIC_AUDIO.json');styles=data['group_view']
    raw=np.array([[float(Q(x,v['d'])) for x in v['samples']]+[float(Q(v['mask']))] for v in data['views']])
    K=np.load(pub/'OUTPUT_KERNEL.npy');choice={(r['arm'],r['outer'],r['replicate']):r for r in j(pred/'CHOICES.json')}
    mass=np.array([float(frac(g['input_mass'])) for g in groups])
    snapshots={k:np.load(pub/(k+'.npy')) for k in ('initial','final')}
    sol=j(pred/'MODELS.json');hs=(1/32,1/16,1/8,1/4,.5,1.,2.,math.inf)
    max_error=0.;max_score_error=0.;choice_ok=0;predictions=0
    for fold in range(5):
        fi=[i for i,f in enumerate(splits) if f not in (fold,(fold+1)%5)];dv=[i for i,f in enumerate(splits) if f==(fold+1)%5];te=[i for i,f in enumerate(splits) if f==fold]
        chkset=set(styles[i] for i in fi)
        ck(chkset==set(range(len(raw))) and sol[fold]['fit_landmarks']['rank']==8 and sol[fold]['fit_groups']==fi and sol[fold]['dev_groups']==dv and sol[fold]['test_groups']==te,'FIT-only landmark or split certificate differs')
        w=mass[fi]/np.sum(mass[fi])
        for rep in range(4):
            F=np.array([a['counts'] for a in observed[rep,fold,'FIT']])/16.
            V=np.array([a['counts'] for a in observed[rep,fold,'DEV']])/16.
            g=w@F
            err=float(np.max(np.abs(integer[rep,0,te].astype(float)/U-g)))
            max_error=max(max_error,err);predictions+=len(te)
            for ai,arm in enumerate(arms[1:],1):
                snap,dim=arm.split('_');z=snapshots[snap]
                # Compare via ordinary Euclidean raw audio, no author's rational-basis implementation.
                x=z if dim=='32' else np.column_stack((z,raw[styles]))
                train=x[fi];both=x[dv+te]
                # O(fit*queries) memory, avoid a 500MB [query,fit,1057] temporary.
                dist=np.stack([np.einsum('ij,ij->i',train-a,train-a) for a in both])
                center=np.average(train,axis=0,weights=w)
                factor=float(np.sum(w*np.einsum('ij,ij->i',train-center,train-center)))*2
                ck(math.isclose(factor,sol[fold]['twice_FIT_variance'][arm],abs_tol=2e-12,rel_tol=2e-12),'FIT scale differs')
                scores=[];test_values=[]
                for h in hs:
                    if h==math.inf:
                        pred_all=np.broadcast_to(g,(len(both),64))
                    else:
                        logp=-dist/(2*factor*h*h);rel=np.exp(logp-logp.max(axis=1,keepdims=True))*w[None,:]
                        pred_all=(rel@F)/rel.sum(axis=1,keepdims=True)
                    pd=pred_all[:len(dv)];loss=np.einsum('ij,ij->i',pd@K,pd-2*V)
                    scores.append(float(np.average(loss,weights=mass[dv])));test_values.append(pred_all[len(dv):])
                rec=choice[arm,fold,rep]
                delta=max(abs(a-b) for a,b in zip(scores,rec['scores']));max_score_error=max(max_score_error,delta)
                # New evaluator can omit sub-2^-48 quantisation during CV only, since deployment itself is separately exact.
                got=min(range(8),key=lambda q:(scores[q],-q));ck(got==rec['selected_index'] and delta<5e-12,'DEV selection/direction differs')
                actual=integer[rep,ai,te].astype(float)/U
                err=float(np.abs(actual-test_values[got]).max());max_error=max(max_error,err)
                ck(err<5e-12,'New TEST categorical law inconsistent with FIT+DEV-only independent reference')
                choice_ok+=1;predictions+=len(te)
    ck(choice_ok==80 and predictions==11200,'Incomplete modeled population')
    return {'choices':choice_ok,'deployed_tables_compared':predictions,
            'max_abs_DEV_score_difference':max_score_error,'max_abs_coordinate_probability_difference':max_error,
            'reference':'separate floating evaluation of full raw Euclidean metric, tolerance 5e-12, does not assert bitwise equal; actual dyadic laws then exactly audited'}

def deliveries(groups,splits,allowed,integer):
    d=R/'delivered';meta=j(d/'DELIVERY_SEALED.json');ck(meta['draws']==11200 and meta['media_files']==44800,'Missing terminal')
    saints=[];pack=[]
    keys=['text','image','audio','video']
    for i in range(64):
        p=original/'templates'/f'config-{i:03}'; br=j(p/'BUNDLE.json');saints.append(br['media_sha256'])
        with np.load(p/'OBSERVATION.npz') as a:pack.append({k:a[k].copy() for k in keys})
    seen=set();count=0;used=Counter()
    with (d/'DELIVERIES.csv').open() as f:
        for a in csv.DictReader(f):
            rep,i,k=int(a['rep']),int(a['group']),arms.index(a['arm']);fold=splits[i];sig=rep,i,k
            ck(sig not in seen and int(a['outer'])==fold,'Delivery case mismatch');seen.add(sig)
            u=sample(U,['delivery',rep,groups[i]['public_sha256']]);w=integer[rep,k,i]
            ck(int(w.sum())==U and np.min(w)>=0 and set(np.flatnonzero(w)).issubset(allowed[rep,fold]),'Estimated distribution exceeds observed FIT support')
            # bisect CDF matches fixed left-closed sampling intervals.
            templ=int(np.searchsorted(np.cumsum(w),u,side='right'));ck(templ==int(a['template']) and int(a['uniform48'])==u,'Rendered template does not follow probability table')
            p=d/a['relative_dir'];expected=f"rep-{rep}/{arms[k]}/group-{i:03}";ck(str(p.relative_to(d))==expected,'Wrong directory')
            files={'image':'image.png','text':'text.txt','audio':'audio.wav','video':'video.apng'}
            ck({x.name for x in p.iterdir()}==set(files.values()),'Missing or extra delivered file')
            for z,n in files.items():ck(array_sha(p/n)==saints[templ][z]==a[z+'_sha256'],'Wrong media digest')
            raw=pack[templ]
            ck((p/'text.txt').read_text().strip()==f"action={int(raw['text'][0])};sound={int(raw['text'][1])}",'Wrong text')
            with Image.open(p/'image.png') as im:ck(np.array_equal(np.asarray(im.convert('RGB')),raw['image'].transpose(1,2,0)),'Wrong image')
            with wave.open(str(p/'audio.wav'),'rb') as wv:ck(wv.getnframes()==1024 and wv.getframerate()==2048 and wv.readframes(1024)==raw['audio'].astype('<i2').tobytes(),'Wrong waveform')
            with Image.open(p/'video.apng') as im:
                ck(im.n_frames==4,'Wrong frame count')
                for ix in range(4):
                    im.seek(ix);ck(np.array_equal(np.asarray(im.convert('RGB')),raw['video'][ix].transpose(1,2,0)),'Wrong video frame')
            used[templ]+=1;count+=4
    ck(len(seen)==11200 and count==44800 and sum(used.values())==11200,'Missing delivery')
    return {'bundles':len(seen),'media_decoded':count,'distinct_delivered_templates':len(used)}

def score_all(groups,integer):
    rows=j(original/'TARGET_GRAM.json');center=np.zeros((64,64),object);span=np.zeros((64,64),object)
    for a in rows:
        i,k=a['left'],a['right'];lo=frac(a['lower'])*KD;hi=frac(a['upper'])*KD
        ck(lo.denominator==hi.denominator==1,'Lost original kernel grid')
        center[i,k]=center[k,i]=int(lo+hi);span[i,k]=span[k,i]=int(hi-lo)
    accum={};tight={};seen=set();pergroup=R/'evaluation/PER_GROUP_RISKS.csv.gz'
    with gzip.open(pergroup,'rt') as stream:
        for row in csv.DictReader(stream):
            i=int(row['group']);rep=int(row['rep']);k=arms.index(row['arm'])
            ck((rep,k,i) not in seen,'Duplicate TEST risk');seen.add((rep,k,i))
            g=groups[i];m=int(row['mask']);mu=frac(g['input_mass']);ck(Q(row['mass'])==mu and g['mask']==m,'Bad TEST weighting')
            law={a['representative_config_id']:frac(a['weight']) for a in g['observable_law']}
            present=sorted(set(np.flatnonzero(integer[rep,k,i]))|set(law))
            fracv=[Q(int(integer[rep,k,i,n]),U)-law.get(n,0) for n in present]
            denom=math.lcm(*(x.denominator for x in fracv))
            v=np.array([int(x*denom) for x in fracv],dtype=object); ids=np.ix_(present,present)
            mid=int(v@center[ids]@v);absolute=np.abs(v)
            # Direct per-entry sign-specific Gram interval; strictly as sharp as global-width bound.
            err=int(absolute@span[ids]@absolute);D0=2*KD*denom**2
            l=max(Q(0),Q(mid-err,D0));u=Q(mid+err,D0)
            ol,ou=Q(row['mmd2_lower']),Q(row['mmd2_upper'])
            ck(ol<=l<=u<=ou,'Exact sign-sensitive MMD is not covered by recorded bounds')
            for mask in (0,m):
                ky=rep,k,mask
                if ky not in accum:accum[ky]=[Q(0),Q(0),Q(0)];tight[ky]=[Q(0),Q(0)]
                accum[ky][0]+=mu*ol;accum[ky][1]+=mu*ou;accum[ky][2]+=mu
                tight[ky][0]+=mu*l;tight[ky][1]+=mu*u
    ck(len(seen)==11200,'Missing exact TEST risks')
    report={}
    for a in j(R/'evaluation/ABSOLUTE.json'):
        mask=a['mask'];k=arms.index(a['arm']);rep=a['rep'];rs=range(4) if rep=='mean_over_four' else [rep]
        low=sum(accum[r,k,mask][0]/accum[r,k,mask][2] for r in rs)/len(rs)
        high=sum(accum[r,k,mask][1]/accum[r,k,mask][2] for r in rs)/len(rs)
        ck(Q(a['risk']['lower'])==low and Q(a['risk']['upper'])==high,'Mean aggregate mismatch')
        report[rep,k,mask]=(low,high)
    cn=0;diff=[]
    for a in j(R/'evaluation/CONTRASTS.json'):
        k1=arms.index(a['left']);k2=arms.index(a['right']);rep=a['rep'];mask=a['mask']
        l1,u1=report[rep,k1,mask];l2,u2=report[rep,k2,mask]
        ck(l1-u2==Q(a['risk_difference']['lower']) and u1-l2==Q(a['risk_difference']['upper']),'Wrong paired sign, weighting or subtraction')
        cn+=1
        if (k1,k2) in ((2,1),(4,3)):
            diff.append({'rep':rep,'mask':mask,'snapshot':a['left'].split('_')[0],'delta40_minus32':float((l1+u1-l2-u2)/2),'sign':a['direction']})
    ck(len(report)==400 and cn==480,'Aggregate population mismatch')
    return {'signed_Gram_per_condition_risks':len(seen),'source_weighted_aggregates':len(report),'full_contrasts':cn,'within_snapshot':diff}

def main():
    out=R/'independent-review';out.mkdir()
    groups=j(original/'POSTERIOR.json')['groups']
    probs=np.load(R/'frozen-predictions/PREDICTIONS.npy',allow_pickle=False)
    ck(probs.shape==(4,5,560,64),'Wrong probability array')
    roles,allowed,observed=source_roles(groups)
    model=forecast_audit(roles,observed,probs,groups)
    produced=deliveries(groups,roles,allowed,probs)
    risks=score_all(groups,probs);detail=risks.pop('within_snapshot')
    with (out/'MASK_AND_REPLICATE_CONTRASTS.csv').open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(detail[0]));w.writeheader();w.writerows(detail)
    result={'status':'pass','candidate_program_imports':0,'role_label_draws_verified':143360,'model':model,'deliveries':produced,'risk':risks,
        'all_five_folds_retain_nine_public_audio_views_in_FIT':True,'new_NN_or_media_outputs':0,
        'per_mask_csv_sha256':array_sha(out/'MASK_AND_REPLICATE_CONTRASTS.csv'),'registered_results_sha256':array_sha(R/'evaluation/RESULTS.json')}
    (out/'REVIEW.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
if __name__=='__main__':
    try:main()
    except BaseException:
        import traceback
        (R/'independent-review/FAILED.json').write_text(json.dumps({'traceback':traceback.format_exc()})+'\n')
        raise
