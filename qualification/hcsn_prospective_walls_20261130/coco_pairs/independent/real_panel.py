"""Read-only scoring of all completed real COCO candidates from their selected weights."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re
import sys
import time
import numpy as np
import torch
import cca_check

def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def array_hash(a):return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()

def rebuild(root,co,meta):
    work=root/'working';annpath=work/'captions.json';ledger=root/'image-evidence.tsv'
    assert sha(annpath)==meta['member_sha256'] and sha(ledger)==meta['source_ledger_sha256']
    data=read(annpath)
    ids=sorted((r['id'] for r in data['images']),key=lambda n:hashlib.sha256(('hcsn-coco-037661:'+str(n)).encode()).digest())[:2816]
    assert np.array_equal(ids,co['image_ids']) and len(set(ids))==len(ids)
    index={n:j for j,n in enumerate(ids)}
    desc=[tuple(line.split('\t')) for line in ledger.read_text().strip().splitlines()]
    assert [int(x[0]) for x in desc]==ids
    raw=[];nbytes=0
    for (key,digest,count),n in zip(desc,ids):
        with np.load(work/'patch'/f'{n:012d}.npz',allow_pickle=False) as z:
            assert str(z['sha'].item())==digest and int(z['n'])==int(count)
            raw.append(z['patch'])
        nbytes+=int(count)
    assert nbytes==meta['raw_jpeg_bytes']
    raw=np.stack(raw);control=(raw-raw[:2048].mean((0,1)))/np.maximum(raw[:2048].std((0,1)),1e-6)
    patch_error=float(abs(control-co['images']).max());assert patch_error==0
    rows=sorted((index[a['image_id']],a['id'],re.findall(r"[a-z0-9]+(?:'[a-z]+)?",a['caption'].lower())[:24])
        for a in data['annotations'] if a['image_id'] in index)
    counts=Counter(w for j,_,words in rows if j<2048 for w in words)
    d={w:i+2 for i,w in enumerate(sorted(counts,key=lambda w:(-counts[w],w))[:2048])}
    tok=np.zeros((len(rows),24),dtype=np.int16)
    for i,(_,_,words) in enumerate(rows):
        row=[d.get(w,1) for w in words] or [1];tok[i,:len(row)]=row
    assert len(d)==meta['vocab'] and np.array_equal(tok,co['captions']) and np.array_equal([r[0] for r in rows],co['owners'])
    assert np.array_equal([r[1] for r in rows],co['caption_ids'])
    with np.load(work/'train_dev.npz') as td:
        for key in co:
            count=2304 if key in ('images','image_ids') else int((co['owners']<2304).sum())
            assert np.array_equal(co[key][:count],td[key])
    return dict(official_images_in_annotation=len(data['images']),used_images=len(ids),used_captions=len(rows),
        canonical_normalized_patches_bitwise=True,canonical_tokens_owners_caption_ids_bitwise=True,
        prepared_fit_dev_slice_bitwise=True,cache_jpeg_digest_and_size_entries=len(desc),listed_raw_bytes=nbytes,
        decoded_cached_patch_arrays_sha256=array_hash(raw),raw_jpeg_bodies_retained=False,
        within_held_caption_counts=dict(zip(*[list(map(int,k)) for k in np.unique(np.bincount(co['owners'])[2304:],return_counts=True)])))

from rank_reference import independent_scores

def embeddings(model,co,lo,hi):
    x=torch.from_numpy(co['images'][lo:hi].astype('float32',copy=False))
    mask=(co['owners']>=lo)&(co['owners']<hi)
    words=torch.from_numpy(co['captions'][mask].astype('int64'))
    def encode(f,x):
        return torch.cat([f(x[i:i+64]) for i in range(0,len(x),64)]).detach().numpy()
    with torch.no_grad():return encode(model.img,x),encode(model.txt,words),co['owners'][mask]-lo

def max_diff(report,expected):
    return max(float(abs(a-np.asarray(expected[k])).max()) for k,a in report.items())

def main():
    p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();root=a.source.resolve();w=root/'working'
    sys.path.insert(0,str(root));import model
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    baseline=read(root/'results.json');seal=read(root/'training_seal.json');meta=read(root/'source.json')
    assert baseline['cohort']==meta
    inp=read(w/'train_dev_binding.json')
    hashes=dict(prepared_train_dev=sha(w/'train_dev.npz'),cohort_sha256=sha(w/'cohort.npz'),source_sha256=sha(root/'source.json'),
                code={name:sha(root/name) for name in ('model.py','fit.py','binding.py','prepare_split.py','quotes.json')})
    assert inp==dict(train_dev_sha256=hashes['prepared_train_dev'],source_sha256=hashes['source_sha256'],cohort_sha256=hashes['cohort_sha256'])
    for field in ('results.json','training_seal.json','held_per_image.npz','score.py','inputs.py','panel.py'):
        if not (root/field).is_file():raise FileNotFoundError(field)
    co=dict(np.load(w/'cohort.npz',allow_pickle=False))
    data=rebuild(root,co,meta);per0=dict(np.load(root/'held_per_image.npz'))
    quotes=read(root/'quotes.json');rows=[];allper={};dev_max=0.;held_max=0.;image_max=0.
    for seed in (17,41,73):
        for arm in ('price','price_off','lif','transformer'):
            name=f'{arm}-{seed}';d=w/name;info=read(d/'seal.json');curves=info['curves']
            assert info==seal[name] and (info['arm'],info['seed'],info['batch'],info['steps'])==(arm,seed,32,256)
            assert info['binding']==hashes and [c['step'] for c in curves]==[64,128,256]
            assert all(np.isfinite(c['avg_train_loss']) for c in curves)
            assert np.all(np.diff([c['optimizer_seconds'] for c in curves])>=0)
            chosen=max(curves,key=lambda c:c['dev']['mean'][1])
            assert chosen['step']==info['selected'] and chosen['weights_sha256']==sha(d/'selected.pt')==info['selected_sha256']
            log=(d/'train.log').read_text().strip().splitlines()
            got=[(int(s.split()[2]),float(s.split()[3])) for s in log if s.startswith(name.split('-')[0]+' '+str(seed)+' ')]
            assert got[-3:]==[(c['step'],c['dev']['mean'][1]) for c in curves]
            progress=read(d/'progress.json');assert progress['step']==256 and abs(progress['seconds']-info['optimizer_seconds'])<1e-9
            net=model.Pair(arm,meta['vocab'],quotes).eval();net.load_state_dict(torch.load(d/'selected.pt',weights_only=True),strict=True)
            nparam=sum(x.numel() for x in net.parameters());nactive=sum(x.numel() for x in net.parameters() if x.requires_grad)
            assert nparam==info['parameters'] and nactive==info['trainable_parameters']==info['parameters_with_gradient_tensor']['256']==info['parameters_with_gradient_tensor']['1']
            metrics={};one=[]
            for split,lo,hi in [('dev',2048,2304),('held',2304,2816)]:
                im,tx,own=embeddings(net,co,lo,hi)
                report,clusters=independent_scores(im,tx,own)
                if split=='dev':
                    err=max_diff(report,chosen['dev']);dev_max=max(dev_max,err)
                else:
                    err=max_diff(report,baseline['rows'][name]);held_max=max(held_max,err)
                    pererr=float(abs(clusters-per0[name]).max());image_max=max(image_max,pererr);allper[name]=clusters
                    one.append(pererr)
                metrics[split]=err
            assert max(metrics.values())<2e-12 and max(one)<2e-12
            cold_outer=d/'cold_time.json'
            rows.append(dict(arm=arm,seed=seed,weights_sha256=sha(d/'selected.pt'),step=chosen['step'],
                params=nparam,trainable=nactive,fit_cold_to_seal_seconds=info['cold_process_to_seal_seconds'],
                external_cold_receipt=cold_outer.exists(),optimizer_seconds=info['optimizer_seconds'],selected_replay_errors=metrics,
                held_per_image_error=one[0]))
    # Independent symmetric covariance whitening, all training image-caption pairs, capped at 32 dimensions.
    start=time.perf_counter()
    eig,A,B=cca_check.solve(co['images'].reshape(2816,-1).astype(float),co['captions'],co['owners'],meta['vocab'])
    ctime=time.perf_counter()-start
    cca_errors={}
    for split,lo,hi in [('dev',2048,2304),('held',2304,2816)]:
        ix=(co['owners']>=lo)&(co['owners']<hi);re,cl=independent_scores(A[lo:hi],B[ix],co['owners'][ix]-lo)
        cca_errors[split]=max_diff(re,baseline['cca'][split])
        if split=='held':allper['cca']=cl;cca_errors['held_per_image']=float(abs(cl-per0['cca']).max())
    cca_errors['spectrum']=float(abs(eig[:32]-baseline['cca']['typical_correlations']).max())
    assert max(cca_errors.values())<2e-10
    ix=co['owners']>=2304;own=co['owners'][ix]-2304;n=512;m=len(own);sizes=np.bincount(own)
    im=np.array([np.mean([1-math.comb(m-int(k),rank)/math.comb(m,rank) for k in sizes]) for rank in (1,5,10)])
    tx=np.array([1,5,10])/n;ch=max(float(abs(baseline['chance'][key]-val).max()) for key,val in [('mean',(tx+im)/2),('image_to_text',im),('text_to_image',tx)])
    samples=np.random.default_rng(4781).integers(512,size=(2500,512))
    counts=np.stack([np.bincount(row,minlength=512) for row in samples])/512
    contrast_error={}
    for against in ('price_off','lif','transformer','cca'):
        diff=np.stack([allper[f'price-{s}']-allper[('cca' if against=='cca' else f'{against}-{s}')] for s in (17,41,73)]).mean(0)
        avg=diff.mean(0);boot=np.quantile(counts@diff,[.025,.975],axis=0).T
        target=baseline['contrasts']['price_minus_'+against]
        err=max(float(abs(avg-target['mean']).max()),float(abs(boot-target['descriptive_image_bootstrap_95']).max()))
        assert err<2e-12;contrast_error[against]=err
    out=dict(verified_fit_rows=rows,bindings_for_all_rows=hashes,source_and_split_rebuild=data,
             independent_scorer='sort each query; hypergeometric tied inclusion, image and caption weighting',
             max_selected_development_result_error=dev_max,max_selected_held_result_error=held_max,
             max_per_image_error=image_max,cca_alternative_symmetric_whitening_errors=cca_errors,
             cca_alternative_cpu_seconds=ctime,chance_error=ch,paired_2500_image_bootstrap_errors=contrast_error,
             evaluated_queries=dict(held_images=512,held_captions=m,development_captions=int(np.sum((co['owners']>=2048)&(co['owners']<2304)))),
             output_file_sha256={name:sha(root/name) for name in ('results.json','training_seal.json','held_per_image.npz','score.py','inputs.py','panel.py')})
    a.out.write_text(json.dumps(out,indent=2)+'\n')
if __name__=='__main__':main()
