"""End-to-end output codec test for precisely defined digit signals."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import wave
import numpy as np
import organ


def ffmpeg(*args,feed=None):
    return subprocess.run(['ffmpeg','-v','error','-threads','1',*args],
                          input=feed,check=True,capture_output=True).stdout


def write_read(folder,trial):
    digits=[int(row['sent']) for row in trial['trials'] if not row['touch']]
    out=[organ.emit(np.eye(10,dtype=int)[d]) for d in digits]
    text=''.join(o['text'] for o in out)
    pcm=np.concatenate([o['pcm'] for o in out]).astype('<i2')
    signal=np.concatenate([o['frames'] for o in out])*255
    folder.mkdir(exist_ok=False)
    with wave.open(str(folder/'tones.wav'),'wb') as f:
        f.setparams((1,2,8000,0,'NONE','not compressed'))
        f.writeframes(pcm.tobytes())
    (folder/'digits.txt').write_text(text+'\n')
    ffmpeg('-f','rawvideo','-pix_fmt','gray','-s','5x9','-r','90','-i','pipe:0',
           '-c:v','ffv1','-level','3','-threads','1',str(folder/'readings.mkv'),
           feed=signal.tobytes())
    ffmpeg('-f','rawvideo','-pix_fmt','gray','-s','5x9','-i','pipe:0','-frames:v','1',
           '-threads','1',str(folder/'last.png'),feed=signal[-1].tobytes())
    def decode(filename):
        return ffmpeg('-i',str(folder/filename),'-f','rawvideo','-pix_fmt','gray','pipe:1')
    if decode('readings.mkv')!=signal.tobytes() or decode('last.png')!=signal[-1].tobytes():
        raise ValueError('frame readback mismatch')
    with wave.open(str(folder/'tones.wav'),'rb') as f:
        decoded=np.frombuffer(f.readframes(f.getnframes()),'<i2').reshape(-1,800)
    recovered=[int(organ.acoustic(raw/32768).argmax()) for raw in decoded]
    if (recovered!=digits or text!=''.join(map(str,digits)) or
            (folder/'digits.txt').read_text().rstrip()!=text):
        raise ValueError('text/audio mismatch')
    return dict(waveform_samples=pcm.size,rate_hz=8000,frames=len(signal),fps=90,
                digits=len(digits),unique_symbols=sorted(set(digits)),
                waveform_sha256=sha256(pcm.tobytes()).hexdigest(),
                decoded_pixel_sha256=sha256(signal.tobytes()).hexdigest(),
                scope='Instrument readback only, distinct from task accuracy and generative media.')


if __name__=='__main__':
    data=json.loads(Path(__file__).with_name('panel_edited.json').read_text())
    with TemporaryDirectory() as temp:
        print(json.dumps(write_read(Path(temp)/'output',data),indent=2))
