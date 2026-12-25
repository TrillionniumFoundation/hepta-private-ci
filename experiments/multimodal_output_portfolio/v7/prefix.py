"""Materialize timestamp-censored GRID inputs on the private data host."""
import hashlib
import json
from pathlib import Path
import sys
import subprocess
import numpy as np

SETS_V7 = {'fit': ('.','ASR_192','ORIGINAL',96),
           'evaluation': ('.','ASR_192','ORIGINAL',64),
           'external': ('EIGHT_SPEAKERS','ASR_EXTERNAL_128','EXTERNAL',128),
           'replica': ('REPLICA_256_PACKETS','REPLICA_256_FULL','REPLICA',256)}


def select_rows(root, key):
    sub,bank,tag,n = SETS_V7[key]
    records = json.loads((root/sub/'PACKETS.json').read_bytes())['cases']
    obs = json.loads((root/f'CENSORED_CTC_{tag}_V1'/'PUBLIC.json').read_bytes())
    rows = [(r,c) for r,c in zip(records,obs,strict=True)
            if tag!='ORIGINAL' or r['split']==key]
    assert len(rows)==n
    return rows


def one_second(src, row):
    streams = {s['codec_type']:s for s in row['streams']}
    assert streams['audio']['sample_rate']=='44100'
    assert streams['video']['avg_frame_rate']=='25/1'
    offset=float(streams['video']['start_time'])-float(streams['audio']['start_time'])
    a,b = round(44100*offset),round(44100*(1+offset))
    raw=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-threads','1','-i',str(src),
         '-map','0:a:0','-af',f'atrim=end_sample={b}','-ac','1','-ar','44100','-f','s16le','-'],
         stderr=subprocess.PIPE, timeout=20)
    head=np.pad(np.frombuffer(raw,dtype='<i2')[max(0,a):b],(max(0,-a),0))
    assert len(head)==44100
    # 32 ordered blocks of the first 43,520 samples, 32 contiguous
    # frequency bins per block, average power followed by log1p.
    x=head[:43520].astype(np.float64).reshape(32,1360)/32768
    f=np.fft.rfft(x*np.hanning(1360),n=2048,axis=1)[:,1:]
    return np.log1p((np.abs(f)**2).reshape(32,32,32).mean(2)).flatten()


def make_prefix(root,folder):
    folder.mkdir(exist_ok=False)
    sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
    log={}
    for key,(sub,_,_,n) in SETS_V7.items():
        frames=[]
        for r,c in select_rows(root,key):
            f=root/sub/'PACKETS'/r['packet']
            source=root/sub/'originals'/r['speaker']/(r['stem']+'.mpg')
            assert sha(f)==r['sha256']==c['packet'] and sha(source)==r['original_video_sha256']
            with np.load(f,allow_pickle=False) as z:
                cmd=np.eye(4)[int(z['public_tokens'][0])-1]
                # Public packet video has original frame indices [3,13,23,33].
                video=z['public_video'][:3].astype(float)/255
                image=video[-1]
                feat=np.concatenate([cmd,one_second(source,r),image.flatten(),
                                     video.flatten(),np.zeros_like(image).flatten()])
                assert feat.shape==(4868,) and np.isfinite(feat).all()
                frames.append(feat)
        target=folder/(key+'.npy')
        np.save(target,np.stack(frames),allow_pickle=False)
        log[key]=dict(rows=n,sha256=sha(target))
    (folder/'prefix.json').write_text(json.dumps(log))
    print(json.dumps(log))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit("assertions required")
    make_prefix(*map(Path,sys.argv[1:]))
