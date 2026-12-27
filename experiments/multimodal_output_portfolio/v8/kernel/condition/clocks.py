"""Match target audio samples and four frame indices to the original MPEG clock."""
from pathlib import Path
import json
import hashlib
import subprocess
import sys

import numpy as np

V7=next(d/'v7' for d in Path(__file__).resolve().parents if (d/'v7'/'prefix.py').exists())
sys.path.insert(0,str(V7))
from prefix import select_rows, SETS_V7


def decoded(file,args):
    return subprocess.check_output(['ffmpeg','-nostdin','-v','error','-threads','1',
        '-i',str(file),*args,'-threads','1','-'],stderr=subprocess.PIPE,timeout=30)


def compare(file,row,packet):
    streams={m['codec_type']:m for m in row['streams']}
    v,a=streams['video'],streams['audio']
    assert (v['avg_frame_rate'],a['sample_rate'])==('25/1','44100')
    offset=float(v['start_time'])-float(a['start_time'])
    f=lambda t:round((t+offset)*44100)
    start,end=f(1.5),f(2.)
    raw=decoded(file,['-map','0:a:0','-ac','1','-ar','44100','-f','s16le'])
    samples=np.frombuffer(raw,dtype='<i2')[start:end].astype(float)/32768
    assert len(samples)==end-start
    edges=np.linspace(0,len(samples),1025)
    area=np.interp(edges,np.arange(len(samples)+1),np.r_[0.,samples.cumsum()])
    wave=np.rint(32767*np.diff(area)/np.diff(edges)).clip(-32767,32767)
    rgb=decoded(file,['-map','0:v:0','-vf','scale=16:16:flags=area',
                      '-fps_mode','passthrough','-f','rawvideo','-pix_fmt','rgb24'])
    frames=np.frombuffer(rgb,dtype=np.uint8).reshape(-1,16,16,3).transpose(0,3,1,2)
    with np.load(packet,allow_pickle=False) as z:
        e=np.abs(wave-z['target_audio'])
        v=np.abs(frames[[38,41,44,47]].astype(float)-z['target_video'])
    return [int(e.max()),int(v.max()),int((e>0).sum()),int((v>0).sum())]


def test(root,out):
    result={}
    for key in ('fit','evaluation','external','replica'):
        part=root/SETS_V7[key][0]
        items=[]
        checksum=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
        for r,c in select_rows(root,key):
            src=part/'originals'/r['speaker']/(r['stem']+'.mpg')
            packet=part/'PACKETS'/r['packet']
            assert checksum(src)==r['original_video_sha256']
            assert checksum(packet)==r['sha256']==c['packet']
            items.append(compare(src,r,packet))
        x=np.array(items)
        result[key]=dict(n=len(x),max_error=x[:,:2].max(0).tolist(),unequal=x[:,2:].sum(0).tolist())
        print(key,result[key],flush=True)
    print(json.dumps(result))
    with out.open('x') as handle:
        json.dump(result,handle)


if __name__=='__main__':
    test(*map(Path,sys.argv[1:]))
