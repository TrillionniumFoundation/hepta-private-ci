"""Export one experimental replacement first drive, without any text or test data."""
import argparse
import json
from pathlib import Path
import numpy as np
from .identity import require
from .predict import check
from .static_edit import BLOCK,install,hash_array


def materialize(models,edits,size,destination):
    archive = edits/'sem_replay'/'lexicon.npz'
    check(archive,'lexicon')
    with np.load(archive,allow_pickle=False) as lex:
        model,_,summary = install(models,edits,size,lex['vocab'].tolist(),lex['edits'])
    destination.mkdir(mode=0o700)
    target = destination/'blocks.0.drive.weight.npy'
    weights = model.tensor(BLOCK)
    with target.open('xb') as f:
        np.save(f,weights,allow_pickle=False)
    saved = np.load(target,mmap_mode='r',allow_pickle=False)
    require(saved.dtype==np.dtype('<f4') and saved.shape==(model.width,model.width)
            and hash_array(saved)==summary['post'],'saved weight mismatch')
    manifest = dict(**model.identity,modification=summary,filename=target.name,
                    saved_npy_bytes=target.stat().st_size)
    (destination/'receipt.json').write_text(json.dumps(manifest,sort_keys=True,indent=2)+'\n')
    return manifest


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('models',type=Path)
    p.add_argument('edits',type=Path)
    p.add_argument('size',choices=('0.1B','0.5B','1B'))
    p.add_argument('destination',type=Path)
    args = p.parse_args()
    print(json.dumps(materialize(**vars(args)),sort_keys=True,allow_nan=False))
