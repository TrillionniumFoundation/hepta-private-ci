"""Fixed original-word admission for the single five-checkpoint postprocessing request."""
import hashlib
import os
from pathlib import Path
import stat

from once_inputs import canonical,identity,need,parse,put,read,STAMP

INPUT_SHA='5407b1f0b333c60cba1c57fc6bbf31594115e9dea2e49006bab4ed25b0344299'
PREPARATION_SHA='6a99deb125eeae693058adacac2caa450bb64c7ff6ece0fc4d2766153168d642'
SCIENCE_SHA='e59ad0d05752501e9519f7cc1b23d8dc2a38e290ae55384a6bc1372bca22100f'
PACK_SHA='6e77ee8af066140b2a2dfb6d9b3183473dbd8c64ca6798ae8dedd1dbfcf6e6f2'
EXTERNAL=('config','build','control_source','control_summary','audit_process','gate_process',
          'audit_stdout','audit_stderr','gate_stdout','gate_stderr')
SPEC_KEYS={'schema','mode','archive','audit_root','audit_terminal','audit_manifest',*EXTERNAL}
STAGES=('initial','supervised_08','supervised_32','joint_01','joint_02')

def stamp(info):
    return [getattr(info,key) for key in STAMP]

def streamed(path,cap):
    path=Path(path).absolute()
    need(path.resolve()==path,'Canonical original path')
    before=path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1
         and 0<=before.st_size<=cap,'Bounded single-link original')
    size=0;digest=hashlib.sha256()
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,'rb') as stream:
        need(stamp(os.fstat(stream.fileno()))==stamp(before),'Original descriptor identity')
        while True:
            word=stream.read(1048576)
            if not word:
                break
            size+=len(word)
            need(size<=cap,'Entire original bound; never truncate')
            digest.update(word)
        need(stamp(os.fstat(stream.fileno()))==stamp(before),'Opened original unchanged')
    need(size==before.st_size and stamp(path.lstat())==stamp(before),'Complete original unchanged')
    return dict(bytes=size,sha256=digest.hexdigest(),stat=stamp(before))

def descriptor(value,cap,path=True):
    need(type(value) is dict and set(value)==({'bytes','sha256','path'} if path else {'bytes','sha256'}),
         'Exact original descriptor schema')
    need(type(value['bytes']) is int and 0<=value['bytes']<=cap
         and type(value['sha256']) is str and len(value['sha256'])==64
         and all(c in '0123456789abcdef' for c in value['sha256']),'Bounded original word identity')
    if path:
        name=value['path']
        need(type(name) is str and Path(name).is_absolute() and str(Path(name))==name
             and Path(name).resolve()==Path(name),'Canonical original copy path')
    return value

def audit_inventory(root):
    root=Path(root).absolute()
    need(root.resolve()==root and stat.S_ISDIR(root.lstat().st_mode),'Canonical complete original audit root')
    files={}
    def onerror(error):
        raise error
    for parent,children,names in os.walk(root,followlinks=False,onerror=onerror):
        parent=Path(parent)
        need(stat.S_ISDIR(parent.lstat().st_mode)
             and all(stat.S_ISDIR((parent/n).lstat().st_mode) for n in children),
             'No original symbolic directory')
        for name in names:
            path=parent/name
            files[path.relative_to(root).as_posix()]=streamed(path,4*1024**2)
            need(len(files)<=51,'Exactly the fixed original51 files')
    need(len(files)==51,'Complete original51-file audit namespace')
    return files

def bind_inputs(spec_path,preparation_path,qualification_root,native_record_path):
    spec_raw,spec_identity=read(spec_path,65536)
    preparation_raw,preparation_identity=read(preparation_path,65536)
    need(spec_identity['sha256']==INPUT_SHA and preparation_identity['sha256']==PREPARATION_SHA,
         'Exact prepared original input specification and original-copy receipt')
    spec,preparation=parse(spec_raw),parse(preparation_raw)
    need(set(spec)==SPEC_KEYS and spec['schema']=='a16-proposal-portfolio-inputs-v1'
         and spec['mode']=='capability-train','Actual fixed capability input contract')
    descriptor(spec['archive'],98041856)
    need({k:spec['archive'][k] for k in ('bytes','sha256')}
         ==dict(bytes=47396463,sha256=SCIENCE_SHA),'Complete frozen original scientific ZIP')
    descriptor(spec['audit_terminal'],4*1024**2,False)
    descriptor(spec['audit_manifest'],1024**2,False)
    paths={str(Path(spec_path).absolute()):65536,str(Path(preparation_path).absolute()):65536}
    for name in EXTERNAL:
        cap=1024**2 if name.endswith(('stdout','stderr')) else 262144
        descriptor(spec[name],cap)
        paths[spec[name]['path']]=cap
    paths[spec['archive']['path']]=98041856
    audit_root=Path(spec['audit_root'])
    audit=audit_inventory(audit_root)

    expected={k[len('independent_proposal_audit_first/'):]:v
              for k,v in preparation['original_copied_members'].items()
              if k.startswith('independent_proposal_audit_first/')}
    need(set(audit)==set(expected) and all({k:row[k] for k in ('bytes','sha256')}==expected[n]
         for n,row in audit.items()),'Every original audit word equals the fixed raw original copy')
    for name in audit:
        paths[str(audit_root/name)]=4*1024**2
    for name,key in (('TERMINAL.private.json','audit_terminal'),('OUTPUT_MANIFEST.json','audit_manifest')):
        need({k:audit[name][k] for k in ('bytes','sha256')}==spec[key],'Exact original audit completion identities')
    qualification=bind_qualification(Path(qualification_root),Path(native_record_path),paths)
    before={name:streamed(Path(name),cap) for name,cap in paths.items()}
    for name in EXTERNAL+('archive',):
        need({k:before[spec[name]['path']][k] for k in ('bytes','sha256')}
             =={k:spec[name][k] for k in ('bytes','sha256')},'Entire external original identity')
    return dict(spec=spec,spec_raw=spec_raw,preparation_raw=preparation_raw,paths=paths,
        before=before,audit_root=audit_root,audit_before=audit,qualification=qualification,
        qualification_root=Path(qualification_root),qualification_native_path=Path(native_record_path))

