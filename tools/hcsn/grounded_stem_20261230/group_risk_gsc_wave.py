"""Supplementary byte-level check for the WAV non-audio chunk warning."""
from io import BytesIO
from pathlib import Path
import json
import sys
import warnings
import wave

from scipy.io import wavfile
import group_risk_gsc as g


def check(path):
    n=warn=0
    for batch in g.data(path).iter_batches(columns=["audio"],batch_size=100):
        for raw in batch.column("audio").field("bytes").to_pylist():
            with wave.open(BytesIO(raw),"rb") as f:
                if (f.getframerate(),f.getnchannels(),f.getsampwidth())!=(16000,1,2):
                    raise ValueError("header mismatch")
                pcm=f.readframes(f.getnframes())
            with warnings.catch_warnings(record=True) as ws:
                warnings.simplefilter("always")
                sr, samples=wavfile.read(BytesIO(raw))
            warn+=int(bool(ws))
            if sr!=16000 or pcm!=samples.astype("<i2",copy=False).tobytes():
                raise ValueError("PCM mismatch")
            n+=1
    if n!=g.N:
        raise ValueError("missing records")
    return dict(pcm_exact=n,rows_with_decoder_warning=warn)


if __name__=="__main__":
    print(json.dumps(check(Path(sys.argv[1]))))
