"""Private four-second board and bilingual audio. No TTS or external IO.
English quantity/garment occupy windows 10..16 and 17..24. The Mandarin
quantity occupies 25..31. Frame/sampling boundaries are exact at 8 Hz/16 kHz.
"""
import io,tempfile,wave,json,subprocess
from pathlib import Path
import numpy as np
from PIL import ImageDraw
ROOT=Path(__file__).resolve().parent
RATE=16000;HOP=2000;SIZE=32*HOP
BOUNDS=(10,17,25,32)
WINDOWS=tuple(zip(BOUNDS,BOUNDS[1:]))
def need(v):
    if not v:raise ValueError('joint media contract')
def wavebytes(x):
    b=io.BytesIO()
    with wave.open(b,'wb')as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(RATE)
        f.writeframes(x.astype('<i2').tobytes())
    return b.getvalue()
def readwave(raw,n):
    need(raw[:4]==b'RIFF' and int.from_bytes(raw[4:8],'little')+8==len(raw))
    with wave.open(io.BytesIO(raw),'rb')as f:
        need(f.getnchannels()==1 and f.getsampwidth()==2 and f.getframerate()==RATE and f.getnframes()==n)
        return np.frombuffer(f.readframes(n),'<i2')
def waveform(bank,c,n):
    u=np.zeros(SIZE,'<i2')
    for frame,stop,x in ((11,17,bank[0][n]),(17,25,bank[0][10+c]),(26,32,bank[1][n])):
        need(frame*HOP+len(x)<stop*HOP)
        u[frame*HOP:frame*HOP+len(x)]=x
    return u
def energy(pcm):
    z=pcm[:SIZE].astype(float).reshape(32,HOP)
    return np.sqrt(np.mean(z*z,axis=1))
def pictures(board,c,n,pcm):
    images=board.make(c,n,True)
    images.extend(images[-1].copy()for _ in range(8))
    for i,(im,active)in enumerate(zip(images,energy(pcm)>500)):
        if active:
            # A lit underline in the header indicates which panel is spoken.
            x=18 if 17<=i<25 else 145
            ImageDraw.Draw(im).rounded_rectangle((x,0,x+91,5),radius=2,fill=(246,159,21))
    return images

def process(cmd,raw,fds=()):
    job=subprocess.run(cmd,pass_fds=fds,input=raw,capture_output=True,timeout=35)
    need(job.returncode==0)
    return job.stdout
def encode(images,audio):
    with tempfile.TemporaryDirectory(prefix='joint-clip-',dir=ROOT)as d,tempfile.TemporaryFile(dir=ROOT)as pcm:
        pcm.write(audio.astype('<i2').tobytes());pcm.seek(0)
        output=Path(d)/'draft.mp4'
        process(['ffmpeg','-nostdin','-v','error','-xerror','-threads','1','-filter_threads','1',
            '-f','rawvideo','-s','256x144','-pix_fmt','rgb24','-r','8','-i','pipe:0',
            '-f','s16le','-ac','1','-ar','16000','-i',f'pipe:{pcm.fileno()}',
            '-map','0:v:0','-map','1:a:0','-c:v','libx264','-bf','0','-threads','1','-preset','veryfast',
            '-g','32','-crf','18','-pix_fmt','yuv420p','-c:a','aac','-b:a','64k',
            '-movflags','+faststart','-f','mp4',str(output)],b''.join(im.tobytes()for im in images),(pcm.fileno(),))
        raw=output.read_bytes()
        need(3000<len(raw)<500000 and raw[4:8]==b'ftyp')
        return raw
def decode(raw):
    need(3000<len(raw)<500000 and raw[4:8]==b'ftyp')
    info=json.loads(process(['ffprobe','-v','error','-protocol_whitelist','pipe','-threads','1','-f','mov',
           '-show_entries','frame=media_type,best_effort_timestamp_time,nb_samples:stream=codec_name,codec_type,duration,sample_rate,width,height',
           '-of','json','-i','pipe:0'],raw))
    streams=info['streams']
    need(len(streams)==2 and [z['codec_name']for z in streams]==['h264','aac'])
    need((streams[0]['width'],streams[0]['height'],streams[1]['sample_rate'])==(256,144,'16000'))
    pts=[];samples=0
    ok=all(abs(float(z['duration'])-4.)<1.e-5 for z in streams)
    for f in info['frames']:
        t=float(f['best_effort_timestamp_time'])
        if f['media_type']=='video':pts.append(t)
        elif f['media_type']=='audio':
            ok=ok and abs(t-samples/RATE)<1.e-5
            samples+=int(f['nb_samples'])
        else:raise ValueError('unexpected track')
    need(len(pts)==32)
    ok=ok and SIZE<=samples<SIZE+1024 and all(abs(t-i/8.)<1.e-5 for i,t in enumerate(pts))
    with tempfile.TemporaryFile(dir=ROOT)as wav:
        pixels=process(['ffmpeg','-nostdin','-v','error','-xerror','-protocol_whitelist','pipe','-threads','1',
            '-filter_threads','1','-f','mov','-i','pipe:0','-map','0:v:0','-fps_mode','passthrough',
            '-pix_fmt','rgb24','-threads','1','-f','rawvideo','pipe:1',
            '-map','0:a:0','-ar','16000','-ac','1','-f','s16le',f'pipe:{wav.fileno()}'],raw,(wav.fileno(),))
        wav.seek(0)
        x=np.frombuffer(wav.read(),'<i2')
    need(len(x)==samples and len(pixels)==32*144*256*3)
    return np.frombuffer(pixels,'u1').reshape(32,144,256,3),x[:SIZE],bool(ok)
def compare(p,q):
    # Waveform checks are independent of the recognized words.
    a=p.astype(float);b=q.astype(float)
    norm=np.linalg.norm(a)*np.linalg.norm(b)
    if norm<1:return -1.,SIZE
    n=1<<(len(a)*2-1).bit_length()
    cross=np.fft.irfft(np.conj(np.fft.rfft(a,n))*np.fft.rfft(b,n),n)
    lag=int(np.argmax(cross))
    return float((a@b)/norm),abs(lag if lag<n//2 else lag-n)
def synchronization(frames,track,ref,pts):
    # Compare independently decoded RGB highlights with AAC energy.
    on=[]
    for x in (18,145):
        z=frames[:,1:5,x+5:x+86].astype(float).mean(axis=(1,2))
        on.append((z[:,0]>170)&(z[:,1]<216)&(z[:,2]<115))
    left,right=on
    voice=energy(track)>500
    stamp=all((left if lo==17 else right)[lo:hi].any() and voice[lo:hi].any() for lo,hi in WINDOWS)
    visible=np.count_nonzero((left|right)!=voice)
    match=(not left[:17].any() and not left[25:].any() and not right[17:25].any()
           and not (left|right)[:10].any()and not voice[:10].any())
    pairs=[compare(track[a*HOP:b*HOP],ref[a*HOP:b*HOP])for a,b in WINDOWS]
    corr=min(u for u,v in pairs);lag=max(v for u,v in pairs)
    return dict(pts=bool(pts),ribbon=bool(stamp and match and visible<=1),
        audio=bool(corr>=.90 and lag<=32),min_correlation=corr,max_abs_lag=lag,
        highlight_discrepancy=int(visible))
