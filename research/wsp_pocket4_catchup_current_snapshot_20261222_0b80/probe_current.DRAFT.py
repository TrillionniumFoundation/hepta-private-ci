"""One read-only, redacted predicate projection of a fixed configured snapshot."""
import time
T0 = time.monotonic()
import os, sys, resource, signal, stat, hashlib, json, math, re, zlib, datetime
from pathlib import PurePosixPath

EVENT = 'wsp0b80-pocket4-current-catchup-predicates-once-v2'
ENV_PATH = '/home/alex/.config/heptatrader/execution.env'
ENV_SHA = '75380e4d6fc9496b5b8300e96f7f09d50e2baebce03739ec5232151d9db88e5a'
MIXED = 'BTC.USD|BTC|CRYPTO|PAXOS|USD;EUR.USD|EUR|CASH|IDEALPRO|USD'
CAP_PHYSICAL = 64 << 20
CAP_DECODED = 64 << 20
CAP_RECORD = 256 << 10
CAP_RECORDS = 65536
CAP_SELECTED = 8192
CAP_SELECTED_TEXT = 16 << 20
OUTPUT_CAP = 65536
# Fixed identities observed by the retained v1 event; no new payload read.
PRIOR_FILES = {'baseline': {'path': '/home/alex/.config/heptatrader/credentials/hepta-fx-cash-baseline', 'before': {'bytes': 119, 'ctime_ns': 1791348706506291764, 'dev': 66306, 'gid': 1000, 'ino': 31592710, 'mode': 256, 'mtime_ns': 1791348706506291764, 'nlink': 1, 'uid': 1000}, 'sha256': 'ab063e6158c1a81f6399aa0ad39c6b0e6dda2e2e39e40966a30b5699936603d1'}, 'checkpoint': {'path': '/home/alex/.local/state/heptatrader/execution/ib-fx-cash-restart-attestation', 'before': {'bytes': 192, 'ctime_ns': 1793743883319075948, 'dev': 66306, 'gid': 1000, 'ino': 33431730, 'mode': 384, 'mtime_ns': 1793743883318075914, 'nlink': 1, 'uid': 1000}, 'sha256': 'd8cd76d6474bd318bbc30b7be80399fbb017f58cd8ec755bb9f942b17e57b447'}, 'environment': {'path': '/home/alex/.config/heptatrader/execution.env', 'before': {'bytes': 1162, 'ctime_ns': 1791963854664751265, 'dev': 66306, 'gid': 1000, 'ino': 31611169, 'mode': 384, 'mtime_ns': 1791963854663751221, 'nlink': 1, 'uid': 1000}, 'sha256': '75380e4d6fc9496b5b8300e96f7f09d50e2baebce03739ec5232151d9db88e5a'}, 'journal': {'path': '/home/alex/.local/state/heptatrader/execution/oms-journal.jsonl', 'before': {'bytes': 53092563, 'ctime_ns': 1797966139097532185, 'dev': 66306, 'gid': 1000, 'ino': 33452815, 'mode': 384, 'mtime_ns': 1793768427661573587, 'nlink': 1, 'uid': 1000}}}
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
       'model_calls':0, 'production_writes':0, 'raw_values_exported':False,
       'predecessor_job_id':'1a29f22796c-d253-c33d',
       'prior_identity_rule':'fixed_paths; current_full_stat_stability; three_known_hashes; journal_exact_size; old_stat_comparison_only',
       'journal_current_sha_not_historical_binding':True}

class Rejected(Exception):
    def __init__(self, code): self.code = code

def need(ok, code):
    if not ok: raise Rejected(code)