def recheck_inputs(binding,output):
    after={};errors=[]
    for name,cap in binding['paths'].items():
        try:
            after[name]=streamed(Path(name),cap)
            need(after[name]==binding['before'][name],'Every original word and observation unchanged')
        except BaseException as error:
            errors.append(error)
    try:
        current=audit_inventory(binding['audit_root'])
        need(current==binding['audit_before'],'Whole original audit namespace and words unchanged')
    except BaseException as error:
        errors.append(error)
    try:
        current_qualification=bind_qualification(binding['qualification_root'],binding['qualification_native_path'],{})
        need(current_qualification==binding['qualification'],'Original qualification completion still valid')
    except BaseException as error:
        errors.append(error)
    try:
        put(output,'ORIGINAL_INPUT_IDENTITIES_AFTER.json',canonical(after))
    except BaseException as error:
        errors.append(error)
    if errors:
        raise BaseExceptionGroup('All original input postcheck failures',errors)
    return dict(passed=True,files=len(after),complete_original_audit_files=51,
        original_model_or_bank_replayed=False)

def bind_qualification(root,native_path,paths):
    root=root.absolute();native_path=native_path.absolute()
    need(root.resolve()==root and root.is_dir(),'Canonical retained first qualification directory')
    need(not any((root/name).exists() or (root/name).is_symlink()
                 for name in ('FINALIZATION_FAILURE.private.json','HOLD_RUNTIME.private.json')),
         'No failed or unresolved qualification finalization')
    terminal_path=root/'CONTROL_TERMINAL.json'
    archive_path=root/'QUALIFICATION_ORIGINALS.private.zip'
    terminal_raw,terminal_identity=read(terminal_path,4096)
    native_raw,native_identity=read(native_path,4096)
    need(terminal_identity['sha256']=='bc05bd4b781d554d2d86cf4d30ec5cc5579c5b63a0bd1dcc8c9d35133683959d'
         and native_identity['sha256']=='d265e0b3329b7acc66ff3fe5711a7cf92ae564dee4044cfd18d75faf5ef32310',
         'Exact first qualification completion and original native status')
    terminal,native=parse(terminal_raw),parse(native_raw)
    need(terminal['schema']=='a16-qualification-once-control-terminal-v3'
         and terminal['passed'] is True and terminal['finalization_complete'] is True
         and terminal['hold_runtime'] is False and terminal['process_absence_established'] is True
         and terminal['candidate_manifest_sha256']=='bb557c6ff97394998647c44324e3f22f744a858cfcba8a8869d33d46ba778b6a'
         and terminal['control_manifest_sha256']=='dbe3064ca3b286bff58b7aef8e334359b7d80e4ca2dfea0918296b076ae3aa49'
         and type(terminal['child_real_exit_code']) is int and terminal['child_real_exit_code']==0
         and terminal['original_source_qualification_cases']==18,'First complete frozen qualification')
    archive=streamed(archive_path,5*1024**2)
    expected=dict(bytes=4304197,sha256='cb7970ab2c552bea5ccae9a0a242064e2e5a9a0122ab9f8d37baa36eb06489d5')
    need({k:archive[k] for k in ('bytes','sha256')}==expected
         and terminal['archive']['archive']==dict(name=archive_path.name,**expected),
         'Complete retained qualification archive; identity only, no qualification replay')
    need(native['job_id']=='1a2a43d3599-d253-14ff9'
         and native['state']=='succeeded' and type(native['exit_code']) is int and native['exit_code']==0
         and native['timed_out'] is False and native['automatic_retry'] is False
         and native['output_complete'] is True and native['output_durable'] is True
         and native['terminal_publication_confirmed'] is True
         and native['log_truncated']==dict(stdout=False,stderr=False)
         and native['log_synced']==dict(stdout=True,stderr=True)
         and native['log_bytes']==dict(stdout=dict(seen=1271,stored=1271),stderr=dict(seen=0,stored=0)),
         'Actual first native exit and complete durable logs, not a synthetic process flag')
    paths[str(terminal_path)]=4096;paths[str(native_path)]=4096;paths[str(archive_path)]=5*1024**2
    return dict(terminal=identity(terminal_raw),native_status=identity(native_raw),archive=expected,
                qualification_reexecuted=False,prior_array_math_recomputed_by_this_control=False)
