"""Adapt one declared 0.5 second interval of every retrieved GRID file to the public ABI."""
import hashlib,io,json,subprocess,tarfile
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.signal import resample_poly
from math import gcd
D=Path(__file__).resolve().parent
source=json.loads((D/'FILES.json').read_text())
transcript={
'command':dict(b='bin',l='lay',p='place',s='set'),
'colour':dict(b='blue',g='green',r='red',w='white'),
'prep':dict(a='at',b='by',i='in',w='with'),
'adverb':dict(a='again',n='now',p='please',s='soon')}
digits='zero one two three four five six seven eight nine'.split()
def tokens(stem):
    a,b,c,l,num,t=stem
    return [transcript['command'][a],transcript['colour'][b],transcript['prep'][c],l,digits[0 if num=='z' else int(num)],transcript['adverb'][t]]
lex=sorted(set(sum((list(v.values()) for v in transcript.values()),[])+list('abcdefghijklmnopqrstuvxyz')+digits+['before']))
ids={w:i+1 for i,w in enumerate(lex)}
assert len(ids)<128
out=D/'features-stereo-mean';out.mkdir(exist_ok=False); index=[]
for name,git,bytes_ in source:
    f=D/Path(name).name
    raw=f.read_bytes()
    assert len(raw)==bytes_ and hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==git
    if f.suffix!='.mpg':continue
    stem=f.stem.split('_')[-1]; sent=tokens(stem)
    if stem=='swwp2s':
        lines=(D/'swwp2s.align').read_text().splitlines()
        assert [l.split()[-1] for l in lines if l.split()[-1]!='sil']==sent
    probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries','stream=codec_type,sample_rate,channels,width,height,r_frame_rate,duration','-of','json',str(f)]))
    v,a=(next(x for x in probe['streams'] if x['codec_type']==kind) for kind in ('video','audio'))
    sr=int(a['sample_rate'])
    pcm=np.frombuffer(subprocess.check_output(['ffmpeg','-loglevel','error','-i',str(f),'-map','0:a:0','-af','pan=mono|c0=0.5*c0+0.5*c1','-ac','1','-f','f64le','-']),dtype='<f8')
    samples=pcm[sr:sr+sr//2];g=gcd(sr,2048);aud=resample_poly(samples,2048//g,sr//g)
    assert len(aud)==1024 and np.isfinite(aud).all() and np.max(np.abs(aud))<=1
    # Seek by timestamp on the decoded presentation clock. Preserve a single
    # fixed crop for all runs, rather than choosing time by speech activity.
    frames=[]
    for timestamp in ('1.00','1.12','1.24','1.36'):
        arr=subprocess.check_output(['ffmpeg','-loglevel','error','-threads','1','-i',str(f),'-ss',timestamp,'-frames:v','1','-pix_fmt','rgb24','-f','rawvideo','-'])
        img=Image.frombytes('RGB',(int(v['width']),int(v['height'])),arr)
        frames.append(np.array(img.resize((16,16),Image.Resampling.BOX)).transpose(2,0,1))
    video=np.stack(frames); foto=video[0]
    port=out/(stem+'.npz')
    np.savez_compressed(port,image=foto.astype(np.float64)/255,image_mask=np.ones(foto.shape),
                        audio=aud,audio_mask=np.ones(aud.shape),video=video.astype(np.float64)/255,
                        video_mask=np.ones(video.shape),tokens=np.array([ids[w] for w in sent],dtype=np.int64))
    index.append({'stem':stem,'source_path':name,'source_git_blob':git,'source_sha256':hashlib.sha256(raw).hexdigest(),
                  'canonical_public_sha256':hashlib.sha256(port.read_bytes()).hexdigest(),'words':sent,'probe':probe['streams']})
assert len(index)==11
(out/'INDEX.json').write_text(json.dumps({'examples':index,'lexicon':ids,'word_ids_are_an_explicit_new_input_adapter':True,'window':[1,1.5],'video_times':[1,1.12,1.24,1.36]},indent=2)+'\n')
pack=D/'features.tar.xz'
with tarfile.open(pack,'x:xz') as tar:
    for f in sorted(out.iterdir()):
        member=tarfile.TarInfo(f.name);buf=f.read_bytes();member.size=len(buf);tar.addfile(member,io.BytesIO(buf))
print(len(index),pack.stat().st_size,hashlib.sha256(pack.read_bytes()).hexdigest())
