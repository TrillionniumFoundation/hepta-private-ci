"""One resource-limited official private child; no automatic allocation or retry."""
from pathlib import Path
import hashlib
import json
import os
import stat
import sys

CONFIG_RAW = None
CONFIG_PIN = None
SOURCE = None


def need(ok, why):
    if not ok: raise ValueError(why)


def main():
    need('ipykernel' not in sys.modules and 'IPython' not in sys.modules
         and os.getpgrp() == os.getpid() and os.getsid(0) == os.getpid(),
         'official separate scientific process, never notebook kernel')
    need('HEPTA_PRIVATE_INPUT_ROOT' in os.environ and 'HEPTA_PRIVATE_INPUT_ATTESTATION' in os.environ,
         'normal official private-input bootstrap is mandatory')
    need(type(CONFIG_RAW) is bytes and len(CONFIG_RAW) == CONFIG_PIN['bytes']
         and hashlib.sha256(CONFIG_RAW).hexdigest() == CONFIG_PIN['sha256'], 'exact frozen configuration')
    cfg = json.loads(CONFIG_RAW)
    expected = cfg['own_source_members']
    need(set(SOURCE) == set(expected), 'complete frozen own-module namespace')
    root = Path.cwd()/'fresh64_source'
    root.mkdir(mode=0o700, exist_ok=False)
    sys.dont_write_bytecode = True
    for name, (raw, size, sha) in sorted(SOURCE.items()):
        need(type(raw) is bytes and len(raw) == size and hashlib.sha256(raw).hexdigest() == sha
             and expected[name] == {'bytes':size,'sha256':sha} and name == Path(name).name
             and name.endswith('.py') and name[:-3] not in sys.modules, 'fixed literal source bytes')
        fd = os.open(str(root/name), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            view = memoryview(raw)
            while view:
                n = os.write(fd, view[:65536]); need(n > 0, 'full source write'); view = view[n:]
            os.fsync(fd)
        finally:
            os.close(fd)
        info = os.stat(root/name, follow_symlinks=False)
        need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and (root/name).read_bytes() == raw,
             'complete actual source readback')
    for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS',
                 'NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):
        os.environ[name] = '1'
    sys.path.insert(0, str(root))
    import stage_entry
    return stage_entry.run(cfg, str(root), SOURCE, str(Path(__file__).resolve()))


if __name__ == '__main__': raise SystemExit(main())
