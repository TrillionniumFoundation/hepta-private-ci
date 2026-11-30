"""Cross-check the independently sealed external COCO gallery and native/direct towers."""
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path
import numpy as np
import torch
from rank_reference import independent_scores
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT))
from model import Pair


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path):return json.loads(path.read_text())
def norm(a):return a/np.maximum(np.linalg.norm(a,axis=1,keepdims=True),1.e-12)


def verify_source(work,new,meta):
    path=work/'captions.json'
    assert sha(path)==meta['source_sha']==read(ROOT/'source.json')['member_sha256']
    orig=np.load(work/'cohort.npz'); ann=read(path)
    ids=sorted((r['id'] for r in ann['images']),key=lambda x:hashlib.sha256(('hcsn-coco-037661:'+str(x)).encode()).digest())
    assert np.array_equal(orig['image_ids'],ids[:2816]) and np.array_equal(new['image_ids'],ids[2816:3328])
    assert len(set(ids[:3328]))==3328
    ledger=ROOT/'direct/image-evidence.tsv';assert sha(ledger)==meta['image_ledger_sha']
    oldraw=np.stack([np.load(work/'patch'/f'{j:012d}.npz')['patch'] for j in ids[:2048]])
    rows=ledger.read_text().splitlines(); patches=[];total=0
    for i,(row,id_) in enumerate(zip(rows,ids[2816:3328])):
        fields=row.split('\t')
        assert int(fields[0])==id_
        with np.load(work/'external_patch'/f'{id_:012d}.npz') as opened:
            assert str(opened['sha'].item())==fields[1] and int(opened['n'])==int(fields[2])
            total+=int(fields[2]);patches.append(opened['patch'])
    assert len(rows)==512 and total==meta['jpeg_bytes']
    assert np.array_equal((np.stack(patches)-oldraw.mean((0,1)))/np.maximum(oldraw.std((0,1)),1e-6),new['images'])
    vocab_source=set(ids[:2048]);target={id_:j for j,id_ in enumerate(ids[2816:3328])}
    bag=Counter();sequences=[]
    for a in ann['annotations']:
        i=a['image_id']
        if i not in vocab_source and i not in target:continue
        terms=re.findall(r"[a-z0-9]+(?:'[a-z]+)?",a['caption'].lower())[:24]
        if i in vocab_source:bag.update(terms)
        else:sequences.append((target[i],a['id'],terms))
    vocab={w:i+2 for i,w in enumerate(sorted(bag,key=lambda w:(-bag[w],w))[:2048])}
    assert len(sequences)==len(new['captions'])==meta['captions']
    for j,(o,id_,words) in enumerate(sorted(sequences)):
        nums=[vocab.get(w,1) for w in words] or [1]
        assert o==new['owners'][j] and id_==new['caption_ids'][j]
        assert np.array_equal(nums+[0]*(24-len(nums)),new['captions'][j])
    return {'raw_ledger_images':len(rows),'raw_ledger_bytes':total,'captions':len(sequences),'split_and_token_identity':True,
            'normalized_cache_patch_identity':True,'original_jpeg_bytes_retained':False}


def compare_scores(im,tx,own,name,pan,per):
    report,values=independent_scores(im,tx,own)
    row=pan['rows'][name]
    metric=max(float(np.max(np.abs(v-row[k]))) for k,v in report.items())
    diff=float(np.max(np.abs(values-per[name])))
    assert max(metric,diff)<1.e-11,(name,metric,diff)
    return values,dict(max_aggregate_error=metric,max_image_error=diff,r5=float(report['mean'][1]))


