"""Direct entries for individual visual tokens. Does not render any panel."""
import numpy as np
from lexicon import phrases
from retina import Bank,Reader
from display import SEEN,stamp


def write():
    tables=[]
    for entries,width in ((phrases(),24),([(t,t) for t in '0123456789:OIS'],12)):
        rows=[]
        for key,label in entries:
            for face in SEEN:
                if not label.isascii() and ord(label[0])>255 and face!='han':
                    continue
                for size in (19,26):
                    mark=np.asarray(stamp(label,face,size),'f4')/255
                    rows.append((key,mark))
        tables.append(Bank(rows,width))
    return Reader(*tables)
