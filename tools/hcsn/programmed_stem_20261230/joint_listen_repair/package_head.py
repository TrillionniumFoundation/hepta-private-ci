"""Direct sparse readout edit. Coefficients chosen during development."""
from pathlib import Path
import sys,struct,base64,json
import repair as R
import numpy as np
from waveform import pin,need

HERE=Path(__file__).resolve().parent
OLDER=HERE.parent/'joint_listen'


def params():
    return struct.pack('<H10B',2600,8,10,45,2,3,12,15,3,85,68)


def load(name,base=HERE):
    b=base64.b64decode((base/name).read_text().strip(),validate=True)
    return b


def build(folder):
    fields=params()
    prior=load('SMALL.b64',OLDER)
    body=R.wrap(prior,fields)
    speaker,recovered=R.unwrap(body)
    need(recovered==fields)
    need(body[4:60]==prior[4:60]and body[72:1120]==prior[72:1120])
    folder.mkdir(mode=0o700)
    pinbook={}
    for name,b in [('PATCH.b64',fields),('L8R1.b64',body)]:
        (folder/name).write_text(base64.b64encode(b).decode()+'\n')
        pinbook[name]=dict(length=len(b),sha256=pin(b))
    pinbook['upstream']=pin(prior)
    pinbook['fields']=list(struct.unpack('<H10B',fields))
    (folder/'LAYOUT.json').write_text(json.dumps(pinbook,sort_keys=True,indent=1)+'\n')


def receiver(size):
    need(size in ('native','small'))
    name='L8R1.b64' if size=='small' else 'PATCH.b64'
    b=load(name)
    need(pin(b)==json.loads((HERE/'LAYOUT.json').read_bytes())[name]['sha256'])
    return R.Ear(b)


if __name__=='__main__':
    build(Path(sys.argv[1]))
