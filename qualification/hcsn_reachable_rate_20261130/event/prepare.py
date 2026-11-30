"""Create verified, compact train OR held DVS-Gesture features from the Tonic release."""
import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import tarfile
import time

import numpy as np

SOURCES = {
    'train': (38022171, '3a8f0d4120a166bac7591f77409cb105', 23),
    'test': (38020584, '56070e45dadaa85fff82e0fbfbc06de5', 6),
}


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def download(split, path):
    index, md5, _ = SOURCES[split]
    if path.exists():
        with path.open('rb') as stream:
            if hashlib.file_digest(stream,'md5').hexdigest() == md5:
                return 'cached-verified'
        raise ValueError(f'Downloaded archive has wrong MD5: {path}')
    for host in ('https://api.figshare.com/v2/file/download/', 'https://figshare.com/ndownloader/files/',
                 'https://ndownloader.figshare.com/files/'):
        url = host + str(index)
        temporary = path.with_suffix('.partial')
        result = subprocess.run(['curl','-fLsS','--connect-timeout','30','--max-time','800',
                                 '--retry','2','--retry-delay','2',url,'-o',str(temporary)])
        if result.returncode or not temporary.exists():
            continue
        with temporary.open('rb') as stream:
            verified = hashlib.file_digest(stream,'md5').hexdigest() == md5
        if verified:
            temporary.replace(path)
            return url
        print(f'Observed MD5 mismatch for {url}; retaining no unverified dataset.', flush=True)
    raise OSError(f'No source provided the preregistered {split} bytes')


def bin_events(events):
    if events.ndim != 2 or events.shape[1] != 4 or len(events) == 0:
        raise ValueError('Expected nonempty events [n,(x,y,p,t_ms)]')
    addresses = events[:, :3]
    timestamp = events[:, 3]
    if not np.isfinite(events).all():
        raise ValueError('Nonfinite event in the verified data')
    if not np.equal(addresses, np.floor(addresses)).all():
        raise ValueError(f'Nonintegral spatial or polarity address; bounds={[(float(col.min()),float(col.max())) for col in addresses.T]}')
    # The official reader accepts floating-point milliseconds. The locked feature
    # map explicitly uses integer milliseconds, so quantize the timestamp only.
    x, y, p = addresses.T.astype(np.int64,copy=False)
    t = np.floor(timestamp).astype(np.int64)
    if x.min()<0 or y.min()<0 or x.max()>127 or y.max()>127 or p.min()<0 or p.max()>1:
        raise ValueError(f'Invalid 128x128 address or polarity: bounds={[(int(col.min()),int(col.max())) for col in (x,y,p)]}')
    first=int(t.min());span=int(t.max())-first+1
    phase=(12*(t-first))//span
    idx=((phase*8+y//16)*8+x//16)*2+p
    hist=np.bincount(idx,minlength=12*128).reshape(12,128)
    if int(hist.sum()) != len(events):
        raise ValueError('Event conservation failure')
    return np.log1p(hist).astype(np.float32), len(t), span-1


def archive_rows(path, split):
    rows = {}
    folder = 'ibmGestureTrain' if split=='train' else 'ibmGestureTest'
    with tarfile.open(path,'r|gz') as archive:
        for member in archive:
            name=PurePosixPath(member.name)
            if not member.isfile() or not name.name.endswith('.npy'):
                continue
            if any(part.startswith('._') or part=='__MACOSX' for part in name.parts):
                continue
            match = re.fullmatch(r'user(\d+)_(.+)',name.parent.name,re.IGNORECASE)
            if not match or (folder not in name.parts and len(name.parts)>2):
                raise ValueError(f'Unrecognized clip path {member.name!r}')
            label = int(name.stem)
            if not 0<=label<11:
                raise ValueError(f'Unrecognized label {label}')
            # Do not extract files to disk; OS metadata gets no samples.
            raw = archive.extractfile(member).read()
            features, num, duration = bin_events(np.load(io.BytesIO(raw),allow_pickle=False))
            key=f'{name.parent.name}/{name.name}'
            if key in rows:
                raise ValueError(f'Duplicate clip {key}')
            rows[key]=(features,label,int(match[1]),match[2],num,duration)
    return rows


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--split',choices=SOURCES,required=True)
    ap.add_argument('--directory',type=Path,required=True)
    a=ap.parse_args();a.directory.mkdir(parents=True,exist_ok=True)
    dest=a.directory;file=dest/f'{a.split}.tar.gz'
    start=time.perf_counter();source=download(a.split,file);dig=sha(file);fetched=time.perf_counter()
    data=archive_rows(file,a.split)
    keys=sorted(data)
    if not keys:
        raise ValueError('No clips in release')
    X,Y,U,L,N,D=map(np.asarray,zip(*(data[k] for k in keys)))
    if len(np.unique(U))!=SOURCES[a.split][2] or set(Y)!=set(range(11)):
        raise ValueError(f'Subject/class coverage failure: {np.unique(U)}, {np.unique(Y)}')
    np.savez_compressed(dest/f'{a.split}.npz',X=X,y=Y,u=U,lighting=L,keys=keys,events=N,duration_ms=D)
    row=dict(split=a.split,release_id=SOURCES[a.split][0],md5=SOURCES[a.split][1],download_source=source,
             archive_sha256=dig,archive_bytes=file.stat().st_size,feature_file_sha256=sha(dest/f'{a.split}.npz'),
             source_verification_seconds=fetched-start,stream_binning_and_save_seconds=time.perf_counter()-fetched,
             clips=len(Y),subjects=np.unique(U).tolist(),class_counts=np.bincount(Y,minlength=11).tolist(),
             lighting_counts=dict(Counter(L.tolist())),events=int(N.sum()),duration_ms_range=[int(D.min()),int(D.max())],
             shape=list(X.shape))
    (dest/f'{a.split}.json').write_text(json.dumps(row,indent=2)+'\n');print(json.dumps(row),flush=True)

if __name__=='__main__':
    main()
