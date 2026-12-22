"""One read-only, redacted predicate projection of a fixed configured snapshot."""
import time
T0 = time.monotonic()
import os, sys, resource, signal, stat, hashlib, json, math, re, zlib, datetime
from pathlib import PurePosixPath

EVENT = 'wsp0b80-pocket4-current-catchup-predicates-once-v1'
ENV_PATH = '/home/alex/.config/heptatrader/execution.env'
ENV_SHA = '75380e4d6fc9496b5b8300e96f7f09d50e2baebce03739ec5232151d9db88e5a'
MIXED = 'BTC.USD|BTC|CRYPTO|PAXOS|USD;EUR.USD|EUR|CASH|IDEALPRO|USD'
CAP_PHYSICAL = 16 << 20
CAP_DECODED = 64 << 20
CAP_RECORD = 256 << 10
CAP_RECORDS = 65536
CAP_SELECTED = 8192
CAP_SELECTED_TEXT = 16 << 20
OUTPUT_CAP = 65536
files, held, missing_paths = {}, [], []
emitted_bytes = 0
counts = dict(open_returns=0, physical_bytes=0, decoded_bytes=0, records=0,
              gzip_members=0, selected_events=0, selected_text_bytes=0)
missing_fields, skip_counts = {}, {}
branches = {f'E{i}': {'evaluations': 0, 'violations': 0} for i in range(1, 7)}
out = {'schema':'wsp.pocket4.current-catchup-predicates.v1', 'event': EVENT,
       'historical_exit6_input_identity_proven':False,
       'current_process_environment_reconstructed':False,
       'binding':'current_fixed_configured_source_snapshot',
       'original_Replay_or_Init_calls':0, 'service_or_broker_calls':0,
       'model_calls':0, 'production_writes':0, 'raw_values_exported':False}

class Rejected(Exception):
    def __init__(self, code): self.code = code

def need(ok, code):
    if not ok: raise Rejected(code)

def check_time():
    need(time.monotonic()-T0 < 24 and time.process_time() < 19, 'ACCEPTANCE_RESOURCE_LIMIT')

def meta(s):
    return dict(dev=s.st_dev, ino=s.st_ino, bytes=s.st_size, uid=s.st_uid,
                gid=s.st_gid, mode=stat.S_IMODE(s.st_mode), nlink=s.st_nlink,
                mtime_ns=s.st_mtime_ns, ctime_ns=s.st_ctime_ns)