def check_time():
    need(time.monotonic()-T0 < 180 and time.process_time() < 39, 'ACCEPTANCE_RESOURCE_LIMIT')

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
        if role in PRIOR_FILES: raise Rejected('PRIOR_SNAPSHOT_FILE_MISSING')
        if not optional: raise
        missing_paths.append(path); files[role]={'path':path,'absent':True}; return None
    counts['open_returns'] += 1
    held.append((fd,path,role,None))
    s=os.fstat(fd); m=meta(s); held[-1]=(fd,path,role,m)
    files[role]={'path':path,'before':m,'complete':False}
    need(stat.S_ISREG(s.st_mode) and s.st_uid==1000 and s.st_nlink==1 and
         stat.S_IMODE(s.st_mode) in modes, 'SOURCE_OWNER_MODE')
    need(0 <= s.st_size <= cap, 'SOURCE_EXTENT_LIMIT')
    prior=PRIOR_FILES.get(role)
    need(prior is not None and path==prior['path'], 'PRIOR_PATH_CHANGED')
    files[role]['prior_stat_matches']={k:m[k]==v for k,v in prior['before'].items()}
    files[role]['old_stat_comparison_is_admission_gate']=False
    if role=='journal':
        need(s.st_size==prior['before']['bytes'], 'JOURNAL_KNOWN_EXTENT_CHANGED')
    return fd

def source_chunks(role, fd):
    extent=files[role]['before']['bytes']; offset=0; digest=hashlib.sha256()
    while offset<extent:
        check_time(); raw=os.read(fd,min(8192,extent-offset))
        need(bool(raw),'SOURCE_SHORT_READ'); offset+=len(raw)
        counts['physical_bytes']+=len(raw)
        need(counts['physical_bytes'] <= CAP_PHYSICAL + 40960, 'TOTAL_PHYSICAL_LIMIT')
        digest.update(raw); yield raw
    actual_sha=digest.hexdigest()
    files[role].update(complete=True,sha256=actual_sha)
    prior_sha=PRIOR_FILES[role].get('sha256')
    need(prior_sha is None or actual_sha==prior_sha, 'PRIOR_SNAPSHOT_BYTES_CHANGED')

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
    # Do not invent a narrower deployment path that was never observed.
    need(state.startswith('/home/alex/') and credentials.startswith('/home/alex/'), 'SOURCE_ROOT_SCOPE')
    out['configuration_predicates']={'pinned_env_sha_matches':True,'user_scope':True,
        'observation_only':False,'uses_separate_crypto':uses_crypto,
        'domain_defaulted':not env.get('HEPTA_IB_EXECUTION_DOMAIN_ID'),
        'contract_count':len(contracts),'cash_contract_count':sum(v[2]=='CASH' for v in contracts.values())}
    return dict(account=account,tool='agent.tool:'+agent,broker='agent:'+agent,
                domain=env.get('HEPTA_IB_EXECUTION_DOMAIN_ID') or 'PAPER',
                client=client,gross=gross,contracts=contracts,crypto=uses_crypto,
                state=state,credentials=credentials)

def sha_text(s):return 'sha256:'+hashlib.sha256(s.encode('utf-8')).hexdigest()

def valid_baselines(rows,c):
    cash={k:v for k,v in c['contracts'].items() if v[2]=='CASH'}
    checks={'record_count':len(rows)==len(cash),'cash_coverage':all(k in rows for k in cash),
            'account':True,'instrument':True,'currency':True,'finite':True,'time':True,
            'proof_format':True,'cash_identity':True}
    for key,contract in cash.items():
        if key not in rows:continue
        r=rows[key];checks['account'] &= r['account']==c['account'];checks['instrument'] &= r['instrument']==key
        checks['currency'] &= r['currency']==contract[1]
        checks['finite'] &= all(math.isfinite(r[x]) for x in ('baseline','observed','delta')) and math.isfinite(r['baseline']+r['delta'])
        checks['time'] &= r['time']>0;checks['proof_format'] &= bool(re.fullmatch('sha256:[0-9a-fA-F]{64}',r['proof']))
        checks['cash_identity'] &= abs((r['baseline']+r['delta'])-r['observed'])<=1e-6
    return checks

