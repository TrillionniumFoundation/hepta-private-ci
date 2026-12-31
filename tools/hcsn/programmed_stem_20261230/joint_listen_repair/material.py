"""Development sources. Original predictions are verified before comparison."""
from pathlib import Path
import sys,json
import numpy as np
HERE=Path(__file__).resolve().parent
BASE=HERE.parent/'joint_listen'
sys.path.insert(0,str(BASE))
import rhythm as r
import digit_listener as dl
import record
import corpus
from waveform import need,pin


def verify():
    for path,expected in [(BASE/'RELEASE.sha256','aef4bf121153d8003f81bc2ddcb341f80f27c2af683373ffd623c807acb75df0')]:
        need(pin(path.read_bytes())==expected)
        for line in path.read_text().splitlines():
            h,name=line.split()
            need(pin((path.parent/name).read_bytes())==h)


def known(folder):
    verify()
    waves,_,meta=record.gather(folder)
    expected=json.loads((BASE/'PREDICT.json').read_bytes())
    need(meta['n']==480 and meta['source']==expected['source'] and not meta['missing'])
    return waves


def replay(folder):
    waves=known(folder)
    expected=json.loads((BASE/'PREDICT.json').read_bytes())
    book={}
    for condition,rows in [('clean',waves),('noise',record.noise(waves))]:
        for name,head in [('native',dl.Listener()),('small',dl.small())]:
            z,d,a=head.score(rows)
            for key,val in zip(('z','d','ok'),[z.astype('<f8'),d.astype('<i2'),a.astype('u1')]):
                tag=condition+'_'+name+'__'+key
                need(pin(val.tobytes())==expected['signatures'][tag])
                book[tag]=val
        print('verified',condition,flush=True)
    return book


if __name__=='__main__':
    raw,dest=map(Path,sys.argv[1:])
    need(not dest.exists())
    np.savez(dest,**replay(raw))
