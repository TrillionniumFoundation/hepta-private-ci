"""Store only private scores before pairing. Label parser is disabled for the pen source."""
from pathlib import Path
import json,sys
import numpy as np
from combine import Receiver,INK,VOICE,pin,need
from importlib.util import spec_from_file_location,module_from_spec
spec=spec_from_file_location('ink_dataset',INK/'source.py')
pen_source=module_from_spec(spec)
spec.loader.exec_module(pen_source)
collect=pen_source.collect
from corpus import fetch
from intake import slice_audio


def signature(data):
    return {k:pin(v.tobytes())for k,v in data.items()}


def project(visual,speech,folder):
    receiver=Receiver(visual,speech)
    paths,groups,labels,_=collect(folder/'uci.zip','tes',blind=True)
    need(not len(groups) and not len(labels))
    h,h2=receiver.pen_batch(paths,both=True)
    gold=json.loads((INK/'PREDICT.json').read_bytes())['predictions']
    need(pin(h[:,1:].tobytes())==gold['complete_guard'])
    need(pin(h2[:,1:].tobytes())==gold['prefix_guard'])
    rows=fetch(folder/'voices','held')
    overseas,meta=slice_audio(folder/'voices')
    v=receiver.ears(rows)
    x=receiver.ears(overseas) if overseas else np.empty((0,12),'f8')
    short=receiver.ears([a[:len(a)*2//3] for a in rows])
    def double(n):
        return receiver.ears([np.concatenate((a,np.zeros(n,'<i2'),b))
                              for a,b in zip(rows[::2],rows[1::2])])
    quiet=double(800)
    connected=double(0)
    anchors=json.loads((VOICE/'HELD.json').read_bytes())['signatures']
    need(pin(v[:,1:11].tobytes())==anchors['held_joint'])
    need(pin(quiet[:,1:11].tobytes())==anchors['pair_joint'])
    external=json.loads((VOICE/'OTHER.json').read_bytes())
    if not meta['missing']:
        need(meta==external['external_source'])
        need(pin(x[:,1:11].tobytes())==external['signatures']['different_joint'])
    scores=dict(pen=h,pen_short=h2,sound=v,sound_short=short,
                silence=quiet,joined=connected,extra=x)
    result=dict(signatures=signature(scores),external=meta,
                counts={k:len(s)for k,s in scores.items()})
    with (folder/'private.npz').open('xb')as f:np.savez(f,**scores)
    with (folder/'CAPTURE.json').open('x')as f:
        f.write(json.dumps(result,sort_keys=True,indent=1)+'\n')
    print(pin((folder/'CAPTURE.json').read_bytes()))


if __name__=='__main__':
    project(*map(Path,sys.argv[1:4]))
