"""Resume just the interrupted Cargo invocation in its own step97 directory."""
import fcntl
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parent
pins = {
    'build97.py': '623438c579f34d902d9070696ffc7898623155849e1934d28b470fa6eb5b8f1a',
    'build97.log': 'cfea1f5f7e460a7882ca5e719c696f45358f103132949b3d878787bb50b84c55',
    'build97.jsonl': '8254c26caea6299866827d1507a7f8c7b17520061edd52ddf3ecc44d63b21341',
    'open97.rs': '27bfdb060dda1cb08fd591d61fabcb4936066e5abf42b17e6c5f7cb1dded6bb8',
}
for name, digest in pins.items():
    if hashlib.sha256((root / name).read_bytes()).hexdigest() != digest:
        raise ValueError('prior record differs')
if any(json.loads(s)['reason'] == 'build-finished' for s in (root/'build97.jsonl').read_bytes().splitlines()):
    raise ValueError('terminal already recorded')
if any((root/p).exists() for p in ('built.json','open97','build/debug/trnm-pon-node','build97b.log','build97b.jsonl')):
    raise FileExistsError('separate result required')
with (root/'build/debug/.cargo-lock').open('rb') as handle:
    fcntl.flock(handle.fileno(), fcntl.LOCK_SH | fcntl.LOCK_NB)
driver = (root/'build97.py').read_text()
header = driver[:driver.index("ok(git('rev-parse','HEAD',cwd=chain)")]
tail = driver[driver.index("os.environ['TMPDIR']=str(tmp)"):]
tail = tail.replace('build97.log','build97b.log').replace('build97.jsonl','build97b.jsonl')
checks = """
ok(git('rev-parse','HEAD')==commit and git('rev-parse','HEAD^{tree}')==tree,'revision')
ok(not git('status','--porcelain=v1'),'source changes')
tmp=out/'compiler-tmp'
ok(tmp.is_dir() and (out/'cargo').is_dir(),'isolated environment')
print('resume after interruption; first incomplete logs preserved',flush=True)
"""
exec(compile(header + checks + tail, '<pinned build97 resume>', 'exec'))
