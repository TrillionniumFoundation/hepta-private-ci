"""Create-only source installation and AST/compile only; no candidate imports."""
import ast
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import resource
import stat
import sys
import time
import traceback
import zipfile
import zlib

ROOT = Path('/home/qian-qi/work/ndu-modal4-prospective-bridge-source-29c21622-20261226-v2')
DEPENDENCY = Path('/home/qian-qi/work/ndu-four-modal-generation-training-29c21622-20261226-v2r2')
PREP = ROOT / 'source_preparation_v1'
SOURCE_SHA = '9e46e4fb0b15e9150cf598ce8e18d146ac605640be5c581b4f5fb689ac55f268'
DEPENDENCY_SOURCE_SHA = '128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0'
EXECUTOR_SHA = 'fa9ac57a842b0edb9f2dc4c826aca580a6772da2d23effe48da2432312f1739b'
STARTED = time.monotonic()
DEADLINE = STARTED + 60
CAP = 8 << 20
sys.dont_write_bytecode = True


def guard():
    if time.monotonic() >= DEADLINE:
        raise TimeoutError('Fixed source-only 60-second work boundary')


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def file_pin(path):
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > CAP:
        raise ValueError('Only bounded single-link regular source/control files')
    digest = hashlib.sha256()
    total = 0
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        opened = os.fstat(fd)
        if (before.st_dev, before.st_ino) != (opened.st_dev, opened.st_ino):
            raise ValueError('File changed at open')
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            total += len(chunk)
            if total > CAP:
                raise ValueError('Bounded source/control bytes')
            digest.update(chunk)
        after = os.fstat(fd)
    finally:
        os.close(fd)
    fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_nlink')
    if any(getattr(opened, k) != getattr(after, k) for k in fields) or total != opened.st_size:
        raise ValueError('Complete stable source/control read')
    return {'bytes': total, 'sha256': digest.hexdigest()}


def safe_name(name):
    p = PurePosixPath(name)
    if (type(name) is not str or not name or p.is_absolute() or str(p) != name
            or any(x in ('', '.', '..') for x in p.parts)):
        raise ValueError('Canonical relative source name')
    return p


def write(path, raw):
    if type(raw) is not bytes:
        raise TypeError('Original bytes only')
    path.parent.mkdir(parents=True, exist_ok=True)
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError('No symlink source installation')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        at = 0
        while at < len(raw):
            n = os.write(fd, raw[at:])
            if n <= 0:
                raise OSError('Short source write')
            at += n
        os.fsync(fd)
    finally:
        os.close(fd)
    parent_fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(parent_fd)
    finally:
        os.close(parent_fd)
    if file_pin(path) != identity(raw) or path.read_bytes() != raw:
        raise ValueError('Complete immediate original-byte readback')
    return identity(raw)


