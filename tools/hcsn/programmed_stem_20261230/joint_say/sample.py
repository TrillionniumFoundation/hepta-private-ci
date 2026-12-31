"""Render a WAV from two verified public packets alone. No device or ASR access."""
from pathlib import Path
import argparse,base64,json,sys
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from capsule import sha,require,pack,START,END,OFFSET,LENGTH,unwrap,BLOCK
from cold import Reader,Channel,Header
from delivery import save

SOUND='ad768dc147b1326d4829b1affde05aa66ed764a7242cc3cd75c873faa0097cab'


class Portable:
    # Exact same renderer. The packet loader makes no attestation about a whole model.
    render=Reader.render
    __call__=Reader.__call__

    def __init__(self):
        profile=json.loads((HERE.parent/'joint_speech/PAYLOAD.json').read_bytes())
        raw=bytes.fromhex(profile['hex'])
        extra=base64.b64decode((HERE/'SAV1.b64').read_text().strip(),validate=True)
        require(len(raw)*8==LENGTH and sha(raw)==BLOCK and len(extra)==1037 and sha(extra)==SOUND)
        # Pad only to reuse the existing segment offsets. These buffers are not full decoded pages.
        header=np.zeros(END*8,'u1')
        header[OFFSET:OFFSET+LENGTH]=np.unpackbits(np.frombuffer(raw,'u1'),bitorder='little')
        self.bank=Header(header.tobytes())
        payload=unwrap(bytes(START)+extra+bytes(END-START-len(extra)))
        self.speech=Channel(self.bank,payload['candidate'],range(11))
        self.status=Channel(self.bank,payload['status'],(12,13))


def generate(path,state,digits=''):
    voice=Portable()
    ids=voice.bank.indices(state,digits)
    pcm=voice.render(ids)
    save(path,[pcm.tobytes()])
    return dict(words=voice.bank.text(ids),samples=len(pcm),pcm=sha(pcm.tobytes()),
                wav=sha(path.read_bytes()),sample_rate=16000)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('path',type=Path)
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument('--digits',metavar='CODE')
    group.add_argument('--unknown',action='store_true')
    group.add_argument('--withdrawn',action='store_true')
    a=p.parse_args()
    state='unknown' if a.unknown else ('withdrawn' if a.withdrawn else 'hypothesis')
    print(json.dumps(generate(a.path,state,a.digits or ''),sort_keys=True))
