"""Checksum-verified original OpenAI CLIP encoders for the paired catalog benchmark."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import subprocess
from time import perf_counter
import numpy as np
from PIL import Image
from threadpoolctl import threadpool_limits
from lazy_clip import Encoder

SHA='40d365715913c9da98579312b702a82c18be219cc2a73407c4526f58eba950af'
CLIP_COMMIT='d05afc436d78f1c48dc0dbf8e5980a9d471f35f6'
DATA_COMMIT='0ce98ce4412b0c7b6b76d8fe809c1e78c7e16b5f'


def load_module(name,file):
    spec=importlib.util.spec_from_file_location(name,file)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def checksum(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def pre(im):
    # Reproduce the public torchvision Resize(short side, bicubic), CenterCrop and Normalize.
    w,h=im.size
    nw,nh=(224,int(224*h/w)) if w<=h else (int(224*w/h),224)
    im=im.resize((nw,nh),Image.Resampling.BICUBIC)
    l,t=round((nw-224)/2),round((nh-224)/2)
    rgb=np.asarray(im.crop((l,t,l+224,t+224)).convert('RGB'),dtype=np.float32)/255.
    mu=np.array([.48145466,.4578275,.40821073],dtype=np.float32)
    sd=np.array([.26862954,.26130258,.27577711],dtype=np.float32)
    return np.moveaxis((rgb-mu)/sd,-1,0)


def ordered(clean,full):
    info=json.loads((clean/'inputs.json').read_text())
    first={a['handle']:a for a in json.loads((clean/'manifest.json').read_text())}
    allrows=json.loads((full/'manifest.json').read_text())
    covered={a['group'] for a in allrows if a['handle'] in first}
    unseen=[a for a in allrows if a['representative'] and a['group'] not in covered]
    unseen.sort(key=lambda a:hashlib.sha256(('external-fixed-gallery:'+a['handle']).encode()).hexdigest())
    rows=[first[h] for h in info['representatives']]+unseen
    sizes=info['split_counts']+[len(unseen)]
    assert sizes==[1024,218,220,1117] and len({a['handle'] for a in rows})==sum(sizes)
    return rows,sizes


def main():
    p=argparse.ArgumentParser()
    for key in ('catalog','clip_repo','weights','inputs','all_inputs','out'):
        p.add_argument('--'+key.replace('_','-'),type=Path,required=True)
    p.add_argument('--threads',type=int,default=4);p.add_argument('--batch',type=int,default=12)
    args=p.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    for repo,commit in ((args.catalog,DATA_COMMIT),(args.clip_repo,CLIP_COMMIT)):
        assert subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True).strip()==commit
    start=perf_counter()
    assert checksum(args.weights)==SHA
    tokenizer=load_module('official_tokenizer',args.clip_repo/'clip/simple_tokenizer.py').SimpleTokenizer()
    model=Encoder(args.weights)
    print('Loaded verified FP32 CLIP tensor map.',flush=True)
    load_s=perf_counter()-start
    rows,sizes=ordered(args.inputs,args.all_inputs)
    handles=[r['handle'] for r in rows]
    lookup=[tokenizer.encoder['<|startoftext|>'],tokenizer.encoder['<|endoftext|>']]
    cache=args.out/'batches';cache.mkdir(exist_ok=True)
    outputs=[[],[]]; records=[];offset=0
    with threadpool_limits(limits=args.threads):
        for role,size in zip(('train','dev','test','external'),sizes):
            end=offset+size
            totals=np.zeros(4)
            for j in range(offset,end,args.batch):
                ss=rows[j:min(end,j+args.batch)]
                tag=hashlib.sha256(('\n'.join(r['handle'] for r in ss)+':'+SHA+':fp32:'+str(args.threads)).encode()).hexdigest()
                out=cache/(tag+'.npz')
                if out.exists():
                    with np.load(out) as v:
                        vi,vt,timing=v['image'],v['text'],v['time']
                else:
                    tick=perf_counter();batch=[]
                    for r in ss:
                        path=args.catalog/'thumbnails'/(r['handle']+'.jpg')
                        assert checksum(path)==r['raw_sha256']
                        with Image.open(path) as f:batch.append(pre(f))
                    image=np.stack(batch)
                    t1=perf_counter();vi=model.image(image)
                    t2=perf_counter()
                    text=np.zeros((len(ss),77),dtype=int)
                    for k,r in enumerate(ss):
                        ids=[lookup[0],*tokenizer.encode(r['title']),lookup[1]]
                        assert len(ids)<=77
                        text[k,:len(ids)]=ids
                    t3=perf_counter();vt=model.text(text)
                    timing=np.diff([tick,t1,t2,t3,perf_counter()])
                    tmp=out.with_suffix('.tmp.npz')
                    np.savez_compressed(tmp,image=vi,text=vt,time=timing)
                    tmp.replace(out)
                assert vi.shape==vt.shape==(len(ss),512) and np.isfinite(vi).all() and np.isfinite(vt).all()
                outputs[0].append(vi);outputs[1].append(vt);totals+=timing
                if (j-offset)//args.batch%16==0:
                    print(f'{role}: {min(end,j+args.batch)-offset}/{size} pairs, total time {totals.sum():.2f}s',flush=True)
            records.append(dict(role=role,count=size,image_pre_s=totals[0],image_encoder_s=totals[1],
                                text_pre_s=totals[2],text_encoder_s=totals[3]))
            offset=end
    matrices=[np.concatenate(v) for v in outputs]
    np.savez_compressed(args.out/'embeddings.npz',image=matrices[0],text=matrices[1])
    result=dict(weights_sha256=SHA,official_source=CLIP_COMMIT,catalog=DATA_COMMIT,counts=sizes,
                numpy=np.__version__,python=platform.python_version(),device='cpu',dtype='float32',
                threads=args.threads,batch=args.batch,loaded_model_s=load_s,
                handle_order_digest=hashlib.sha256(
                    '\n'.join(handles).encode()).hexdigest(),embedding_digest=[hashlib.sha256(
                    m.astype('<f4').tobytes()).hexdigest() for m in matrices],timing=records)
    (args.out/'clip_receipt.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
