"""The same frozen English acoustic model with its separate broad n-gram model."""
from hashlib import sha256
import ctypes as C
import numpy as np
import cards
from listen import SPEECH,ear,verify

LM='db21d0642286677699e6dbc859d2e5395570222361999387ce60f6e1d01995d6'


class Full:
    def __init__(self):
        verify(SPEECH)
        lm=SPEECH/'en-us.lm.bin'
        ear.need(sha256(lm.read_bytes()).hexdigest()==LM)
        self.base,self.ps=ear.api()
        self.args=['test','-hmm',str(SPEECH/'en-us'),'-dict',str(SPEECH/'cmudict-en-us.dict'),
                   '-lm',str(lm),'-samprate','16000','-cmn','batch','-logfn','/dev/null']

    def decode(self,pcm):
        argv=(C.c_char_p*len(self.args))(*[s.encode() for s in self.args])
        cfg=self.base.cmd_ln_parse_r(None,self.ps.ps_args(),len(argv),argv,1)
        ear.need(cfg)
        d=self.ps.ps_init(cfg)
        self.base.cmd_ln_free_r(cfg)
        ear.need(d)
        try:
            raw=np.ascontiguousarray(pcm,dtype='<i2')
            ear.need(raw.ndim==1 and 0<len(raw)<160000)
            ear.need(self.ps.ps_start_utt(d)==0)
            ear.need(self.ps.ps_process_raw(d,raw.ctypes.data,len(raw),0,1)>=0)
            ear.need(self.ps.ps_end_utt(d)==0)
            return (self.ps.ps_get_hyp(d,None) or b'').decode('ascii').strip()
        finally:
            self.ps.ps_free(d)
