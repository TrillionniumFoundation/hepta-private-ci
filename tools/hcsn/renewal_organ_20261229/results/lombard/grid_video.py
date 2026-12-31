"""Front view of one utterance. Neither transcript nor filename is a feature.
The search area, per-clip motion peak, and 12x8 aperture grid are fixed, not learned from face identities.
"""
import os,subprocess,io,json
from fractions import Fraction
import numpy as np
from scipy.ndimage import uniform_filter
from scipy.interpolate import interp1d

SIDE=96
SLOTS=20
VIEW=(8,12)
SHAPE=(SLOTS,8,12,2)
def frames(b):
    if not 100<len(b)<8*1024*1024:raise ValueError('length')
    with os.fdopen(os.memfd_create('clip',os.MFD_CLOEXEC),'wb')as f:
        f.write(b);f.flush();f.seek(0)
        fd=f.fileno();p='/proc/self/fd/%d'%fd
        def call(cmd):
            r=subprocess.run(cmd,pass_fds=(fd,),capture_output=True,timeout=15)
            if r.returncode:raise ValueError('decoder')
            return r.stdout
        opts=['-v','error','-protocol_whitelist','file,pipe','-threads','1','-f','mov','-i',p]
        z=json.loads(call(['ffprobe','-select_streams','v:0','-show_entries','stream=width,height,codec_name,duration,nb_frames,start_time','-of','json']+opts))
        info=z['streams'][0]
        if (int(info['width']),int(info['height']),info['codec_name'])!=(720,480,'h264'):raise ValueError('shape')
        n=int(info['nb_frames']);duration=float(info['duration']);start=float(info['start_time'])
        if not (5<=n<=256 and .15<=duration<=12 and abs(start)<=1.e-3):raise ValueError('clock')
        f.seek(0)
        out=call(['ffmpeg','-nostdin','-filter_threads','1']+opts+['-an','-map','0:v:0','-vf',
              'scale=96:96:flags=area,format=rgb24','-frames:v','257','-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','pipe:1'])
        if len(out)!=n*SIDE*SIDE*3:raise ValueError('framecount')
        return np.frombuffer(out,dtype=np.uint8).reshape(n,SIDE,SIDE,3),duration
def find_center(v):
    # Only smooth motion and a fixed normalized lower-face prior. No classification target.
    r,g,b=v.transpose(3,0,1,2).astype(np.float32)
    y=(r+2*g+b)*.25
    motion=uniform_filter(abs(np.diff(y,axis=0)).mean(0),size=(6,11))
    yy,xx=np.ogrid[:SIDE,:SIDE]
    prior=np.exp(-.5*(((xx-49)/12.)**2+((yy-65)/17.)**2))
    score=motion*prior
    cy,cx=np.unravel_index(score[45:81,32:66].argmax(),(36,34))
    cy=int(cy+45);cx=int(cx+32)
    # Subpixel barycentre around the peak. Bias the aperture centre one pixel down.
    m=motion[cy-5:cy+6,cx-10:cx+11]**2
    if m.sum()<1.e-5:raise ValueError('static')
    oy,ox=np.ogrid[-5:6,-10:11]
    cy=int(round(cy+(m*oy).sum()/m.sum()+1))
    cx=int(round(cx+(m*ox).sum()/m.sum()))
    return int(np.clip(cy,12,84)),int(np.clip(cx,18,78)),y,r-g
def crop(packet):
    raw,a,b,seconds=packet
    v,duration=frames(raw)
    if b>duration+.02:raise ValueError('bounds')
    cy,cx,y,chroma=find_center(v)
    def patch(z):
        return z[:,cy-12:cy+12,cx-18:cx+18].reshape(len(z),8,3,12,3).mean((2,4))
    z=np.stack((patch(y),patch(chroma)),axis=-1)
    # Nominal centre of each video frame, clock in seconds. Four ticks of margin either side.
    time=(np.arange(len(z))+.5)*duration/len(z)
    t=a+(b-a)*(np.arange(-4,16)+.5)/12.
    grid=interp1d(time,z,axis=0,bounds_error=False,fill_value=(z[0],z[-1]))(t)
    if grid.shape!=SHAPE or not np.isfinite(grid).all():raise ValueError('numerics')
    return grid.astype('<f4'),(cy,cx,len(z),duration-seconds)
def try_crop(packet):
    if packet is None:return 'not_found',None,None
    try:
        x,p=crop(packet)
    except (ValueError,KeyError,IndexError,subprocess.TimeoutExpired)as e:
        return str(e)if isinstance(e,ValueError) and len(str(e))<14 else 'video',None,None
    return 'ok',x,p
