"""Frozen independent acoustic scorer. No TTS imports or per-request grammar hints."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import ctypes as C
import sys
import numpy as np
from tasks import DIGITS,STATES,EXTRA
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'modal_words'))
import ear

SPEECH=Path(sys.base_prefix)/'share/pocketsphinx/model/en-us'
PINS=ear.PINS|{'cmudict-en-us.dict':'9de99dd2a24b63c653c1c30ab39388d05185cae36d0875f15c319b4ad6dc43af',
               'feat.params':'9f8058c107ebbc42abef6d39c67c6aedbcf60ac371332e550994e12a0392cb02'}
VOCAB=sorted(set(DIGITS+list(STATES)+EXTRA))


def verify(root):
    for name,pin in PINS.items():
        f=(root if name=='cmudict-en-us.dict' else root/'en-us')/name
        ear.need(sha256(f.read_bytes()).hexdigest()==pin)


def perturbed(wav,seed):
    rng=np.random.default_rng(seed)
    z=rng.normal(size=len(wav))
    return np.rint(wav+z*np.linalg.norm(wav)/np.linalg.norm(z)/np.sqrt(10)).clip(-32768,32767).astype('<i2')


def upsample(y):
    z=2*np.arange(len(y))
    return np.rint(np.interp(np.arange(2*len(y)),z,y)).astype('<i2')


def rule(mode):
    if mode=='wide':
        return '('+' | '.join(VOCAB)+')+'
    if mode=='format':
        return '('+' | '.join(STATES)+') ('+' | '.join(DIGITS)+')+'
    raise ValueError('grammar')


class Listener:
    def __init__(self,folder,root=SPEECH):
        verify(root)
        self.base,self.ps=ear.api()
        path=Path(folder)/'fixed.dict'
        names=set(VOCAB)
        samples=(root/'cmudict-en-us.dict').read_text().splitlines()
        lines=[r for r in samples if r and r.split()[0].split('(')[0] in names]
        ear.need(not names-{r.split()[0] for r in lines})
        path.write_text('\n'.join(lines)+'\n',encoding='ascii')
        self.args=['ear','-hmm',str(root/'en-us'),'-dict',str(path),'-samprate','16000',
                   '-logfn','/dev/null','-cmn','batch']

    def decode(self,pcm,mode,rate=8000):
        raw=upsample(pcm) if rate==8000 else np.ascontiguousarray(pcm,dtype='<i2')
        argv=(C.c_char_p*len(self.args))(*[s.encode() for s in self.args])
        cfg=self.base.cmd_ln_parse_r(None,self.ps.ps_args(),len(argv),argv,1)
        ear.need(cfg)
        d=self.ps.ps_init(cfg)
        self.base.cmd_ln_free_r(cfg)
        ear.need(d)
        try:
            script=('#JSGF V1.0; grammar hears; public <line> = '+rule(mode)+';').encode()
            ear.need(self.ps.ps_set_jsgf_string(d,b'heard',script)==0)
            ear.need(self.ps.ps_set_search(d,b'heard')==0)
            ear.need(self.ps.ps_start_utt(d)==0)
            ear.need(self.ps.ps_process_raw(d,raw.ctypes.data,len(raw),0,1)>=0)
            ear.need(self.ps.ps_end_utt(d)==0)
            return (self.ps.ps_get_hyp(d,None) or b'').decode('ascii').strip()
        finally:
            self.ps.ps_free(d)
