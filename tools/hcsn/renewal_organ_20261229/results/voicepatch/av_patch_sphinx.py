"""Independent, offline English recognizer using system libpocketsphinx.so.3.
No row hints, manual scores, TTS references or training audio enter the decoder."""
from pathlib import Path
import ctypes as C, tempfile
from hashlib import sha256
import numpy as np
WORDS=('zero','one','two','three','four','five','six','seven','eight','nine',
       'tee shirt','trousers','pull over','dress','coat','sandal','shirt','sneaker','bag','ankle boot')
ROOT=Path(__file__).resolve().parent
DATA=Path('/usr/share/pocketsphinx/model/en-us')
def pins():
    files=[DATA/'cmudict-en-us.dict',*sorted((DATA/'en-us').glob('*'))]
    return {f.relative_to(DATA).as_posix():sha256(f.read_bytes()).hexdigest()for f in files if f.is_file()}
def check(ok):
    if not ok:raise RuntimeError('offline decoder or ABI')
class Decoder:
    def __init__(self,mode):
        self.mode=mode
        self.tmp=tempfile.TemporaryDirectory(dir=ROOT)
        p=C.CDLL('libpocketsphinx.so.3');b=C.CDLL('libsphinxbase.so.3')
        P=C.c_void_p;I=C.c_int;S=C.c_char_p
        def call(lib,name,ret,*args):
            fn=getattr(lib,name);fn.argtypes=list(args);fn.restype=ret;return fn
        args=call(p,'ps_args',P)()
        opts=['decoder','-hmm',str(DATA/'en-us'),'-dict',str(DATA/'cmudict-en-us.dict'),
              '-logfn',str(Path(self.tmp.name)/'isolated.log'),'-samprate','16000','-cmn','batch']
        v=(S*len(opts))(*(t.encode()for t in opts))
        self.config=call(b,'cmd_ln_parse_r',P,P,P,I,C.POINTER(S),I)(None,args,len(opts),v,1)
        check(self.config)
        self.ps=call(p,'ps_init',P,P)(self.config);check(self.ps)
        self.release=call(p,'ps_free',I,P)
        self.clear=call(b,'cmd_ln_free_r',I,P)
        expr={'all':' | '.join(WORDS),'pair':'('+' | '.join(WORDS[:10])+') ('+' | '.join(WORDS[10:])+')',
             'reordered':'('+' | '.join(WORDS[10:])+') ('+' | '.join(WORDS[:10])+')','digits':' | '.join(WORDS[:10]),'items':' | '.join(WORDS[10:])}[mode]
        jsgf=('#JSGF V1.0; grammar offline; public <target> = '+expr+' ;').encode()
        check(call(p,'ps_set_jsgf_string',I,P,S,S)(self.ps,b'offline',jsgf)==0)
        check(call(p,'ps_set_search',I,P,S)(self.ps,b'offline')==0)
        self.begin=call(p,'ps_start_utt',I,P)
        self.decode=call(p,'ps_process_raw',I,P,P,C.c_size_t,I,I)
        self.end=call(p,'ps_end_utt',I,P)
        self.hyp=call(p,'ps_get_hyp',S,P,P)
    def read(self,pcm):
        x=np.ascontiguousarray(np.pad(pcm,(4800,4800)),dtype='<i2')
        check(self.begin(self.ps)==0)
        check(self.decode(self.ps,x.ctypes.data,len(x),0,1)>=0)
        check(self.end(self.ps)==0)
        v=self.hyp(self.ps,None)
        return ' '.join(v.decode('ascii').strip().split())if v else ''
    def close(self):
        self.release(self.ps);self.clear(self.config);self.tmp.cleanup()
