"""Frozen 20-token and 100-pair synthetic tests. Never read speech corpora.
The direct generator needs only NumPy and the pinned HIA carry engine.
The peer reference, token recognizer and Q31 digit observers are external."""
import os,sys,time,resource
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
from pathlib import Path
import io,json,wave
from hashlib import sha256
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import av_voice_source as source
import av_voice_sphinx as sphinx
import av_media_emit as peer
BASE={
 'phone_fixed.py':'73c67c54a0a214d88a57fc923a3ce2ad15045dd4182bf4fb133bb63d5f430bdb',
 'phone_manual.py':'d6969e7eda82e36f964a4479e2f48b6d3d2d83125e1315bd224f34391996a329',
 'phone_evaluate.py':'adb5175ecbd02752e9087ff3e31d3bf8c8c7f320016eb7a8f79c910f4d36c5cb',
 'phone_guards.py':'0e301a3316234a10fdef94140bd5ff81cda4cc9f36d7141049b7ba8b399fd2a5',
 'audio60_steps.json':'3f0f53c5daa4b47b78736e4a14dd293e564a355c0fc5ea0bc1b7082901be69ec',
 'acoustic_guard.so':'084108d2b0af95f7e65c9e27a8372b926947c37141cb330d264f6a3ff7259b3e',
 'hia_q38.py':'98a10bf13cff9c49918965a8fe41e3d10557f90dbf9053738b896b282af32268',
 'hia_q38.hepta':'f2416a13149f9db2c482b11ef8094d6c8fdc9938be20255bb4297b12cea1c3f5',
}
def need(t):
    if not t:raise ValueError('contract')
def filehash(p):return sha256(p.read_bytes()).hexdigest()
def down(x):
    z=np.arange(-32,33)
    fir=.47*np.sinc(.47*z)*np.hamming(len(z));fir/=fir.sum()
    return np.convolve(x.astype(float)/32768.,fir,mode='same')[::2]
def speech(t,index,style):
    pitch,speed=((50,166),(60,182),(43,151))[style]
    y=peer.trim(t.speak(sphinx.WORDS[index],'en-us',pitch,speed)).astype(float)
    j=np.arange(-32,33);f=.69*np.sinc(.69*j)*np.hamming(len(j));f/=f.sum()
    y=np.convolve(y,f,'same')
    x=np.interp(np.arange(0,len(y),22050/16000),np.arange(len(y)),y)
    return np.rint(x*26500./np.max(np.abs(x))).astype('<i2')

def wav_readback(x):
    blob=source.wavebytes(x)
    with wave.open(io.BytesIO(blob),'rb')as f:
        need(f.getnchannels()==1 and f.getframerate()==16000 and f.getsampwidth()==2)
        pcm=np.frombuffer(f.readframes(f.getnframes()),'<i2')
    need(np.array_equal(x,pcm))
    return blob,pcm

def compare(d,g,lib,path,files):
    profiles=json.loads((path/'audio60_steps.json').read_text())
    codebook={'parent':g.ZERO,'spectrum':g.FULL,'negative1':tuple(profiles['negative1']['steps'])}
    need(all(list(v)==profiles[k]['steps'] for k,v in codebook.items()))
    y=np.tile(np.arange(10),len(files))
    data=g.ev.features([down(x)for row in files for x in row[:10]])
    x=g.f.quantize(np.column_stack((data/4.,np.ones(len(data)))))
    votes={name:g.dispatch(lib,x,coeff) for name,coeff in codebook.items()}
    def info(v):
        return {'correct':int((v==y).sum()),'total':len(y),'by_style':(v==y).reshape(-1,10).sum(1).tolist(),
                'by_digit':(v==y).reshape(-1,10).sum(0).tolist(),
                'confusion':np.bincount(10*y+v,minlength=100).reshape(10,10).tolist()}
    d['frozen_digit_observer']={k:info(v)for k,v in votes.items()}
    d['q31_calls']=len(y)*len(votes)
    bits=''.join(''.join(str(int(z))for z in arr)for arr in votes.values())
    d['vote_sha256']=sha256(bits.encode()).hexdigest()

