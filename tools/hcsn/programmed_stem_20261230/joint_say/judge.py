"""Strictly offline evaluation-only Vosk 0.3.45 interface. The synthesis path never calls this."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
from tempfile import TemporaryDirectory
from contextlib import contextmanager
import ctypes as C
import json
import numpy as np

MODEL='vosk-model-small-en-us-0.15'
PINS={
    'model.zip':'30f26242c4eb449f948e42cb302dd7a686cb29a3423a8367f99ff41780942498',
    'wheel.zip':'25e025093c4399d7278f543568ed8cc5460ac3a4bf48c23673ace1e25d26619f'
}


def extract(path,bundle):
    for name,digest in PINS.items():
        source=Path(bundle)/name
        if sha256(source.read_bytes()).hexdigest()!=digest:
            raise ValueError('wrong external evaluation asset')
        with ZipFile(source) as archive:
            for item in archive.infolist():
                if item.is_dir():continue
                if name=='wheel.zip' and item.filename!='vosk/libvosk.so':continue
                dst=path/item.filename
                if not dst.resolve().is_relative_to(path.resolve()):
                    raise ValueError('path')
                dst.parent.mkdir(parents=True,exist_ok=True)
                dst.write_bytes(archive.read(item))


class Judge:
    def __init__(self,path):
        p=C.c_void_p
        s=C.c_char_p
        i=C.c_int
        lib=C.CDLL(str(path/'vosk/libvosk.so'))
        for name,ret,args in [('set_log_level',None,[i]),('model_new',p,[s]),
              ('model_free',None,[p]),('recognizer_new',p,[p,C.c_float]),
              ('recognizer_accept_waveform',i,[p,s,i]),('recognizer_set_words',None,[p,i]),
              ('recognizer_final_result',s,[p]),('recognizer_free',None,[p])]:
            fn=getattr(lib,'vosk_'+name)
            fn.restype=ret
            fn.argtypes=args
            setattr(self,name,fn)
        self.set_log_level(-1)
        self.model=self.model_new(str(path/MODEL).encode())
        if not self.model:raise RuntimeError('model initialization failed')

    def transcript(self,pcm):
        if pcm.dtype!=np.dtype('<i2') or pcm.ndim!=1 or not 0<len(pcm)<160000:
            raise ValueError('PCM format')
        C.CDLL(None).srand(42161)
        r=self.recognizer_new(self.model,16000.)
        if not r:raise RuntimeError('recognizer')
        try:
            self.recognizer_set_words(r,1)
            raw=pcm.tobytes()
            if self.recognizer_accept_waveform(r,raw,len(raw))<0:
                raise RuntimeError('waveform')
            info=json.loads(self.recognizer_final_result(r))
            return info['text'],[(z['word'],round(16000*z['start']),round(16000*z['end']))
                                 for z in info.get('result',[])]
        finally:
            self.recognizer_free(r)


@contextmanager
def judge(bundle):
    with TemporaryDirectory(dir=bundle) as directory:
        extract(Path(directory),bundle)
        v=Judge(Path(directory))
        try:
            yield v
        finally:
            v.model_free(v.model)
