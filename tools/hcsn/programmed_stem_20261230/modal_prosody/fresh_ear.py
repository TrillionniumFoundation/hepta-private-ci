"""Use the previous acoustic model and candidate vocabularies. Reset for each utterance."""
import ctypes as C
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from modal_words import ear


def language(scope):
    if scope == 'phrases':
        return '('+' | '.join(ear.PHRASES)+')'
    if scope == 'words':
        return '('+' | '.join(ear.WORDS)+')+'
    if scope == 'pairs':
        starts = sorted({x.split()[0] for x in ear.PAIRS})
        ends = sorted({x.split()[1] for x in ear.PAIRS})
        body = '[maybe] ('+' | '.join(starts)+') ('+' | '.join(ends)+')'
        return '('+body+') | '+' | '.join(ear.STATES)
    raise ValueError(scope)


class Factory:
    """Only immutable grammar/dictionary bytes and shared library handles are reused."""
    def __init__(self, root):
        root = Path(root).resolve()
        ear.verify(root)
        self.base, self.ps = ear.api()
        self.folder = TemporaryDirectory()
        path = Path(self.folder.name)/'ear.dict'
        source = (root/'cmudict-en-us.dict').read_text('utf8').splitlines()
        allowed = set(ear.WORDS)
        rows = [row for row in source if row and row.split()[0].split('(')[0] in allowed]
        ear.need(not allowed - {row.split()[0] for row in rows})
        path.write_text('\n'.join(rows)+'\n', encoding='ascii')
        self.args = ['ear', '-hmm', str(root/'hmm'), '-dict', str(path), '-samprate',
                     '16000', '-logfn', '/dev/null', '-cmn', 'batch']
        self.calls = 0

    def close(self):
        self.folder.cleanup()

    def listen(self, scope, raw):
        argv = (C.c_char_p*len(self.args))(*[s.encode() for s in self.args])
        cfg = self.base.cmd_ln_parse_r(None, self.ps.ps_args(), len(argv), argv, 1)
        ear.need(cfg)
        d = self.ps.ps_init(cfg)
        self.base.cmd_ln_free_r(cfg)
        ear.need(d)
        try:
            script = ('#JSGF V1.0; grammar hears; public <line> = '+language(scope)+';').encode('ascii')
            ear.need(self.ps.ps_set_jsgf_string(d, b'heard', script) == 0)
            ear.need(self.ps.ps_set_search(d, b'heard') == 0)
            pcm = np.ascontiguousarray(raw, dtype='<i2')
            ear.need(pcm.ndim == 1 and 0 < len(pcm) <= 160000)
            ear.need(self.ps.ps_start_utt(d) == 0)
            ear.need(self.ps.ps_process_raw(d, pcm.ctypes.data, len(pcm), 0, 1) >= 0)
            ear.need(self.ps.ps_end_utt(d) == 0)
            self.calls += 1
            return (self.ps.ps_get_hyp(d, None) or b'').decode('ascii').strip()
        finally:
            self.ps.ps_free(d)