def load_baselines(c):
    raw=small('baseline',c['credentials']+'/hepta-fx-cash-baseline',16384,{0o400})
    lines=raw.decode('utf-8').split('\n');need(lines[0]=='HFX1','BASELINE_HEADER');rows={}
    for line in lines[1:]:
        if not line:continue
        f=line.split('|');need(len(f)==8,'BASELINE_FIELDS')
        need(sha_text(line.rsplit('|',1)[0])==f[7],'BASELINE_DIGEST')
        need(f[1] and f[1] not in rows,'BASELINE_DUPLICATE')
        rows[f[1]]=dict(account=f[0],instrument=f[1],currency=f[2],baseline=finite_decimal(f[3]),
                       observed=finite_decimal(f[4]),delta=finite_decimal(f[5]),time=uint(f[6]),proof=f[7])
    out['initial_baseline_predicates']=valid_baselines(rows,c)
    need(rows and all(out['initial_baseline_predicates'].values()),'BASELINE_INVALID')
    raw=small('checkpoint',c['state']+'/ib-fx-cash-restart-attestation',16384,{0o600},True)
    if raw is None:return rows
    lines=raw.decode('utf-8').split('\n');need(lines[0]=='HFXR1','CHECKPOINT_HEADER');advanced={}
    for line in lines[1:]:
        if not line:continue
        f=line.split('|');need(len(f)==9,'CHECKPOINT_FIELDS')
        need(sha_text(line.rsplit('|',1)[0])==f[8],'CHECKPOINT_DIGEST')
        old=rows.get(f[1]);need(old is not None and f[1] not in advanced,'CHECKPOINT_COVERAGE')
        need(f[:3]==[old['account'],old['instrument'],old['currency']],'CHECKPOINT_IDENTITY')
        baseline,observed,delta=map(finite_decimal,f[3:6]);at=uint(f[6])
        need(at>=old['time'] and f[7]==old['proof'] and abs(baseline-old['baseline'])<=1e-6 and
             math.isfinite(baseline+delta) and abs((baseline+delta)-observed)<=1e-6,'CHECKPOINT_ANCHOR')
        advanced[f[1]]={**old,'observed':observed,'delta':delta,'time':at}
    need(set(advanced)==set(rows),'CHECKPOINT_FULL_AXIS')
    return advanced

class Number(str): pass

def number_token(s):
    need(len(s)<=128,'JSON_NUMBER_TOKEN_LIMIT');return Number(s)

def unique_pairs(pairs):
    obj={}
    for key,value in pairs:
        need(key not in obj,'DUPLICATE_JSON_KEY');obj[key]=value
    return obj

STRINGS=('event req_id client_req_id trace_id event_id risk_code venue strategy account execution_domain '
    'request_hash venue_correlation_id broker_callback_type broker_service_epoch broker_message '
    'broker_advanced_order_reject_json broker_why_held broker_execution_id instrument side status reason source').split()
INTS={'schema_version':(1,32,True),'ts_ms':(0,64,True),'order_id':(-1,64,True),
      'broker_connection_epoch':(0,64,False),'broker_client_id':(-1,32,True),
      'broker_request_id':(0,64,True),'broker_error_code':(0,32,True)}
DOUBLES=('qty price broker_remaining_quantity broker_market_cap_price').split()
ECON=('version valid kind contract_identity contract_id permanent_order_id shares execution_price '
      'cumulative_quantity cumulative_average price_revision_pending commission commission_currency '
      'realized_pnl realized_pnl_known').split()
KEEP=set(('event ts_ms order_id source trace_id req_id account execution_domain strategy instrument side '
    'venue_correlation_id qty price broker_service_epoch broker_connection_epoch broker_client_id '
    'broker_execution_id broker_callback_type broker_remaining_quantity status').split())

