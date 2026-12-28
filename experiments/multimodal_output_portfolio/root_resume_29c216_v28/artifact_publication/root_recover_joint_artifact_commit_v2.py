"""Finish an interrupted artifact-only Git preparation from complete saved bytes.

No experiments or push. The reviewed remote parent already owns unchanged blobs;
write-tree --missing-ok avoids downloading those blobs in the filtered clone.
Every new blob, full original partition, and every index entry is checked here.
"""
from pathlib import Path
import hashlib, json, os, resource, signal, stat, subprocess, time

ROOT = Path('/home/qian-qi/work/ndu-artifact-publication-29c21622-v1')
REPO = ROOT / 'repo.git'
OLD = ROOT / 'prepared_joint_originals_v1'
FILES = OLD / 'files'
STAGE = ROOT / 'prepared_joint_originals_recovery_v2'
BASE = '9fe460d2bd0107c12177c51f210e05cc3778a780'
BRANCH = 'research/ndu-output-control-20261225-29c216'
URL = 'https://github.com/TrillionniumFoundation/hepta-private-ci.git'
PREFIX = 'experiments/multimodal_output_portfolio/joint_raw_gain_retention_29c216_v1r1/actual'
ARCHIVE = Path('/home/qian-qi/work/ndu-joint-raw-gain-29c21622-v1r1/first_fixed_vector_v1r1/ORIGINALS.zip')
EXPECTED = {'bytes': 118415690, 'sha256': '39b165f3ac44e952f2557b4f781828bfb0b3b0bc15fddc038ce7281e668231fa'}

