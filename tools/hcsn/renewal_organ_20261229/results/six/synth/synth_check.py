"""Verify synthetic waveforms and model implementation. No listener or ASR labels."""
import sys,os,json,tempfile,hashlib
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from synth_make import frozen,check,decode,sha,pack
NATIVE={
    'hia_kernel.py':'1401a4eec111d49e335221090e362cff11a616df32ffe3b7f948d4d9d36650ad',
    'native31.so':'b904368062925df70beee2f3d72a45f7308986298a0a6b179fc8948987ed25b1',
    'affine_step.hepta':'f5bd27856831b3f09643ed2897585c1ba13e3f96a7589b8220411c8e249d945f',
    'build.json':'5aad625f74bf98bf69ffe48339ed93c1fc4155b66557db9212298d019878e761'}
LOCK='b237ad5a4b54f598a05d3ec5355b53923c24375fecc90b16891d0ee9476da6df'
def hia(base,tmp):
    src=base/'grid31replay1'
    files={n:((base if n=='native31.so'else src)/n).read_bytes()for n in NATIVE}
    check({n:sha(x)for n,x in files.items()}==NATIVE,'pinned core')
    for n,x in files.items():
        (tmp/('affine_step.so' if n=='native31.so' else n)).write_bytes(x)
    sys.path.insert(1,str(tmp))
    from hia_kernel import NativeAffineStep
    return NativeAffineStep(tmp)
def ag(rows):
    return {k:[float(fn([x[k]for x in rows]))for fn in (min,np.median,max)]for k in rows[0]}
