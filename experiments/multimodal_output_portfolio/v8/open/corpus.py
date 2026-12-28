"""Restricted host. Produce first/second/third-clock features and forecasts after the third clock."""
from pathlib import Path
import sys
import os
import subprocess
import json
import re
from time import perf_counter
sys.path.insert(1,str(Path(__file__).resolve().parents[2]/'v7'))
from asr.replay_asr import setup,sha,kernel,torch,np

PINS={'sintel':'80eb5a3ffec55a5074334b048caa5094d5114cd75d41488ab9e8ac27fbb5b876',
      'tos':'1cbbdb5893bafd0aefc69ef2238728360bca2cd75bf10ffd8f413493796fc1ff'}
FF=['ffmpeg','-nostdin','-threads','1','-copyts','-i']


def source(root,film):
    d=root/'OPEN_FILM_SOURCES_V1'
    file=root/'OPEN_FILM_PACKETS_V1'/film/'PACKETS.json'
    assert sha(file)==PINS[film]
    packet=json.loads(file.read_bytes())
    fp=d/(film+'_verified.json')
    assert sha(fp)==packet['source_sha256']
    rec=json.loads(fp.read_bytes())
    media=d/rec['media']
    assert sha(media)==rec['media_sha256'] and sha(d/rec['subtitle'])==rec['subtitle_sha256']
    probe=rec['probe']
    audio=next(v for v in probe['streams'] if v['index']==packet['audio_stream'])
    assert float(audio['start_time'])==float(probe['format'].get('start_time',0))==0
    rows=[]
    for case in packet['cases']:
        if not rows or case['cue']-rows[-1]['cue']>=4:
            rows.append(case)
    return packet,media,int(audio['sample_rate']),rows[:4*(len(rows)//4)]


def decode_audio(media,packet,sr):
    """Expose decoded samples and frames on their presentation clocks."""
    args=FF+[str(media),'-map','0:'+str(packet['audio_stream']),'-v','error','-ac','1',
             '-af',f'aresample={sr}:async=1:first_pts=0','-f','s16le','-']
    raw=subprocess.check_output(args)
    return np.frombuffer(raw,dtype='<i2')


def decode(media,packet,sr):
    pcm=decode_audio(media,packet,sr)
    args=FF+[str(media),'-map','0:'+str(packet['video_stream']),
             '-vf','scale=16:16:flags=area,format=rgb24,showinfo','-fps_mode','passthrough',
             '-threads','1','-f','rawvideo','-pix_fmt','rgb24','-']
    result=subprocess.run(args,check=True,capture_output=True)
    nums=re.findall(rb' n:\s*(\d+)\s+pts:\s*(-?\d+)\s+pts_time:',result.stderr)
    rate=re.search(rb'config in time_base:\s*(\d+)/(\d+)',result.stderr)
    ts=np.array([int(t) for i,t in nums])*int(rate[1])/int(rate[2])
    data=np.frombuffer(result.stdout,dtype=np.uint8).reshape(-1,16,16,3)
    assert len(data)==len(ts)==packet['original_video_frames'] and np.all(np.diff(ts)>0)
    return pcm,ts,data


def wave(raw,sr):
    x=torch.from_numpy(raw.astype('float32')/32768.)
    if sr==44100:
        k=kernel()
        y=torch.nn.functional.conv1d(torch.nn.functional.pad(x[None,None],(17,458)),k,stride=441)
        return y.transpose(1,2).reshape(1,-1)[:,:len(raw)*160//441]
    assert sr==48000
    # Local Hann-windowed sinc on the isolated prefix. Future samples never enter the filter.
    t=torch.arange(-48,49)*(.99/3)
    h=torch.sinc(t)*torch.hann_window(len(t),periodic=False)
    return torch.nn.functional.conv1d(x[None,None],(h/h.sum())[None,None],padding=48,stride=3)[0]


def summary(pcm,sr,times,frames,end):
    i=round(sr*end)
    x=pcm[i-sr//2:i].astype(float)/32768.
    assert len(x)==sr//2 and i<=len(pcm)
    # Last half-second split into five non-overlapping windows.
    xf=x.reshape(5,-1)
    power=np.abs(np.fft.rfft(xf*np.hanning(xf.shape[1]),axis=1))**2
    a=np.log1p(power[:,1:801].reshape(5,16,50).mean((0,2)))
    a=a/(1+a)
    grid=end-.5+np.arange(5)*.124
    ix=np.searchsorted(times,grid,side='left')-1
    assert np.all(times[ix]<end) and min(ix)>=0
    v=frames[ix].astype(float)/255
    image=v[-1].reshape(4,4,4,4,3).mean((1,3)).ravel()
    motion=np.abs(np.diff(v,axis=0)).mean((1,2,3)).ravel()
    return np.concatenate((a,image,motion))


def ctc(model,labels,pcm,sr):
    y=wave(pcm,sr)
    logits,_=model(y)
    p=logits[0].double().softmax(-1).numpy()
    m=p.argmax(1)
    first=np.r_[True,m[:-1]!=m[1:]] & (m!=0)
    hypothesis=''.join(labels[i] for i in m[first]).replace('|',' ').lower().strip()
    ent=-(p*np.log(p.clip(1e-30))).sum(1)
    tail=max(1,len(p)//5)
    features=[ent.mean(),ent[-tail:].mean(),1-p[:,0].mean(),1-p[-tail:,0].mean(),
              first.sum()/len(p),first[-tail:].mean(),p.max(1).mean(),p[-tail:].max(1).mean(),
              len(hypothesis.split()),len(hypothesis)]
    return hypothesis,np.asarray(features)


@torch.inference_mode()
def build(root,out):
    root,out=root.resolve(),out.resolve()
    out.mkdir(exist_ok=False,parents=True)
    os.chdir(root)
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    model,labels,_=setup()
    report={}
    for film in PINS:
        start=perf_counter()
        packet,media,sr,rows=source(root,film)
        print('loading',film,len(rows),flush=True)
        pcm,times,frames=decode(media,packet,sr)
        print('decoded',film,len(frames),flush=True)
        values=[]
        for r in rows:
            cue=r['cue']
            i=round((cue-.2)*sr)
            assert i>0 and (i+3*sr)/sr<cue+3
            observations=[]
            for t in (1,2,3):
                j=i+t*sr
                text,features=ctc(model,labels,pcm[i:j],sr)
                desc=summary(pcm,sr,times,frames,j/sr)
                observations.append((text,features,desc))
            # Require all future target frame timestamps to follow the last input.
            k=np.searchsorted(times,cue+3,side='left')-1
            assert times[k]>(i+3*sr)/sr
            target=summary(pcm,sr,times,frames,cue+3.5)
            values.append((r['target'],observations,target))
        path=out/(film+'.npz')
        np.savez_compressed(path,ref=[r[0] for r in values],
            text=[[o[0] for o in r[1]] for r in values],
            feat=[[o[1] for o in r[1]] for r in values],
            media=[[o[2] for o in r[1]] for r in values],target=[r[2] for r in values])
        n=len(rows)
        report[film]=dict(admitted=packet['admitted'],used=n,seconds=round(perf_counter()-start,5),
            asr_calls=3*n,rate=sr,frames=len(frames),hash=sha(path))
        print('complete',film,n,flush=True)
    (out/'summary.json').write_text(json.dumps(report))
    print(json.dumps(report))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    build(*map(Path,sys.argv[1:]))
