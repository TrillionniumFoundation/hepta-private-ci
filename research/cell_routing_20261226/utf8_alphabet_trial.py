"""Emit only characters observed during native training. No external vocabulary or filtering."""
from pathlib import Path
from random import Random
import sys

import numpy as np
from massive_panel import body,require
from utf8_alphabet_build import WORK
from utf8_sample import Sampler,TAG,frame
from utf8_sample_check import replay,branch_check
from utf8_fused import Fused,PIN as OLD
from utf8_sample_trial import run


class Alphabet(Sampler):
    pin="f79653fa3dd29752c6d3bc4b45dacaf64f621f24e22e745c1f16958f8b4be80c"
    work=WORK


def check(image,base):
    kernel=Alphabet(image)
    oracle=Fused(base)
    rng=Random(481)
    # Cover lead endpoints, all special second-byte categories, all bitset
    # words, shared first/second prefixes and an unrelated four-byte scalar.
    corpus=[chr(i) for i in (0,31,32,63,64,65,94,127,128,2047,2048,4095,53248,
                             55295,57344,65535,65536,65537,65599,65600,
                             262143,262144,1048576,1114111)]
    groups=[corpus[i::10]+["Aé中","AAA"+str(i)] for i in range(10)]
    alphabet={c for group in groups for w in group for c in w}
    support={c.encode()[:j] for c in alphabet for j in range(1,len(c.encode())+1)}
    net=(np.eye(10,dtype=bool),{65*257:7,256*256+65:2})
    size=12
    words=[TAG]*size+[TAG*2-1]*size
    for y in (224,237,240,244):
        words.extend([65]*8+[y,TAG,TAG,TAG])
    words.extend(TAG+rng.getrandbits(52) for _ in range(size*3))
    results=[]
    for mode in (0,1):
        raw=frame(groups,words,size,*net,mode)
        rc,out,_=kernel.invoke(raw,len(words))
        require(rc==0,"positive "+str(rc))
        texts=replay(oracle,groups,net,mode,size,out)
        require(set("".join(texts))<=alphabet and texts[0]=="\x00"*12
                and texts[1]==chr(1114111)*3,"support")
        results.append(branch_check(oracle,groups,net,mode,words,size,out,support))
    # The training alphabet has no single-byte option. Refuse when no
    # observed character fits, never return a partial sequence or fallback.
    noascii=[["中"]]*10
    probe=frame(noascii,[TAG]*4,4,*net)
    codes=[]
    for args in ((probe,4),(probe,4,0,1),(frame(groups,[245,TAG],2,*net),2),
                 (frame(groups,[242,TAG,TAG,TAG],4,*net),4)):
        rc,out,_=kernel.invoke(*args)
        require(not out,"failed call edited output")
        codes.append(rc)
    require(codes==[3,1,2,3],"refusals "+str(codes))
    return dict(image=kernel.pin,base=OLD,
                alphabet=len(alphabet),tests=results,errors=codes)


if __name__=="__main__":
    if sys.argv[1]=="check":
        result=check(*map(Path,sys.argv[2:]))
    else:
        require(sys.argv[1]=="trial","mode")
        result=run(*map(Path,sys.argv[2:]),sampler=Alphabet)
    sys.stdout.buffer.write(body(result)+b"\n")