def fixed_open(path, flags):
    parts = PurePosixPath(path).parts
    need(path.startswith('/home/alex/') and len(parts) <= 24 and
         all(p not in ('.','..','') for p in parts[1:]) and
         str(PurePosixPath(path)) == path, 'FIXED_PATH')
    fd = os.open('/', os.O_PATH|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        for component in parts[1:-1]:
            child = os.open(component, os.O_PATH|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC, dir_fd=fd)
            os.close(fd); fd=child
        return os.open(parts[-1], flags|os.O_NOFOLLOW|os.O_CLOEXEC, dir_fd=fd)
    finally: os.close(fd)

def open_input(role, path, cap, modes, optional=False):
    check_time()
    try: fd=fixed_open(path, os.O_RDONLY|os.O_NONBLOCK|os.O_NOATIME)
    except FileNotFoundError:
        if not optional: raise
        missing_paths.append(path); files[role]={'path':path,'absent':True}; return None
    counts['open_returns'] += 1
    held.append((fd,path,role,None))
    s=os.fstat(fd); m=meta(s); held[-1]=(fd,path,role,m)
    files[role]={'path':path,'before':m,'complete':False}
    need(stat.S_ISREG(s.st_mode) and s.st_uid==1000 and s.st_nlink==1 and
         stat.S_IMODE(s.st_mode) in modes, 'SOURCE_OWNER_MODE')
    need(0 <= s.st_size <= cap, 'SOURCE_EXTENT_LIMIT')
    return fd

def source_chunks(role, fd):
    extent=files[role]['before']['bytes']; offset=0; digest=hashlib.sha256()
    while offset<extent:
        check_time(); raw=os.read(fd,min(8192,extent-offset))
        need(bool(raw),'SOURCE_SHORT_READ'); offset+=len(raw)
        counts['physical_bytes']+=len(raw)
        need(counts['physical_bytes'] <= CAP_PHYSICAL + 40960, 'TOTAL_PHYSICAL_LIMIT')
        digest.update(raw); yield raw
    files[role].update(complete=True,sha256=digest.hexdigest())

def small(role,path,cap,modes,optional=False):
    fd=open_input(role,path,cap,modes,optional)
    return None if fd is None else b''.join(source_chunks(role,fd))

def stable_all():
    for fd,path,role,before in held:
        need(before is not None,'SOURCE_METADATA_INCOMPLETE')
        after=meta(os.fstat(fd)); files[role]['after']=after
        need(after==before,'SOURCE_DESCRIPTOR_CHANGED')
        verify=fixed_open(path,os.O_PATH)
        try: need(meta(os.fstat(verify))==before,'SOURCE_PATH_CHANGED')
        finally: os.close(verify)
    for path in missing_paths:
        try: fd=fixed_open(path,os.O_PATH)
        except FileNotFoundError: continue
        os.close(fd); raise Rejected('OPTIONAL_SOURCE_APPEARED')

def finite_decimal(s):
    need(type(s) is str and len(s)<=128 and
         re.fullmatch(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?',s),
         'NUMERIC_LITERAL_UNSUPPORTED')
    value=float(s)
    need(math.isfinite(value),'NONFINITE_NUMBER')
    # A normal diagnostic subset avoids libc-dependent underflow handling.
    need(value==0.0 or abs(value)>=sys.float_info.min,'SUBNORMAL_INPUT_UNSUPPORTED')
    need(value!=0.0 or not re.search('[1-9]',re.split('[eE]',s)[0]),'DECIMAL_UNDERFLOW')
    return value

def uint(s):
    need(type(s) is str and re.fullmatch('[0-9]{1,20}',s),'UINT_LITERAL')
    n=int(s);need(0<n<(1<<64),'UINT_RANGE');return n

def environment(raw):
    need(hashlib.sha256(raw).hexdigest()==ENV_SHA,'ENV_SOURCE_CHANGED')
    needed={'STATE_DIRECTORY','CREDENTIALS_DIRECTORY','HEPTA_IB_EXECUTION_MODE',
        'HEPTA_IB_PAPER_USER_SCOPE','HEPTA_IB_PAPER_OBSERVATION_ONLY',
        'HEPTA_IB_PAPER_ACCOUNT','HEPTA_IB_PAPER_CLIENT_ID','HEPTA_IB_PAPER_MAX_GROSS_POSITION',
        'HEPTA_IB_EXECUTION_GATEWAY_AGENT_ID','HEPTA_IB_EXECUTION_DOMAIN_ID',
        'HEPTA_IB_PAPER_QUOTE_CONTRACTS','HEPTA_EXECUTION_EXTERNAL_P1_CANARY_LMT_DAY',
        'HEPTA_EXECUTION_EXTERNAL_QUALIFICATION_LMT_DAY'}
    env={}
    for line in raw.decode('utf-8').splitlines():
        line=line.strip()
        if not line or line.startswith('#'):continue
        key,sep,value=line.partition('=')
        need(sep and re.fullmatch('[A-Z_][A-Z0-9_]*',key),'ENV_LITERAL_SYNTAX')
        if key not in needed:continue
        need(key not in env,'ENV_DUPLICATE');value=value.strip()
        if value[:1] in ('"',"'"):
            need(len(value)>=2 and value[-1:]==value[:1],'ENV_LITERAL_QUOTES');value=value[1:-1]
        need(not any(c in value for c in '\\$%\x00\r\n"\''),'ENV_LITERAL_EXPANSION_UNSUPPORTED')
        env[key]=value
    need(env.get('HEPTA_IB_EXECUTION_MODE')=='PAPER' and
         env.get('HEPTA_IB_PAPER_USER_SCOPE')=='1' and
         env.get('HEPTA_IB_PAPER_OBSERVATION_ONLY','0') in ('','0'),'ENV_PROFILE_SCOPE')
    need(not any(k in env for k in needed if k.startswith('HEPTA_EXECUTION_EXTERNAL_')),'EXTERNAL_MODE_UNSUPPORTED')
    account=env.get('HEPTA_IB_PAPER_ACCOUNT','');agent=env.get('HEPTA_IB_EXECUTION_GATEWAY_AGENT_ID','')
    need(bool(account) and bool(agent),'ENV_REQUIRED_IDENTITY_MISSING')
    client=uint(env.get('HEPTA_IB_PAPER_CLIENT_ID',''));need(client<=65535,'CLIENT_RANGE')
    gross=finite_decimal(env.get('HEPTA_IB_PAPER_MAX_GROSS_POSITION',''));need(gross>0,'GROSS_RANGE')
    contracts={}; raw_contracts=env.get('HEPTA_IB_PAPER_QUOTE_CONTRACTS','')
    records=raw_contracts.split(';');need(1<=len(records)<=64,'CONTRACT_COUNT')
    uses_crypto=raw_contracts==MIXED
    for row in records:
        f=row.split('|');need(len(f)==5,'CONTRACT_SHAPE')
        need(all(f) and f[0]==f[1]+'.'+f[4] and f[0] not in contracts,'CONTRACT_IDENTITY')
        need(f[2]=='CASH' or (uses_crypto and f==['BTC.USD','BTC','CRYPTO','PAXOS','USD']),'CONTRACT_TYPE')
        contracts[f[0]]=f
    state=env.get('STATE_DIRECTORY','');credentials=env.get('CREDENTIALS_DIRECTORY','')
    # Values are obtained only from the byte-pinned historical environment file.