def read_int(obj,key,default,bits=64,signed=True):
    if key not in obj:return default
    s=obj[key];need(type(s) is Number and re.fullmatch('-?[0-9]+',s),'JSON_INTEGER_TYPE')
    need(signed or not s.startswith('-'),'JSON_UNSIGNED_NEGATIVE')
    value=int(s);need(-(1<<(bits-1))<=value<(1<<(bits-1)) if signed else 0<=value<(1<<bits),'JSON_INTEGER_RANGE')
    return value

def read_string(obj,key,default=''):
    value=obj.get(key,default);need(type(value) is str,'JSON_STRING_TYPE');return value

def read_double(obj,key):
    if key not in obj:return 0.0
    need(type(obj[key]) is Number,'JSON_DOUBLE_TYPE');return finite_decimal(str(obj[key]))

def valid_tree(value,depth=0):
    need(depth<64,'JSON_DEPTH')
    if isinstance(value,str):value.encode('utf-8')
    elif type(value) is dict:
        for k,v in value.items(): k.encode('utf-8');valid_tree(v,depth+1)
    elif type(value) is list:
        for v in value:valid_tree(v,depth+1)

def decode_event(raw):
    obj=json.loads(raw.decode('utf-8'),object_pairs_hook=unique_pairs,
        parse_int=number_token,parse_float=number_token,
        parse_constant=lambda _:need(False,'JSON_NONFINITE_CONSTANT'))
    need(type(obj) is dict,'JSON_OBJECT');valid_tree(obj)
    e={k:read_string(obj,k) for k in STRINGS}
    e.update({k:read_int(obj,k,*spec) for k,spec in INTS.items()})
    e.update({k:read_double(obj,k) for k in DOUBLES})
    need(1<=e['schema_version']<=4 and e['broker_client_id']>=-1 and e['event'],'EVENT_SCHEMA')
    has_econ=any(k.startswith('broker_econ_') for k in obj)
    if has_econ:
        expected={'broker_econ_'+k for k in ECON}
        need({k for k in obj if k.startswith('broker_econ_')}==expected,'ECONOMICS_FIELD_SET')
        z={k:read_int(obj,'broker_econ_'+k,0,64 if k in ('contract_id','permanent_order_id') else 32)
           for k in ('version','valid','contract_id','permanent_order_id','price_revision_pending','realized_pnl_known')}
        z.update({k:read_string(obj,'broker_econ_'+k) for k in ('kind','contract_identity','commission_currency')})
        z.update({k:read_double(obj,'broker_econ_'+k) for k in
                  ('shares','execution_price','cumulative_quantity','cumulative_average','commission','realized_pnl')})
        need(z['version']==1 and z['kind'] in ('EXECUTION','COMMISSION') and
             all(z[k] in (0,1) for k in ('valid','price_revision_pending','realized_pnl_known')) and
             z['contract_id']>=0 and z['permanent_order_id']>=0,'ECONOMICS_SHAPE')
        if z['kind']=='EXECUTION':
            need(e['event']=='broker_execution' and z['commission']==0 and not z['commission_currency'] and
                 z['realized_pnl']==0 and not z['realized_pnl_known'],'EXECUTION_ECONOMICS_SHAPE')
            if z['valid']:
                need(z['contract_identity'] and z['contract_id']>0 and 0<z['shares']<1e100 and
                     0<z['execution_price']<1e100 and z['shares']<=z['cumulative_quantity']<1e100 and
                     0<z['cumulative_average']<1e100,'EXECUTION_ECONOMICS_VALUE')
        else:
            need(e['event']=='broker_commission' and not z['contract_identity'] and
                 all(z[k]==0 for k in ('contract_id','permanent_order_id','shares','execution_price',
                     'cumulative_quantity','cumulative_average','price_revision_pending')) and
                 (z['realized_pnl_known'] or z['realized_pnl']==0),'COMMISSION_ECONOMICS_SHAPE')
            if z['valid']:
                need(abs(z['commission'])<=1000000 and re.fullmatch('[A-Z]{3}',z['commission_currency']),
                     'COMMISSION_ECONOMICS_VALUE')
    if e['event']=='broker_commission':
        need(has_econ and e['order_id']==-1 and e['broker_client_id']==-1 and e['source']=='ib-api-callback' and
             all(not e[k] for k in ('req_id','client_req_id','account','trace_id','instrument','venue_correlation_id')),
             'COMMISSION_ROUTE')
    if not e['req_id']:e['req_id']=e['client_req_id']
    if not e['client_req_id']:e['client_req_id']=e['req_id']
    e['_missing']=[k for k in KEEP if k not in obj]
    return {k:v for k,v in e.items() if k in KEEP or k=='_missing'}

