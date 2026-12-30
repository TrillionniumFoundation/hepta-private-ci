"""Saved arithmetic only: no project imports, optimizer, gradient or sqrt search.

The source is not executed during preparation.  A future invocation verifies
complete downloaded originals and recomputes only the prespecified rational
upper bounds from already qualified saved values.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import resource
import signal
import stat
import struct
import sys
import time
import traceback
import zipfile
from fractions import Fraction

PROFILE = 'repo-audit.allocation-gap-tightening-result-reader.v1'
CONSUMER = 'ndu.allocation-gap-tightening.saved-only.v1'
ROOT = '/home/qian-qi/HeptaRuntimeTasks/ndu-allocation-gap-tightening-29c21622-v1'
MF = {'bytes': 2507, 'sha256': '23e9c2c08db45120720d7dad2e4f202d21e3cc7863f552087c78e83036497206'}
ZIP_PIN = {'bytes': 37957, 'sha256': '2de3a84002f8bd894953159609146ccaf78f47d5a0bbe21dd2d709fcfdb71a56'}
MIB = 1 << 20
START = END = CLOSE_END = None
CHECKS = READ_BYTES = WRITE_BYTES = ROWS = ROW_BYTES = 0
READSET = {}
OUTPUT = None
ROW_FD = None


def need(ok, name):
    global CHECKS
    CHECKS += 1
    if not ok:
        raise ValueError(name)


def close_phase():
    global CLOSE_END
    if CLOSE_END is None:
        CLOSE_END = min(START + 60, time.monotonic() + 15)
        signal.signal(signal.SIGXCPU, signal.SIG_IGN)
        signal.setitimer(signal.ITIMER_REAL, max(.001, CLOSE_END-time.monotonic()))


def alarm(signum, frame):
    if CLOSE_END is not None:
        os._exit(124)
    close_phase()
    raise TimeoutError('Saved arithmetic work deadline; one closing interval')


def guard():
    now = time.monotonic()
    if CLOSE_END is not None and now >= CLOSE_END:
        os._exit(124)
    if CLOSE_END is None and now >= END:
        close_phase()
        raise TimeoutError('Saved arithmetic work deadline')


def limits():
    global START, END
    START = time.monotonic(); END = START + 45
    signal.signal(signal.SIGALRM, alarm); signal.signal(signal.SIGXCPU, alarm)
    signal.setitimer(signal.ITIMER_REAL, 45)
    for name, wanted in [('AS',(256*MIB,256*MIB)),('CPU',(30,45)),('FSIZE',(16*MIB,16*MIB)),('NOFILE',(64,64)),('CORE',(0,0))]:
        key=getattr(resource,'RLIMIT_'+name); old=resource.getrlimit(key)
        resource.setrlimit(key,tuple(w if p==resource.RLIM_INFINITY else min(w,p) for w,p in zip(wanted,old)))
    allowed=sorted(os.sched_getaffinity(0)); need(bool(allowed),'Nonempty allowed CPU set')
    os.sched_setaffinity(0,{allowed[0]})
    nice=os.getpriority(os.PRIO_PROCESS,0)
    if nice<15: os.nice(15-nice)
    if hasattr(sys,'set_int_max_str_digits'): sys.set_int_max_str_digits(10000)
    return {'work_seconds':45,'close_seconds':15,'absolute_seconds':60,'allowed_before':allowed,
            'affinity':sorted(os.sched_getaffinity(0)),'nice':os.getpriority(os.PRIO_PROCESS,0),
            'rlimits':{n:list(resource.getrlimit(getattr(resource,'RLIMIT_'+n))) for n in ('AS','CPU','FSIZE','NOFILE','CORE')}}


def pin(b): return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def tok(s): return [s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def enc(x): return (json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)+'\n').encode()
def equal(a,b): return enc(a)==enc(b)


def parse(b):
    need(type(b) is bytes and len(b)<=8*MIB,'Bounded complete JSON')
    def pairs(rows):
        out={}
        for k,v in rows:
            need(k not in out,'Unique JSON keys'); out[k]=v
        return out
    def bad(x): raise ValueError('Nonfinite JSON number '+x)
    return json.loads(b,object_pairs_hook=pairs,parse_constant=bad)


def relative(n):
    need(type(n) is str and 0<len(n)<=240,'Bounded member name')
    p=PurePosixPath(n)
    need(not p.is_absolute() and p.as_posix()==n and all(q not in ('','.','..') for q in p.parts),'Canonical relative member')


def ancestors(p):
    need(p.is_absolute() and all(q not in ('','.','..') for q in p.parts),'Canonical absolute local path')
    for q in reversed(p.parents):
        st=q.lstat(); need(stat.S_ISDIR(st.st_mode) and not stat.S_ISLNK(st.st_mode),'Real local directory ancestry')


def read(p,cap,expected=None):
    global READ_BYTES
    guard(); p=Path(p); ancestors(p); st=p.lstat()
    need(stat.S_ISREG(st.st_mode) and 0<=st.st_size<=cap,'Bounded regular input')
    need(READ_BYTES+st.st_size<=160*MIB,'Total local read cap')
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        need(tok(os.fstat(fd))==tok(st),'Opened exact input inode'); chunks=[]; count=0
        while True:
            guard(); b=os.read(fd,min(65536,cap+1-count))
            if not b: break
            count+=len(b); need(count<=cap,'Input EOF within cap'); chunks.append(b)
        need(tok(os.fstat(fd))==tok(st)==tok(p.lstat()),'Stable complete local input')
    finally: os.close(fd)
    body=b''.join(chunks); need(len(body)==st.st_size,'Whole local input EOF')
    if expected is not None: need(pin(body)==expected,'Exact expected original bytes/SHA')
    READ_BYTES+=len(body); READSET[str(p)]={'pin':pin(body),'token':tok(st)}
    return body


def descriptor(d,cap):
    need(type(d) is dict and set(d)=={'path','bytes','sha256'} and type(d['path']) is str
         and type(d['bytes']) is int and 0<=d['bytes']<=cap and type(d['sha256']) is str
         and re.fullmatch('[0-9a-f]{64}',d['sha256']) is not None,'Complete actual descriptor; null is not ready')
    return read(d['path'],cap,{k:d[k] for k in ('bytes','sha256')})


def sync(p):
    guard(); fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)


def put(name,b):
    global WRITE_BYTES
    guard(); relative(name)
    need('/' not in name and len(b)<=4*MIB and WRITE_BYTES+len(b)<=8*MIB,'Bounded flat verifier output')
    p=OUTPUT/name; fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        os.fchmod(fd,0o600); at=0
        while at<len(b):
            guard(); n=os.write(fd,b[at:at+65536]); need(n>0,'Whole verifier output write'); at+=n
        os.fsync(fd)
    finally: os.close(fd)
    sync(OUTPUT); WRITE_BYTES+=len(b)
    need(read(p,4*MIB,pin(b))==b,'Whole verifier output readback')


def record(row):
    global ROWS,WRITE_BYTES,ROW_BYTES
    guard(); b=enc(row)
    need(ROWS<1120 and len(b)<=32768 and ROW_BYTES+len(b)<=4*MIB
         and WRITE_BYTES+len(b)<=8*MIB,'Finite arithmetic verification records')
    at=0
    while at<len(b):
        n=os.write(ROW_FD,b[at:]); need(n>0,'Whole verification record'); at+=n
    os.fsync(ROW_FD); ROWS+=1; ROW_BYTES+=len(b); WRITE_BYTES+=len(b)


def zip_all(b,cap,expected_members=None):
    guard(); need(len(b)>=22 and len(b)<=48*MIB,'Bounded whole ZIP')
    end=struct.unpack('<4s4H2LH',b[-22:])
    need(end[0]==b'PK\x05\x06' and end[1]==end[2]==end[7]==0 and end[3]==end[4]
         and end[5]+end[6]+22==len(b),'Exact single-disk ZIP EOF')
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        infos=z.infolist(); need(0<len(infos)<=256 and len(infos)==len(set(z.namelist()))==end[3],'Unique complete ZIP members')
        files={}; size=0
        for q in infos:
            guard(); relative(q.filename)
            need(not q.is_dir() and not q.flag_bits&1 and q.file_size<=8*MIB,'Regular bounded unencrypted member')
            size+=q.file_size; need(size<=cap,'Complete expanded ZIP cap')
            body=z.read(q); need(len(body)==q.file_size,'Complete member CRC/EOF'); files[q.filename]=body
    if expected_members is not None:
        need({n:pin(v) for n,v in files.items()}==expected_members,'Every frozen historical member')
    return files


def source_read(root,expected_sha):
    mf=read(root/'SOURCE_MANIFEST.json',128<<10)
    need(pin(mf)['sha256']==expected_sha,'Exact verifier source manifest')
    rows=parse(mf)['files']; need(type(rows) is dict and len(rows)<=16,'Finite verifier source tree')
    need({p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}==set(rows)|{'SOURCE_MANIFEST.json'},'Exact verifier source namespace')
    out={}; total=0
    for n,d in rows.items():
        relative(n); b=read(root/n,MIB,d); total+=len(b); need(total<=MIB,'Verifier whole source cap'); out[n]=b
    return {'manifest':pin(mf),'files':{n:pin(b) for n,b in out.items()}},out


def unwrap(b):
    x=parse(b); need(x.get('isError') is False and len(x['content'])==1
                     and x['content'][0]['type']=='text','Complete original MCP text')
    return parse(x['content'][0]['text'].encode())


def bind_actual(inp,own):
    keys={'normal','start','status','logs','receipt','archive_report','archive'}
    need(set(inp)=={'schema','expected_job_id','files'} and inp['schema']==PROFILE+'.input'
         and type(inp['expected_job_id']) is str and 1<=len(inp['expected_job_id'])<=128
         and set(inp['files'])==keys,'Exact future actual input contract')
    raw={k:descriptor(inp['files'][k],48*MIB if k=='archive' else MIB) for k in sorted(keys)}
    req=parse(raw['normal']); template=parse(own['provenance/NORMAL_TIGHTEN.template.json'])
    need(equal({k:v for k,v in req.items() if k!='stdin'},{k:v for k,v in template.items() if k!='stdin'}),'Exact reviewed formal normal literals')
    actual_input=req['stdin'].encode(); actual=parse(actual_input); initial=parse(template['stdin'].encode())
    expected_review={'passed':True,'flags':{k:True for k in initial['root_review']['flags']},'actual':None}
    initial['root_review']=expected_review
    need(equal(actual,initial) and actual['source_manifest']==MF,'Only reviewed three flags change in formal input')
    launch,status,logs=(unwrap(raw[k]) for k in ('start','status','logs'))
    job=inp['expected_job_id']
    need(launch['job']['id']==status['job_id']==logs['job_id']==job and launch['reused'] is False
         and launch['job']['launch_state']=='launched','Single exact original actual job')
    need(all(equal(launch['job'][k],req[k]) for k in ('host','executable','args','cwd','idempotency_key')),'Actual process started exact formal request')
    need(status['state']=='succeeded' and type(status['exit_code']) is int and status['exit_code']==0
         and status['output_complete'] is True and status['output_durable'] is True
         and all(status[k] is False for k in ('automatic_retry','timed_out','cancelled')),'Complete successful non-retried actual')
    streams={}
    for name in ('stdout','stderr'):
        s=logs[name]; need(type(s['bytes_hex']) is str and len(s['bytes_hex'])<=2*MIB,'Whole bounded original stream')
        b=bytes.fromhex(s['bytes_hex']); streams[name]=b
        need(s['offset']==0 and s['eof'] is True and s['size']==s['next_offset']==len(b),'Original stream EOF')
        need(equal(status['log_bytes'][name],{'seen':len(b),'stored':len(b)})
             and status['log_synced'][name] is True and status['log_truncated'][name] is False
             and status['log_errors'][name] is None,'Whole durable original stream')
    need(streams['stdout']==raw['receipt'] and streams['stderr']==b'','Standalone receipt is exact normal stdout')
    receipt=parse(raw['receipt']); report=parse(raw['archive_report'])
    need(receipt['schema']==CONSUMER+'.receipt' and receipt['passed'] is True and receipt['error'] is None
         and receipt['preservation_errors']==[] and receipt['automatic_retry'] is False,'Successful final closing authority')
    need(receipt['completed_cases']==8 and receipt['original_points_consumed']==333
         and all(type(receipt[k]) is int and receipt[k]==0 for k in ('new_points','new_gradients','new_sqrt_searches','original_checker_calls')),'Exact actual scope and counts')
    ad=receipt['archive']; need({k:ad[k] for k in ('bytes','sha256')}==pin(raw['archive'])
         and ad['path']==ROOT+'/first_saved_v1/ORIGINALS.zip','Receipt exact downloaded complete archive')
    files=zip_all(raw['archive'],40*MIB)
    need(len(files)==ad['members'] and sum(map(len,files.values()))==ad['expanded'],'Archive reported complete sizes')
    need(report['passed'] is True and report['whole_SHA_CRC_EOF'] is True and equal(report['archive'],ad)
         and report['member_pins']=={n:pin(b) for n,b in files.items()},'Whole archival report independently checked')
    index=parse(files['FILE_INDEX.json'])
    need(set(index['files'])|{'FILE_INDEX.json'}==set(files),'Exact full success index')
    for n,d in index['files'].items():
        need(d['pin']==pin(files[n]) and len(d['token'])==9 and all(type(x) is int for x in d['token'])
             and d['token'][6]==len(files[n]) and d['write_completed'] is True,'Every success member whole and completed')
    need(pin(own['provenance/CONSUMER_SOURCE_ORIGINALS.zip'])==ZIP_PIN,'Frozen consumer source ZIP identity')
    src=zip_all(own['provenance/CONSUMER_SOURCE_ORIGINALS.zip'],MIB)
    need(pin(src['SOURCE_MANIFEST.json'])==MF and {n[7:]:b for n,b in files.items() if n.startswith('source/')}==src,'Every new archived source byte equals reviewed source')
    expected={'INPUT.original.json','REQUEST.json','RESOURCES.json','SOURCE_BEFORE.json','SOURCE_AFTER.json',
              'originals/producer.ORIGINALS.zip','originals/saved.ORIGINALS.zip','HISTORICAL_ADMISSION.json',
              'old/PRODUCER.stdout.original','old/SAVED.stdout.original','RESULT.json','PROCESS.json',
              'ORIGINAL_PRODUCER_AFTER.json','ORIGINAL_SAVED_AFTER.json','FILE_INDEX.json'}
    expected|={'source/'+n for n in src}
    expected|={'cases/'+format(i,'02d')+'/'+n for i in range(8) for n in ('UPPER_SOURCES.jsonl','BEST_POINT.original.json','RESULT.json')}
    need(set(files)==expected,'All and only frozen successful output artifacts')
    need(files['INPUT.original.json']==actual_input,'Whole normal stdin preserved')
    request=parse(files['REQUEST.json'])
    need(request['argv']==req['args'][3:] and request['input']==pin(actual_input)
         and request['profile']==CONSUMER and request['source_manifest']==MF and request['automatic_retry'] is False,'Normal/archive request/source join')
    need(files['SOURCE_BEFORE.json']==files['SOURCE_AFTER.json'],'Source tokens and words unchanged through close')
    sb=parse(files['SOURCE_BEFORE.json'])
    need(sb['manifest']==MF and sb['total_bytes']==sum(map(len,src.values())) and set(sb['files'])==set(src),'Whole consumer source snapshot')
    for n,b in src.items(): need(sb['files'][n]['pin']==pin(b) and sb['files'][n]['token'][6]==len(b),'Consumer source snapshot bytes')
    process=parse(files['PROCESS.json']); recorded=parse(files['RESOURCES.json'])
    need(process['error'] is None and process['preservation_errors']==[] and process['automatic_retry'] is False
         and process['original_solver_or_checker_launches']==0 and equal(process['resources'],recorded),'Actual process and recorded resource closure')
    need((process['work_wall_cap'],process['closing_wall_cap'],process['absolute_wall_cap'])==(45,15,60)
         and 0<=process['close_end_from_start']<=60 and 0<=receipt['elapsed_seconds']<=60,'Unchanged actual deadline contract')
    for n,cap in [('AS',256*MIB),('CPU',45),('FSIZE',64*MIB),('NOFILE',64),('CORE',0)]:
        pair=recorded['rlimits'][n]; need(len(pair)==2 and all(type(x) is int for x in pair)
                                        and 0<=pair[0]<=pair[1]<=cap,'Finite actual rlimit '+n)
    need(recorded['rlimits']['CPU'][0]<=30 and len(recorded['affinity'])==1 and recorded['affinity'][0] in recorded['allowed_before']
         and recorded['nice']>=15 and recorded['normal_host']=='rog' and recorded['cloud_attestation'] is None,'Actual single CPU/nice/host scope')
    need(receipt['result']==pin(files['RESULT.json']),'Final receipt binds entire mathematical result')
    history=parse(src['data/HISTORY.json']); old={}
    for role in ('producer','saved'):
        b=files['originals/'+role+'.ORIGINALS.zip']; h=history['archives'][role]
        need(pin(b)=={k:h[k] for k in ('bytes','sha256')},'Exact original ZIP, unchanged source')
        old[role]=zip_all(b,2*MIB,h['member_pins'])
        need(len(old[role])==h['members'] and sum(map(len,old[role].values()))==h['expanded'],'Complete old archive members')
        after=parse(files['ORIGINAL_'+role.upper()+'_AFTER.json'])
        need(after['pin']==pin(b) and after['token'][6]==len(b),'Historical archive closing identity')
    prod,saved=old['producer'],old['saved']; checker=parse(saved['math_output/RESULT.json'])
    outputs={n[12:]:b for n,b in prod.items() if n.startswith('math_output/')}
    need(len(outputs)==12 and checker['passed'] is True and checker['error'] is None and checker['checks']==40147
         and checker['original_pins']=={n:pin(b) for n,b in outputs.items()},'Prior independent checker binds all twelve original files')
    need(prod['SOURCE_BEFORE.json']==prod['SOURCE_AFTER.json'] and saved['SOURCE_BEFORE.json']==saved['SOURCE_AFTER.json']
         and outputs['SOURCE_BEFORE.json']==outputs['SOURCE_AFTER.json'],'Prior complete source closing bytes')
    need(files['old/PRODUCER.stdout.original']==saved['producer_originals/RECEIPT.json'],'Prior producer stdout bytes preserved')
    old_logs=unwrap(src['provenance/SAVED_LOGS.original.json'])
    need(files['old/SAVED.stdout.original']==bytes.fromhex(old_logs['stdout']['bytes_hex']),'Prior checker stdout bytes preserved')
    original=parse(outputs['RESULT.json']); cases=parse(prod['math_source/CASES.json'])['cases']
    need(original['records']==333 and original['case_count']==8 and original['updates']==324
         and len(cases)==len(original['cases'])==8,'Fixed original eight cases/333 points')
    return files,src,history,prod,original,cases,process,receipt,index


def f(v,bits=512):
    need(type(v) is str and len(v)<=20000 and re.fullmatch(r'-?(0|[1-9][0-9]*)/[1-9][0-9]*',v) is not None,'Canonical saved rational')
    n,d=map(int,v.split('/')); need(max(n.bit_length(),d.bit_length())<=bits,'Bounded rational operands')
    q=Fraction(n,d); need(v==word(q),'Reduced canonical rational string'); return q


def word(q):
    need(type(q) is Fraction and max(q.numerator.bit_length(),q.denominator.bit_length())<=32768,'Bounded exact intermediate')
    return str(q.numerator)+'/'+str(q.denominator)


def v4(xs):
    need(type(xs) is list and len(xs)==4,'Four exact saved coordinates'); return [f(x) for x in xs]


def one_case(i,raw,s,old,files,index):
    case=raw['id']; prefix='cases/'+format(i,'02d')+'/'; trace_name='TRACE_'+format(i,'02d')+'.jsonl'
    trace=old['math_output/'+trace_name]; lines=trace.splitlines(keepends=True)
    need(trace.endswith(b'\n') and 1<=len(lines)<=130 and len(lines)==s['records'],'Entire fixed original trace')
    candidate_raw=files[prefix+'UPPER_SOURCES.jsonl']; rows=candidate_raw.splitlines(keepends=True)
    need(candidate_raw.endswith(b'\n') and 1<=len(rows)<=140 and all(len(x)<=32768 for x in rows),'Whole bounded candidate stream')
    stream=index['candidate_streams'][prefix+'UPPER_SOURCES.jsonl']
    need(equal(stream,{'bytes':len(candidate_raw),'records':len(rows),'complete':True}),'Full successful stream counters')
    mu=f(s['bounds']['strong_concavity_lower']); lower=f(s['feasible_value_lower']); upper=f(s['global_conditional_upper'])
    target=f(s['target_gap']); oldgap=f(s['global_conditional_gap_upper'])
    need(mu>=0 and target==f(raw['target_gap'])>0 and upper-lower==oldgap>=0,'Original unchanged value domain')
    need(f(raw['c'])>0 and f(raw['beta'])>=0,'Original coefficient sign domain')
    choices=[(upper,{'kind':'original_upper'})]; position=0; applied=0
    def checkrow(want):
        nonlocal position
        guard(); need(position<len(rows) and equal(parse(rows[position]),want),'Entire independently reconstructed upper-source row')
        record({'case':case,'record':position,'kind':want['kind'],'upper':want['upper'],
                'candidate_original':pin(rows[position]),'computed_and_all_fields_equal':True})
        position+=1
    checkrow({'kind':'original_upper','case':case,'upper':s['global_conditional_upper'],
              'origin':s['upper_record'],'original_summary_index':i})
    r,d=v4(raw['r']),v4(raw['d']); k=f(raw['constant'])
    need(1<=len(raw['planes'])<=8,'All original cost planes bounded')
    for j,plane in enumerate(raw['planes']):
        a=v4(plane['a']); b=f(plane['b']); linear=[r[n]-d[n]-a[n] for n in range(4)]; bound=k-b+max(linear)
        checkrow({'kind':'original_cost_plane','case':case,'plane':j,'constant':raw['constant'],'plane_b':plane['b'],
                  'linear_coefficients':[word(x) for x in linear],'upper':word(bound),'full_space_PSD_from_original_checked_summary':True})
        choices.append((bound,{'kind':'original_cost_plane','plane':j}))
    need(type(s['lower_record']) is int and 0<=s['lower_record']<len(lines),'Original lower owner exists')
    best_line=lines[s['lower_record']]; best=parse(best_line)['point']
    need(files[prefix+'BEST_POINT.original.json']==best_line and best['alpha']==s['best_alpha']
         and best['value'][0]==s['feasible_value_lower'],'Original best row bytes, alpha and lower strings unchanged')
    for j,line in enumerate(lines):
        guard(); need(len(line)<=65537 and line.endswith(b'\n'),'Entire old row with terminal newline')
        q=parse(line); p=q['point']; alpha=v4(p['alpha']); g=v4(p['approximate_gradient'])
        need(q['schema']=='four_modal_allocation.point.v1' and q['case']==case and type(q['index']) is int
             and q['index']==j and min(alpha)>=0 and sum(alpha,Fraction())==1,'Same actual feasible point and contiguous identity')
        need(len(p['value'])==2 and len(p['supergradient'])==4,'Complete original point intervals')
        lo,u=map(f,p['value']); e=f(p['gradient_error_inf']); need(lo<=u and e>=0,'Saved interval/error domain')
        for n,interval in enumerate(p['supergradient']):
            need(len(interval)==2,'Saved supergradient coordinate interval'); gl,gu=map(f,interval)
            need(gl<=gu and max(abs(gl-g[n]),abs(gu-g[n]))<=e,'One original supergradient with simultaneous error')
        src={'trace':trace_name,'trace_pin':pin(trace),'record':j,'record_original':pin(line),'kind':q['kind']}
        if mu==0:
            checkrow({'kind':'strong_concavity_skipped','case':case,'source':src,'mu':s['bounds']['strong_concavity_lower'],
                      'reason':'original_global_mu_is_zero','upper':None})
            continue
        total=sum(g,Fraction()); projected=[(4*x-total)/4 for x in g]
        norm=sum((x*x for x in projected),Fraction()); cross=sum((x*x for x in g),Fraction())-total*total/4
        pairwise=sum(((g[a]-g[b])**2 for a in range(4) for b in range(a+1,4)),Fraction())/4
        need(norm==cross==pairwise and norm>=0,'Three independent projected-norm expressions')
        correction=norm/(2*mu); error=2*e; bound=u+correction+error
        checkrow({'kind':'strong_concavity_tangent','case':case,'source':src,'u':p['value'][1],
                  'gradient':p['approximate_gradient'],'e':p['gradient_error_inf'],'mu':s['bounds']['strong_concavity_lower'],
                  'gradient_mean':word(total/4),'projected_gradient':[word(x) for x in projected],
                  'projected_norm_squared':word(norm),'norm_cross_identity':word(cross),
                  'curvature_term':word(correction),'error_term':word(error),'upper':word(bound)})
        choices.append((bound,{'kind':'strong_concavity_tangent','record':j})); applied+=1
    need(position==len(rows),'No missing or extra upper candidates including skipped points')
    bound,winner=min(choices,key=lambda x:x[0]); gap=bound-lower
    need(0<=gap<=oldgap and bound<=upper,'No negative-gap clamping; actual upper only tightens')
    checked={'case':case,'original_status':s['status'],'original_summary':s,
             'unchanged_lower':s['feasible_value_lower'],'unchanged_best_alpha':s['best_alpha'],
             'unchanged_target_gap':s['target_gap'],'new_upper':word(bound),'new_gap':word(gap),
             'status':'REFINED_GAP_AT_TARGET' if gap<=target else 'REFINED_HOLD','upper_source':winner,
             'complete_upper_sources':dict(path=prefix+'UPPER_SOURCES.jsonl',records=len(rows),**pin(candidate_raw)),
             'original_points_consumed':len(lines),'mu_positive_points_applied':applied,'all_original_planes_consumed':len(raw['planes']),
             'upper_candidates':len(choices),'new_points':0,'new_gradient_evaluations':0,'new_sqrt_searches':0,
             'full_W_global_optimum_claim':False,'hard_codec_gain_claim':False}
    need(equal(parse(files[prefix+'RESULT.json']),checked),'Complete case result matches independent arithmetic and untouched original fields')
    return checked


def verify(inp,own):
    files,src,h,prod,original,cases,process,receipt,index=bind_actual(inp,own)
    names={'cases/'+format(i,'02d')+'/UPPER_SOURCES.jsonl' for i in range(8)}
    need(set(index['candidate_streams'])==names,'Eight complete candidate streams, no extra scope')
    need([s['case'] for s in original['cases']]==[c['id'] for c in cases]
         and len(set(c['id'] for c in cases))==8,'Eight distinct original case identities')
    results=[]
    for i,(c,s) in enumerate(zip(cases,original['cases'])):
        need(pin(prod['math_output/TRACE_'+format(i,'02d')+'.jsonl'])==original['traces']['TRACE_'+format(i,'02d')+'.jsonl'],'Whole original trace/result join')
        results.append(one_case(i,c,s,prod,files,index))
    need(sum(q['original_points_consumed'] for q in results)==333,'Every original point exactly once')
    oldlabels=[s['status'] for s in original['cases']]
    need(oldlabels.count('CONDITIONAL_GAP_CERTIFIED')==5 and oldlabels.count('BUDGET_HOLD')==3,'Five old targets and three old HOLDs unchanged')
    expected={'schema':CONSUMER+'.result','passed':True,'authority':'final RECEIPT includes closing',
              'original_producer':{k:h['archives']['producer'][k] for k in ('bytes','sha256')},
              'original_saved':{k:h['archives']['saved'][k] for k in ('bytes','sha256')},
              'original_checker_checks':40147,'case_count':8,'original_points_consumed':333,'cases':results,
              'original_target_count':5,'original_HOLD_count':3,
              'refined_target_count':sum(q['status']=='REFINED_GAP_AT_TARGET' for q in results),
              'refined_HOLD_count':sum(q['status']=='REFINED_HOLD' for q in results),
              'new_points':0,'new_gradient_evaluations':0,'new_sqrt_searches':0,'original_project_imports':0,
              'H_or_native_calls':0,'scope':'same eight conditional allocation models only',
              'full_W_global_optimum_claim':False,'hard_codec_gain_claim':False}
    need(files['RESULT.json']==enc(expected),'Entire canonical producer result, labels and counts')
    done=[]
    for i,q in enumerate(results):
        p='cases/'+format(i,'02d')+'/RESULT.json'
        done.append({'case':q['case'],'result':dict(path=p,**pin(files[p])),
                     'original_status':q['original_status'],'status':q['status'],'new_gap':q['new_gap']})
    need(equal(process['completed_cases'],done),'Actual process completion owners match complete case files')
    oldpins={n[12:]:pin(b) for n,b in prod.items() if n.startswith('math_output/')}
    admission={'passed':True,'producer_job':h['producer_job_id'],'saved_job':h['saved_job_id'],
               'member_counts':[52,48],'all_twelve_original_pins':oldpins,'checks_of_original_checker':40147,
               'old_labels':oldlabels,'new_solver_points':0,'new_gradients':0,'new_sqrt_searches':0}
    need(equal(parse(files['HISTORICAL_ADMISSION.json']),admission),'Preserved actual historical qualification summary')
    return {'schema':PROFILE+'.result','arithmetic_verified':True,'actual_job_id':inp['expected_job_id'],
            'consumer_source_manifest':MF,'consumer_result':pin(files['RESULT.json']),
            'whole_actual_archive':{k:inp['files']['archive'][k] for k in ('bytes','sha256')},
            'whole_actual_members':len(files),'whole_historical_members':[52,48],'case_count':8,'original_points':333,
            'old_labels':oldlabels,'cases':[{'case':q['case'],'original_status':q['original_status'],
            'new_status':q['status'],'unchanged_lower':q['unchanged_lower'],'new_upper':q['new_upper'],
            'new_gap':q['new_gap'],'upper_source':q['upper_source']} for q in results],
            'all_original_point_and_plane_candidates_recomputed':True,'best_point_bytes_unchanged':True,
            'new_rational_bound_recomputations':sum(q['upper_candidates']-1 for q in results),
            'new_optimization_points':0,'model_or_gradient_calls':0,'sqrt_searches':0,'old_checker_calls':0,
            'project_imports':0,'H_or_native_calls':0,'scope':'new rational verification of saved upper-bound arithmetic only',
            'full_W_global_optimum_claim':False,'hard_codec_gain_claim':False,'authority':'final verifier RECEIPT and exit0'}


def main():
    global OUTPUT,ROW_FD
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--input',required=True); ap.add_argument('--output',required=True); ap.add_argument('--source-sha',required=True)
    args=ap.parse_args(); error=None; closing=[]; result=None; original_reads={}; resources=None; before=None; stream_pin=None
    source=Path(__file__).absolute().parent
    try:
        resources=limits(); need(re.fullmatch('[0-9a-f]{64}',args.source_sha) is not None,'Exact verifier source identity argument')
        before,own=source_read(source,args.source_sha)
        body=read(Path(args.input),64<<10); inp=parse(body)
        out=Path(args.output); ancestors(out)
        need(out!=source and source not in out.parents,'Output outside frozen source')
        out.mkdir(mode=0o700); OUTPUT=out; sync(out.parent)
        put('INPUT.original.json',body); put('SOURCE_BEFORE.json',enc(before)); put('RESOURCES.json',enc(resources))
        ROW_FD=os.open(out/'ARITHMETIC_CHECKS.jsonl',os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        os.fchmod(ROW_FD,0o600); os.fsync(ROW_FD); sync(out)
        result=verify(inp,own)
    except BaseException as exc:
        error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    finally:
        if START is None: return 1
        close_phase()
        if ROW_FD is not None:
            try: os.fsync(ROW_FD)
            except BaseException as exc: closing.append({'stage':'row_fsync','error':repr(exc)})
            finally: os.close(ROW_FD); ROW_FD=None
            try:
                b=read(OUTPUT/'ARITHMETIC_CHECKS.jsonl',4*MIB)
                need(len(b)==ROW_BYTES and len(b.splitlines())==ROWS and (b.endswith(b'\n') if ROWS else b==b''),'Entire durable verification stream')
                stream_pin=dict(pin(b),records=ROWS)
            except BaseException as exc: closing.append({'stage':'row_readback','error':repr(exc)})
        original_reads=dict(READSET)
        if OUTPUT is not None:
            try:
                for name,old in original_reads.items():
                    read(name,48*MIB,old['pin']); need(READSET[name]['token']==old['token'],'Every original local input unchanged at close')
                after,_=source_read(source,args.source_sha)
                need(equal(before,after),'Entire own source unchanged')
                put('SOURCE_AFTER.json',enc(after)); put('READSET.json',enc(original_reads))
                if result is not None: put('RESULT.json',enc(result))
            except BaseException as exc: closing.append({'stage':'readback_or_result','error':repr(exc)})
        answer={'schema':PROFILE+'.receipt','passed':error is None and not closing and result is not None,
                'error':error,'preservation_errors':closing,'checks':CHECKS,'durable_arithmetic_rows':ROWS,'arithmetic_stream':stream_pin,
                'input_read_bytes':READ_BYTES,'output_bytes_before_receipt':WRITE_BYTES,'resources':resources,
                'elapsed_seconds':time.monotonic()-START,'automatic_retry':False,'new_optimization_points':0,
                'project_imports':0,'model_or_gradient_calls':0,'sqrt_searches':0,'old_checker_calls':0,
                'source_manifest_sha256':args.source_sha,'result':None if result is None else pin(enc(result)),
                'hard_limit_guarantee':'only already fsynced prefix; no automatic retry or partial PASS'}
        if OUTPUT is not None:
            try: put('RECEIPT.json',enc(answer))
            except BaseException as exc:
                answer['passed']=False; closing.append({'stage':'receipt_write','error':repr(exc)})
        guard(); sys.stdout.buffer.write(enc(answer)); sys.stdout.buffer.flush(); guard()
        os._exit(0 if answer['passed'] else 1)


if __name__=='__main__':
    raise SystemExit(main())
