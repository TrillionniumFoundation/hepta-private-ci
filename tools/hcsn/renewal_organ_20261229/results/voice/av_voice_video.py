"""Standalone, synthetic-only AAC transport comparison. No user predictions."""
import os,sys,time,json,resource
from pathlib import Path
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import av_voice_evaluate as lab
import av_voice_source as synth
import av_voice_sphinx as native
import av_media_emit as media
import av_media_read as scan
import numpy as np
from hashlib import sha256

def downsample(x):
    k=np.arange(-32,33)
    f=.69*np.sinc(.69*k)*np.hamming(len(k));f/=f.sum()
    y=np.convolve(x.astype(float),f,'same')
    z=np.interp(np.arange(0,len(y),22050/16000),np.arange(len(y)),y)
    return np.rint(np.clip(z,-32767,32767)).astype('<i2')

def transcribe(data):
    d=native.Decoder('pair')
    try:utterance=d.read(data)
    finally:d.close()
    left,_,right=utterance.partition(' ')
    if left not in native.WORDS[:10]or right not in native.WORDS[10:]:return None
    return (native.WORDS[10:].index(right),native.WORDS[:10].index(left))

def probe(bank,icons,ref):
    receipt=sha256()
    outcomes={k:0 for k in ('video_frames','bytes','exact_before','exact_after','picture','connected','wrong_as_some_other_pair',
        'unrecognized_after','became_correct','became_wrong','class_after','number_after','changed','min_motion')}
    outcomes['min_motion']=24
    t=time.perf_counter()
    for digit in range(10):
        for item in range(10):
            truth=(item,digit)
            data=synth.pair(bank[digit],bank[10+item])
            wav,pcm=lab.wav_readback(data)
            receipt.update(wav)
            before=transcribe(pcm)
            # Only the test fixture's own fixed 10-by-10 grid is rendered.
            movie=media.clip(icons,item,digit,wav)
            pixels,sound=scan.decode_video(movie)
            movement=int(np.sum(np.mean(np.abs(np.diff(pixels.astype('i2'),axis=0)),axis=(1,2,3))>.12))
            frames=[scan.pixels(pixels[k],ref)[0]for k in (16,19,23)]
            valid=all(r==truth for r in frames) and movement>=9
            after=transcribe(downsample(sound))
            outcomes['min_motion']=min(outcomes['min_motion'],movement)
            outcomes['video_frames']+=len(pixels)
            outcomes['bytes']+=len(movie)
            outcomes['picture']+=int(valid)
            outcomes['exact_before']+=int(before==truth)
            outcomes['exact_after']+=int(after==truth)
            outcomes['connected']+=int(valid and after==truth)
            outcomes['changed']+=int(after!=before)
            outcomes['became_correct']+=int(before!=truth and after==truth)
            outcomes['became_wrong']+=int(before==truth and after!=truth)
            if after is None:outcomes['unrecognized_after']+=1
            else:
                outcomes['class_after']+=int(after[0]==item)
                outcomes['number_after']+=int(after[1]==digit)
                outcomes['wrong_as_some_other_pair']+=int(after!=truth)
    outcomes['waves']=receipt.hexdigest()
    outcomes['pairs']=100
    outcomes['seconds']=time.perf_counter()-t
    return outcomes

def run(phon,elf):
    start=time.perf_counter();t=time.process_time()
    lab.need(lab.filehash(phon/'hia_q38.py')==lab.BASE['hia_q38.py'])
    sys.path.insert(0,str(phon))
    from hia_q38 import CarryNative
    e=CarryNative(elf)
    icons=media.icon_set()
    visual=scan.visual_bank(media.icon_set((15,67,102)))
    direct=[synth.pcm(e,i)for i in range(20)]
    peer=media.Synth()
    reference=[lab.speech(peer,i,0)for i in range(20)]
    result={k:probe(x,icons,visual)for k,x in [('direct',direct),('espeak',reference)]}
    result.update(q38_calls=e.calls,seconds=time.perf_counter()-start,python_cpu_s=time.process_time()-t,
        sha256=lab.filehash(Path(__file__)),visual_sha256=lab.filehash(Path(scan.__file__)))
    r=resource.getrusage(resource.RUSAGE_CHILDREN)
    result.update(child_cpu_s=r.ru_utime+r.ru_stime,max_child_rss_kib=r.ru_maxrss,
                  max_self_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    return result

if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve()),indent=2,sort_keys=True))
