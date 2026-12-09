"""Six contiguous 0.5s windows; transcript metadata is kept out of model inputs."""
import hashlib,io,json,subprocess,tarfile
from math import gcd
from pathlib import Path
import numpy as np
from scipy.signal import resample_poly

root=Path(__file__).resolve().parent
index=json.loads((root/'features-stereo-mean/INDEX.json').read_bytes())
out=root/'sequence-inputs';out.mkdir(exist_ok=False)
metadata=[]
for row in index['examples']:
    file=root/Path(row['source_path']).name
    assert hashlib.sha256(file.read_bytes()).hexdigest()==row['source_sha256']
    info=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','frame=best_effort_timestamp_time','-of','json',str(file)]))
    times=np.array([float(v['best_effort_timestamp_time']) for v in info['frames']])
    rawvid=subprocess.check_output(['ffmpeg','-v','error','-threads','1','-i',str(file),'-map','0:v:0','-vf','scale=16:16:flags=area','-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','-'])
    vid=np.frombuffer(rawvid,dtype=np.uint8).reshape(-1,16,16,3).transpose(0,3,1,2)
    assert len(vid)==len(times) and np.all(np.diff(times)>0)
    target=np.add.outer(np.arange(6)/2,np.array([0.,.12,.24,.36]))
    chosen=np.searchsorted(times,target-1e-7)
    assert np.max(chosen)<len(times)
    video=vid[chosen].copy()
    assert np.max(abs(times[chosen]-target))<.041
    a=next(s for s in row['probe'] if s['codec_type']=='audio');sr=int(a['sample_rate'])
    pcm=np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-i',str(file),'-map','0:a:0','-af','pan=mono|c0=0.5*c0+0.5*c1','-ac','1','-f','f64le','-']),dtype='<f8')
    g=gcd(sr,2048);audio=resample_poly(pcm,2048//g,sr//g)
    # The codec expects bounded PCM, so retain a single fixed half-amplitude
    # gain for every full clip; there is no per-utterance peak normalization.
    audio=audio*.5
    assert .0<np.max(abs(audio))<=1.
    count=min(6144,len(audio))
    x=np.zeros(6144);x[:count]=audio[:count]
    valid=np.zeros(6144,dtype=np.uint8);valid[:count]=1
    assert count>=5900
    out_file=out/(row['stem']+'.npz')
    np.savez_compressed(out_file,video=video,audio=x.reshape(6,1024),audio_mask=valid.reshape(6,1024))
    metadata.append({'stem':row['stem'],'target_words':row['words'],'input_digest':hashlib.sha256(out_file.read_bytes()).hexdigest(),
        'original_git':row['source_git_blob'],'frames':chosen.tolist(),'actual_window_times':times[chosen].tolist(),'valid_audio_samples':count})
(out/'INDEX.json').write_text(json.dumps(metadata,sort_keys=True,indent=2)+'\n')
target=root/'sequence-inputs.tar.xz'
with tarfile.open(target,'x:xz',preset=4) as tar:
    for path in sorted(out.iterdir()):
        blob=path.read_bytes();m=tarfile.TarInfo(path.name);m.size=len(blob);tar.addfile(m,io.BytesIO(blob))
print(len(metadata),target.stat().st_size,hashlib.sha256(target.read_bytes()).hexdigest())