def journal_events(c,baselines):
    fd=open_input('journal',c['state']+'/oms-journal.jsonl',CAP_PHYSICAL,{0o600})
    selected=[];pending=b'';checkpoint=max(r['time'] for r in baselines.values())
    def consume(raw):
        nonlocal pending
        counts['decoded_bytes']+=len(raw);need(counts['decoded_bytes']<=CAP_DECODED,'DECODED_LIMIT')
        parts=raw.split(b'\n')
        for part in parts[:-1]:
            need(len(pending)+len(part)<=CAP_RECORD,'RECORD_BYTES_LIMIT');line=pending+part;pending=b''
            counts['records']+=1;need(counts['records']<=CAP_RECORDS and line,'RECORD_COUNT_OR_EMPTY')
            e=decode_event(line)
            if e['ts_ms']<=0 or e['ts_ms']<=checkpoint:continue
            if e['source'] not in (c['tool'],c['broker']):continue
            contract=c['contracts'].get(e['instrument'])
            if c['crypto'] and contract==['BTC.USD','BTC','CRYPTO','PAXOS','USD']:continue
            if e['event'] not in ('place_sent','flatten_sent','broker_order_accepted','broker_execution','broker_order_status'):continue
            counts['selected_events']+=1;need(counts['selected_events']<=CAP_SELECTED,'SELECTED_EVENT_LIMIT')
            counts['selected_text_bytes']+=sum(len(v.encode('utf-8')) for v in e.values() if type(v) is str)
            need(counts['selected_text_bytes']<=CAP_SELECTED_TEXT,'SELECTED_TEXT_LIMIT')
            for key in e.pop('_missing'):missing_fields[key]=missing_fields.get(key,0)+1
            selected.append(e)
        need(len(pending)+len(parts[-1])<=CAP_RECORD,'RECORD_BYTES_LIMIT');pending+=parts[-1]
    stream=source_chunks('journal',fd); first=next(stream,b'')
    compressed=first.startswith(b'\x1f\x8b');out['journal_gzip']=compressed
    decoder=None
    def decode_chunk(chunk):
        nonlocal decoder
        if not compressed:consume(chunk);return
        data=chunk
        drain = bool(data)
        while drain:
            check_time()
            if decoder is None:decoder=zlib.decompressobj(31)
            output=decoder.decompress(data,8192)
            consume(output)
            if decoder.eof:
                counts['gzip_members']+=1;need(counts['gzip_members']<=CAP_RECORDS,'GZIP_MEMBER_LIMIT')
                data=decoder.unused_data;decoder=None;drain=bool(data)
            else:
                remaining=decoder.unconsumed_tail
                if not data and not output:
                    # The next physical chunk may contain the remaining trailer.
                    drain=False;break
                need(output or len(remaining)<len(data),'GZIP_NO_PROGRESS')
                data=remaining;drain=bool(data) or len(output)==8192
    decode_chunk(first)
    for chunk in stream:decode_chunk(chunk)
    need(not compressed or decoder is None,'GZIP_INCOMPLETE')
    need(not pending,'JOURNAL_TORN_LAST_RECORD')
    return selected

def predicate(code,failed):
    branches[code]['evaluations']+=1
    if failed:branches[code]['violations']+=1
    return failed

def side(s):return {'BOT':'BUY','SLD':'SELL'}.get(s,s)

