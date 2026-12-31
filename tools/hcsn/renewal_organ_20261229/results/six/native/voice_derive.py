import os,sys,json,tempfile,hashlib
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from voice_ops import check,Kernel,word,sha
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
    "child_core.json": "592f2fef8a840e2c2495f27b5afcfd4713e21a2a6b7a3373f6ef5f585d0c0087"
}
def setup(base,tmp):
    src=base/'grid31replay1';six=base/'six32field2'
    parent=base/'hepta_hcsn_leased_stem_v1.npz'
    binary=base/'native31.so'
    paths=[parent,binary]+[src/n for n in ('grid_stem.py','hia_kernel.py','affine_step.hepta','build.json')]
    paths+=[six/n for n in ('six_field.py','six_states.py','six_viterbi.py','six_encoding.py','six_wave.py','grid_sound.py')]
    paths+=[HERE/'six_child.py',HERE/'child_core.json']
    check({p.name:sha(p.read_bytes())for p in paths}==PINS,'pinned files')
    sys.path[1:1]=[str(src),str(six)]
    from grid_stem import load_core
    import six_child
    base=load_core(parent)
    raw=paths[-1].read_bytes()
    check(six_child.write(base).encode()==raw,'child manifest')
    core=six_child.read(base,raw)
    return core,Kernel(src,binary,tmp)
def start(base,tmp):
    core,k=setup(base,tmp)
    from voice_pair import Replay,checkclips
    op=Replay(core,k)
    rec,features=checkclips(op)
    data=dict(pins=PINS,software=[sys.version.split()[0],np.__version__],sparse_child_tensors=len(core),
              frame_tests=rec,comparisons=op.rows,affine_exports=k.engine.calls)
    return data,core,k,features
