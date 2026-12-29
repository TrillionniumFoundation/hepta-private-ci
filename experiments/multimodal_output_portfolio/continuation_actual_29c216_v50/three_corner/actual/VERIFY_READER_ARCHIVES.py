"""Root-owned bounded complete byte verification; no model or mathematical calls."""
import time
START = time.monotonic()
import hashlib, json, os, resource, signal, stat, sys, zipfile
from pathlib import Path, PurePosixPath

ROOT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-shared-W-reader-R2-archive-check-29c21622-v1')
def expired(*unused): os._exit(124)
signal.signal(signal.SIGALRM, expired)
signal.setitimer(signal.ITIMER_REAL, max(.000001, START + 180 - time.monotonic()))
resource.setrlimit(resource.RLIMIT_CPU, (60, 75))
resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
def need(value, message):
    if not value: raise ValueError(message)
def pin(raw): return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
def token(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
def read(path, cap, wanted=None):
    path = Path(path)
    need(not any(p.is_symlink() for p in (path, *path.parents)), 'No path aliases')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and 0 <= before.st_size <= cap, 'Bounded regular original')
        parts = []; count = 0
        while True:
            data = os.read(fd, 65536)
            if not data: break
            count += len(data); need(count <= cap, 'Complete input cap'); parts.append(data)
        raw = b''.join(parts)
        need(count == before.st_size and token(before) == token(os.fstat(fd)) == token(path.lstat()), 'Stable whole original EOF')
    finally: os.close(fd)
    if wanted is not None: need(pin(raw) == wanted, 'Exact root-bound original bytes')
    return raw, token(before)
def parse(raw):
    def pairs(items):
        result = {}
        for k, v in items:
            need(k not in result, 'Unique JSON keys'); result[k] = v
        return result
    return json.loads(raw, object_pairs_hook=pairs)
def sync(p):
    fd = os.open(p, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)
def put(name, raw):
    p = ROOT / name; fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        offset = 0
        while offset < len(raw):
            n = os.write(fd, raw[offset:]); need(n > 0, 'Write progress'); offset += n
        os.fsync(fd)
    finally: os.close(fd)
    sync(ROOT); need(read(p, 1 << 20)[0] == raw, 'Complete verification result readback')
    return {'path': str(p), **pin(raw)}

raw_input = sys.stdin.buffer.read((1 << 16) + 1)
need(len(raw_input) <= 1 << 16, 'Bounded explicit input')
data = parse(raw_input)
need(set(data) == {'schema', 'arms'} and data['schema'] == 'ndu.root.saved-reader-archive-check.v1', 'Exact verification contract')
need([x['name'] for x in data['arms']] == ['equal', 'ndu_only', 'jpriority'], 'Fixed three completed actual arms')
need(not ROOT.exists() and ROOT.parent.is_dir(), 'New verification namespace')
ROOT.mkdir(mode=0o700); sync(ROOT.parent); put('INPUT.original.json', raw_input)
results = []
for arm in data['arms']:
    output = Path(arm['root'])
    rr, rt = read(output / 'terminal/RECEIPT.json', 65536, arm['receipt'])
    receipt = parse(rr)
    need(receipt['passed'] is True and receipt['error'] is None and receipt['closing_errors'] == [] and receipt['automatic_retry'] is False and receipt['new_scientific_calls'] == 0, 'Actual successful saved-reader receipt')
    rp, rpt = read(output / 'terminal/ARCHIVE_REPORT.json', 512 << 10, receipt['archive_report'])
    report = parse(rp); members = report['members']
    need({k:report[k] for k in ('path','bytes','sha256','member_count','passed')} == receipt['archive'], 'Actual receipt and full archive report relation')
    need(report['passed'] is True and report['compression'] == 'ZIP_STORED' and report['full_member_sha_and_eof_crc_checked'] is True and len(members) == report['member_count'] <= 4096, 'Complete bounded producer member manifest')
    zip_path = output / 'ORIGINALS.zip'
    need(report['path'] == str(zip_path), 'Fixed archive path')
    body, ztoken = read(zip_path, 128 << 20, {k:report[k] for k in ('bytes','sha256')})
    del body
    total = 0; member_digest = hashlib.sha256()
    with zipfile.ZipFile(zip_path) as z:
        infos = z.infolist()
        need(z.namelist() == sorted(members) and len(infos) == len(members) and not z.comment, 'All and only complete ordered archive members')
        for info in infos:
            name = info.filename; p = PurePosixPath(name)
            need(str(p) == name and not p.is_absolute() and '..' not in p.parts and '\\' not in name and not info.is_dir() and not info.flag_bits & 1 and info.compress_type == zipfile.ZIP_STORED and info.file_size <= 64 << 20, 'Safe bounded complete stored member')
            raw = z.read(info); actual = pin(raw)
            need(actual == members[name], 'Every original full SHA, CRC and EOF')
            original, _ = read(output / 'reader' / name, 64 << 20, actual)
            need(original == raw, 'Every standalone original matches whole archived bytes')
            total += len(raw); need(total <= 128 << 20, 'Finite expanded archive')
            member_digest.update(json.dumps([name, actual], sort_keys=True, separators=(',', ':')).encode() + b'\n')
    need(token(zip_path.lstat()) == ztoken and token((output/'terminal/RECEIPT.json').lstat()) == rt and token((output/'terminal/ARCHIVE_REPORT.json').lstat()) == rpt, 'Sources unchanged during whole verification')
    results.append({'name':arm['name'],'archive':receipt['archive'],'receipt':pin(rr),'archive_report':pin(rp),'members':len(members),'expanded_bytes':total,'ordered_complete_member_pin_stream_sha256':member_digest.hexdigest(),'all_member_SHA_CRC_EOF_and_standalone_bytes_checked':True})
usage = resource.getrusage(resource.RUSAGE_SELF)
result = {'schema':'ndu.root.saved-reader-archive-check.v1.result','passed':True,'arms':results,'wall_seconds':time.monotonic()-START,'user_cpu_seconds':usage.ru_utime,'system_cpu_seconds':usage.ru_stime,'new_model_or_mathematical_calls':0,'full_archives_downloaded_to_chat_workspace':False}
raw = (json.dumps(result,sort_keys=True,separators=(',',':'))+'\n').encode()
desc = put('RESULT.json',raw)
print(json.dumps({'passed':True,'result':desc,'arms':3,'new_scientific_calls':0},sort_keys=True),flush=True)
os._exit(0)
