"""Local encoder and fixed synthetic faults. Only operate in pcast.py's scratch directory."""
from copy import deepcopy
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys

import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import regional_media as chart
import receipt_audio as voice

ZH_LABELS=("非洲","亚洲","欧洲","北美洲","大洋洲","南美洲")
ZH_PHASES=("保存前","已保存","已撤销")
CASES=("original","gain","clock","speech","subtitle","frame","consistent","absent","silent","phrase")
FF=["ffmpeg","-nostdin","-hide_banner","-loglevel","error","-filter_threads","1"]


def slot(blob,seconds):
    width=32000*seconds
    if not 0<len(blob)<=width or len(blob)%2:
        raise ValueError("speech duration")
    return blob.ljust(width,b"\0")


@lru_cache(None)
def tag(t,j):
    words=(chart.PHASES[t]+" "+chart.LABELS[j]).lower()
    return slot(subprocess.check_output(FF+["-f","lavfi","-i","flite=text='"+words+"':voice=slt",
                "-ac","1","-ar","16000","-f","s16le","pipe:1"],
                stdin=subprocess.DEVNULL,timeout=20),3)


@lru_cache(None)
def number(d):
    return slot(voice._synthesize(voice.DIGITS[d],"slt"),2)


def timestamp(seconds,frac=0):
    return f"00:{seconds//60:02}:{seconds%60:02},{frac:03}"


def speech_and_text(data,case):
    chunks,cues=[],[]
    for t,field in enumerate(("before","saved","restored")):
        for i,n in enumerate(data[field]):
            k=t*6+i
            # Exchange just two values at save. The total and all other slots stay fixed.
            j=5-i if t==1 and i in (2,3) else i
            heard=data[field][j] if case=="speech" else n
            seen=data[field][j] if case=="subtitle" else n
            chunks.append(tag(t,j if case=="phrase" else i))
            for u,d in enumerate(str(heard)):
                chunks.append(bytes(64000) if (case,k,u)==("silent",8,0) else number(int(d)))
            start=timestamp(9*k,250 if (case,k)==("clock",8) else 0)
            stop=timestamp(9*k+9)
            cues.append(f"{k+1}\n{start} --> {stop}\n"
                        f"{chart.PHASES[t]} | {chart.LABELS[i]} | {seen} units\n"
                        f"{ZH_PHASES[t]} | {ZH_LABELS[i]} | {seen} 件\n\n")
    pcm=b"".join(chunks)
    if len(pcm)!=162*32000:
        raise ValueError("speech layout")
    if case=="gain":
        pcm=(np.frombuffer(pcm,dtype="<i2")//2).astype("<i2").tobytes()
    return pcm,"".join(cues)


def encode(data):
    chart.validate(data)
    alt=deepcopy(data)
    for name in ("counts","saved"):
        col=alt[name]
        col[2],col[3]=col[3],col[2]
    alt["plan"]=chart.binding(alt)
    chart.validate(alt)
    if alt["plan"]==data["plan"]:
        raise ValueError("inactive control")
    with TemporaryDirectory(dir=".") as raw:
        base=Path(raw)
        v,a,s=(str(base/name) for name in ("v.rgb","a.pcm","s.srt"))
        panels=[chart.frame(data,i).tobytes() for i in (1,2,3)]
        for idx,case in enumerate(CASES):
            current=alt if case=="consistent" else data
            pcm,sub=speech_and_text(current,case)
            seq=panels
            if case=="frame":
                seq=[panels[i] for i in (0,2,1)]
            if case=="consistent":
                seq=[chart.frame(alt,i).tobytes() for i in (1,2,3)]
            Path(v).write_bytes(b"".join(seq))
            Path(a).write_bytes(pcm)
            Path(s).write_text(sub,encoding="utf-8")
            inp=["-f","rawvideo","-pixel_format","rgb24","-video_size","1248x824",
                 "-framerate","1/54","-i",v,
                 "-f","s16le","-ac","1","-ar","16000","-i",a]
            streams=["-map","0:v:0","-map","1:a:0"]
            if case!="absent":
                inp+=["-f","srt","-i",s]
                streams+=["-map","2:s:0","-c:s","srt"]
            cmd=FF+["-n"]+inp+streams+["-map_metadata","-1","-c:v","ffv1","-threads:v","1",
                "-pix_fmt","bgr0","-fps_mode:v","passthrough","-c:a","pcm_s16le",
                "-fflags","+bitexact","-f","matroska",f"{idx:02}.mkv"]
            subprocess.run(cmd,check=True,stdin=subprocess.DEVNULL,timeout=60)
    return list(CASES)


if __name__=="__main__":
    if not Path.cwd().name.startswith("pcast-") or not Path(".pcast-job").is_file():
        raise RuntimeError("use pcast.py in a private run")
    print(json.dumps(encode(json.load(sys.stdin))))
