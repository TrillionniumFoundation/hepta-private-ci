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

ROOT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-modal4-prospective-windows-29c21622-20261226-v2')
PREP = ROOT / 'source_preparation_v1'
SOURCE_SHA = 'afc89ebf1ae501a0c40b4511f447f6c080801fa7907629ef1c0c566e2a632003'
STARTED = time.monotonic()
DEADLINE = STARTED + 120
CAP = 32 << 20
sys.dont_write_bytecode = True


def guard():
    if time.monotonic() >= DEADLINE:
        raise TimeoutError('Fixed source-only 120-second work boundary')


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
    # Exact existing environment metadata and five pinned files only. No imports,
    # package discovery, environment modifications, annotations, media, or models.
    projection=json.loads((ROOT/'metadata/CODEC_ENVIRONMENT_PROJECTION.json').read_bytes())
    pins={'original_environment':projection['source'], 'python':projection['python']}
    pins.update({'module:'+name:pin for name,pin in projection['module_files'].items()})
    if len(pins)!=6 or sys.version_info[:2]!=(3,12):
        raise ValueError('Existing Python3.12 and exact six environment originals')
    observed={}
    for name,pin in sorted(pins.items()):
        guard();actual=file_pin(Path(pin['path']))
        if actual!={k:pin[k] for k in ('bytes','sha256')}:
            raise ValueError('Existing codec metadata identity changed: '+name)
        observed[name]={'path':pin['path'],**actual}
    if os.path.realpath(sys.executable)!=projection['resolved_python']:
        raise ValueError('Exact original codec Python path')
    return {'read_only':True,'fixed_files':observed,'candidate_or_av_numpy_imports':0,
            'historical_package_labels':projection['packages'],
            'new_environment_installation_or_full_runtime_admission':False}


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
    resource.setrlimit(resource.RLIMIT_CPU,(90,120))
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
        if (package['schema']!='modal4.prospective-windows.source-installation.v2'
                or package['remote_root']!=str(ROOT) or package['source_manifest_sha256']!=SOURCE_SHA
                or len(package['files'])!=61):
            raise ValueError('25 frozen source members plus exact delivery metadata/templates, total61')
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
        before=manifest(ROOT,'SOURCE_MANIFEST.json',SOURCE_SHA,25)
        delivery=json.loads((ROOT/'DELIVERY_MANIFEST.json').read_bytes())['files']
        expected=set(delivery)|{'DELIVERY_MANIFEST.json','HANDOFF.json'}
        if len(delivery)!=59 or not set(before).issubset(delivery):raise ValueError('Exact frozen delivery set')
        for name,pin in sorted(delivery.items()):
            if installed[name]!=pin:raise ValueError('Delivery original differs: '+name)
        if set(installed)!=expected:raise ValueError('Exact installed original member set')
        deps_before=dependencies()
        save(PREP/'SOURCE_BEFORE.json',{'source':before,'dependencies':deps_before,'all_installed_originals':installed})
        pyfiles=sorted(n for n in before if n.endswith('.py'))
        if len(pyfiles)!=16 or {p.relative_to(ROOT).as_posix() for p in (ROOT/'source').rglob('*.py')}!=set(pyfiles):
            raise ValueError('Exactly16 frozen Python source files')
        rows=[]
        for name in pyfiles:
            guard();path=ROOT/name;tree=ast.parse(path.read_bytes().decode(),filename=str(path))
            compile(tree,str(path),'exec',dont_inherit=True)
            rows.append({'name':name,**before[name],'AST':True,'compile_only':True,'import_or_execute':False})
        save(PREP/'AST_COMPILE_ONLY.json',{'count':16,'files':rows,'candidate_imports':0,'candidate_functions_called':0})
        publication_templates=sorted((ROOT/'templates').glob('ROOT_PUBLICATION_*.template.json'))
        normal_templates=sorted((ROOT/'templates').glob('PENDING_NORMAL_*.json'))
        if len(publication_templates)!=10 or len(normal_templates)!=10:
            raise ValueError('Exactly ten source-only pending phases')
        for path in publication_templates:
            value=json.loads(path.read_bytes())
            if (value['scientific_evaluation_or_training_authorized'] is not False
                    or value['source_full_readback_passed'] is not False
                    or value['actual_checkpoint_export_and_mode_freeze_verified'] is not False
                    or value['commit'] is not None or value['binding_sha256'] is not None
                    or value['source_manifest_sha256']!=SOURCE_SHA):
                raise ValueError('Original pending publication remains unauthorized')
        for path in normal_templates:
            value=json.loads(path.read_bytes());args=value['args']
            if (value['host']!='desktop' or value['executable']!=sys.executable
                    or args[args.index('--published-commit')+1]!='PENDING_ROOT_PUBLICATION'
                    or args[args.index('--binding-sha256')+1]!='PENDING_ACTUAL_BINDING_SHA256'
                    or args[args.index('--publication-sha256')+1]!='PENDING_ACTUAL_PUBLICATION_SHA256'):
                raise ValueError('Pending scientific request unchanged, never executed here')
        after=manifest(ROOT,'SOURCE_MANIFEST.json',SOURCE_SHA,25)
        deps_after=dependencies()
        after_installed={n:file_pin(ROOT/n) for n in sorted(installed)}
        unchanged=after==before and deps_after==deps_before and after_installed==installed
        save(PREP/'SOURCE_AFTER.json',{'source':after,'dependencies':deps_after,
            'all_installed_originals':after_installed,'unchanged':unchanged})
        if not unchanged:raise ValueError('Every installed and referenced original remains unchanged')
        save(PREP/'RESULT.json',{'schema':'modal4.prospective-windows.source-only-preparation.v2','passed':True,
            'source_manifest_sha256':SOURCE_SHA,'source_members':25,'installed_originals':61,'python_AST_compile_only':16,
            'existing_codec_metadata_files':6,'codec_environment_read_only_before_after_equal':True,
            'all_originals_full_readback_equal':True,'actual_scientific_publications_still_unfilled':True,
            'science_authorization':False,'candidate_imports':0,'candidate_functions_called':0,
            'select_HEAD_window_collect_calls':0,'CSV_media_target_encoder_model_native_reads_or_calls':0,
            'old_codec_environment_mutations':0,'old_source_output_mutations':0,'Git_writes':0})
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
    receipt={'schema':'modal4.prospective-windows.source-only-preparation-receipt.v2',
        'passed':bool(passed and failure is None and not errors),'error':failure,'finalization_errors':errors,
        'archive':archive,'total_seconds':time.monotonic()-STARTED,'source_manifest_sha256':SOURCE_SHA,
        'normal_exit0_complete_durable_separately_required':True,'scientific_calls':0}
    save(ROOT/'source_preparation_v1.RECEIPT.json',receipt)
    print(json.dumps(receipt,sort_keys=True))
    return 0 if receipt['passed'] else 1


if __name__=='__main__':
    sys.exit(main())
