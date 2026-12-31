"""Read the existing three physical fields, then reuse letter weights for visible identity."""
from hashlib import sha256
from pathlib import Path
import re
import numpy as np
from board import demand
from route import organ,speech,Page

PIN='95ac8810da8332ecb7cddb683e73d08b7bf8a1a1e4b8e4de828aef1c15df3cd6'


def open_page(p):
    raw=Path(p).read_bytes()
    demand(sha256(raw).hexdigest()==PIN,'readout identity')
    layer=np.frombuffer(raw,'u1').reshape(2560,28)
    math=np.packbits(layer.reshape(-1)[68488:70328],bitorder='little').tobytes()
    demand(sha256(math).hexdigest()=='216c55e2876a1734de836a911362346b894efdd880199f7495fb4188cbc49c57','math')
    return Page(math),dict(old=organ.open_layer(layer),new=speech.open_page(layer,25248))


class Visible(organ.Clip):
    def __init__(self,clip,ref):
        super().__init__(**vars(clip))
        demand(re.fullmatch('[1-9][0-9]{2}[1-8]',ref),'reference')
        self.ref=ref

    def still(self):
        a=super().still()
        h=self.head
        demand(h.scale==6,'scale')
        for text,y,x0,k in [('ID',23,240,6),(self.ref,93,186,5)]:
            for j,c in enumerate(text):
                bits=h.letters[c][::6,::6]
                mask=np.repeat(np.repeat(bits,k,0),k,1)
                x=x0+6*k*j
                a[y:y+7*k,x:x+5*k][mask]=h.palette[2]
        return a


def old_content(clip):
    # Compute the unmarked content identity before raster augmentation.
    h=sha256((clip.text+'\n').encode())
    h.update(clip.still().tobytes())
    for frame in clip.frames():
        h.update(frame.tobytes())
    h.update(clip.pcm.tobytes())
    return h.hexdigest()
