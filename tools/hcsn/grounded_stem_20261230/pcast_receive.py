"""No sender module or origin SQL. Decode this run's locally generated clips only."""
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import json
import re
import subprocess
import sys

import numpy as np
from PIL import Image
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import receipt_audio as audio
import regional_media_read as pixel
import regional_mobile as mobile

PHASE=("保存前","已保存","已撤销")
REGION=("非洲","亚洲","欧洲","北美洲","大洋洲","南美洲")
RATE=32000
FF=["ffmpeg","-nostdin","-hide_banner","-loglevel","error","-filter_threads","1"]
LOCAL=["-protocol_whitelist","file,pipe"]


class Refused(Exception):
    pass


def need(flag,reason):
    if not flag:
        raise Refused(reason)


def output(args):
    return subprocess.check_output(args,stdin=subprocess.DEVNULL,timeout=60)


def probe(path):
    info=json.loads(output(["ffprobe","-v","error",*LOCAL,"-show_packets","-show_streams",
        "-show_entries","stream=index,codec_name,codec_type,time_base,width,height,sample_rate,channels:"
        "packet=stream_index,pts,duration,size","-of","json",str(path)]))
    tracks=info["streams"]
    need(len(tracks)==3,"missing")
    v,a,s=tracks
    need([x["index"] for x in tracks]==[0,1,2] and
         [x["codec_type"] for x in tracks]==["video","audio","subtitle"] and
         [x["codec_name"] for x in tracks]==["ffv1","pcm_s16le","subrip"] and
         [x["time_base"] for x in tracks]==["1/1000"]*3 and
         (v["width"],v["height"],int(a["sample_rate"]),a["channels"])==(1248,824,16000,1),"format")
    packets=info["packets"]
    def track(i):
        return [p for p in packets if p["stream_index"]==i]
    need([p["pts"] for p in track(0)]==[0,54000,108000],"frame time")
    need([(p["pts"],p["duration"]) for p in track(2)]==[(9000*i,9000) for i in range(18)],"cue time")
    offset=0
    for p in track(1):
        n=int(p["size"])
        need(n>0 and n%2==0 and abs(p["pts"]*32-offset)<=16,"pcm time")
        offset+=n
    need(offset==162*RATE,"pcm length")


def demux(path,track,*args):
    return output([*FF,*LOCAL,"-threads","1","-i",str(path),"-map","0:"+track+":0",*args,"pipe:1"])


def panels(raw):
    size=1248*824*3
    need(len(raw)==3*size,"frame count")
    previous=[]
    for k in range(3):
        image=Image.frombytes("RGB",(1248,824),raw[k*size:(k+1)*size])
        stage,labels,cols=pixel.read_panel(image)
        need(stage==k+1,"frame order")
        need(cols[:len(previous)]==previous,"frame history")
        previous=cols
    c,x,y,z=previous
    rows=[list(row) for row in zip(labels,x,y,strict=True)]
    plan=sha256(json.dumps(rows,separators=(",",":")).encode("ascii")).hexdigest()
    return dict(regions=labels,counts=c,before=x,saved=y,restored=z,plan=plan),rows


def gains(raw):
    return raw,(np.frombuffer(raw,dtype="<i2")//2).astype("<i2").tobytes()


@lru_cache(None)
def headings():
    templates={}
    for t,phase in enumerate(pixel.VERSION):
        for j,tag in enumerate(pixel.TEXT):
            name=tag.split("   ")[1]
            text=(phase+" "+name).lower()
            raw=output([*FF,"-f","lavfi","-i",f"flite=text='{text}':voice=slt",
                        "-ac","1","-ar","16000","-f","s16le","pipe:1"])
            for g,buf in enumerate(gains(raw.ljust(3*RATE,b"\0"))):
                if len(buf)!=3*RATE or buf in templates:
                    raise RuntimeError("speech dictionary")
                templates[buf]=(t,j,g)
    return templates


@lru_cache(64)
def digit(raw,g):
    d,_=audio.recognize(raw)
    need(d is not None,"no digit")
    # DTW identifies the digit. The exact closed-channel check rejects extra acoustic content.
    ref=audio._synthesize(audio.DIGITS[d],"slt").ljust(2*RATE,b"\0")
    need(raw==gains(ref)[g],"unverified sound")
    return d


def hear(pcm):
    need(len(pcm)==RATE*162,"sound size")
    values=[]
    level=None
    for k in range(18):
        offset=RATE*9*k
        hit=headings().get(pcm[offset:offset+RATE*3])
        need(hit is not None and hit[:2]==divmod(k,6),"spoken label")
        if level is None:
            level=hit[2]
        need(level==hit[2],"gain shift")
        n=0
        for sec in (3,5,7):
            o=offset+RATE*sec
            n=10*n+digit(pcm[o:o+RATE*2],level)
        values.append(n)
    return values,level


def read_cues(blob):
    text=blob.decode("utf-8").replace("\r\n","\n")
    cues=text.rstrip("\n").split("\n\n")
    need(len(cues)==18,"cue count")
    values=[]
    for k,cue in enumerate(cues):
        t,i=divmod(k,6)
        lines=cue.splitlines()
        def clock(j):
            return f"00:{j*9//60:02d}:{j*9%60:02d},000"
        need(len(lines)==4 and lines[:2]==[str(k+1),clock(k)+" --> "+clock(k+1)],"cue alignment")
        name=pixel.TEXT[i].split("   ")[1]
        en=re.fullmatch(r"(.+) \| (.+) \| ([1-9][0-9]{2}) units",lines[2])
        need(en and en.groups()[:2]==(pixel.VERSION[t],name),"English cue")
        need(lines[3]==f"{PHASE[t]} | {REGION[i]} | {en[3]} 件","Chinese cue")
        values.append(int(en[3]))
    return values


def check(path,archive):
    probe(path)
    raw=demux(path,"v","-fps_mode:v","passthrough","-pix_fmt","rgb24","-threads:v","1","-f","rawvideo")
    data,rows=panels(raw)
    pcm=demux(path,"a","-f","s16le")
    spoken,gain=hear(pcm)
    text=read_cues(demux(path,"s","-f","srt"))
    expected=data["before"]+data["saved"]+data["restored"]
    need(expected==spoken,"speech mismatch")
    need(expected==text,"caption mismatch")
    # The archive is outside the media and never participates in reading words or digits.
    need(data["plan"]==json.loads(archive)["desktop"]["reply"]["plan"],"archive mismatch")
    pixel.bind(data,archive)
    payload=json.dumps(rows,separators=(",",":")).encode("ascii")
    need(list(mobile.parse(payload))==data["regions"],"mobile schema")
    return dict(status="pass",rows=rows,plan=data["plan"],pcm=sha256(pcm).hexdigest(),
                raster=sha256(raw).hexdigest(),gain_shift=gain,visual_numbers=63,
                spoken_digits=54,spoken_headers=18,subtitle_pairs=18)


if __name__=="__main__":
    if not Path.cwd().name.startswith("pcast-") or not Path(".pcast-job").is_file():
        raise RuntimeError("use pcast.py in a private run")
    archive=(HERE/"regional_hosts.json").read_bytes()
    if sha256(archive).hexdigest()!=pixel.HOSTS:
        raise RuntimeError("prior archive")
    results=[]
    for path in sorted(Path.cwd().glob("*.mkv")):
        try:
            results.append(check(path,archive))
        except Refused as e:
            results.append(dict(status=str(e)))
    print(json.dumps(results,sort_keys=True))
