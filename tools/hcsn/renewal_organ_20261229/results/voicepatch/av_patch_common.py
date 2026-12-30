"""Shared closed grammar readers and fixed native state checks."""
import os,sys,time,json,resource
from pathlib import Path
from hashlib import sha256
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import av_patch_voice as organ
import av_patch_sphinx as opaque
import av_voice_evaluate as ref
def native(path,elf):
    if not all(ref.filehash(path/k)==v for k,v in ref.BASE.items()):raise ValueError('observer mismatch')
    sys.path.insert(0,str(path))
    from hia_q38 import CarryNative
    import phone_guards as guard
    return CarryNative(elf),guard,guard.runtime(path/'acoustic_guard.so')

def hear(pcm,order='pair'):
    r=opaque.Decoder(order)
    try:heard=r.read(pcm)
    finally:r.close()
    if order=='all':
        return opaque.WORDS.index(heard)if heard in opaque.WORDS else 20
    if order=='pair':num,_,item=heard.partition(' ')
    elif order=='reordered':item,_,num=heard.rpartition(' ')
    else:raise ValueError('grammar')
    n=opaque.WORDS[:10].index(num)if num in opaque.WORDS[:10]else 10
    c=opaque.WORDS[10:].index(item)if item in opaque.WORDS[10:]else 10
    return n,c

def observers(model,lib,path,digits):
    out={}
    ref.compare(out,model,lib,path,[digits])
    return {k:dict(total=v['total'],correct=v['correct'],two=v['by_digit'][2])
        for k,v in out['frozen_digit_observer'].items()}

def digest(x):return sha256(x.tobytes()).hexdigest()
def code():
    names=['av_voice_source.py','av_voice_evaluate.py','av_patch_sphinx.py','av_patch_common.py','av_patch_voice.py']
    return {f:ref.filehash(ROOT/f)for f in names}
