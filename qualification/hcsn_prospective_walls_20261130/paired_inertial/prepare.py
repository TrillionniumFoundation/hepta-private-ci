"""Read the untouched UCI release; retain disjoint windows and six raw segments."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile

import numpy as np

ARCHIVE_SHA='c00b803081a5c797cd5e4b83700a9810b38d53d9d84e01917e090e1fdbc81031'


def read_split(z,split):
    base=f'UCI HAR Dataset/{split}/'
    subject=np.loadtxt(io.BytesIO(z.read(base+f'subject_{split}.txt')),dtype=int)
    activity=np.loadtxt(io.BytesIO(z.read(base+f'y_{split}.txt')),dtype=int)
    signals=[]
    for sensor in ['body_acc','body_gyro']:
        dims=[]
        for axis in 'xyz':
            name=base+f'Inertial Signals/{sensor}_{axis}_{split}.txt'
            dims.append(np.loadtxt(io.BytesIO(z.read(name)),dtype=np.float64))
        signals.append(np.stack(dims,-1))
    signals=np.concatenate(signals,-1)
    selected=[]; histories={};seen=set(); collisions=0
    for index,person in enumerate(subject):
        ordinal=histories.get(person,0);histories[person]=ordinal+1
        if ordinal%2:continue
        hashes={hashlib.sha256(np.ascontiguousarray(block).tobytes()).digest() for block in np.split(signals[index],2)}
        if not hashes.isdisjoint(seen):collisions+=1;continue
        seen.update(hashes);selected.append(index)
    kept=signals[selected]; frames=[]
    for t in range(6):
        part=kept[:,128*t//6:128*(t+1)//6,:]
        frames.append(np.stack([part.mean(1),np.sqrt((part**2).mean(1))],-1))
    data=np.stack(frames,1)
    arrays=dict(acc=data[:,:,:3].reshape(len(data),6,6),gyro=data[:,:,3:].reshape(len(data),6,6),subject=subject[selected],activity=activity[selected],index=np.array(selected))
    return arrays,dict(source=len(subject),selected=len(selected),subjects=sorted(set(subject.tolist())),removed_overlaps=collisions,half_windows=len(seen))


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('archive',type=Path);ap.add_argument('folder',type=Path);a=ap.parse_args()
    if hashlib.sha256(a.archive.read_bytes()).hexdigest()!=ARCHIVE_SHA:raise ValueError('archive identity differs')
    with zipfile.ZipFile(a.archive) as outer:
        inner=outer.read('UCI HAR Dataset.zip')
    z=zipfile.ZipFile(io.BytesIO(inner));report={'source':'https://archive.ics.uci.edu/static/public/240/human+activity+recognition+using+smartphones.zip','doi':'10.24432/C54S4K','original_sha256':ARCHIVE_SHA,'nested_sha256':hashlib.sha256(inner).hexdigest()};data={}
    for split in ('train','test'):
        arrays,report[split]=read_split(z,split)
        data.update({split+'_'+key:value for key,value in arrays.items()})
    assert set(report['train']['subjects']).isdisjoint(report['test']['subjects'])
    for field in ('acc','gyro'):
        train=data['train_'+field]; mu=train.mean(axis=(0,1));std=train.std(axis=(0,1)).clip(1e-8)
        for split in ('train','test'):data[split+'_'+field]=(data[split+'_'+field]-mu)/std
    np.savez_compressed(a.folder/'cohort.npz',**data);(a.folder/'cohort.json').write_text(json.dumps(report,indent=2)+'\n')
