"""Independent Mandarin observer. Read-only Vosk CPU API v0.3.45,
src/vosk_api.h at Git blob 9816019829a3f7b234e9bda9a09d44a9c9a15b7b.
No speaker adaptation across utterances. Allocation per signal.
"""
from pathlib import Path
from hashlib import sha256
import ctypes as C
import json
import numpy as np
DIGITS='零一二三四五六七八九'
def code(word):
    # Exact isolated token, no phonetic rewriting, substring or homophone credit.
    if len(word)!=1:return 10
    if word in DIGITS:return DIGITS.index(word)
    if word in '0123456789':return int(word)
    return 10
def need(flag):
    if not flag:raise ValueError('observer verification or ABI failed')
class Vosk:
    def __init__(self,where):
        pins=json.loads((Path(__file__).resolve().parent/'av_digits_sources.json').read_bytes())
        actual={k.relative_to(where).as_posix():sha256(k.read_bytes()).hexdigest()
                for k in where.rglob('*')if k.is_file() and not k.is_symlink()}
        need(actual==pins['native_and_weights'])
        need(not any(k.is_symlink()for k in where.rglob('*')))
        self.lib=C.CDLL(str((where/'vosk/libvosk.so').resolve()))
        P,I,S,F=C.c_void_p,C.c_int,C.c_char_p,C.c_float
        def call(name,ret,*args):
            f=getattr(self.lib,'vosk_'+name)
            f.restype=ret;f.argtypes=list(args);return f
        call('set_log_level',None,I)(-1)
        self.model=call('model_new',P,S)(str((where/'vosk-model-small-cn-0.22').resolve()).encode())
        need(self.model)
        self.find=call('model_find_word',I,P,S)
        self.new=call('recognizer_new',P,P,F)
        self.constrained=call('recognizer_new_grm',P,P,F,S)
        self.words=call('recognizer_set_words',None,P,I)
        self.decode=call('recognizer_accept_waveform',I,P,P,I)
        self.end=call('recognizer_final_result',S,P)
        self.clear=call('recognizer_free',None,P)
        self.free=call('model_free',None,P)
        self.vocab={c:self.find(self.model,c.encode())for c in [*DIGITS,'[unk]']}
        need(all(j>=0 for j in self.vocab.values()))
    def read(self,pcm,grammar='open'):
        need(pcm.dtype==np.dtype('<i2') and pcm.ndim==1)
        if grammar=='open':p=self.new(self.model,16000.)
        elif grammar=='digits':
            j=json.dumps([*DIGITS,'[unk]'],ensure_ascii=False).encode()
            p=self.constrained(self.model,16000.,j)
        else:raise ValueError('observer')
        need(p)
        try:
            self.words(p,1)
            x=np.ascontiguousarray(np.pad(pcm,(4800,4800)),dtype='<i2')
            need(self.decode(p,x.ctypes.data,x.nbytes)>=0)
            result=json.loads(self.end(p))
            word=result.get('text','').strip()
            confidence=min((float(r['conf'])for r in result.get('result',[])),default=0.)
            return code(word),confidence,word
        finally:self.clear(p)
    def close(self):
        if self.model:self.free(self.model);self.model=None