def bump(code):skip_counts[code]=skip_counts.get(code,0)+1

def classify(events,c,baselines):
    submitted={};acceptances=[];executions=[];statuses=[]
    for e in events:
        check_time();kind=e['event']
        if kind in ('place_sent','flatten_sent'):
            if e['source']!=c['tool'] or e['order_id']<0 or not e['trace_id'] or e['account']!=c['account'] or \
               e['execution_domain']!=c['domain'] or e['strategy']!='agent-native' or not e['instrument'] or \
               not e['venue_correlation_id'] or e['qty']<=0:
                return 'SUBMISSION_INVALID'
            old=submitted.get(e['order_id'])
            if old is not None and any(old[k]!=e[k] for k in ('venue_correlation_id','ts_ms','req_id')):
                return 'SUBMISSION_INVALID'
            submitted[e['order_id']]={**e,'accepted':False}
        elif kind=='broker_order_accepted' and e['source']==c['broker']:acceptances.append(e)
        elif kind=='broker_execution' and e['source']==c['broker']:executions.append(e)
        elif kind=='broker_order_status' and e['source']==c['broker']:statuses.append(e)
    counts.update(submission_orders=len(submitted),acceptance_records=len(acceptances),
                  execution_records=len(executions),status_records=len(statuses))
    for e in acceptances:
        s=submitted.get(e['order_id'])
        if s is None:bump('ACCEPTANCE_NO_SUBMISSION');continue
        if (e['req_id'] and s['req_id'] and e['req_id']!=s['req_id']) or \
           (e['venue_correlation_id'] and e['venue_correlation_id']!=s['venue_correlation_id']) or \
           any(e[k]!=s[k] for k in ('trace_id','execution_domain','instrument','side','qty')) or \
           e['account']!=c['account'] or e['strategy']!='agent-native' or not e['broker_service_epoch'] or \
           e['broker_connection_epoch']==0 or e['ts_ms']>s['ts_ms'] or s['ts_ms']-e['ts_ms']>5000:
            return 'ACCEPTANCE_INVALID'
        if s['accepted'] and any(s[k]!=e[k] for k in ('broker_service_epoch','broker_connection_epoch')):
            return 'ACCEPTANCE_INVALID'
        s.update(accepted=True,acceptance_command=e['req_id'],broker_client_id=e['broker_client_id'],
                 broker_service_epoch=e['broker_service_epoch'],broker_connection_epoch=e['broker_connection_epoch'])
    advanced={k:dict(v) for k,v in baselines.items()};ids=set();completed=set();economic=set()
    counts['accepted_orders']=sum(s['accepted'] for s in submitted.values())
    for e in executions:
        check_time();s=submitted.get(e['order_id'])
        if s is None or not s['accepted']:bump('EXECUTION_NO_ACCEPTED_SUBMISSION');continue
        failures=[]
        for k in ('broker_service_epoch','broker_connection_epoch','trace_id','execution_domain','instrument'):
            if e[k]!=s[k]:failures.append('EXECUTION_'+k.upper()+'_MISMATCH')
        if e['account']!=c['account']:failures.append('EXECUTION_ACCOUNT_MISMATCH')
        if e['strategy']!='agent-native':failures.append('EXECUTION_STRATEGY_MISMATCH')
        if not e['broker_execution_id']:failures.append('EXECUTION_ID_EMPTY')
        if e['qty']<=0 or e['qty']>s['qty']:failures.append('EXECUTION_QUANTITY_RANGE')
        if e['price']<=0:failures.append('EXECUTION_PRICE_RANGE')
        if failures:
            for code in failures:bump(code)
            continue
        if predicate('E1',bool(e['venue_correlation_id']) and e['venue_correlation_id']!=s['venue_correlation_id']):return 'E1'
        economic.add(e['order_id'])
        if e['order_id'] in completed:bump('EXECUTION_COMPLETED_ORDER_DUPLICATE');continue
        if e['broker_execution_id'] in ids:bump('EXECUTION_ID_DUPLICATE');continue
        ids.add(e['broker_execution_id']);direction=side(e['side'])
        if predicate('E2',direction!=side(s['side']) or direction not in ('BUY','SELL')):return 'E2'
        if e['qty']<s['qty']:bump('EXECUTION_PARTIAL_ONLY');continue
        if predicate('E3',e['instrument'] not in advanced):return 'E3'
        baseline=advanced[e['instrument']];delta=baseline['delta']+(e['qty'] if direction=='BUY' else -e['qty'])
        failures={'next_delta_nonfinite':not math.isfinite(delta),
            'absolute_limit_exceeded':abs(delta)>c['gross']+1e-6,
            'next_cash_nonfinite':not math.isfinite(baseline['baseline']+delta)}
        if predicate('E4',any(failures.values())):
            out['E4_subpredicates']=failures;return 'E4'
        baseline.update(delta=delta,observed=baseline['baseline']+delta,time=max(baseline['time'],e['ts_ms']))
        completed.add(e['order_id'])
    # Set membership preserves the source's existential conflict checks, without quadratic rescans.
    exec_commands={e['req_id'] for e in executions if e['req_id']}
    exec_correlations={e['venue_correlation_id'] for e in executions if e['venue_correlation_id']}
    contradictory_status={(e['req_id'],e['venue_correlation_id']) for e in statuses
        if e['qty']!=0 or e['price']!=0 or e['status']=='Filled'}
    zero=set()
    for e in statuses:
        check_time();s=submitted.get(e['order_id'])
        if s is None or not s['accepted']:continue
        if e['status'] not in ('Cancelled','ApiCancelled'):continue
        if not s['req_id'] or s['acceptance_command']!=s['req_id'] or \
           any(e[k]!=s[k] for k in ('req_id','venue_correlation_id','trace_id','execution_domain','instrument',
                                  'broker_service_epoch','broker_connection_epoch')) or \
           e['account']!=c['account'] or e['strategy']!='agent-native' or side(e['side'])!=side(s['side']) or \
           e['broker_callback_type']!='orderStatus' or s['broker_client_id']!=c['client'] or \
           e['broker_client_id']!=c['client'] or e['ts_ms']<s['ts_ms'] or e['qty']!=0 or e['price']!=0 or \
           e['broker_remaining_quantity'] not in (0,s['qty']) or e['broker_execution_id']:
            return 'NOFILL_IDENTITY_INVALID'
        if s['venue_correlation_id'] in exec_correlations or s['req_id'] in exec_commands or \
           e['order_id'] in economic or (s['req_id'],s['venue_correlation_id']) in contradictory_status:
            return 'NOFILL_CONFLICT'
        zero.add(e['order_id'])
    counts.update(completed_orders=len(completed),zero_fill_cancelled_orders=len(zero))
    for key,s in sorted(submitted.items()):
        if s['accepted'] and predicate('E5',key not in completed and key not in zero):return 'E5'
    out['final_baseline_predicates']=valid_baselines(advanced,c)
    if predicate('E6',not all(out['final_baseline_predicates'].values())):return 'E6'
    return 'NO_CATCHUP_EXECUTION_INVALID_IN_COMPLETE_CURRENT_PROJECTION'

