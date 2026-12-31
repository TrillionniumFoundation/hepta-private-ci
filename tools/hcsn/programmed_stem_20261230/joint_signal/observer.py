"""Media readers. No emitter imports, private state, manifests or source tokens."""
from pathlib import Path
from hashlib import sha256
import json
import subprocess
import re
import wave
import numpy as np
from PIL import Image

# Receive-side protocol, hand-transcribed as hexadecimal five-bit rows.
TABLE={
 '0':'0e11131519110e','1':'040c040404040e','2':'0e11010204081f','3':'1e01010e01011e',
 '4':'02060a121f0202','5':'1f10101e01011e','6':'0608101e11110e','7':'1f010204080808',
 '8':'0e11110e11110e','9':'0e11110f01020c','W':'1111111515150a','A':'0e11111f111111',
 'I':'0e04040404040e','T':'1f040404040404','H':'1111111f111111','E':'1f10101e10101f',
 'L':'1010101010101f','D':'1e11111111111e','V':'11111111110a04','O':'0e11111111110e',
 'N':'11191915131311'}
CODE={bytes.fromhex(v):k for k,v in TABLE.items()}


def ensure(ok):
    if not ok:
        raise ValueError('media protocol mismatch')


def raw_text(s):
    ensure(type(s) is str and re.fullmatch('(WAIT|HELD|VOID|DENIED) (0|[1-9][0-9]{0,3})',s))
    name,num=s.split()
    return name.lower(),int(num)


def pixels(frame):
    ensure(frame.shape==(168,320,3))
    texts=[]
    for y,n in ((23,6),(90,4)):
        chars=[]
        for j in range(n):
            x=26+j*36
            data=frame[y:y+42,x:x+30].max(axis=2)>160
            bits=data.reshape(7,6,5,6).sum((1,3))
            ensure(np.all((bits==0)|(bits==36)))
            if not bits.any():
                continue
            ensure(len(chars)==j)
            key=((bits>0)@(1<<np.arange(4,-1,-1))).astype('u1').tobytes()
            ensure(key in CODE)
            chars.append(CODE[key])
        texts.append(''.join(chars))
    return raw_text(' '.join(texts))


def wave_file(path):
    with wave.open(str(path),'rb') as f:
        ensure(f.getnchannels()==1 and f.getsampwidth()==2 and f.getframerate()==16000)
        return np.frombuffer(f.readframes(f.getnframes()),'<i2')


def movie(path):
    def decode(args):
        cmd=['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-cpucount','1','-threads','1',
             '-filter_threads','1','-i',str(path),'-threads','1',*args,'pipe:1']
        return subprocess.run(cmd,check=True,timeout=25,capture_output=True).stdout
    video=decode(['-map','0:v:0','-pix_fmt','rgb24','-f','rawvideo'])
    audio=decode(['-map','0:a:0','-f','s16le'])
    meta=subprocess.check_output(['ffprobe','-v','error','-show_entries',
            'stream=codec_name,width,height,avg_frame_rate,sample_rate,start_time','-of','json',
            str(path)],timeout=10)
    a,b=json.loads(meta)['streams']
    ensure(a['codec_name']=='ffv1' and (a['width'],a['height'])==(320,168)
           and a['avg_frame_rate']=='25/1' and b['codec_name']=='pcm_s16le'
           and b['sample_rate']=='16000' and float(a['start_time'])==float(b['start_time'])==0.)
    return np.frombuffer(video,'u1').reshape(-1,168,320,3),np.frombuffer(audio,'<i2')


def cues(frames):
    # Fixed token slots. At most one active underline is permitted per frame.
    state=frames[:,72,32].max(1)>160
    body=frames[:,139,32:175:36,:].max(2)>160
    flags=np.column_stack((state,body))
    ensure(np.all(flags.sum(1)<=1))
    return np.where(flags.any(1),flags.argmax(1),-1)


def sync(track,pcm,digits):
    ensure(len(pcm)==len(track)*640)
    active=np.max(abs(pcm.astype('i4').reshape(-1,640)),axis=1)>80
    ensure(not np.any(active&(track<0)))
    runs=track[np.r_[True,np.diff(track)!=0]]
    expected=[-1]
    for k in range(1+digits):
        expected.extend((k,-1))
        ensure(np.count_nonzero(active&(track==k))>=4)
    ensure(list(runs)==expected)
    return int(active.sum())


def fails(fn,*args):
    try:
        fn(*args)
    except ValueError:
        return 1
    return 0


def inspect(path):
    text=(path/'receipt.txt').read_text(encoding='utf8')
    ensure(text.count('\n')==1 and text.endswith('\n'))
    label=raw_text(text[:-1])
    still=np.array(Image.open(path/'receipt.png').convert('RGB'))
    image=pixels(still)
    pcm=wave_file(path/'receipt.wav')
    frames,mux=movie(path/'receipt.mkv')
    ensure(np.array_equal(pcm,mux) and image==label)
    # The two decoded text regions must be invariant across all frames.
    ensure(all(np.array_equal(f[y:y+42],still[y:y+42]) for f in frames for y in (23,90)))
    ensure(pixels(frames[0])==label and pixels(frames[-1])==label)
    cues0=cues(frames)
    periods=len(str(label[1]))
    sounded=sync(cues0,pcm,periods)
    tests=[fails(sync,cues0[:-1],pcm,periods),fails(sync,cues0,np.roll(pcm,3*640),periods),
           fails(sync,cues0,np.zeros_like(pcm),periods)]
    digest=sha256(text.encode()+still.tobytes()+frames.tobytes()+mux.tobytes()).hexdigest()
    return label,pcm,len(frames),sounded,tests,digest
