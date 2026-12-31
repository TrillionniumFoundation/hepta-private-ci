"""Decode only visible pixels. Titles and quantities come from the original independent observer."""
from hashlib import sha256
from pathlib import Path
import re
import sys
import numpy as np
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'joint_signal'))
from observer import inspect,CODE,ensure,pixels


def read_id(a):
    ensure(a.shape==(168,320,3))
    words=[]
    for n,x0,y,s in [(2,240,23,6),(4,186,93,5)]:
        cells=[]
        for i in range(n):
            x=x0+6*s*i
            ink=(a[y:y+7*s,x:x+5*s].max(2)>160).reshape(7,s,5,s).sum((1,3))
            ensure(np.all((ink==0)|(ink==s*s)))
            row=((ink>0)@(1<<np.arange(4,-1,-1))).astype('u1').tobytes()
            ensure(row in CODE)
            cells.append(CODE[row])
        words.append(''.join(cells))
    ensure(words[0]=='ID' and re.fullmatch('[1-9][0-9]{2}[1-8]',words[1]))
    return words[1]


def view(a):
    return pixels(a),read_id(a)


def disabled(a):
    try:
        view(a)
    except ValueError:
        return True
    return False


def splice(donor,copy_from):
    swapped=donor.copy()
    swapped[93:128,186:301]=copy_from[93:128,186:301]
    return swapped


def receive(path):
    label,pcm,frames,_,faults,content=inspect(path)
    # inspect() enforces every frame's entire rows 23:65 and 90:132 equal the PNG.
    image=np.array(Image.open(path/'receipt.png').convert('RGB'))
    observed= view(image)
    ensure(observed[0]==label)
    masked=image.copy()
    masked[93:128,186:301]=0
    drift=image.copy()
    drift[93:128,186:301]=np.roll(drift[93:128,186:301],1,axis=1)
    ensure(disabled(masked) and disabled(drift))
    ensure(faults==[1,1,1])
    return observed,image,content,sha256(pcm.tobytes()).hexdigest(),frames
