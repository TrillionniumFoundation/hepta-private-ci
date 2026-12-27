"""Build aligned v7-format tensors and posterior counterfactuals. No evaluation."""
import hashlib
import json
import os
from pathlib import Path
import sys
import subprocess
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'v7'))
from asr.replay_asr import setup,kernel,pcm,torch,np
from prefix import one_second
from acquire import SPEAKERS,freeze,render,digest

def sha_pre(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def require(value, reason):
    if not value:
        raise ValueError(reason)


def run(command):
    return subprocess.check_output(command, stderr=subprocess.PIPE)


def area_bins(x):
    edges = np.linspace(0, len(x), 1025)
    area = np.interp(edges, np.arange(len(x)+1), np.r_[0., np.cumsum(x,dtype=float)])
    return np.diff(area) / np.diff(edges)


def spectrum(x):
    # Preserve the 0--4 kHz speech band. Compute on the real clock before pooling.
    n = 1024
    centers = np.linspace(0,len(x)-1,32).round().astype(int)
    padded = np.pad(x,n//2)
    frames = np.stack([padded[i:i+n] for i in centers])
    power = abs(np.fft.rfft(frames*np.hanning(n)))**2
    bins = np.fft.rfftfreq(n,1/44100.)
    bands = np.stack([power[:,(bins>=a)&(bins<a+125)].mean(axis=1) for a in range(0,4000,125)],axis=1)
    log = np.log1p(10*bands)
    return (log/(1+log)).reshape(1024)



def make_packet(mpg,stem):
    meta=json.loads(run(["ffprobe","-v","error","-show_entries","stream=codec_type,codec_name,avg_frame_rate,start_time,sample_rate,width,height",
                              "-of","json",str(mpg)]))["streams"]
    vm=next(s for s in meta if s["codec_type"]=="video")
    am=next(s for s in meta if s["codec_type"]=="audio")
    require(vm["avg_frame_rate"]=="25/1" and am["sample_rate"]=="44100","native clocks")
    # Both time windows below refer to the common original MPEG timeline.
    vo,ao=float(vm["start_time"]),float(am["start_time"])
    require(abs(vo-ao)<=.04,"embedded stream start discrepancy")
    rawv=run(["ffmpeg","-nostdin","-v","error","-threads","1","-i",str(mpg),"-map","0:v:0",
              "-vf","scale=16:16:flags=area","-fps_mode","passthrough","-threads","1","-f","rawvideo","-pix_fmt","rgb24","-"])
    frames=np.frombuffer(rawv,dtype=np.uint8).reshape(-1,16,16,3).transpose(0,3,1,2)
    rawa=run(["ffmpeg","-nostdin","-v","error","-threads","1","-i",str(mpg),"-map","0:a:0","-ac","1","-ar","44100","-f","s16le","-"])
    audio=np.frombuffer(rawa,dtype="<i2").astype(np.float64)/32768
    require(len(frames)>=50 and len(audio)>=2*44100,"incomplete interval")
    # Anchor at the beginning of the video's timeline; map the audio's declared start.
    ai=lambda sec: int(round((sec+vo-ao)*44100))
    require(ai(0)>=-1764 and ai(1.5)>0 and ai(2.)<=len(audio),"audio window coverage")
    if ai(0)<0:
        prefix=np.r_[np.zeros(-ai(0)),audio[:ai(1.5)]]
    else:
        prefix=audio[ai(0):ai(1.5)]
    future=audio[ai(1.5):ai(2.0)]
    obj={"public_tokens":np.array(["blps".index(stem[0])+1],dtype=np.int64),
         "public_image":frames[37].copy(),"public_video":frames[[3,13,23,33]].copy(),
         "public_audio":spectrum(prefix),"persistence_audio":np.rint(32767*area_bins(audio[ai(1.):ai(1.5)])).astype("<i2"),
         "target_image":frames[49].copy(),"target_video":frames[[38,41,44,47]].copy(),
         "target_audio":np.clip(np.rint(32767*area_bins(future)),-32767,32767).astype("<i2"),
         "target_text":np.array(["bgrw".index(stem[1]),"abiw".index(stem[2])],dtype=np.int64)}
    for key,a in obj.items():
        require(np.isfinite(a).all(),key)

    return meta,obj


def recognize(net,labels,backend,filt,mpg,row,token,t):
    speech=pcm(mpg,row,t)
    signal=torch.from_numpy(speech.astype('float32')/32768)
    conv=torch.nn.functional.conv1d(torch.nn.functional.pad(signal[None,None],(17,458)),filt,stride=441)
    x=conv.transpose(1,2).reshape(1,-1)[:,:int(t*16000)]
    logits,_=net(x)
    lp=logits[0].double().log_softmax(-1).numpy()
    command=('bin','lay','place','set')[token]
    if t<1.5:
        masses,_=backend.censored_ctc_tree.grid(labels,command).run(lp)
    else:
        masses,_=backend.ctc_prefix_events.grid_law(lp,labels,command)
    law=np.exp(masses-np.logaddexp.reduce(masses))
    assert np.isfinite(law).all() and abs(law.sum()-1)<1e-9
    return law


def first_input(mpg,row,packet):
    video=packet['public_video'][:3].astype(float)/255
    token=int(packet['public_tokens'][0])-1
    return np.concatenate([np.eye(4)[token],one_second(mpg,row),video[-1].flatten(),
                           video.flatten(),np.zeros_like(video[0]).flatten()])


def prepare_one(models,folder,speaker):
    stage=folder/(speaker+'.prepared.json')
    if stage.exists():
        receipt=json.loads(stage.read_bytes())
        assert sha_pre(folder/(speaker+'.npz'))==receipt['bank']
        return receipt
    rows=json.loads((folder/(speaker+'.done.json')).read_bytes())
    assert len(rows)==32 and all(r['speaker']==speaker for r in rows)
    assert len({r['original_video_sha256'] for r in rows})==32
    features=[]
    events=[]
    records=[]
    start=time.perf_counter()
    for r in rows:
        stem=r['stem']
        path=folder/'originals'/speaker/(stem+'.mpg')
        assert sha_pre(path)==r['original_video_sha256']
        streams,z=make_packet(path,stem)
        packet=folder/'PACKETS'/(speaker+'-'+stem+'.npz')
        if packet.exists():
            with np.load(packet,allow_pickle=False) as old:
                assert set(old.files)==set(z) and all(np.array_equal(old[k],v) for k,v in z.items())
        else:
            np.savez(packet,**z)
        row=dict(**r,streams=streams,packet=packet.name,sha256=sha_pre(packet))
        f=first_input(path,row,z)
        features.append(f)
        events.append([recognize(*models,path,row,int(f[:4].argmax()),t) for t in (1.,1.25,1.5)])
        records.append(row)
    assert np.stack(features).shape==(32,4868) and np.stack(events).shape==(32,3,16)
    freeze(folder/(speaker+'.packets.json'),render(records))
    bank=folder/(speaker+'.npz')
    if bank.exists():
        with np.load(bank,allow_pickle=False) as old:
            assert np.array_equal(old['early'],features) and np.array_equal(old['events'],events)
    else:
        np.savez(bank,early=np.stack(features),events=np.stack(events))
    receipt=dict(speaker=speaker,manifest=digest(render(records)),bank=sha_pre(bank),count=len(records),
                 seconds=round(time.perf_counter()-start,4))
    freeze(stage,render(receipt))
    return receipt


@torch.inference_mode()
def run_all(grid,folder,mode='available'):
    if not __debug__:
        raise ValueError('assertions required')
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    folder=folder.resolve()
    os.chdir(grid)
    models=(*setup(),kernel())
    (folder/'PACKETS').mkdir(exist_ok=True)
    assert mode in ('all','available','follow')
    out=[]
    end=time.time()+2200
    for speaker in SPEAKERS:
        path=folder/(speaker+'.done.json')
        while mode=='follow' and not path.exists() and time.time()<end:
            time.sleep(8)
        if not path.exists() and mode=='available':
            continue
        out.append(prepare_one(models,folder,speaker))
        print(speaker,len(out),out[-1]['seconds'],flush=True)
    print(json.dumps(out),flush=True)


if __name__=='__main__':
    run_all(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
