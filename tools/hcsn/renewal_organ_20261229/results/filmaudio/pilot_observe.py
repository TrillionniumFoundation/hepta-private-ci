"""Read-only external PocketSphinx baseline. No model fitting or case-specific lexicon."""
from pathlib import Path
import ctypes as C,ctypes.util,os,hashlib
MODEL=Path('/usr/share/pocketsphinx/model/en-us')
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def manifest():
    files=[MODEL/'cmudict-en-us.dict',MODEL/'en-us.lm.bin']
    files.extend(p for p in sorted((MODEL/'en-us').iterdir())if p.is_file())
    return {str(f.relative_to(MODEL)):sha(f) for f in files}
def need(ok):
    if not ok:raise ValueError('external observer unavailable')
P=C.c_void_p;I=C.c_int;B=C.c_char_p
def fn(lib,name,result,*args):
    x=getattr(lib,name);x.restype=result;x.argtypes=args;return x
class English:
    def __init__(self):
        base=C.CDLL(ctypes.util.find_library('sphinxbase'))
        ps=C.CDLL(ctypes.util.find_library('pocketsphinx'))
        self.release=fn(base,'cmd_ln_free_r',I,P)
        self.finish=fn(ps,'ps_free',I,P)
        init=fn(base,'cmd_ln_init',P,P,P,I)
        self.opts=init(None,fn(ps,'ps_args',P)(),I(1),
            B(b'-hmm'),B(os.fsencode(MODEL/'en-us')),
            B(b'-lm'),B(os.fsencode(MODEL/'en-us.lm.bin')),
            B(b'-dict'),B(os.fsencode(MODEL/'cmudict-en-us.dict')),
            B(b'-samprate'),B(b'16000'),B(b'-logfn'),B(b'/dev/null'),P())
        need(self.opts)
        self.d=fn(ps,'ps_init',P,P)(self.opts);need(self.d)
        self.begin=fn(ps,'ps_start_utt',I,P)
        self.push=fn(ps,'ps_process_raw',I,P,B,C.c_size_t,I,I)
        self.end=fn(ps,'ps_end_utt',I,P)
        self.hyp=fn(ps,'ps_get_hyp',B,P,P)
    def read(self,pcm):
        need(len(pcm)>0 and len(pcm)%2==0 and self.begin(self.d)==0)
        need(self.push(self.d,pcm,len(pcm)//2,0,1)>=0)
        need(self.end(self.d)==0)
        return (self.hyp(self.d,None)or b'').decode('utf8','replace')
    def close(self):
        self.finish(self.d);self.release(self.opts)
def read(pcm):
    engine=English()
    try:return engine.read(pcm)
    finally:engine.close()
