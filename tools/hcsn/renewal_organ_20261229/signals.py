"""Independent signal fixtures for the offline panel."""
import wave
import base64
import io
import numpy as np

def fixture_audio(d, seed):
    # Independent digit-to-frequency table, phase and channel variation.
    row = [941,697,697,697,770,770,770,852,852,852][d]
    col = [1336,1209,1336,1477,1209,1336,1477,1209,1336,1477][d]
    t = np.arange(800)/8000
    x = .38*np.cos(2*np.pi*row*t + .07*seed)+.35*np.sin(2*np.pi*col*t-.21*seed)
    x += .02*np.sin(2*np.pi*490*t)
    f = io.BytesIO()
    with wave.open(f,'wb') as w:
        w.setparams((1,2,8000,800,'NONE','not compressed'))
        w.writeframes(np.rint(x*32767).astype('<i2').tobytes())
    return 'data:audio/wav;base64,'+base64.b64encode(f.getvalue()).decode()


def samples(uri):
    with wave.open(io.BytesIO(base64.b64decode(uri.split(',')[1])),'rb') as w:
        if (w.getframerate(),w.getnchannels(),w.getsampwidth(),w.getnframes())!=(8000,1,2,800):
            raise ValueError('wrong waveform type')
        return np.frombuffer(w.readframes(800),'<i2')/32768
