"""Column-pruned PCM input for the held-out Speech Commands diagnostic."""
from pathlib import Path
from hashlib import sha256
import io,sys
import numpy as np
import pyarrow.parquet as pq
from scipy.io import wavfile
from scipy.signal import resample_poly
sys.path.insert(0,str(Path(__file__).resolve().parent))
import duet_source
from openmic_runner import down,pcm
from meta_source import need
def corpus(path,meta=False):
    keys=['file','label','speaker_id','utterance_id'] if meta else []
    f=pq.ParquetFile(str(path))
    for batch in f.iter_batches(32,columns=['audio.bytes',*keys],use_threads=False):
        for row in batch.to_pylist():
            raw=row.pop('audio')
            need(set(raw)=={'bytes'} and isinstance(raw['bytes'],bytes),'audio column')
            hz,x=wavfile.read(io.BytesIO(raw['bytes']))
            need(x.ndim==1 and hz==16000 and x.dtype==np.int16 and x.size>0,'mono')
            b=x.astype('<i2').tobytes()
            need(set(row)==set(keys),'metadata separation')
            yield b,pcm(down(b)),row
def training_pcm(folder):
    root=Path(folder)
    for oid,_,n in duet_source.catalog(root):
        blob=duet_source.verify((root/(oid+'.wav')).read_bytes(),oid,n)
        hz,x=wavfile.read(io.BytesIO(blob))
        need(hz==48000 and x.ndim==1 and x.dtype==np.int16,'training PCM')
        yield pcm(resample_poly(x.astype('f8'),1,6,window=('kaiser',5.),padtype='constant'))
