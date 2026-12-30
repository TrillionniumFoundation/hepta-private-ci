"""Create-only copying for the approved historical artifact task; no native calls."""
import base64
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

BASE = Path('/home/qian/hepta-hia-release-e8e4620c-270d-r3')
WORKSPACE = BASE/'binary-readiness-v1/ordinary-stdio/workspace'
CONFIG = BASE/'binary-readiness-v1/ordinary-stdio/runtime.json'
BINARY = BASE/'bin/hepta-runtime'
TASK = WORKSPACE/'c072-controlled-fresh-recovery-20261230-v1'
PRIOR = WORKSPACE/'c072-conditional-native-restore-20261230-v2'
PROTOCOL_SHA = 'acfd57183349dfa23a0ac24eb86a9bcf3071ff7fe75dd3ad1787b1136ef8e316'
PUBLIC_FILES = {'PROTOCOL.json','PROTOCOL_ZH.md','SOURCE_MANIFEST.public.json',
    'INDEPENDENT_SOURCE_REVIEW_ZH.md','ROOT_SOURCE_REVIEW_ZH.md',
    'run_recovery.py','recovery_support.py','recovery_bindings.py',
    'recovery_transport.py','recovery_phases.py'}
INPUT_ORIGINS = {'SOURCE_ADAPTER.safetensors':PRIOR/'inputs/SOURCE_ADAPTER.safetensors',
    'PATCH_TEMPLATE.private.json':PRIOR/'inputs/PATCH_TEMPLATE.private.json',
    'NATIVE_CAPABILITIES.json':PRIOR/'inputs/NATIVE_CAPABILITIES.json',
    'PRIOR_V2_PROTOCOL.json':PRIOR/'PROTOCOL.json',
    'PRIOR_V2_RESULT.json':PRIOR/'output/RESULT.public.json'}


def need(value, code):
    if not value:
        raise RuntimeError(code)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def pairs(items):
    result = {}
    for key, value in items:
        need(key not in result, 'DUPLICATE_KEY')
        result[key] = value
    return result


def read(path, cap, private=True):
    need(path.resolve(strict=True) == path, 'CANONICAL_OLD_PATH')
    fd = os.open(path, os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,'rb') as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
             before.st_uid == os.geteuid() and before.st_size <= cap, 'BOUNDED_OWNED_FILE')
        if private:
            need(stat.S_IMODE(before.st_mode) == 0o600, 'PRIVATE_OLD_FILE')
        raw = stream.read(cap+1)
        after = os.fstat(stream.fileno())
    signature = lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    need(signature(before) == signature(after) and len(raw) == before.st_size, 'STABLE_OLD_BYTES')
    return raw, {'bytes':len(raw),'sha256':digest(raw),'device':before.st_dev,
        'inode':before.st_ino,'mtime_ns':before.st_mtime_ns,'ctime_ns':before.st_ctime_ns,
        'uid':before.st_uid,'mode':stat.S_IMODE(before.st_mode)}


def sync_dir(path):
    fd = os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def create(path, raw):
    fd = os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    sync_dir(path.parent)
    actual, rec = read(path,262144)
    need(actual == raw, 'COPIED_BYTES_EXACT')
    return rec


def main():
    need(sys.flags.isolated and sys.flags.no_site and sys.platform=='linux','ISOLATED_LINUX_ONLY')
    os.umask(0o077)
    raw = sys.stdin.buffer.read(262145)
    need(len(raw)<=262144, 'PACKET_BOUND')
    packet=json.loads(raw,object_pairs_hook=pairs)
    need(set(packet)=={'files','protocol_sha256'} and packet['protocol_sha256']==PROTOCOL_SHA and
         set(packet['files'])==PUBLIC_FILES, 'EXACT_FROZEN_PACKET')
    public={name:base64.b64decode(value,validate=True) for name,value in packet['files'].items()}
    need(all(0<len(x)<=65536 for x in public.values()),'SMALL_PUBLIC_SOURCES')
    need(digest(public['PROTOCOL.json'])==PROTOCOL_SHA, 'FROZEN_PROTOCOL')
    protocol=json.loads(public['PROTOCOL.json'],object_pairs_hook=pairs)
    need(protocol['task_path']==str(TASK) and set(protocol['input_files'])==set(INPUT_ORIGINS),
         'EXACT_TASK_AND_INPUTS')
    for name, expected in protocol['source_files_sha256'].items():
        need(digest(public[name])==expected, 'FROZEN_SOURCE')
    manifest=json.loads(public['SOURCE_MANIFEST.public.json'])
    for item in manifest['files']:
        need(len(public[item['filename']])==item['bytes'] and
             digest(public[item['filename']])==item['sha256'], 'SOURCE_MANIFEST')
    need(not TASK.exists() and not TASK.is_symlink(), 'CREATE_ONLY_NEW_TASK')
    need(WORKSPACE.resolve(strict=True)==WORKSPACE and WORKSPACE.is_dir(), 'EXISTING_WORKSPACE')
    before={}
    for name,path,cap,private in [('binary',BINARY,67108864,False),('config',CONFIG,4096,True)]:
        content,before[name]=read(path,cap,private)
        expected=protocol['runtime_binary_sha256'] if name=='binary' else protocol['unchanged_config_sha256']
        need(digest(content)==expected,'ORIGINAL_BINARY_CONFIG')
    for proc in Path('/proc').iterdir():
        if not proc.name.isdigit():
            continue
        try:
            if proc.stat().st_uid==os.geteuid():
                need(str(CONFIG).encode() not in (proc/'cmdline').read_bytes().split(b'\0'),
                     'EXISTING_SAME_CONFIG_OWNER')
        except (FileNotFoundError,ProcessLookupError):
            pass
    private_inputs={}
    for name,path in INPUT_ORIGINS.items():
        content,before['input/'+name]=read(path,262144)
        spec=protocol['input_files'][name]
        need(len(content)==spec['bytes'] and digest(content)==spec['sha256'],'ORIGINAL_INPUT_PIN')
        private_inputs[name]=content
    need(sum(map(len,private_inputs.values()))==120642,'EXACT_SMALL_INPUT_TOTAL')
    TASK.mkdir(mode=0o700,exist_ok=False)
    sync_dir(WORKSPACE)
    (TASK/'inputs').mkdir(mode=0o700,exist_ok=False)
    sync_dir(TASK)
    copied={name:create(TASK/name,value) for name,value in public.items()}
    copied.update({'inputs/'+name:create(TASK/'inputs'/name,value) for name,value in private_inputs.items()})
    for name,path,cap,private in [('binary',BINARY,67108864,False),('config',CONFIG,4096,True)]:
        need(read(path,cap,private)[1]==before[name],'OLD_BINARY_CONFIG_UNCHANGED')
    for name,path in INPUT_ORIGINS.items():
        need(read(path,262144)[1]==before['input/'+name],'OLD_INPUT_UNCHANGED')
    need(not (TASK/'output').exists(),'QUALIFICATION_NOT_EXECUTED')
    print(json.dumps({'schema':'hepta.controlled-fresh-recovery.stage.v1','status':'STAGED_CREATE_ONLY',
        'protocol_sha256':PROTOCOL_SHA,'packet_sha256':digest(raw),'files':copied,
        'original_sources_unchanged':True,'native_calls':0,'HIA_calls':0,'model_calls':0,
        'quality_status':None,'coordinator_executed':False},sort_keys=True),flush=True)


if __name__=='__main__':
    main()
