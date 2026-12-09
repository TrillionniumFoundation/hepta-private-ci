"""Materialize public prefixes and future native-format targets from the original synchronized MPEG."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import wave

import numpy as np


def sha(path):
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


def main(root):
    manifest=json.loads((root/"ORIGINALS.json").read_bytes())
    cases=json.loads((root/"CASES.json").read_bytes())
    expected={(v["speaker"],v["stem"],v["extension"]):v["sha256"] for v in manifest}
    require(len(cases)==192 and len(expected)==576,"complete natural-data cohort")
    dest=root/"PACKETS"
    dest.mkdir(exist_ok=True)
    colors=("blue","green","red","white")
    positions=("at","by","in","with")
    commands=("bin","lay","place","set")
    records=[]
    for row in cases:
        stem=row["stem"]; source=root/"originals"/row["speaker"]/stem
        for ext in (".mpg",".wav",".align"):
            require(sha(source.with_suffix(ext))==expected[row["speaker"],stem,ext],"original source")
        mpg=source.with_suffix(".mpg")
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
        alignment=[s.split() for s in source.with_suffix(".align").read_text().splitlines()]
        speech=[r for r in alignment if r[-1] not in ("sil","sp")]
        words=[w[-1] for w in speech]
        require(len(words)==6 and words[0][0]==stem[0] and words[1][0]==stem[1] and words[2][0]==stem[2],
                "word and filename agreement")
        # Secondary waveform is endpointed; it is never treated as a time-aligned full track.
        with wave.open(str(source.with_suffix(".wav"))) as wav:
            require((wav.getframerate(),wav.getnchannels(),wav.getsampwidth())==(25000,1,2),"aux WAV")
            endpoint_delta=wav.getnframes()-(int(speech[-1][1])-int(speech[0][0]))
        obj={"public_tokens":np.array([commands.index(words[0])+1],dtype=np.int64),
             "public_image":frames[37].copy(),"public_video":frames[[3,13,23,33]].copy(),
             "public_audio":spectrum(prefix),"persistence_audio":np.rint(32767*area_bins(audio[ai(1.):ai(1.5)])).astype("<i2"),
             "target_image":frames[49].copy(),"target_video":frames[[38,41,44,47]].copy(),
             "target_audio":np.clip(np.rint(32767*area_bins(future)),-32767,32767).astype("<i2"),
             "target_text":np.array([colors.index(words[1]),positions.index(words[2])],dtype=np.int64)}
        for key,a in obj.items():
            require(np.isfinite(a).all(),key)
        p=dest/(row["speaker"]+"-"+stem+".npz")
        if p.exists():
            with np.load(p,allow_pickle=False) as z:
                require(set(z.files)==set(obj) and all(np.array_equal(z[k],v) for k,v in obj.items()),"existing packet")
        else:
            np.savez(p,**obj)
        records.append(dict(**row,packet=p.name,sha256=sha(p),original_video_sha256=expected[row["speaker"],stem,".mpg"],
                            streams=meta,frame_count=len(frames),audio_samples=len(audio),endpoint_alignment_difference=endpoint_delta))
    out=root/"PACKETS.json"
    text=json.dumps({"original_manifest_sha256":sha(root/"ORIGINALS.json"),"prep_source_sha256":sha(Path(__file__)),
                     "cases":records},sort_keys=True,indent=2)+"\n"
    if out.exists(): require(out.read_text()==text,"existing final manifest")
    else: out.write_text(text)
    print("complete",len(records),sha(out),flush=True)


if __name__=="__main__":
    main(Path(sys.argv[1]))