def raw(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        a = os.fstat(fd)
        if not stat.S_ISREG(a.st_mode) or a.st_nlink != 1 or not 0 <= a.st_size <= cap:
            raise ValueError('Bounded single-link file required')
        chunks = []
        while True:
            b = os.read(fd, 1 << 20)
            if not b: break
            chunks.append(b)
        b = b''.join(chunks)
        z = os.fstat(fd)
        if (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns) != (z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns) or len(b) != a.st_size:
            raise ValueError('File changed')
        return b
    finally: os.close(fd)

def sha(b): return hashlib.sha256(b).hexdigest()
def pin(b): return {'bytes': len(b), 'sha256': sha(b)}
def canon(v): return (json.dumps(v, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()

def save(path, b):
    with path.open('xb') as f:
        f.write(b); f.flush(); os.fsync(f.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
    if raw(path, len(b)) != b: raise ValueError('Complete write readback')

sequence = 0
def git(*args):
    global sequence
    sequence += 1
    stem = STAGE / ('GIT_%03d' % sequence)
    env = dict(os.environ, GIT_TERMINAL_PROMPT='0', GIT_INDEX_FILE=str(STAGE/'prepared.index'), GIT_NO_LAZY_FETCH='1')
    save(Path(str(stem)+'.request.json'), canon({'args':list(args),'timeout_seconds':60}))
    p = subprocess.run(['/usr/bin/git','--git-dir',str(REPO),*args], env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    save(Path(str(stem)+'.stdout.original'), p.stdout)
    save(Path(str(stem)+'.stderr.original'), p.stderr)
    save(Path(str(stem)+'.return.json'), canon({'returncode':p.returncode}))
    if p.returncode: raise RuntimeError('Git failed; complete outputs preserved at '+str(stem))
    return p.stdout.decode('utf-8')

def main():
    began = time.monotonic()
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_CPU,(300,330))
    resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
    signal.signal(signal.SIGALRM, lambda *a: os._exit(124)); signal.alarm(600)
    STAGE.mkdir(mode=0o700)
    original_source = raw(ROOT/'prepare_joint_artifact_commit_v1.py',16384)
    if sha(original_source) != '5189727e92cdadaf0fac946b1cb1af8fecdda958d1f21e0111d970b24a8ab985':
        raise ValueError('Original preparation source changed')
    old_index = raw(OLD/'prepared.index',64<<20)
    save(STAGE/'prepared.index',old_index)
    if git('config','--get','remote.origin.url').strip()!=URL:
        raise ValueError('Reviewed parent/repository')
    git('fetch','--no-tags','--depth','1','--filter=blob:none','origin',BASE)
    if git('rev-parse','FETCH_HEAD^{commit}').strip()!=BASE:
        raise ValueError('Exact current parent commit')
    git('read-tree',BASE)
    additions = {}
    files = sorted(FILES.rglob('*'))
    if any(p.is_symlink() for p in files): raise ValueError('No staged symlinks')
    for path in files:
        if not path.is_file(): continue
        rel = path.relative_to(FILES).as_posix()
        if not rel.startswith(PREFIX+'/'): raise ValueError('Unexpected staged path')
        b = raw(path, 17<<20)
        blob = hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
        if git('hash-object','--no-filters',str(path)).strip()!=blob: raise ValueError('Original blob identity')
        # Re-create selected objects from verified saved bytes; no cat-file/promisor fetch.
        if git('hash-object','-w','--no-filters',str(path)).strip()!=blob:
            raise ValueError('Complete original Git object write')
        git('update-index','--add','--cacheinfo','100644,'+blob+','+rel)
        additions[rel] = dict(pin(b),git_blob_sha1=blob)
    if not 12 <= len(additions) <= 77: raise ValueError('Bounded actual new namespace')
    mb = raw(FILES/PREFIX/'ORIGINAL_ARTIFACT_MANIFEST.json',65536)
    if sha(mb)!='6fafe9160b54297b15f35ba1c321f9ac58e48a4c4b1fd5719191a0a2c0346ccb':
        raise ValueError('Previously observed complete manifest')
    manifest = json.loads(mb)
    if manifest['archive']!=EXPECTED or len(manifest['ordered_parts'])!=8: raise ValueError('Full original partition')
    whole = hashlib.sha256(); offset = 0
    with ARCHIVE.open('rb') as source:
        for part in manifest['ordered_parts']:
            b = raw(FILES/part['path'],16<<20)
            if part['offset']!=offset or additions[part['path']]!={k:part[k] for k in ('bytes','sha256','git_blob_sha1')}:
                raise ValueError('Part index identity')
            if source.read(len(b))!=b: raise ValueError('Part original byte equality')
            offset += len(b); whole.update(b)
        if source.read(1) or offset!=EXPECTED['bytes'] or whole.hexdigest()!=EXPECTED['sha256']:
            raise ValueError('Whole original byte partition')
    base_entries = {}
    for item in git('ls-tree','-r','-z','--full-tree',BASE).split('\0'):
        if not item: continue
        header,path = item.split('\t',1); mode,kind,blob = header.split()
        if kind not in ('blob','commit'): raise ValueError('Unexpected base tree kind')
        base_entries[path] = (mode,blob)
    staged = {}
    for item in git('ls-files','--stage','-z').split('\0'):
        if not item: continue
        header,path = item.split('\t',1); mode,blob,stage = header.split()
        if stage!='0' or path in staged: raise ValueError('Unmerged/repeated index')
        staged[path] = (mode,blob)
    if set(base_entries) & set(additions): raise ValueError('Artifacts must be new paths')
    expected = dict(base_entries)
    expected.update({k:('100644',v['git_blob_sha1']) for k,v in additions.items()})
    if staged!=expected: raise ValueError('Every base and addition index entry must match')
    tree = git('write-tree','--missing-ok').strip()
    commit = git('commit-tree',tree,'-p',BASE,'-m','Preserve complete Joint raw-flow original archive and independent causal readback').strip()
    changed = git('diff-tree','--no-commit-id','--name-only','-r',BASE,commit).splitlines()
    if set(changed)!=set(additions) or len(changed)!=len(additions): raise ValueError('Exact prepared diff')
    # Root rechecks remote ref before any later non-force push.
    result = {'schema':'ndu.complete-original-artifact-recovery-prepared-commit.v2','passed':True,
        'prior_prepare_jobs':['1a2bb704a18-49c7-4dad','1a2bb76cf6e-49c7-4e9a'],'prior_failed_phases':['write-tree 150s timeout','cat-file 60s timeout'],
        'recovery_scope':'artifact-only rebuild from complete retained bytes on V27 parent', 'remote_ref_recheck_required':True,
        'expected_parent':BASE,'prepared_commit':commit,'prepared_tree':tree,'branch':BRANCH,
        'old_index':pin(old_index),'base_entries_checked':len(base_entries),'files':additions,
        'parts':8,'whole_archive':EXPECTED,'copied_consumer_namespaces':manifest['copied_consumer_namespaces'],
        'remote_ref_written':False,'scientific_calls':0,'wall_seconds':time.monotonic()-began}
    save(STAGE/'RESULT.json',canon(result))
    print(json.dumps({k:v for k,v in result.items() if k!='files'},sort_keys=True),flush=True)

if __name__=='__main__': main()
