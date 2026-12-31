"""Render one short synthetic line to an in-memory WAV. No decoder, playback or device action."""
from pathlib import Path
from io import BytesIO
from hashlib import sha256
import json,sys,wave

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from synth import RATE,load_page
from flow import model
from scope import STATES,DIGITS


def allowed(line):
    if type(line) is not str or not (1<=len(line)<=48):
        return False
    tokens=line.split()
    if ' '.join(tokens)!=line:
        return False
    if tokens[0]=='wait' and tokens[-1] in ('day','days'):
        tokens=tokens[1:]
    if tokens[-1] in ('day','days'):
        return len(tokens)==2 and tokens[0] in DIGITS and ((tokens[0]=='one')==(tokens[1]=='day'))
    return 2<=len(tokens)<=5 and tokens[0] in STATES and all(d in DIGITS for d in tokens[1:])


def render(page,line,voice='flow_sum'):
    if not allowed(line):
        raise ValueError('use a status and one to four digits, or a supported day phrase')
    pcm=model(load_page(page),voice).render(line)
    out=BytesIO()
    with wave.open(out,'wb') as f:
        f.setparams((1,2,RATE,0,'NONE','uncompressed'))
        f.writeframes(pcm.tobytes())
    return out.getvalue()


if __name__=='__main__':
    data=render(Path(sys.argv[1]),sys.argv[3],sys.argv[2])
    print(json.dumps(dict(bytes=len(data),sha256=sha256(data).hexdigest())))
