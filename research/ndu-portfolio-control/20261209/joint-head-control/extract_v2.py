"""Recover raw text decoder coordinates for each original, previously certified terminal intervention."""
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import tarfile

import numpy as np
import torch


def pin(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def run(root,dest):
    dest.mkdir(exist_ok=False)
    torch.set_num_threads(1)
    collection=json.loads((root/'run/COLLECTION.json').read_bytes())
    pins={(fold,j):digest for fold,j,digest,_,_ in collection['scenarios']}
    for fold in ('fit','test'):
        values=np.empty((16,156,80),dtype=np.float64)
        bound=[]
        for j in range(16):
            archive=root/'run'/fold/f'seed-{j:02d}-originals.tar.gz'
            receipt=root/'run'/fold/f'seed-{j:02d}.json'
            assert pin(receipt)==pins[fold,j]
            assert pin(archive)==json.loads(receipt.read_bytes())['originals']['sha256']
            logits={}
            receipts={}
            with tarfile.open(archive,'r|gz') as tar:
                for member in tar:
                    match=re.fullmatch(r'word-(\d+)/((?:RAW_DECODER\.pt)|(?:PATH\.json))',member.name)
                    if match is None:
                        continue
                    word=int(match[1])
                    data=tar.extractfile(member).read()
                    if match[2]=='PATH.json':
                        receipts[word]=json.loads(data)['decoder']['file_sha256']
                    else:
                        raw=torch.load(io.BytesIO(data),map_location='cpu',weights_only=True)
                        a,b=raw['text']
                        assert a.shape==(1,63) and b.shape==(1,17) and a.dtype==b.dtype==torch.float64
                        values[j,word]=np.concatenate([a.numpy()[0],b.numpy()[0]])
                        logits[word]=hashlib.sha256(data).hexdigest()
            assert logits==receipts and set(logits)==set(range(156))
            bound.append([logits[i] for i in range(156)])
        np.savez_compressed(dest/(fold+'.npz'),logits=values)
        (dest/(fold+'-original-pins.json')).write_text(json.dumps(bound)+'\n')
        print(fold,values.shape,float(np.max(abs(values))),pin(dest/(fold+'.npz')),flush=True)


if __name__=='__main__':
    run(*(Path(v) for v in sys.argv[1:]))
