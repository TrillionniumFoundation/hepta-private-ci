"""External acoustic scoring only. No synthesis import. Targets are never per-request."""
import ctypes as C
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

COMMIT = 'f20ff1b7a5db64c5e892a798479e20df86e79a35'
PINS = {
    'cmudict-en-us.dict':'20b5c293e1f311fb375fe067e500ec5636f4fc7af5594967263696def9b23bfe',
    'feat.params':'c982c5f75e2a30c34d2c9ef1f6b129a5a00e67e3e927565076b58664cc2404c9',
    'mdef':'2360f9a86889c1cfee8bd618a0269387911e5fb2920a594f506b18b8c79683b0',
    'means':'832019e32cac12eb318964f96f469034acb12d0348eeddc3831831a100cb4dd4',
    'noisedict':'7295b07df2c204c4f87c6782b6be1a3859d7006d4e3864181c955d6dab105a33',
    'sendump':'8c9564c0d5bef69ca9d9bf1014abe162f071644cf02cf1fa8a483c3dc165a7a8',
    'transition_matrices':'c1f7f28ea43177be734be1f88bd7f1b9a853d0e660f8599c67c6eaeca8bb539a',
    'variances':'b00d696f85e96834fc10f8e5f06428d8c4db6bffdbe5845b6f69bf6efbc48fa5',
}
# One fixed language for every query. Names and prompts are mixed.
PAIRS = ('mira lake', 'amber crown', 'silver mark', 'lark city', 'cedar centre',
         'lumen works', 'north harbor', 'aurora republic', 'amber mill',
         'silver port', 'cedar union', 'opal handbook', 'cloud recorder', 'pine works')
STATES = ('not enough evidence', 'conflicting answers', 'too many paths',
          'please repeat', 'what name')
PHRASES = PAIRS + tuple('maybe '+x for x in PAIRS) + STATES
EXTRA = ('mirror late number ground sit liver march dark sitting seed winter human words '
         'noise harder aura public upper meal short unit open book loud record fine '
         'work lady name ask could more said home street water needs why no change '
         'will try night made answer please ready stop new now is the sure').split()
WORDS = sorted(set(' '.join(PHRASES).split() + EXTRA))


def need(ok):
    if not ok:
        raise ValueError('external ASR initialization or decode failure')


def verify(root):
    for f, pin in PINS.items():
        path = root/f if f.endswith('.dict') else root/'hmm'/f
        need(sha256(path.read_bytes()).hexdigest() == pin)


def api():
    base = C.CDLL('libsphinxbase.so.3')
    ps = C.CDLL('libpocketsphinx.so.3')
    ptr, st, it = C.c_void_p, C.c_char_p, C.c_int
    for lib, name, out, args in [
        (base,'cmd_ln_parse_r', ptr, [ptr,ptr,it,C.POINTER(st),it]),
        (base,'cmd_ln_free_r', it,[ptr]),
        (ps,'ps_args',ptr,[]), (ps,'ps_init',ptr,[ptr]),
        (ps,'ps_set_jsgf_string',it,[ptr,st,st]),
        (ps,'ps_set_search',it,[ptr,st]),
        (ps,'ps_start_utt',it,[ptr]),
        (ps,'ps_process_raw',it,[ptr,ptr,C.c_size_t,it,it]),
        (ps,'ps_end_utt',it,[ptr]),
        (ps,'ps_get_hyp',st,[ptr,ptr]),
        (ps,'ps_free',it,[ptr]),
    ]:
        fn = getattr(lib, name)
        fn.argtypes = args
        fn.restype = out
    return base, ps


class Ear:
    def __init__(self, root, scope):
        verify(root)
        self.base, self.ps = api()
        if scope == 'phrases':
            grammar = '('+' | '.join(PHRASES)+')'
        elif scope == 'words':
            grammar = '('+' | '.join(WORDS)+')+'
        else:
            raise ValueError('unknown scope')
        with TemporaryDirectory() as folder:
            small = Path(folder)/'ear.dict'
            source = (root/'cmudict-en-us.dict').read_text('utf8').splitlines()
            reduced = [row for row in source if row and row.split()[0].split('(')[0] in WORDS]
            absent = set(WORDS) - set(row.split()[0] for row in reduced)
            if absent:
                raise ValueError(sorted(absent))
            small.write_text('\n'.join(reduced)+'\n', encoding='ascii')
            opts = ['ear','-hmm',str(root/'hmm'),'-dict',str(small),
                    '-samprate','16000','-logfn','/dev/null','-cmn','batch']
            self.argv = (C.c_char_p*len(opts))(*[s.encode() for s in opts])
            cfg = self.base.cmd_ln_parse_r(None, self.ps.ps_args(), len(opts), self.argv, 1)
            need(cfg)
            self.d = self.ps.ps_init(cfg)
            self.base.cmd_ln_free_r(cfg)
            need(self.d)
            script = '#JSGF V1.0; grammar hears; public <line> = '+grammar+';'
            need(self.ps.ps_set_jsgf_string(self.d, b'heard', script.encode('ascii')) == 0)
            need(self.ps.ps_set_search(self.d, b'heard') == 0)

    def close(self):
        if self.d:
            self.ps.ps_free(self.d)
            self.d = None

    def listen(self, raw):
        wave = np.ascontiguousarray(raw, dtype='<i2')
        need(wave.ndim == 1 and 0 < len(wave) <= 160000 and self.d)
        need(self.ps.ps_start_utt(self.d) == 0)
        need(self.ps.ps_process_raw(self.d, wave.ctypes.data, len(wave), 0, 1) >= 0)
        need(self.ps.ps_end_utt(self.d) == 0)
        out = self.ps.ps_get_hyp(self.d, None)
        return (out or b'').decode('ascii').strip()
