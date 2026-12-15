"""Reduce a small noncommercial RAVDESS subset, never exporting source frames."""
import argparse
from hashlib import sha1,sha256
from io import BytesIO
import json
from pathlib import Path
import wave
import numpy as np

ROOT=Path(__file__).resolve().parent
CACHE='12138tony1111/ravdess_avfusion'
CACHE_REV='e94ec46d476e9049c156d640a0322e70904dd9f7'
WAV='sirfrank0511/Sentiment_CREMA-D_RAVDESS'
WAV_REV='a826bacd92ec705e8e9abfd67b28d6caf1d88aa5'
BASE='data/processed/av/early_fusion_cache'
LAGS=(0,-20,20)


def subset():
    for actor in range(1,25):
        part='train' if actor<=16 else 'valid' if actor<=20 else 'test'
        for condition in (1,3):
            for sentence in (1,2):
                for repeat in (1,2):
                    yield f'01-{condition:02}-01-{sentence:02}-{repeat:02}-{actor:02}',part


def oid(body):
    return sha1(b'blob '+str(len(body)).encode()+b'\x00'+body).hexdigest()


def extract(cache,wav,key,part):
    v=(cache/BASE/'video_frames_5f_224'/part/f'02-{key}.npy').read_bytes()
    a=(cache/BASE/'audio_logmel_sr16000_mel80_t256'/part/f'03-{key}.npy').read_bytes()
    w=(wav/'RAVDESS'/('Actor_'+key[-2:])/f'03-{key}.wav').read_bytes()
    with wave.open(BytesIO(w),'rb') as reader:
        hz,samps,ch,bits=reader.getframerate(),reader.getnframes(),reader.getnchannels(),8*reader.getsampwidth()
    video=np.load(BytesIO(v),allow_pickle=False)
    mel=np.load(BytesIO(a),allow_pickle=False)
    if video.shape!=(5,3,224,224) or mel.shape!=(1,80,256):
        raise ValueError(key)
    if not (np.isfinite(mel).all() and np.all((video>=0)&(video<=1))):
        raise ValueError(key)
    crop=np.floor(video[:,:,48:176,48:176].astype(float)*255+.5).astype(np.int64)
    y=3*crop[:,0]+6*crop[:,1]+crop[:,2]
    visual=y.reshape(5,8,16,8,16).sum((2,4)).reshape(5,64)
    centers=[int(25*i*samps/hz+.5) for i in (1,2)]
    quant=np.floor(mel[0].T.astype(float)*1024+.5).astype(np.int64)
    audio=[]
    for lag in LAGS:
        snippets=[]
        for center in centers:
            start=center+lag-10
            if start<0 or start+21>256:
                raise ValueError('incomplete audio window')
            snippets.append(quant[start:start+21].reshape(3,7,8,10).sum((1,3)).reshape(-1).tolist())
        audio.append(snippets)
    return dict(id=key,part=part,git_video=oid(v),git_audio=oid(a),git_wav=oid(w),
                hz=hz,samps=samps,ch=ch,bits=bits,fmt=1,visual=visual.tolist(),
                centers=centers,audio=audio)


def combine(rows):
    data={r['id']:r for r in rows}
    if len(data)!=len(rows) or len(data)!=192:
        raise ValueError('duplicate or absent clips')
    records=[]
    for key,part in subset():
        r=data[key]
        if r['part']!=part or (r['hz'],r['bits'],r['fmt'])!=(48000,16,1):
            raise ValueError('incorrect video key or metadata')
        if r['centers']!=[int(25*i*r['samps']/r['hz']+.5) for i in (1,2)]:
            raise ValueError('time anchor mismatch')
        records.append(r)
    # Drop both sentences and both repetitions if one actor-condition has
    # duplicate video, audio or reduced features. This keeps the task balanced.
    before=records
    groups=set()
    duplicates={}
    for field in ('git_video','git_audio','git_wav','visual','audio'):
        seen={}
        for r in before:
            code=str(r[field])
            if code in seen:
                a,b=seen[code],r['id']
                duplicates.setdefault(field,[]).append([a,b])
                for key in (a,b):
                    groups.add((key[:5],key[-2:]))
            seen[code]=r['id']
    records=[r for r in before if (r['id'][:5],r['id'][-2:]) not in groups]
    if len(records)!=184:
        raise ValueError('unexpected duplicate groups')
    def digest(seq):
        return sha256(json.dumps(seq,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    keys=('id','part','git_video','git_audio','git_wav','hz','samps','ch','bits','fmt','centers')
    index=[{k:r[k] for k in keys} for r in records]
    art=dict(video_audio_source=CACHE,cache_ref=CACHE_REV,wave_metadata_source=WAV,wave_ref=WAV_REV,
             candidate_clips=len(before),duplicates=duplicates,retained=len(records),
             metadata_sha256=digest(index),all_sha256=digest(records),
             samples_min=min(r['samps'] for r in records),samples_max=max(r['samps'] for r in records),
             stereo=sum(r['ch']==2 for r in records),lags_centiseconds=list(LAGS))
    ids=np.array([r['id'] for r in records])
    v=np.array([r['visual'] for r in records],dtype=np.int64)
    a=np.array([r['audio'] for r in records],dtype=np.int64)
    if v.shape!=(184,5,64) or a.shape!=(184,3,2,24):
        raise ValueError('invalid feature shape')
    if any(len({sha256(row.tobytes()).digest() for row in data})!=len(data) for data in (v,a)):
        raise ValueError('duplicated feature tensor')
    tensors=dict(ids=ids,visual=v,audio=a)
    art['arrays_sha256']=array_hash(tensors)
    return art,tensors


def array_hash(tensors):
    return sha256(tensors['ids'].astype('S17').tobytes()+tensors['visual'].astype('<i8').tobytes()
                  +tensors['audio'].astype('<i8').tobytes()).hexdigest()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('cache_repo',type=Path)
    parser.add_argument('wav_repo',type=Path)
    parser.add_argument('--output',required=True,type=Path)
    opts=parser.parse_args()
    rows=[extract(opts.cache_repo,opts.wav_repo,key,part) for key,part in subset()]
    info,data=combine(rows)
    if info!=json.loads((ROOT/'source.json').read_text()):
        raise ValueError('the public source panel has changed')
    np.savez(opts.output,**data)
