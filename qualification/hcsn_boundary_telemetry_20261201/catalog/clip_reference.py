"""Independent check against the released OpenAI PyTorch model with layerwise loading."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
from PIL import Image
import torch
from torch import nn
from clip_encode import CLIP_COMMIT,SHA,checksum,load_module,ordered,pre
from lazy_clip import Encoder


def put(module,name,array):
    keys=name.split('.');owner=module
    for k in keys[:-1]:owner=getattr(owner,k)
    setattr(owner,keys[-1],nn.Parameter(array,requires_grad=False))


def validate(args):
    assert checksum(args.weights)==SHA
    modelmod=load_module('released_clip_model',args.clip_repo/'clip/model.py')
    tok=load_module('released_clip_bpe',args.clip_repo/'clip/simple_tokenizer.py').SimpleTokenizer()
    core=Encoder(args.weights)
    with torch.device('meta'):
        ref=modelmod.CLIP(512,224,12,768,32,77,49408,512,8,12)
    weights=core.weights
    for name,parameter in list(ref.named_parameters()):
        if '.resblocks.' not in name and name!='token_embedding.weight':
            put(ref,name,torch.from_numpy(weights.get(name)))
    # Exact embedding lookup, retaining the archive's float values.
    ref.token_embedding.forward=lambda x:torch.from_numpy(np.array(weights.raw('token_embedding.weight')[x.numpy()],
                                                                    dtype=np.float32))
    for prefix,tower in [('visual.transformer.resblocks',ref.visual.transformer.resblocks),
                         ('transformer.resblocks',ref.transformer.resblocks)]:
        for i,block in enumerate(tower):
            if prefix.startswith('transformer'):
                block.attn_mask=torch.full((77,77),-torch.inf).triu_(1)
            base=prefix+'.'+str(i)+'.'
            def on(b,inputs,prefix=base):
                for key,param in list(b.named_parameters()):
                    put(b,key,torch.from_numpy(weights.get(prefix+key)))
            def off(b,inputs,result):
                for key,param in list(b.named_parameters()):
                    put(b,key,torch.empty(param.shape,device='meta',dtype=torch.float32))
            block.register_forward_pre_hook(on)
            block.register_forward_hook(off)
    ref.eval()
    rows,_=ordered(args.inputs,args.all_inputs)
    items=[rows[i] for i in (0,817,1245,2578)]
    pixels=[];ids=np.zeros((len(items),77),dtype=np.int64)
    for i,row in enumerate(items):
        with Image.open(args.catalog/'thumbnails'/(row['handle']+'.jpg')) as im:
            pixels.append(pre(im))
        tt=[tok.encoder['<|startoftext|>'],*tok.encode(row['title']),tok.encoder['<|endoftext|>']]
        ids[i,:len(tt)]=tt
    pixels=np.stack(pixels)
    torch.set_num_threads(2)
    with torch.inference_mode():
        ri=ref.encode_image(torch.from_numpy(pixels)).numpy().copy()
        rt=ref.encode_text(torch.from_numpy(ids)).numpy().copy()
    li,lt=core.image(pixels),core.text(ids)
    rec={}
    for key,expected,actual in (('image',ri,li),('text',rt,lt)):
        err=np.linalg.norm(expected-actual,axis=1)/np.linalg.norm(expected,axis=1)
        cosine=np.sum(expected*actual,axis=1)/(np.linalg.norm(actual,axis=1)*np.linalg.norm(expected,axis=1))
        assert err.max()<1e-4,(key,err)
        rec[key]=dict(relative_norm_errors=err.tolist(),cosines=cosine.tolist(),
                      max_abs=float(np.max(abs(expected-actual))))
    return dict(weights=SHA,source=CLIP_COMMIT,torch=torch.__version__,items=[r['handle'] for r in items],
                note='Released unmodified encode_image/encode_text, original block forward, full 77-token masked text; lazy parameter hooks.', **rec)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('weights','catalog','clip-repo','inputs','all-inputs','out'):
        p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();res=validate(a);a.out.write_text(json.dumps(res,indent=2)+'\n');print(res)