def deny_mutation(event,args):
    if event=='open':
        flags=args[2] if len(args)>2 else 0
        need(isinstance(flags,int) and not flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND),'WRITE_OPEN_DENIED')
    if event.startswith(('socket.','subprocess.')) or event in ('os.system','os.exec','os.posix_spawn','os.fork','os.forkpty',
        'os.remove','os.rename','os.mkdir','os.rmdir','os.link','os.symlink','os.chmod','os.chown','os.truncate'):
        raise Rejected('MUTATION_OR_NETWORK_DENIED')

def emit(row):
    global emitted_bytes
    raw=(json.dumps(row,sort_keys=True,allow_nan=False)+'\n').encode()
    need(emitted_bytes+len(raw)<=OUTPUT_CAP,'OUTPUT_LIMIT')
    sys.stdout.buffer.write(raw);sys.stdout.buffer.flush();emitted_bytes+=len(raw)

def main():
    status=1;complete=False;failure=None
    try:
        resource.setrlimit(resource.RLIMIT_CPU,(40,41))
        resource.setrlimit(resource.RLIMIT_AS,(384<<20,384<<20))
        resource.setrlimit(resource.RLIMIT_FSIZE,(65536,65536))
        resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
        resource.setrlimit(resource.RLIMIT_NPROC,(1,1))
        signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(Rejected('WALL_ALARM')))
        signal.alarm(190)
        allowed=os.sched_getaffinity(0);need(bool(allowed),'AFFINITY_EMPTY');os.sched_setaffinity(0,{min(allowed)})
        need(os.geteuid()==1000 and sys.float_info.mant_dig==53 and sys.float_info.radix==2,'PROCESS_IDENTITY')
        # The exact -c source is bound; no production modules are imported.
        need(len(sys.orig_argv)>=2 and sys.orig_argv.count('-c')==1,'SOURCE_ARGUMENTS')
        actual=sys.orig_argv[sys.orig_argv.index('-c')+1].encode()
        expected=json.loads(sys.argv[1]);need(expected['event']==EVENT,'EVENT_BINDING')
        need(hashlib.sha256(actual).hexdigest()==expected['source_sha256'],'SOURCE_BINDING')
        out['source_sha256']=expected['source_sha256'];out['protocol_sha256']=expected['protocol_sha256']
        sys.addaudithook(deny_mutation)
        context=environment(small('environment',ENV_PATH,8192,{0o600}))
        baselines=load_baselines(context)
        out['loaded_baseline_predicates']=valid_baselines(baselines,context)
        need(all(out['loaded_baseline_predicates'].values()),'LOADED_BASELINE_INVALID')
        events=journal_events(context,baselines)
        stable_all()  # No predicates on a torn or changed input snapshot.
        out['projected_first_outcome']=classify(events,context,baselines)
        stable_all();check_time();complete=True;status=0
    except Rejected as exc:failure=exc.code
    except OSError as exc:failure='OS_ERROR_'+str(exc.errno)
    except Exception as exc:failure='LOCAL_'+type(exc).__name__.upper()
    finally:
        for fd,*_ in held:
            try:os.close(fd)
            except OSError:
                complete=False;status=1;failure=failure or 'CLOSE_FAILED'
    now=datetime.datetime.now(datetime.timezone.utc)
    out.update(complete=complete,current_projection_qualified=complete,failure_code=failure,
        observed_utc=now.isoformat(),observed_America_New_York=now.astimezone(datetime.timezone(datetime.timedelta(hours=-5))).isoformat(),
        files=files,counts=counts,branches=branches,missing_field_counts=missing_fields,skip_counts=skip_counts,
        independently_stable_files_not_atomic_snapshot=True,not_full_native_runtime_validation=True,
        numeric_scope='normal binary64 input subset; unsupported or incomplete input is UNKNOWN',
        self_cpu_before_output=time.process_time(),wall_before_output=time.monotonic()-T0)
    try:
        emit({'kind':'RESULT','result':out});check_time()
        emit({'kind':'TERMINAL','event':EVENT,'complete':complete,'after_result_flush':True,
              'self_cpu_seconds':time.process_time(),'wall_seconds':time.monotonic()-T0,
              'max_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss})
        check_time();signal.alarm(0)
    except Exception:status=1
    return status

if __name__=='__main__':
    try: code=main()
    except BaseException:
        code=1
        try: os.write(1,b'{"kind":"ABORT","code":"OUTER_FAILURE"}\n')
        except BaseException: pass
    sys.exit(code)