@torch.inference_mode()
def run():
    direct=ROOT/'direct';work=ROOT/'working';learned=work/'direct_heads'
    seal=read(direct/'head_seal.json');meta=read(direct/'external_source.json')
    results=read(direct/'results.json');pan=results['panels']['new'];per=np.load(direct/'new_per_image.npz')
    assert meta==results['source']
    assert sha(work/'external_512.npz')==meta['prepared_sha']
    assert sha(work/'train_dev.npz')==seal['train_source_sha256'] and sha(ROOT/'checkpoints.pt')==seal['weights_bank_sha256']
    assert all(sha(direct/f)==h for f,h in seal['code'].items())
    for name,row in seal['rows'].items():assert sha(learned/(name+'.npz'))==row['header_sha256']
    assert sha(learned/'raw.pt')==seal['rows']['raw']['deployed_sha256']
    new=np.load(work/'external_512.npz');meta_check=verify_source(work,new,meta)
    images=torch.from_numpy(new['images']);tok=torch.tensor(new['captions'],dtype=torch.long)
    own=new['owners'];ref=read(ROOT/'source.json');prices=read(ROOT/'quotes.json')
    weights=torch.load(learned/'raw.pt',map_location='cpu',weights_only=True)
    rawim=norm(images.flatten(1).double().numpy()@weights['image.weight'].numpy().T+weights['image.bias'].numpy())
    w=weights['tokens.weight'].numpy();b=weights['text_bias'].numpy()
    rawtxt=norm(np.stack([w[t[t!=0]].mean(0)+b for t in tok.numpy()]))
    ref_raw=np.load(learned/'raw.npz')
    assert np.array_equal(w,ref_raw['wt']) and np.array_equal(b,ref_raw['bt'])
    assert np.array_equal(weights['image.weight'].numpy(),ref_raw['wi'].T) and np.array_equal(weights['image.bias'].numpy(),ref_raw['bi'])
    allper={};rows={}
    allper['raw'],rows['raw']=compare_scores(rawim,rawtxt,own,'raw',pan,per)
    def representations(net,inputs):
        hidden=[]
        def receive(_,ins):hidden.append(ins[0].clone())
        handle=net.readout.register_forward_pre_hook(receive)
        for slab in inputs.split(64):net(slab)
        handle.remove()
        h=torch.cat(hidden)
        native=torch.nn.functional.normalize(net.readout(h),dim=1).numpy()
        return h.numpy().astype(np.float64),native
    for s in (17,41,73):
        for arm in ('price','transformer'):
            for kind in ('bp','random'):
                name=f'{arm}-{kind}-{s}'
                torch.manual_seed(s)
                model=Pair(arm,ref['vocab'],prices).eval()
                if kind=='bp':
                    check=work/f'{arm}-{s}'/'selected.pt'
                    assert sha(check)==read(work/f'{arm}-{s}'/'seal.json')['selected_sha256']
                    model.load_state_dict(torch.load(check,weights_only=True))
                ih,ni=representations(model.img,images);th,nt=representations(model.txt,tok)
                w=np.load(learned/(name+'.npz'))
                transformed=(norm(ih@w['wi']+w['bi']),norm(th@w['wt']+w['bt']))
                for method,(im,tx) in ((name,transformed),('native-'+name,(ni,nt))):
                    allper[method],rows[method]=compare_scores(im,tx,own,method,pan,per)
    assert set(rows)==set(pan['rows'])==set(per.files)
    indices=np.random.default_rng(8253).integers(512,size=(2500,512));counts=np.stack([np.bincount(ix,minlength=512) for ix in indices])/512
    contrast={}
    for key,right in [('raw_minus_price_bp','native-price-bp'),('raw_minus_transformer_bp','native-transformer-bp'),
                      ('raw_minus_random_price_direct','price-random'),('raw_minus_trained_price_direct','price-bp'),
                      ('raw_minus_trained_transformer_direct','transformer-bp')]:
        d=allper['raw']-np.mean([allper[f'{right}-{s}'] for s in (17,41,73)],0)
        mean=d.mean(0);ci=np.quantile(counts@d,[.025,.975],axis=0).T
        exp=pan['contrasts'][key]
        err=max(float(abs(mean-exp['mean']).max()),float(abs(ci-exp['fixed_gallery_image_bootstrap_95']).max()))
        assert err<1.e-11
        contrast[key]=dict(r5=float(mean[1]),ci95_r5=ci[1].tolist(),max_error=err)
    out=dict(source=meta_check,independent_from_root_scoring=True,refit=False,rows=rows,contrasts=contrast,
             hashes={f:sha(direct/f) for f in ('head_seal.json','results.json','external_source.json','new_per_image.npz')})
    (HERE/'direct-panel.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
    print('verified',len(rows),rows['raw'],contrast['raw_minus_price_bp'])

if __name__=='__main__':
    torch.set_num_threads(1)
    run()
