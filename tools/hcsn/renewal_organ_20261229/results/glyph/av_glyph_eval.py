"""Synthetic closed vocabulary probes. No external service, recording or account."""
from pathlib import Path
from hashlib import sha256
import os,sys,time,json,resource,io,subprocess
from collections import Counter
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[k]='1'
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import numpy as np
from PIL import Image
import av_media_emit as old
import av_media_read as read
import av_glyph_emit as source
import av_glyph_see as geometry

def sha(f):return sha256(f.read_bytes()).hexdigest()
def crop_glyph(x):return read.normalize(np.max(x[:66,137:],axis=2)<123)
def bank(new):
    # Explicitly same-style calibration, only one diagonal example per ID.
    samples=[np.asarray(new.make(i,i))for i in range(10)]
    return (np.stack([read.normalize(read.ink(x))for x in samples]),
            np.stack([crop_glyph(x)for x in samples]))
def raster(x,fmt):
    stream=io.BytesIO()
    if fmt=='PNG':x.save(stream,fmt,compress_level=3)
    else:x.save(stream,'JPEG',quality=22,subsampling=2)
    raw=stream.getvalue()
    with Image.open(io.BytesIO(raw))as im:return np.asarray(im.convert('RGB')),raw

def variants(x):
    for factor in (2,4,8):
        yield 'down'+str(factor),np.asarray(x.resize((256//factor,144//factor),Image.Resampling.LANCZOS).resize(x.size,Image.Resampling.LANCZOS))
    a=np.asarray(x)
    y=a.copy();y[:118,:129]=y[:118,:129][:,::-1]
    yield 'flip_icon',y
    yield 'flip_both_panels',np.concatenate((a[:,:129][:,::-1],a[:,129:][:,::-1]),axis=1)
    yield 'flip_board',a[:,::-1].copy()
    y=a.copy();y[15:114,55:76]=237
    yield 'cover_icon',y
    y=a.copy();y[31:42,148:234]=237
    yield 'cover_number',y
    y=a.copy();y[108:129,144:242]=237
    yield 'cover_tally',y
    y=a.copy();y[67:129,144:242]=237
    yield 'erase_tally',y

def strict(a,bank):
    try:return read.pixels(a,bank)[0]
    except ValueError:return None
def nearest(a,bank):
    try:c=read.closest(bank[0],read.normalize(read.ink(a)))[0]
    except ValueError:c=10
    try:n=read.closest(bank[1],crop_glyph(a))[0]
    except ValueError:n=10
    return c,n
def pair(c,n):return (c,n)if 0<=c<10 and 0<=n<10 else None
def measure(a,banks):
    out={}
    for label,b in banks.items():
        c,n=nearest(a,b)
        out[label+'_strict']=strict(a,b)
        out[label+'_nearest']=pair(c,n)
        out[label+'_category']=c
        out[label+'_digit']=n
    c,n,dots=geometry.panel(a)
    out.update(rule_category=c,rule_digit=n,tally=dots,rule_pair=pair(c,n),
               rule_checked=pair(c,n)if n==dots else None)
    return out

def encode(seq,crf):
    # 10 independent 24-frame GOPs. No audio or label track.
    raw=b''.join(z.tobytes() for frames in seq for z in frames)
    if len(raw)!=240*256*144*3:raise ValueError('frame size')
    def tool(input_bytes,args):
        p=subprocess.run(['ffmpeg','-nostdin','-v','error','-xerror','-protocol_whitelist','pipe',
               '-threads','1','-filter_threads','1',*args],input=input_bytes,timeout=60,capture_output=True)
        if p.returncode:raise RuntimeError('codec')
        return p.stdout
    payload=tool(raw,['-f','rawvideo','-pix_fmt','rgb24','-s','256x144','-r','8','-i','pipe:0',
        '-an','-c:v','libx264','-preset','veryfast','-bf','0','-crf',str(crf),'-g','24',
        '-keyint_min','24','-sc_threshold','0','-threads','1','-pix_fmt','yuv420p','-f','h264','pipe:1'])
    dec=tool(payload,['-f','h264','-i','pipe:0','-an','-threads','1','-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','pipe:1'])
    if len(dec)!=len(raw):raise ValueError('frame count')
    return np.frombuffer(dec,'u1').reshape(10,24,144,256,3),payload

def vote(items):
    values=[p for p in items if p is not None]
    return next((p for p,n in Counter(values).items()if n>=2),None)
def motion(frames):
    a=frames.astype(np.int16)
    dif=np.abs(np.diff(a,axis=0)).mean(axis=(1,2,3))
    first,last=[read.ink(frames[i])for i in (0,-1)]
    x0,x1=[np.nonzero(z)[1].mean()for z in (first,last)]
    return bool((x1-x0)>10 and last.sum()>1.65*first.sum() and np.count_nonzero(dif>.12)>=9)
def ascode(p):
    if p is None:return 10
    return int(p)
def arm(mode,engine,renderer,icons,banks):
    t=time.perf_counter();begin=engine.calls
    tally={};confusions={};ledger=sha256();nbytes=Counter()
    adverse=Counter();active=Counter();clips=0
    total_pre=total_codec=0.
    def record(variant,values,c,n):
        group=tally.setdefault(variant,{})
        for k,p in values.items():
            scalar=k.endswith(('_category','_digit'))or k=='tally'
            true=c if k.endswith('_category')else n if scalar else (c,n)
            reject=p is None or (scalar and p==10)
            verdict=2 if reject else int(p!=true)
            rec=group.setdefault(k,[0,0,0]);rec[verdict]+=1
            if scalar and variant=='png':
                a=confusions.setdefault(k,np.zeros((10,11),int));a[true,ascode(p)]+=1
    def collect(key,x,c,n):
        result=measure(x,banks);record(key,result,c,n);return result
    for c in range(10):
        seq=[];ctrl=[]
        start=time.perf_counter()
        for n in range(10):
            if mode=='legacy':clip=[old.picture(icons,c,n,i)for i in range(24)]
            else:clip=renderer.make(c,n,True)
            seq.append(clip)
        total_pre+=time.perf_counter()-start
        for n,clip in enumerate(seq):
            x=clip[-1]
            png,raw=raster(x,'PNG')
            if not np.array_equal(x,png):raise ArithmeticError('PNG drift')
            ledger.update(raw);nbytes['png']+=len(raw)
            vals=collect('png',png,c,n)
            for key,b in banks.items():
                try:z=read.png(raw,b)[0]
                except ValueError:z=None
                if z!=vals[key+'_strict']:raise ArithmeticError('parser mismatch')
            jpg,body=raster(x,'JPEG')
            ledger.update(body);nbytes['jpeg']+=len(body)
            collect('jpeg22',jpg,c,n)
            for name,distorted in variants(x):collect(name,distorted,c,n)
            # An explicit contradiction: splice a valid tally for another amount.
            wrong=png.copy();wrong[66:,137:]=np.asarray(seq[(n+1)%10][-1])[66:,137:]
            conflict=measure(wrong,banks)
            for key in ('legacy_strict','edited_strict','rule_checked'):
                adverse[key]+=int(conflict[key]is not None)
            ctrl.append(vals)
        for q in (18,40):
            start=time.perf_counter()
            decoded,body=encode(seq,q)
            total_codec+=time.perf_counter()-start
            key='h264_'+str(q);ledger.update(body);nbytes[key]+=len(body)
            for n,clip in enumerate(decoded):
                clips+=1
                active[key]+=int(motion(clip))
                z=collect(key,clip[-1],c,n)
                for k in ('legacy_strict','edited_strict','rule_checked'):
                    if ctrl[n][k]!=(c,n) or z[k]!=(c,n):continue
                    active[key+'_'+k+'_kept_correct']+=1
                for nbad in (1,2):
                    # Only frame RGB may identify the digit; no IDs enter voting.
                    three=[clip[i].copy()for i in (16,19,23)]
                    for f in three[-nbad:]:f[:66,137:]=237
                    result={}
                    for prefix,b in banks.items():
                        votes=[strict(f,b)for f in three]
                        result[prefix+'_vote']=vote(votes)
                        result[prefix+'_last']=votes[-1]
                    record(key+'_missing_'+str(nbad),result,c,n)
    assert clips==200 and all(sum(z)==100 for d in tally.values()for z in d.values())
    return dict(scores=tally,clean_confusions={k:v.tolist()for k,v in confusions.items()},
      inconsistent_accepted=dict(adverse),video=dict(active),encoded_bytes=dict(nbytes),
      stream_sha256=ledger.hexdigest(),q38=engine.calls-begin,elapsed=time.perf_counter()-t,
      render_seconds=total_pre,codec_seconds=total_codec)

def run(root,elf):
    tic=time.perf_counter();cpu=time.process_time()
    spec=ROOT/'av_glyph_lock.json'
    pins=json.loads(spec.read_text())
    if not all(sha(ROOT/k)==v for k,v in pins['files'].items()):raise ValueError('inputs')
    if sha(elf)!=pins['native'] or sha(root/'hia_q38.py')!=pins['engine']:raise ValueError('Q38')
    sys.path.insert(0,str(root))
    from hia_q38 import CarryNative
    engine=CarryNative(elf)
    primary=source.Wardrobe(engine);other=source.Wardrobe(engine,1)
    icons=old.icon_set()
    banks=dict(legacy=read.visual_bank(icons),edited=bank(primary))
    init=engine.calls
    result={mode:arm(mode,engine,r,icons,banks)for mode,r in (
        ('legacy',None),('edited',primary),('narrow',other))}
    assert init+sum(d['q38']for d in result.values())==engine.calls
    refused=0
    for bad in ((True,1),(-1,0),(0,10),(1,2.0),('2',3)):
        try:primary.make(*bad)
        except ValueError:refused+=1
    assert refused==5
    c=resource.getrusage(resource.RUSAGE_CHILDREN)
    return dict(arms=result,lock=sha(spec),setup_q38=init,total_q38=engine.calls,
       invalid_rejected=refused,wall=time.perf_counter()-tic,cpu=time.process_time()-cpu,
       child_cpu=c.ru_utime+c.ru_stime,peak_self_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
       peak_child_kib=c.ru_maxrss,ffmpeg=subprocess.check_output(['ffmpeg','-version']).splitlines()[0].decode())
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
