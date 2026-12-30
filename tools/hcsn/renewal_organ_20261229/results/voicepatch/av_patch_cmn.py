"""Exploratory Mandarin digit comparison. Uses no recordings or Mandarin ASR.
The ten reference clips are generated separately by the system eSpeak voice."""
import sys,time,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from av_patch_common import organ,ref
import av_media_read as read
import av_media_emit as external
import numpy as np

# Character, tone and gesture durations. All phones/tones are handwritten.
WORDS=(
    ('零',2,'l55 ee89 ih68 ng117'),
    ('一',1,'ee286'),
    ('二',4,'eh52 er162 r79'),
    ('三',1,'s98 aa148 n100'),
    ('四',4,'s100 apical182'),
    ('五',3,'w48 uu316'),
    ('六',4,'l42 ee37 sch60 oh83 uu55'),
    ('七',1,'cl20 jq16 sh51 asp49 ee219'),
    ('八',1,'cl22 p15 aa240'),
    ('九',3,'cl18 jq17 sh35 ee44 sch58 oh130 uu83'))
CONTOURS={1:[1.15,1.16,1.15,1.15,1.14],2:[.91,.89,.93,1.04,1.18],
          3:[.88,.77,.71,.77,1.01],4:[1.21,1.13,.99,.85,.71]}

def tone_knots(parent,engine,index,style,flat=False):
    _,tone,seq=WORDS[index]
    u=parent.knots(engine,seq,style)
    times=np.arange(len(u))
    active=times[u[:,3]>.22]
    start,end=active[0],active[-1]
    goal=np.interp(times,np.linspace(start,end,5),CONTOURS[1 if flat else tone])*parent.STYLES[style][0]
    data=np.rint(goal/300*parent.Q).astype(int)
    last=int(data[0]);res=(0,)*20
    k=round(parent.S*.54)
    rows=((0,1,parent.S-k,k,0),)+((0,0,0,0,0),)*19
    for i,x in enumerate(data):
        raw=(parent.S-k)*int(x)+k*last+res[0]
        result,res=engine.step([int(x),last]+[0]*30,rows,res)
        ref.need((result[0],res[0])==divmod(raw,parent.S))
        last=result[0];u[i,10]=300*last/parent.Q
    return u

def samples(parent,engine,index,style,flat=False):
    u=tone_knots(parent,engine,index,style,flat)
    raw=parent.voiced(u,style,'direct')
    return np.rint(raw*(26500./np.max(abs(raw)))).astype('<i2')

def observer(x,fs):
    # The previously frozen 22.05 kHz isolated-word audio observer.
    z=np.interp(np.arange(0,len(x),fs/22050),np.arange(len(x)),x)
    bins,hop=read.segment(z)
    return read.acoustic(z[bins[0]*hop:(bins[-1]+1)*hop])

def pitch(x,fs):
    # Waveform-only autocorrelation pitch probe independent of synthesis.
    x=np.asarray(x,dtype=float)
    size=int(.046*fs);hop=int(.006*fs)
    frames=np.lib.stride_tricks.sliding_window_view(x,size)[::hop].copy()
    frames-=frames.mean(axis=1,keepdims=True)
    rms=np.sqrt((frames**2).mean(axis=1))
    low,high=int(fs/320),int(fs/65)
    length=1<<(2*size-1).bit_length()
    corr=np.fft.irfft(abs(np.fft.rfft(frames,length,axis=1))**2,n=length,axis=1)
    peaks=low+np.argmax(corr[:,low:high],axis=1)
    voiced=(rms>.16*max(rms))&(corr[np.arange(len(peaks)),peaks]>.35*corr[:,0])
    if voiced.sum()<8:return 0
    hz=fs/peaks[voiced]
    with np.errstate(invalid='ignore'):
        z=np.array([np.median(v) for v in np.array_split(hz,5)])
    z/=np.median(z)
    if z[0]-z[-1]>.18:return 4
    if z[0]-z[2]>.08 and z[-1]-z[2]>.12:return 3
    if z[-1]-z[0]>.14:return 2
    return 1

def run(root,elf):
    begin=time.perf_counter()
    ref.need(ref.filehash(root/'hia_q38.py')==ref.BASE['hia_q38.py'])
    sys.path.insert(0,str(root))
    from hia_q38 import CarryNative
    h=CarryNative(elf)
    parent=organ.isolated()
    parent.UNITS.update(apical=parent.unit(410,1560,2410,.77,.035,5140,1240),
            jq=parent.unit(315,2150,2780,0,.34,3780,1280,h=.02))
    speaker=external.Synth()
    bank=np.stack([observer(speaker.speak(ch,'cmn',48,162),speaker.rate)for ch,_,_ in WORDS])
    results={}
    for arm in ['direct','flat','espeak']:
        counts=np.zeros((10,10),int);closed=np.zeros((10,11),int);tones=np.zeros((4,5),int)
        starts=h.calls
        for style in (0,1):
            for label,(ch,t,_)in enumerate(WORDS):
                if arm=='espeak':x=speaker.speak(ch,'cmn',(53,61)[style],(167,181)[style]);fs=speaker.rate
                else:
                    x=samples(parent,h,label,style,arm=='flat');fs=16000
                    _,x=ref.wav_readback(x)
                target,similarity,gap=read.closest(bank,observer(x,fs))
                counts[label,target]+=1
                closed[label,target if similarity>.59 and gap>.045 else 10]+=1
                tones[t-1,(pitch(x,fs)-1)%5]+=1
        results[arm]={'n':20,'digit_nearest':int(np.trace(counts)),
             'digit_passed':int(np.trace(closed[:,:10])),'digit_rejected':int(closed[:,10].sum()),
             'wrong_accepted':int(20-np.trace(closed[:,:10])-closed[:,10].sum()),
             'tones_matched':int(np.trace(tones[:,:4])),'tone_counts':tones.tolist(),
             'closed_counts':closed.tolist(),'nearest_counts':counts.tolist(),'q38':h.calls-starts}
    return dict(arms=results,language='cmn',exposure='synthetic sources only, no Mandarin ASR',
         elapsed=time.perf_counter()-begin,code=ref.filehash(Path(__file__)))
if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True,indent=2))
