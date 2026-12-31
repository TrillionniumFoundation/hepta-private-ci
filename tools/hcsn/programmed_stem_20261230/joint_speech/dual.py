"""Physical comparison. Both voiced versions are reconstructed only from the loaded page."""
from pathlib import Path
from hashlib import sha256
import sys
import json
import numpy as np
from assess import HERE,OLD,NEW,heads,read,deck,signals,run,metrics,integrity,require
import speech
import organ

FILES={
    'parent':('f2c2da74dc80a917eeca06cf700fd5b98adbde866396d1fce1d2e843ea322f7e',
              '129fa9597580ce651d647d1f40e7baa3e14cc2d3da36d8dfd8553072d32961e9'),
    'linked':('a5a04e2033c40e9f4ebda8858d90963381f3ab40c07322519069b1d0fcaac2d2',
              'dbde30e7ab250dd1ad8313fd56a37bf0e6112a5c3d01a36e6390f676bd924579')}


def pages():
    shell={}
    info={}
    for tag,(pin,base) in FILES.items():
        root=HERE.parents[1]/'work/signal'/tag
        page=read(root/'dual34.u8',pin)
        h=sha256()
        with (root/'dual34.f32').open('rb') as f:
            for part in iter(lambda:f.read(1048576),b''):
                h.update(part)
        require(h.hexdigest()==base)
        shell[tag]=page
        vector=page.reshape(-1)
        info[tag]=dict(projection=pin,weights=base,
                    new=sha256(vector[NEW:NEW+speech.NBITS].tobytes()).hexdigest(),
                    old=sha256(vector[OLD:OLD+organ.NBITS].tobytes()).hexdigest())
    return shell,info


def physical(pages,info):
    # Full independent render on both actual views. No calibration or fitting.
    streams={}
    for name,page in pages.items():
        pair=heads(page)
        check={}
        for wire,_ in deck(True):
            for branch,wav in signals(pair,wire).items():
                check.setdefault(branch,sha256()).update(wav.tobytes())
            for k,model in enumerate(pair[:2]):
                c=model.emit(wire)
                check.setdefault('layout'+str(k),sha256()).update(c.still().tobytes()+c.cues.tobytes()+c.text.encode())
        streams[name]={k:v.hexdigest() for k,v in check.items()}
    require(streams['linked']==streams['parent'])
    return dict(views=info,hashes=streams,all_equal=True)


def verify():
    for k in ('LOCK.sha256','FREEZE.sha256'):
        for row in (HERE/k).read_text().splitlines():
            h,name=row.split()
            require(h==sha256((HERE/name).read_bytes()).hexdigest())


def test(which):
    verify()
    shell,info=pages()
    if which=='views':
        return physical(shell,info)
    if which=='integrity':
        return integrity(shell['linked'])
    require(which in ('main','other','lm','linked'))
    view='linked' if which=='linked' else 'parent'
    result=run(shell[view],True,'main' if which=='linked' else which)
    result['view']=view
    result['metrics']=metrics(deck(True),result['text'])
    return result


if __name__=='__main__':
    body=(json.dumps(test(sys.argv[1]),sort_keys=True,indent=1)+'\n').encode()
    print(body.decode(),end='')
