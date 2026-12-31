"""Recompile locked HIA, compare every Q38 quotient/remainder and test signal properties."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib,sys,time,io,wave,json
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import grid_voice as g
from grid_voice_lpc import diagnose

def sha(x):return hashlib.sha256(x).hexdigest()
def pin(file,identity):
    if sha(file.read_bytes())!=identity:raise ValueError('unexpected input identity')

def build(code,deps,target):
    code,deps=Path(code).resolve(),Path(deps).resolve()
    pin(code/'hia_q38.py','98a10bf13cff9c49918965a8fe41e3d10557f90dbf9053738b896b282af32268')
    pin(code/'hia_q38.hepta','f2416a13149f9db2c482b11ef8094d6c8fdc9938be20255bb4297b12cea1c3f5')
    sys.path[:0]=[str(code),str(deps)]
    import hia_q38 as hia
    from hepta import hia_agent_assembly as assembly,hia_program_native as native
    assert Path(hia.__file__).resolve().parent==code
    assert all(Path(m.__file__).resolve().parent==deps/'hepta'for m in (assembly,native))
    assert native._implementation_hash()=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991'
    p=assembly.assemble_program((code/'hia_q38.hepta').read_text('ascii'))
    if p.sha256!=hia.CORE:raise ValueError('core')
    obj=native.emit_program_machine(p,foreign_buffer_exports=(('positive_affine_carry_q38',1<<20),))
    if obj.sha256!='4f56628e81245060583371ea22d89b1a02dd2aa9657207fecabb5fc69367fd2b':raise ValueError('object')
    for k in ('one.so','two.so'):
        native.compile_program_machine(obj,program=p,output=target/k,linker='ld')
        pin(target/k,hia.ELF)
    return hia.CarryNative(target/'one.so'),hia.CarryAssembly(),dict(checked_core=p.sha256,
        object=obj.sha256,compiler=obj.implementation_sha256,assembly=hia.ASSEMBLY,original=hia.UPSTREAM,
        target=obj.target,profile=obj.profile,elf=hia.ELF,two_emissions_match_frozen_elf=True)

class Audit:
    def __init__(self,a,b):
        self.a=a;self.b=b;self.count=0;self.carry=hashlib.sha256()
    def step(self,x,w,r):
        y,c=self.a.step(x,w,r)
        yy,cc=self.b.step(x,w,r)
        assert y==yy and c==cc
        for j,(a,b,u,v,d)in enumerate(w):
            assert d==0 and 0<=u+v<=g.S
            # Independent integer conservation check, including the seven unused lanes.
            assert y[j]*g.S+c[j]==u*x[a]+v*x[b]+r[j]
            assert 0<=c[j]<g.S and 0<=y[j]<=g.Q
        self.carry.update(np.asarray((y,c),'<u8').tobytes())
        self.count+=1
        return y,c

def signal(x):
    x=x.astype(float)/32768
    power=abs(np.fft.rfft(x))**2
    return dict(rms_dbfs=round(float(10*np.log10(np.mean(x*x))),3),dc_abs=float(abs(x.mean())),
         clipped=int((abs(x)>=32767/32768).sum()),peak=float(max(abs(x))),peak_slope=float(max(abs(np.diff(x)))),
         high_energy_6k_fraction=float(power[int(len(x)*6000/16000):].sum()/power.sum()))

def decode(raw):
    with wave.open(io.BytesIO(raw))as w:
        assert w.getframerate()==16000 and w.getnchannels()==1 and w.getsampwidth()==2 and w.getcomptype()=='NONE'
        words=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2')
        assert len(raw)==44+len(words)*2 and words[0]==words[-1]==0
        return words

def run(code,deps):
    pin(HERE/'grid_voice_lpc.py','de7e4c3db525a3968ee34eaebbb5f7f5dfcb46fc82c80e800e35eab5f851ab20')
    pin(HERE/'grid_voice.py','4f6a33edea0956fa17f19da18e0b67683dbc52969a325e67871589a939371ee6')
    with TemporaryDirectory()as td:a,b,proof=build(code,deps,Path(td))
    check=Audit(a,b);metrics=[];raw_wave=[];charts={};cpu=[];native=[];stable=[]
    reject=0
    for bad in (False,True,1.,'1',None,-1,4):
        for k in [(bad,0),(0,bad)]:
            try:g.wav(*k)
            except ValueError:reject+=1
    assert reject==14
    def hear(key,index,pcm):
        pred,fig=diagnose(np.asarray(pcm).copy())
        z=charts.setdefault(key,dict(correct=0,trials=0,abstain=0,confusion=np.zeros((4,5),int)))
        z['correct']+=int(pred==index);z['trials']+=1;z['abstain']+=int(pred==-1)
        z['confusion'][index][pred]+=1
        return fig
    for style in range(4):
        for i in range(4):
            t=time.perf_counter();w=g.wav(i,style);cpu.append(time.perf_counter()-t)
            x=decode(w);raw_wave.append(w)
            assert np.array_equal(x,g.pcm(i,style)) and len(x)==80*g.STYLES[style][2]
            t=time.perf_counter();z=g.wav(i,style,engine=a);native.append(time.perf_counter()-t)
            assert w==z
            assert w==g.wav(i,style,engine=check)
            fig=hear('direct',i,x)
            assert signal(x)['clipped']==0
            metrics.append(signal(x))
            if style==0:stable.append(dict(word=g.WORDS[i],wav_sha256=sha(w),signal=metrics[-1],lpc_early_late_hz=fig))
            for mode in ('no_voice','no_air','flat','neutral'):
                hear(mode,i,g.pcm(i,style,mode=mode))
            hear('forced_next',i,g.pcm((i+1)%4,style))
            hear('constant_blue',i,g.pcm(0,style))
            hear('reversed',i,x[::-1])
            hear('silent',i,np.zeros_like(x))
            body=x.copy();body[:len(x)//4]=0;body[7*len(x)//10:]=0
            hear('vowel_only',i,body)
            y=x.astype(float)
            z=np.sign(y)*np.log1p(255*abs(y)/32768)/np.log(256)
            z=np.rint((1+z)*127.5)/127.5-1
            z=np.sign(z)*np.expm1(abs(z)*np.log(256))*32768/255
            hear('mu_law_8bit',i,z)
            for db in (30,15,5):
                for seed in range(5):
                    noise=np.random.default_rng(seed).standard_normal(len(y))
                    noise*=np.linalg.norm(y)/np.linalg.norm(noise)*10**(-db/20)
                    hear('awgn_%ddB'%db,i,np.clip(np.rint(y+noise),-32768,32767))
    for z in charts.values():z['confusion']=z['confusion'].tolist()
    assert check.count==4*sum(t[2]for t in g.STYLES)==b.calls and a.calls==check.count*2
    def timing(vals):return dict(samples=len(vals),total_ms=1000*sum(vals),median_ms=1000*float(np.median(vals)),max_ms=1000*max(vals))
    return dict(profile='four_isolated_words_v1',development_recordings=0,optimizer=False,candidates=1,
        style_words=len(raw_wave),sample_counts=[80*t[2]for t in g.STYLES],invalid_rejected=reject,
        native=dict(build=proof,words=16,steps_per_pass=check.count,native_steps=a.calls,assembly_steps=b.calls,
            checked_live_lanes=13*check.count,checked_all_lanes=20*check.count,trace_sha256=check.carry.hexdigest(),
            waveform_byte_identity=True,wave_concat_sha256=sha(b''.join(raw_wave))),
        timing=dict(host_control_and_sound=timing(cpu),native_control_and_host_sound=timing(native)),
        signal_range={k:[min(row[k]for row in metrics),max(row[k]for row in metrics)]for k in metrics[0]},
        default=stable,probe=charts,numpy=np.__version__,
        files={n:sha((HERE/n).read_bytes())for n in ['grid_voice.py','grid_voice_lpc.py','grid_voice_check.py']})
if __name__=='__main__':
    if not __debug__:raise ValueError('run without optimization')
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,indent=1))
