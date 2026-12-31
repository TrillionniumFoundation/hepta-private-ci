"""Post-hoc local gate. Same words; new positions and noise only."""
from pathlib import Path
import sys,json,io,wave
from collections import Counter
import numpy as np
BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(BASE))
from stream_voice import observe,closures,CLOCKS,mutate
from stream_clock import sources,sha,NEGATIVE
from stream_message import bind,speak

def local(x,linear):
    old=observe(x,linear)
    previous=old['strict']
    ok=next((c for c in CLOCKS if c[0]==len(x)),None)
    if previous<0 or ok is None:return previous,-1,-1
    events=closures(ok,len(x))
    win=np.hanning(320)
    hz=np.fft.rfftfreq(320,1/16000)
    def spectral(x):
        f=np.lib.stride_tricks.sliding_window_view(x,len(win))[::80]
        return np.fft.rfft(f*win,axis=-1)[:,(hz>=100)&(hz<=3800)]
    p=spectral(events);s=1j*spectral(x)
    z=(p.conjugate()*s/np.maximum(1.e-14,abs(s))).real.sum(1)/np.maximum(1.e-12,np.linalg.norm(p,axis=1)/np.sqrt(2))
    rejected=z.min()<-2.5 or np.any((z[1:]<1.75)&(z[:-1]<1.75))
    return previous,previous,-1 if rejected else previous

def run(root,visual,code,deps):
    assert sha((BASE/'STREAM_LOCAL_PLAN_ZH.md').read_bytes())=='ca5a02dce23125e82070179fdeb557743f7ab7d9abd1513df232b18e94aaf94e'
    assert sha((BASE/'stream_message.json').read_bytes())=='838bdead1d7b8638de0c29f52da294a5cd4d980fbdf123d1bb16ad9c3aa35e48'
    linear,synth,_,files=sources(root)
    timing=np.random.Generator(np.random.PCG64(314198))
    rnd=np.random.Generator(np.random.PCG64(310097))
    result={'prior':{},'new':{}}
    def add(bucket,k,i,x):
        opt=result[bucket].setdefault(k,{})
        for name,p in zip(('strict','length','local'),local(x,linear)):
            group=opt.setdefault(name,Counter())
            group['n']+=1;group['accepted']+=int(p>=0)
            group['original_class']+=int(p==i);group['wrong_class']+=int(p!=-1 and p!=i)
    for style in range(4):
        for i in range(4):
            x=synth(i,style)
            for c in NEGATIVE+['clean','gain']+['noise_%d_%d'%(d,k)for d in (25,15)for k in range(3101,3105)]:
                add('prior',c.rsplit('_',1)[0]if c.startswith('noise')else c,i,mutate(x,c))
            for duration in (8,25,45):
                size=duration*16
                for seed in range(5):
                    while True:
                        a,b=sorted(timing.integers(round(.05*len(x)),round(.95*len(x))-size+1,size=2))
                        if b-a>=size:break
                    y=x.copy();y[b:b+size]=x[a:a+size]
                    add('new','copy_'+str(duration),i,y)
                    y[a:a+size]=x[b:b+size]
                    add('new','swap_'+str(duration),i,y)
            for k in range(5):
                z=rnd.standard_normal(len(x));z*=np.linalg.norm(x.astype(float))*.1/np.linalg.norm(z)
                add('new','awgn_20',i,np.clip(np.rint(x+z),-32768,32767).astype('<i2'))
    # Only the audio gate changes. Reuse the prior verified visual/text results;
    # serialize and decode all five audio slots again.
    sys.path.insert(0,str(visual))
    from grid_visual_check import kernels,Witness
    a,b,_=kernels(code,deps);meter=Witness(a,b)
    text='00102031121322330'
    clips=[synth(i,0,meter)for i in range(4)]
    mc={}
    for offset in (0,4,8,12):
        ids=list(map(int,text[offset:offset+5]))
        plan=bind(ids,meter)
        for c in ('clean','near','far','short'):
            samples=np.concatenate([np.pad(mutate(clips[i],c)if k==2 else clips[i],(3200,3200))for k,i in enumerate(ids)])
            with wave.open(io.BytesIO(speak(samples)))as f:
                raw=np.frombuffer(f.readframes(64000),'<i2').astype(float).reshape(5,12800)
            assert not np.any(raw[:,:2560])and not np.any(raw[:,-2560:])
            decoded=[local(x[3200:9600],linear)for x in raw]
            by=mc.setdefault(c,Counter())
            for j,name in enumerate(('strict','length','local')):
                by[name]+=int(bind([item[j]for item in decoded],meter)==plan)
    result['audio_rescan_messages']=mc;result['native_assembly_checks']=meter.calls
    result['full_gate']=all(v['local']['accepted']==0 for k,v in result['new'].items()if k!='awgn_20')and result['prior']['clean']['local']['original_class']==16
    return result
if __name__=='__main__':
    if not __debug__:raise ValueError('assertions required')
    print(json.dumps(run(*(Path(k).resolve()for k in sys.argv[1:])),indent=1,sort_keys=True))