def quality(x,cuts):
    # Independent waveform statistics. None provides a semantic verdict.
    v=x.astype(float)/32768.
    def db(q):return 10.*np.log10(max(1.e-24,q))
    power=np.abs(np.fft.rfft(v))**2
    f=np.fft.rfftfreq(len(v),1/16000.)
    top=int(np.searchsorted(np.cumsum(power),power.sum()*.99))
    zones=[db(np.mean(v[a:b]**2))for a,b in cuts]
    active=np.array([np.mean(t*t)for t in np.array_split(v,len(x)//160)])
    return dict(seconds=len(x)/16000.,rms_dbfs=db(v@v/len(v)),peak=float(abs(v).max()),
            dc_abs=abs(float(v.mean())),flat_rails=int(np.sum(abs(v)>=32767/32768)),
            first_last_60ms_max_code=int(max(abs(x[:960]).max(),abs(x[-960:]).max())),
            band99hz=f[top],energy_hz4000_up=float(power[f>=4000].sum()/power.sum()),
            shortest_word_rms_dbfs=zones[int(np.argmin(cuts[:,1]-cuts[:,0]))],
            weakest_word_rms_dbfs=min(zones),active_fraction=float(np.mean(active>1e-5)))
def counter():
    from synth import synth,plan,smooth,source,pcm,render
    from synth_words import VOCAB
    from synth_track import UNIT
    nerr=0
    for bad in ([0]*5,[0]*7,[-1]*6,[0,0,0,25,0,0],[False]*6,[0.]*6,['0']*6):
        try:synth(bad)
        except ValueError:nerr+=1
    check(nerr==7,'invalid input')
    y=[2,3,0,10,3,0]
    x=synth(y)
    original=x.astype(float);back=original[::-1]
    mag=abs(np.fft.rfft(original));rev=abs(np.fft.rfft(back))
    check(np.array_equal(x,synth(np.asarray(y)))and not np.array_equal(original,back),'interface')
    result=dict(invalid_rejected=nerr,reverse=dict(different_code_count=int(np.sum(original!=back)),
        max_relative_to_peak=float(abs(mag-rev).max()/max(mag)),same_energy=bool(original@original==back@back)))
    # Style 3 rounds m,n to the same length, leaving only location and nasal target changes.
    y1=[1,2,1,VOCAB[3].index('m'),5,3];y2=[1,2,1,VOCAB[3].index('n'),5,3]
    p,ix=plan(y1,3);q,jx=plan(y2,3)
    a,b=render(y1,3)[0],render(y2,3)[0]
    check(np.array_equal(ix,jx)and not np.array_equal(a,b),'full m n')
    diff=np.flatnonzero(np.any(p!=q,axis=0)).tolist()
    for t in (p,q):
        t[:,[0,1,2,4]]=np.array([480.,1400.,2450.,0.])/UNIT[[0,1,2,4]]
    z1=pcm(sum(source(smooth(p),3)))
    z2=pcm(sum(source(smooth(q),3)))
    result['merged_m_n']=dict(addresses=[y1,y2],different_control_columns=diff,
        original_different=int(np.sum(a!=b)),after_merge_different=int(np.sum(z1!=z2)),
        completely_identical=bool(np.array_equal(z1,z2)))
    # A duration-only classifier knows style and slot boundaries, a very strong concession.
    strict=[]
    for v in range(4):
        seen=[]
        for j,g in enumerate(VOCAB):
            ticks=[]
            for k in range(len(g)):
                y=[0]*6;y[j]=k
                _,cuts=plan(y,v)
                ticks.append(int(cuts[j,1]-cuts[j,0]))
            seen.append(len(set(ticks)))
        strict.append(dict(unique_durations=seen,best_per_uniform_grammar=int(np.prod(seen))))
    result['duration_oracle']=strict
    return result
def checkall(root,engine):
    from synth_track import plan,smooth,coefficients,UNIT,HOP,D,SLOW,LINK,FAST
    from synth import source,pcm
    from synth_trial import suite
    from synth_words import VOCAB
    seal=(root/'synth_lock.json').read_bytes()
    check(sha(seal)==LOCK,'lock')
    stamp=json.loads(seal)
    raw=(root/'synth_key.json').read_bytes()
    check(sha(raw)==stamp['key_sha'],'manifest')
    key=json.loads(raw)
    body=hashlib.sha256()
    n=0;rows=[];vrows=[[]for _ in range(4)]
    maxsplit=0.;peak=0.;floor=1.;maxdelta=0.
    diffA=0;diffB=0;diffPCM=0
    r,v,g,u,w=coefficients()
    rho=max(max(r+g),max(v))
    r2=np.exp(-D/(2.*FAST));v2=np.exp(-D/(2.*SLOW))
    # Independent half-tick integration by factoring the exact triangular matrix.
    g2=LINK*(v2-r2)*SLOW/(SLOW-FAST)
    for (style,y),e in zip(suite(),key,strict=True):
        check(e['style']==style and list(y)==e['y'],'suite')
        wave=(root/'blind_wav'/e['file']).read_bytes()
        check(sha(wave)==e['sha256'],'wave')
        body.update(wave)
        x=decode(wave)
        tar,cuts=plan(y,style)
        check(len(x)==len(tar)*HOP,'length')
        b,a=smooth(tar,trace=True)
        aa=np.vstack((tar[0],a[:-1]))
        bb=np.vstack((tar[0],b[:-1]))
        for _ in range(2):
            bb,aa=r2*bb+g2*aa+(1.-r2-g2)*tar,v2*aa+(1.-v2)*tar
        maxsplit=max(maxsplit,float(abs(b-bb).max()),float(abs(a-aa).max()))
        peak=max(peak,float(b.max()),float(a.max()));floor=min(floor,float(b.min()),float(a.min()))
        maxdelta=max(maxdelta,float(abs(b[1:]-b[:-1]).max()))
        if engine is not None:
            bn,an=smooth(tar,engine,trace=True)
            diffA+=int(np.sum(an.view('<u8')!=a.view('<u8')))
            diffB+=int(np.sum(bn.view('<u8')!=b.view('<u8')))
        else:bn=b
        x2=pcm(sum(source(bn*UNIT,style)))
        diffPCM+=int(np.sum(x!=x2))
        n+=len(tar)
        stat=quality(x,cuts)
        rows.append(stat);vrows[style].append(stat)
    check(body.hexdigest()==stamp['ordered_wav_sha']and n*HOP==stamp['total_samples'],'order')
    check(not(diffA or diffB or diffPCM) and maxsplit<1.e-13,'replay')
    count=engine.calls if engine is not None else None
    if engine is not None:check(count==2*n*10,'calls')
    return dict(lock=LOCK,version=[sys.version.split()[0],np.__version__],clipped_samples=sum(r['flat_rails']for r in rows),
          clips=len(rows),skills=[len(v)for v in VOCAB],ticks=n,all_samples=n*HOP,stats=ag(rows),
          by_style=[ag(g)for g in vrows],counter=counter(),dynamics=dict(max_split_error=maxsplit,
          min_state=floor,max_state=peak,max_change=maxdelta,contraction=float(rho),
          native=NATIVE if engine else None,call_count=count,changed_A=diffA if engine else None,
          changed_B=diffB if engine else None,pcm_changed=diffPCM))
def main(root,base=None):
    os.umask(0o077)
    frozen()
    with tempfile.TemporaryDirectory(dir=HERE)as tmp:
        return checkall(root,hia(base,Path(tmp))if base else None)
if __name__=='__main__':
    x=main(Path(sys.argv[1]),Path(sys.argv[2])if len(sys.argv)>2 else None)
    print(json.dumps(x,sort_keys=True,indent=2,allow_nan=False))
