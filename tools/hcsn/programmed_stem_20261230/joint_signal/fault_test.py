"""Development receipts only. Diagnostic mutations bypass the pin in private copies."""
from hashlib import sha256
from pathlib import Path
import tempfile
import json
import numpy as np
from organ import HERE,Head,open_signal,checked,encode,NBITS,require
from tasks import tasks,phrase
from score import data
from observer import inspect
from listen import Listener
import author


def signature(c):
    return sha256(c.text.encode()+c.still().tobytes()+c.pcm.tobytes()+c.cues.tobytes()).hexdigest()


def run():
    b=encode()
    raw=checked(b)
    require(raw==author.build())
    count=0
    for j in range(NBITS):
        v=b.copy()
        v[j]^=1
        try:
            checked(v)
        except ValueError:
            count+=1
    require(count==NBITS)
    first=Head(author.build(original=True))
    live=open_signal(b)
    old_wide=[]
    old_format=[]
    changed=restored=misseen=wrong_line=bad_sound=0
    cases=list(tasks(False))
    with tempfile.TemporaryDirectory(dir=HERE/'.scratch') as temp:
        s=Listener(temp)
        # In this layout, four source-state pairs precede the palette and glyph bank.
        cursor=len(raw)-21*8-1-24-8
        require(raw[cursor:cursor+8]==bytes((10,4,11,5,12,6,13,7)))
        swapped=bytearray(raw)
        swapped[cursor+2:cursor+6]=raw[cursor+4:cursor+6]+raw[cursor+2:cursor+4]
        faulty=Head(bytes(swapped))
        keep=open_signal(b)
        for i,(wire,target) in enumerate(cases):
            a=first.emit(wire)
            for scope,rows in (('wide',old_wide),('format',old_format)):
                rows.append((target,s.decode(a.pcm,scope,first.rate)))
            c=live.emit(wire)
            altered=faulty.emit(wire)
            changed+=int(signature(c)!=signature(altered))
            restored+=int(signature(c)==signature(keep.emit(wire)))
            if c.text!=altered.text:
                path=altered.save(Path(temp)/str(i))
                # A coherent change to all outputs evades cross-track consistency.
                label,*_=inspect(path)
                misseen+=int(label!=target)
                normal=c.save(Path(temp)/('other'+str(i)))
                (path/'receipt.wav').write_bytes((normal/'receipt.wav').read_bytes())
                try:
                    inspect(path)
                except ValueError:
                    bad_sound+=1
                (normal/'receipt.txt').write_bytes((path/'receipt.txt').read_bytes())
                try:
                    inspect(normal)
                except ValueError:
                    wrong_line+=1
    require((changed,restored,misseen,wrong_line,bad_sound)==(4,8,4,4,4))
    return dict(single_bit_refused=count,swapped=changed,restored=restored,
                coherent_semantic_errors=misseen,text_swap_detected=wrong_line,
                sound_swap_detected=bad_sound,initial_8k=dict(wide=data(old_wide),format=data(old_format)))


if __name__=='__main__':
    print(json.dumps(run(),indent=1,sort_keys=True))