def isolated(files,typed=False):
    confusion=np.zeros((20,21),int)
    styles=[]
    for row in files:
        ok=0
        for i,x in enumerate(row):
            # Fresh recognition context for each clip. No online adaptation.
            rec=sphinx.Decoder(('digits' if i<10 else 'items') if typed else 'all')
            try:v=rec.read(x)
            finally:rec.close()
            j=sphinx.WORDS.index(v)if v in sphinx.WORDS else 20
            confusion[i,j]+=1;ok+=int(i==j)
        styles.append(ok)
    return dict(n=int(confusion.sum()),digits_correct=int(np.trace(confusion[:10,:10])),
           items_correct=int(np.trace(confusion[10:,10:20])),unknown=int(confusion[:,20].sum()),
           by_style=styles,confusion=confusion.tolist())

def sequences(wordset):
    number=np.zeros((10,11),int);clothing=np.zeros((10,11),int)
    exact=0;duration=0;size=0
    h=sha256()
    for digit in range(10):
        for item in range(10):
            raw,x=wav_readback(source.pair(wordset[digit],wordset[10+item]))
            h.update(raw);duration+=len(x);size+=len(raw)
            engine=sphinx.Decoder('pair')
            try:v=engine.read(x)
            finally:engine.close()
            left,_,right=v.partition(' ')
            a=sphinx.WORDS[:10].index(left)if left in sphinx.WORDS[:10]else 10
            b=sphinx.WORDS[10:].index(right)if right in sphinx.WORDS[10:]else 10
            number[digit,a]+=1;clothing[item,b]+=1
            exact+=int(digit==a and b==item)
    return dict(n=100,digits_correct=int(np.trace(number)),items_correct=int(np.trace(clothing)),
        pairs_correct=exact,digit_confusion=number.tolist(),item_confusion=clothing.tolist(),
        seconds=duration/16000,bytes=size,ledger=h.hexdigest())

def summary(files):
    allwaves=[x.astype(float)/32768 for row in files for x in row]
    levels=[20*np.log10(np.sqrt(np.mean(x*x)))for x in allwaves]
    lengths=[len(x)/16000 for x in allwaves]
    return dict(rms_dbfs_range=[min(levels),max(levels)],duration_range_s=[min(lengths),max(lengths)],
        peak=float(max(np.max(abs(x))for x in allwaves)),seconds=sum(lengths),clips=len(allwaves),
        clipped=sum(int((abs(x)>.999).sum())for x in allwaves))

def run(path,elf,source_module=source):
    begin=time.perf_counter()
    need(all(filehash(path/k)==v for k,v in BASE.items()))
    sys.path.insert(0,str(path))
    import phone_guards as g
    from hia_q38 import CarryNative
    engine=CarryNative(elf)
    native=g.runtime(path/'acoustic_guard.so')
    synth=peer.Synth()
    data={};ledger={}
    for arm,styles in [('direct',3),('espeak',3),('no_air',1),('neutral',1),('no_track',1),('reverse',1)]:
        start=time.perf_counter();cpu=time.process_time()
        calls=engine.calls
        files=[];h=sha256()
        for j in range(styles):
            row=[]
            for i in range(20):
                if arm=='espeak':pcm=speech(synth,i,j)
                elif arm=='reverse':pcm=data['direct'][0][i][::-1].copy()
                else:pcm=source_module.pcm(engine,i,j,arm)
                raw,pcm=wav_readback(pcm);h.update(raw)
                row.append(pcm)
            files.append(row)
        data[arm]=files
        ledger[arm]=dict(wave_sha256=h.hexdigest(),q38_calls=engine.calls-calls,
            render_and_readback_s=time.perf_counter()-start,render_cpu_s=time.process_time()-cpu,**summary(files))
    # Every waveform is already materialized; scoring cannot reach synthesis.
    for arm,files in data.items():
        d=ledger[arm]
        start=time.perf_counter()
        compare(d,g,native,path,files)
        d['all20']=isolated(files)
        if arm in ('direct','espeak'):
            d['typed10']=isolated(files,typed=True)
            d['pairs']=sequences(files[0])
        d['score_wall_s']=time.perf_counter()-start
    return dict(arms=ledger,code={Path(f).name:filehash(Path(f))for f in
                [__file__,source_module.__file__,sphinx.__file__,peer.__file__]},
        external={'eSpeak_NG':synth.version,'PocketSphinx':sphinx.pins(),'reference':BASE,'q38':filehash(elf)},
        vocabulary=list(sphinx.WORDS),waveform_hz=16000,q38_calls=engine.calls,backend=engine.backend,
        training_steps=0,corpus_reads=0,elapsed_s=time.perf_counter()-begin,
        maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve()),indent=2,sort_keys=True))
