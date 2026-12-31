"""Read only the pinned model, speech sources and HIA kernel."""
import sys,os,hashlib,io
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
PINS={
    "hepta_hcsn_leased_stem_v1.npz": "a6033e935f82dbb06b7c54c66f9ec9e7103404314e0f5670a09ebcc216f5614e",
    "native31.so": "b904368062925df70beee2f3d72a45f7308986298a0a6b179fc8948987ed25b1",
    "hia_kernel.py": "1401a4eec111d49e335221090e362cff11a616df32ffe3b7f948d4d9d36650ad",
    "build.json": "5aad625f74bf98bf69ffe48339ed93c1fc4155b66557db9212298d019878e761",
    "affine_step.hepta": "f5bd27856831b3f09643ed2897585c1ba13e3f96a7589b8220411c8e249d945f",
    "grid_stem.py": "4ba34f59b8dcdbf5e5536ca2f840201d121080bbc2226d4b5856b21a915de185",
    "six_field.py": "db61cdbea58ee6e56823242cbcb6c5ea6fad7a4ec029360a3bc46595813b74d8",
    "six_encoding.py": "18224e0250d9186d1ceac2d7745d5b4c0e62bcd6855bd566c55a6cc0dc833d1f",
    "six_wave.py": "a32c19b030a9792d25624f0734218ac17a26ec7ab14758737dfbf6611cd86715",
    "six_viterbi.py": "36d3412011097d9050b486cfe90026cc7434c8ed6da09466b6ef813cf64da554",
    "six_states.py": "74549f4cab08ce533f4a1bad50951e090f13f3efe658932e5e2ae9795832c772",
    "grid_sound.py": "925d929399b96654d3aa4aa57d69200a49592245d6b109721d980edd8218b956",
    "six_child.py": "23333251663d6e9697ef50693f6cc6a308a8477a80a07388b24faf7cf5b8953c",
    "child_core.json": "592f2fef8a840e2c2495f27b5afcfd4713e21a2a6b7a3373f6ef5f585d0c0087",
    "hdiff4.npz": "0da999dc85bd27b381e9ad29a21daa02bf5bf0368b407fd37909789767aa6033",
    "six_curve.py": "d43f46ef3e6aa321a90e06c19837063b57d6521eb10a7bce3048113ad4daa5bf",
    "voice_ops.py": "554bcfdaaecc54119a9a5b6f105c939908f45f8fe4cd812d4109e90d3bac44bd",
    "voice_pair.py": "ecda44d83ff787f45438c9b2559b82b2eadb36354a6359a048926c5a6a951aac"
}
def sha(z):return hashlib.sha256(z).hexdigest()
def need(x,why):
    if not x:raise ValueError(why)
def load(base,tmp):
    src=base/'grid31replay1'
    heads=base/'six32heads1'
    def root(k):
        if k in ('native31.so','hepta_hcsn_leased_stem_v1.npz'):return base
        if k in ('hia_kernel.py','affine_step.hepta','build.json'):return src
        if k in ('voice_ops.py','voice_pair.py'):return HERE
        return heads
    for k,v in PINS.items():
        if k!='child_core.json':need(sha((root(k)/k).read_bytes())==v,k)
    sys.path[:0]=list(map(str,(HERE,src,heads)))
    from voice_ops import Kernel
    from voice_pair import Replay
    from grid_stem import load_core
    import six_child
    m=load_core(base/'hepta_hcsn_leased_stem_v1.npz')
    raw=six_child.write(m)
    need(sha(raw.encode())==PINS['child_core.json'],'child')
    c=six_child.read(m,raw)
    k=Kernel(src,base/'native31.so',tmp)
    op=Replay(c,k)
    with np.load(heads/'hdiff4.npz',allow_pickle=False)as z:w=dict(z)
    shapes=dict(emit=(459,187),center=(186,),project=(186,32),curve=(459,561),leave=(51,),gaps=(2,7))
    need(set(w)==set(shapes),'keys')
    for n,s in shapes.items():
        x=w[n]
        need(x.shape==s and x.dtype.str==('<f8' if n in ('leave','gaps')else'<f4')and np.isfinite(x).all()and abs(x).max()<64,'layout')
        if n in ('leave','gaps'):need(x.min()>0. and x.max()<1.,'probability')
    return op,w
def inputs():
    """Short exact-length pulse train, too short, blank, chirp and synthetic chords."""
    x=np.zeros(8480,dtype=np.float64)
    x[::317]=1.;x[101::397]=-.375
    yield 'pulse54',x
    yield 'short',np.zeros(6400)
    yield 'blank',np.zeros(16000)
    t=np.arange(24000)/16000.
    yield 'sweep',.8*np.sin(2.*np.pi*(117.*t+1240.*t*t))*np.sin(2.*np.pi*2.*t)**2
    t=np.arange(38176)/16000.
    phase=118.*t+1.7*np.sin(3.*t)
    y=np.sin(2*np.pi*phase)+.5*np.sin(2*np.pi*3*phase)+.3*np.sin(2*np.pi*14*phase)
    yield 'chords',y*np.maximum(0.,np.sin(t*16.7))+.021*np.random.default_rng(719).standard_normal(len(t))
