"""Compile and execute the portable reader with local ImageIO / FFmpeg, no Android or network."""
from pathlib import Path
import sys,os,tempfile,struct,hashlib,subprocess,io,json,time,wave
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from grid_mobile_score import evaluate
def sha(data):return hashlib.sha256(data).hexdigest()
def contrast(data,root):
    sys.path.insert(0,str(Path(root).resolve()))
    import grid_linear_reader as r
    curr=io.BytesIO(data)
    assert curr.read(8)==b'GRD3101\n'
    w=np.frombuffer(curr.read(4*4*97),'>f4').reshape(4,97).astype('<f4')
    count=struct.unpack('>I',curr.read(4))[0];f=[]
    for i in range(count):
        k,size=struct.unpack('>BI',curr.read(5))
        block=curr.read(size)
        if k==3 and r.predict(w,block)>=0:
            with wave.open(io.BytesIO(block))as src:x=np.frombuffer(src.readframes(src.getnframes()),'<i2')
            z=r.represent(x);f.append(np.r_[z,r.responses(w,z)])
    return np.asarray(f)
def run(root,folder):
    key=json.loads((folder/'blind.json').read_bytes());packet=(folder/'packet.bin').read_bytes()
    assert key['packet']==sha(packet)
    assert sha((root/'grid_linear_reader.py').read_bytes())==key['sources']['grid_linear_reader.py']
    with tempfile.TemporaryDirectory()as td:
        def jvm(*args):
            start=time.perf_counter()
            out=subprocess.run(['java','-Duser.home='+td,'-Djava.awt.headless=true','-Djava.io.tmpdir='+td,*args],
                capture_output=True,text=True,cwd=td,timeout=160,check=True)
            return out.stdout.strip(),time.perf_counter()-start
        _,build=jvm(str(HERE/'BuildLocal.java'),'-encoding','UTF-8','-d',td,str(HERE/'Grid.java'),str(HERE/'GridDesktop.java'))
        stdout,seconds=jvm('-cp',td,'org.hepta.chromaread.GridDesktop',str(folder/'packet.bin'),'logits.bin')
        code,summary,media=stdout.splitlines()
        scores=evaluate(key,code,summary)
        assert scores['all_reference_equal']
        java=np.frombuffer((Path(td)/'logits.bin').read_bytes(),'>f8').reshape(-1,100)
        reference=contrast(packet,root)
        delta=np.max(np.abs(java-reference),axis=0)
        assert max(delta)<1e-9
        assert np.array_equal(java[:,96:].argmax(1),reference[:,96:].argmax(1))
    return dict(backend='desktop-java-imageio-and-ffmpeg-yuv420p',android_run=False,
        packet=key['packet'],blind=sha((folder/'blind.json').read_bytes()),
        assets=key['unique'],grid_groups=key['groups'],scores=scores,
        video=dict(zip('streams frames_examined complete_decodes invalid_timing invalid_geometry'.split(),map(int,media.split('_')))),
        cpu_seconds=dict(compile=build,consumer=seconds),
        audio=dict(compared=len(java),features_per_clip=96,logits_per_clip=4,max_feature_error=float(max(delta[:96])),
                   max_response_error=float(max(delta[96:])),minimum_reference_margin=float(np.diff(np.sort(reference[:,96:]),axis=1)[:,-1].min())),
        source_sha256={n:sha((HERE/n).read_bytes())for n in ['BuildLocal.java','Grid.java','GridDesktop.java','grid_mobile_local.py','grid_mobile_score.py']})
if __name__=='__main__':
    if not __debug__:raise ValueError('asserts disabled')
    print(json.dumps(run(*(Path(s).resolve()for s in sys.argv[1:])),indent=1,sort_keys=True))
