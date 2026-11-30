"""Create a physically independent train/development input before fitting."""
import fcntl
import json
from pathlib import Path
import time

import numpy as np
from binding import ROOT,digest


def prepare():
    work=ROOT/'working'
    while not (ROOT/'source.json').is_file():time.sleep(3)
    whole=work/'cohort.npz'; dest=work/'train_dev.npz';marker=work/'train_dev_binding.json'
    with (work/'prepare-split.lock').open('a+') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        hashes=dict(cohort_sha256=digest(whole),source_sha256=digest(ROOT/'source.json'))
        if marker.exists():
            old=json.loads(marker.read_text());
            if any(old[k]!=v for k,v in hashes.items()) or old['train_dev_sha256']!=digest(dest):raise ValueError('existing split binding inconsistent')
            return
        with np.load(whole) as src:
            mask=src['owners']<2304
            if np.any(src['owners'][mask]>=2304):raise ValueError('test owner')
            part=dict(images=src['images'][:2304],captions=src['captions'][mask],owners=src['owners'][mask],image_ids=src['image_ids'][:2304],caption_ids=src['caption_ids'][mask])
        tmp=work/'train_dev.tmp'
        with tmp.open('wb') as f:np.savez_compressed(f,**part)
        tmp.replace(dest);hashes['train_dev_sha256']=digest(dest);tmp=work/'split-marker.tmp';tmp.write_text(json.dumps(hashes,indent=2)+'\n');tmp.replace(marker)


if __name__=='__main__':prepare()