def save(path, value):
    return write(path, (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode())


def manifest(root, filename, wanted, count):
    path=root/filename
    before=file_pin(path)
    raw=path.read_bytes()
    if identity(raw)!=before or before['sha256']!=wanted:
        raise ValueError('Exact frozen manifest original')
    files=json.loads(raw)['files']
    if type(files) is not dict or len(files)!=count:
        raise ValueError('Exact complete source member map')
    for name,pin in sorted(files.items()):
        guard();safe_name(name)
        if file_pin(root/name)!=pin:
            raise ValueError('Frozen source member differs: '+name)
    return files


def dependencies():
    refs=json.loads((ROOT/'DEPENDENCY_REFERENCES.json').read_bytes())
    source=manifest(DEPENDENCY/'source','SOURCE_MANIFEST.json',DEPENDENCY_SOURCE_SHA,80)
    executor=manifest(DEPENDENCY/'execution','EXECUTOR_MANIFEST.json',EXECUTOR_SHA,6)
    if (refs['source_directory']!=str(DEPENDENCY/'source')
            or refs['execution_directory']!=str(DEPENDENCY/'execution')
            or refs['source_files']!=source or refs['executor_files']!=executor
            or refs['source_manifest']!=file_pin(DEPENDENCY/'source/SOURCE_MANIFEST.json')
            or refs['executor_manifest']!=file_pin(DEPENDENCY/'execution/EXECUTOR_MANIFEST.json')):
        raise ValueError('Only the existing installed B2 dependency closure')
    return {'source_manifest_sha256':DEPENDENCY_SOURCE_SHA,'executor_manifest_sha256':EXECUTOR_SHA,
            'source_files':source,'executor_files':executor,'read_only':True}


def archive_all():
    members = {}
    for p in sorted(ROOT.rglob('*')):
        guard()
        if p.is_file():
            name = p.relative_to(ROOT).as_posix()
            if len(members) >= 256:
                raise ValueError('Bounded static archive member count')
            members[name] = file_pin(p)
    if sum(v['bytes'] for v in members.values()) > CAP:
        raise ValueError('Bounded static archive total original bytes')
    save(PREP / 'FILE_MANIFEST.json', {'schema': 'modal4.prospective-source-only-archive-members.v2', 'files': members})
    members['source_preparation_v1/FILE_MANIFEST.json'] = file_pin(PREP / 'FILE_MANIFEST.json')
    destination = ROOT / 'source_preparation_v1.original.zip'
    with zipfile.ZipFile(destination, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9, allowZip64=False) as z:
        for name in sorted(members):
            guard()
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (stat.S_IFREG | 0o600) << 16
            with (ROOT / name).open('rb') as src, z.open(info, 'w') as dst:
                while True:
                    chunk = src.read(65536)
                    if not chunk:
                        break
                    dst.write(chunk)
    with destination.open('rb') as f:
        os.fsync(f.fileno())
    original = file_pin(destination)
    with zipfile.ZipFile(destination) as z:
        if z.namelist() != sorted(members) or len(set(z.namelist())) != len(members):
            raise ValueError('Static archive exact unique member set')
        for name, expected in members.items():
            guard()
            h = hashlib.sha256()
            n = 0
            with z.open(name) as stream:
                while True:
                    chunk = stream.read(65536)
                    if not chunk:
                        break
                    h.update(chunk)
                    n += len(chunk)
            if ({'bytes': n, 'sha256': h.hexdigest()} != expected
                    or file_pin(ROOT / name) != expected):
                raise ValueError('Static member full SHA/CRC/EOF and original identity')
    if file_pin(destination) != original:
        raise ValueError('Static archive changed')
    return {'path': str(destination), **original, 'members': len(members),
            'full_member_sha_crc_eof_and_expanded_readback': True}


def main():
    resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
    resource.setrlimit(resource.RLIMIT_CPU,(60,90))
    resource.setrlimit(resource.RLIMIT_FSIZE,(16<<20,16<<20))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    os.umask(0o077)
    ROOT.mkdir(parents=False,exist_ok=False)
    PREP.mkdir(exist_ok=False)
    errors=[];failure=archive=None;passed=False;installed={}
    try:
        raw=sys.stdin.buffer.read((1<<20)+1)
        if len(raw)>1<<20:raise ValueError('Exact bounded source transport')
        write(PREP/'INPUT.transport.original.json',raw)
        envelope=json.loads(raw)
        compressed=base64.b64decode(envelope['compressed_base64'],validate=True)
        if identity(compressed)!=envelope['compressed_identity']:
            raise ValueError('Compressed transport identity')
        dec=zlib.decompressobj();body=dec.decompress(compressed,CAP+1)
        if (len(body)>CAP or not dec.eof or dec.unused_data or dec.unconsumed_tail
                or identity(body)!=envelope['original_identity']):
            raise ValueError('Complete bounded source package')
        package=json.loads(body)
        if (package['schema']!='modal4.prospective-bridge.source-installation.v2'
                or package['remote_root']!=str(ROOT) or package['source_manifest_sha256']!=SOURCE_SHA
                or len(package['files'])!=16):
            raise ValueError('12 frozen members plus MF and3 original handoff documents')
        write(PREP/'PREPARE_SOURCE_ONLY.py',package['preparation_source'].encode())
        save(PREP/'PLAN.json',package['plan'])
        save(PREP/'ENVIRONMENT_BEFORE.json',{'normal_job_id':os.environ.get('HEPTA_RUNTIME_JOB_ID'),
            'argv':sys.argv,'python':sys.executable,'version':sys.version,
            'affinity':sorted(os.sched_getaffinity(0)),'source_only':True,'candidate_imports':0,'scientific_calls':0})
        for name,item in sorted(package['files'].items()):
            guard();safe_name(name)
            data=base64.b64decode(item['data_base64'],validate=True)
            if identity(data)!={k:item[k] for k in ('bytes','sha256')}:
                raise ValueError('Frozen original source bytes')
            installed[name]=write(ROOT/name,data)
        before=manifest(ROOT,'SOURCE_MANIFEST.json',SOURCE_SHA,12)
        expected=set(before)|{'SOURCE_MANIFEST.json','HANDOFF.json','FINAL_STATIC_REPORT.json','FINAL_MINIMAL_V1_TO_V2.patch'}
        if set(installed)!=expected:raise ValueError('Exact installed original member set')
        deps_before=dependencies()
        save(PREP/'SOURCE_BEFORE.json',{'source':before,'dependencies':deps_before,'all_installed_originals':installed})
        pyfiles=sorted(n for n in before if n.endswith('.py'))
        if len(pyfiles)!=7 or {p.relative_to(ROOT).as_posix() for p in (ROOT/'source').rglob('*.py')}!=set(pyfiles):
            raise ValueError('Exactly7 frozen Python source files')
        rows=[]
        for name in pyfiles:
            guard();path=ROOT/name;tree=ast.parse(path.read_bytes().decode(),filename=str(path))
            compile(tree,str(path),'exec',dont_inherit=True)
            rows.append({'name':name,**before[name],'AST':True,'compile_only':True,'import_or_execute':False})
        save(PREP/'AST_COMPILE_ONLY.json',{'count':7,'files':rows,'candidate_imports':0,'candidate_functions_called':0})
        template=json.loads((ROOT/'templates/ROOT_CHECKPOINT_INPUT.template.json').read_bytes())
        publication=json.loads((ROOT/'templates/ROOT_CHECKPOINT_PUBLICATION.template.json').read_bytes())
        if (template['stage_A'] is not None
                or any(v is not None for k,v in template['stage_B'].items() if k not in ('root','normal_originals'))
                or any(v is not None for v in template['stage_B']['normal_originals'].values())
                or publication['source_full_readback_passed'] is not False
                or publication['original_B_normal_and_archives_verified'] is not False
                or publication['reserved_media_embedding_target_access_authorized'] is not False
                or any(publication[k] is not None for k in ('commit','source_manifest_sha256','binding_sha256'))):
            raise ValueError('Actual pins and authorization remain unfilled')
        after=manifest(ROOT,'SOURCE_MANIFEST.json',SOURCE_SHA,12)
        deps_after=dependencies()
        after_installed={n:file_pin(ROOT/n) for n in sorted(installed)}
        unchanged=after==before and deps_after==deps_before and after_installed==installed
        save(PREP/'SOURCE_AFTER.json',{'source':after,'dependencies':deps_after,
            'all_installed_originals':after_installed,'unchanged':unchanged})
        if not unchanged:raise ValueError('Every installed and referenced original remains unchanged')
        save(PREP/'RESULT.json',{'schema':'modal4.prospective-bridge.source-only-preparation.v2','passed':True,
            'source_manifest_sha256':SOURCE_SHA,'source_members':12,'installed_originals':16,'python_AST_compile_only':7,
            'referenced_installed_B2_source_members':80,'referenced_installed_B2_executor_members':6,
            'all_originals_full_readback_equal':True,'dependency_read_only_before_after_equal':True,
            'actual_B_export_pins_unfilled':True,'science_authorization':False,'candidate_imports':0,
            'candidate_functions_called':0,'checkpoint_export':0,'seven_video_access':0,
            'new_target_source_reads':0,'old_source_output_mutations':0,'Git_writes':0})
        passed=True
    except BaseException as exc:
        failure={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
        try:save(PREP/'FAILURE.json',failure)
        except BaseException as e:errors.append({'stage':'failure_retention','type':type(e).__name__,'message':str(e)})
        sys.stderr.write(failure['traceback'])
    usage=resource.getrusage(resource.RUSAGE_SELF)
    try:
        save(PREP/'PROCESS.json',{'passed_before_archive':passed,'error':failure,'errors':errors,
            'installed_prefix':installed,'work_seconds':time.monotonic()-STARTED,
            'user_cpu_seconds':usage.ru_utime,'system_cpu_seconds':usage.ru_stime,'max_rss_kib':usage.ru_maxrss,
            'candidate_imports':0,'scientific_calls':0})
        archive=archive_all()
    except BaseException as exc:
        errors.append({'stage':'archive_finalization','type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()})
        passed=False
    receipt={'schema':'modal4.prospective-bridge.source-only-preparation-receipt.v2',
        'passed':bool(passed and failure is None and not errors),'error':failure,'finalization_errors':errors,
        'archive':archive,'total_seconds':time.monotonic()-STARTED,'source_manifest_sha256':SOURCE_SHA,
        'normal_exit0_complete_durable_separately_required':True,'scientific_calls':0}
    save(ROOT/'source_preparation_v1.RECEIPT.json',receipt)
    print(json.dumps(receipt,sort_keys=True))
    return 0 if receipt['passed'] else 1


if __name__=='__main__':
    sys.exit(main())
