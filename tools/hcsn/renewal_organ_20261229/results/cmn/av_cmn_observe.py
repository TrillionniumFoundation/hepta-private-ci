"""Reproduce the old Mandarin template gate and test a separate acoustic path."""
from pathlib import Path
import sys,os,json,time
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from hashlib import sha256
import av_patch_cmn as old
import av_media_read as scan
import av_media_emit as external
import av_cmn_ps as ps
import numpy as np

def hia(path,elf):
    old.ref.need(old.ref.filehash(path/'hia_q38.py')==old.ref.BASE['hia_q38.py'])
    sys.path.insert(0,str(path))
    from hia_q38 import CarryNative
    return CarryNative(elf)
def parent(styles=None):
    p=old.organ.isolated('old',styles)
    p.UNITS.update(apical=p.unit(410,1560,2410,.77,.035,5140,1240),
            jq=p.unit(315,2150,2780,0,.34,3780,1280,h=.02))
    return p
def transfer(x,fs):
    if fs==16000:return x
    h=np.arange(-32,33)
    k=.69*np.sinc(.69*h)*np.hamming(len(h));k/=k.sum()
    y=np.convolve(x.astype(float),k,'same')
    u=np.interp(np.arange(0,len(x),fs/16000),np.arange(len(x)),y)
    return np.rint(np.clip(u,-32767,32767)).astype('<i2')
def vote(pcm):
    d=ps.Decoder()
    try:return d.read(pcm)
    finally:d.close()
def count(truth,pred):
    m=np.bincount(11*np.asarray(truth)+np.asarray(pred),minlength=110).reshape(10,11)
    return dict(n=len(truth),correct=int(np.trace(m)),abstain=int(m[:,10].sum()),
         wrong=int(m[:,:10].sum()-np.trace(m)),confusion=m.tolist())

def gate(x,fs,refs):
    v=old.observer(x,fs)
    i,score,gap=scan.closest(refs,v)
    return i if score>.59 and gap>.045 else 10,i,float(score),float(gap)

def moments(x,fs):
    x=np.asarray(x,float)
    step=fs//100
    z=x[:len(x)//step*step].reshape(-1,step)
    active=np.flatnonzero(np.sqrt((z*z).mean(axis=1))>max(70,.012*np.max(np.abs(x))))
    power=abs(np.fft.rfft(x))**2
    freq=np.fft.rfftfreq(len(x),1/fs)
    q=power/power.sum()
    return [(active[-1]-active[0]+1)*.01,float(freq@q),q[freq>2000].sum(),q[freq<500].sum()]

def evaluate(items,refs):
    truth=[];passed=[];closest=[];cross=[];scores=[];gaps=[];stats=[];tone=[]
    for target,x,fs in items:
        i,n,a,b=gate(x,fs,refs)
        truth.append(target);passed.append(i);closest.append(n)
        scores.append(a);gaps.append(b);stats.append(moments(x,fs))
        cross.append(vote(transfer(x,fs)))
        tone.append(old.pitch(x,fs)==old.WORDS[target][1])
    available=[i for i,x in enumerate(passed)if x<10]
    mapping=np.asarray(truth)
    selected=[k for k in available if passed[k]==cross[k]]
    return dict(ps=count(truth,cross),old_gate=count(truth,passed),nearest=count(truth,closest),
        consensus=count(truth,[passed[k] if passed[k]==cross[k] else 10 for k in range(len(truth))]),
        tone=int(sum(tone)),score_short=sum(x<=.59 for x in scores),gap_short=sum(y<=.045 for y in gaps),
        correct_nearest_rejected=sum(x==y and z==10 for x,y,z in zip(truth,closest,passed)),
        mean_by_digit=[np.round(np.mean(np.column_stack([scores,gaps,stats])[mapping==i],axis=0),5).tolist() for i in range(10)],
        duration_centroid_high_low=np.round(np.mean(stats,axis=0),5).tolist())

def run(path,elf):
    t=time.perf_counter()
    h=hia(path,elf)
    p=parent()
    s=external.Synth()
    refs=np.stack([old.observer(s.speak(ch,'cmn',48,162),s.rate)for ch,_,_ in old.WORDS])
    real=[(i,old.samples(p,h,i,k),16000)for k in range(2)for i in range(10)]
    flat=[(i,old.samples(p,h,i,k,True),16000)for k in range(2)for i in range(10)]
    peer=[(i,s.speak(ch,'cmn',(53,61)[k],(167,181)[k]),s.rate)
        for k in (0,1)for i,(ch,_,_)in enumerate(old.WORDS)]
    assert all(np.array_equal(raw,ref)for (_,raw,_),(_,ref,_)in zip(real,[(i,old.samples(p,h,i,k),16000)for k in (0,1)for i in range(10)]))
    result={name:evaluate(items,refs)for name,items in [('parent',real),('flat',flat),('espeak',peer)]}
    result['valid_ps_transfer_control']=result['espeak']['ps']['correct']>=14
    result.update(elapsed_s=time.perf_counter()-t,q38=h.calls,ps_model=ps.pins(),
        hashes={Path(x).name:sha256(Path(x).read_bytes()).hexdigest()for x in
          (__file__,old.__file__,scan.__file__,external.__file__,ps.__file__)})
    return result
if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2])),indent=2,sort_keys=True))
