"""Read one public test module from the already-built #202 worktree."""
import base64, hashlib, os, subprocess, zlib
from pathlib import Path
w=Path.home()/'work'/'pon-joint-660e56d-a09f6a4-ce49'/'step202-client'
s=w/'source'
env=dict(PATH='/usr/local/bin:/usr/bin:/bin',HOME=str(Path.home()),TMPDIR=str(w/'tmp'),
         LANG='C.UTF-8',LC_ALL='C.UTF-8',GIT_OPTIONAL_LOCKS='0',GIT_NO_LAZY_FETCH='1',
         GIT_ALLOW_PROTOCOL='file',GIT_CONFIG_GLOBAL='/dev/null',GIT_CONFIG_NOSYSTEM='1',GIT_TERMINAL_PROMPT='0')
def git(*args):
    return subprocess.check_output(['git',*args],cwd=s,env=env,timeout=60)
assert git('write-tree','--missing-ok').decode().strip()=='b83ec8ca57a014eaebce216e3daa77e5127c1b09'
name='trillionnium/crates/trnm-data-availability/src/cell/discovery/sequence_tests.rs'
p=s/name
assert p.is_file() and not p.is_symlink()
src=p.read_bytes()
assert git('show','HEAD:'+name)==src==git('show',':'+name)
print('source',name,hashlib.sha256(src).hexdigest(),git('hash-object',name).decode().strip())
print('file',base64.b64encode(zlib.compress(src,9)).decode())
