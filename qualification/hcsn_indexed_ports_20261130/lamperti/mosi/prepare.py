"""Prepare word-aligned, video-disjoint CMU-MOSI multimodal features from the official MultiBench release."""
import argparse
import ast
from collections import Counter
import hashlib
import json
from pathlib import Path

import h5py
import numpy as np


def prep(source,folds,out):
    assert hashlib.sha256(source.read_bytes()).hexdigest()=='ddd4aba88e830de1b12546dc804a324c17950ceb2952920de0f296448d999da6'
    official={n.targets[0].id:ast.literal_eval(n.value) for n in ast.parse(folds.read_text()).body if isinstance(n,ast.Assign)}
    video_split={}
    for i,k in enumerate(['standard_train_fold','standard_valid_fold','standard_test_fold']):
        for name in official[k]:
            assert name not in video_split
            video_split[name]=i
    with h5py.File(source) as h:
        labels=h['Opinion Segment Labels'];keys=sorted(labels);n=len(keys)
        assert all(set(h[q])==set(keys) for q in ['words','COVAREP','FACET_4.2'])
        words=[];labels_list=[];ids=[];videos=[];dropped=[0,0,0];nonfinite=[0,0]
        sound=np.zeros((n,64,74),dtype='f4');face=np.zeros((n,64,35),dtype='f4')
        lengths=np.empty(n,dtype=np.int32);vocab=Counter()
        for i,key in enumerate(keys):
            video=key[:key.rindex('[')];part=video_split[video];ids.append(part);videos.append(video)
            token=[w.decode('utf-8',errors='replace').lower() for w in h['words'][key]['features'][:,0]]
            a=h['COVAREP'][key]['features'][()];v=h['FACET_4.2'][key]['features'][()]
            assert len(a)==len(v)==len(token) and len(token)
            m=min(64,len(token));dropped[part]+=len(token)-m;tok=token[:m];words.append(tok);lengths[i]=m
            if part==0:vocab.update(tok)
            for j,(arr,target) in enumerate([(a,sound),(v,face)]):
                raw=arr[:m].astype('f4');nonfinite[j]+=int(np.sum(~np.isfinite(raw)));raw[~np.isfinite(raw)]=np.nan
                target[i,:m]=raw
            labels_list.append(float(labels[key]['features'][0,0]))
        tokens=np.zeros((n,64),dtype=np.int32)
        dic={t:i+2 for i,(t,c) in enumerate(sorted(vocab.items(),key=lambda q:(-q[1],q[0]))[:1022])}
        for i,row in enumerate(words):tokens[i,:len(row)]=[dic.get(t,1) for t in row]
    ids=np.array(ids);mask=np.arange(64)[None,:]<lengths[:,None]
    for x in (sound,face):
        train=x[mask&(ids==0)[:,None]].astype('f8')
        center=np.nanmean(train,axis=0);sd=np.nanstd(train,axis=0)
        center=np.nan_to_num(center);sd=np.where(np.isfinite(sd)&(sd>.00001),sd,1.)
        x[:]=np.clip(np.nan_to_num((x-center)/sd,nan=0),-8,8);x[~mask]=0
    out.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(out/'features.npz',text=tokens,audio=sound,face=face,length=lengths,partition=ids,
                        y=np.array(labels_list,dtype='f4'),videos=np.array(videos),keys=np.array(keys))
    record=dict(official_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),folds_sha256=hashlib.sha256(folds.read_bytes()).hexdigest(),
                panel_sha256=hashlib.sha256((out/'features.npz').read_bytes()).hexdigest(),samples=np.bincount(ids).tolist(),
                videos=[len(set(np.array(videos)[ids==a])) for a in range(3)],dropped_frames=dropped,
                nonfinite_observations_replaced_with_train_means=nonfinite,maximum_vocab_index=max(dic.values()),
                input_modalities=['word tokens','COVAREP-74','FACET4.2-35'])
    (out/'data.json').write_text(json.dumps(record,indent=2)+'\n');print(record,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for a in ['source','folds','out']:p.add_argument(a,type=Path)
    prep(**vars(p.parse_args()))
