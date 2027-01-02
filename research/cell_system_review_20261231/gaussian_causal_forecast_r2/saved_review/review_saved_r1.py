"""Strict read-only review of one complete original forecast qualification.

Imports only stdlib and the separately pinned saved_numeric_r1 implementation.
Never imports the candidate, compiler, original oracle or materializer; never
loads machine code or advances state. The terminal selector contract is frozen
against the actual control API before execution, not inferred from RESULT.
"""
import argparse
import hashlib
import io
import json
import math
import os
from pathlib import Path,PurePosixPath
import resource
import signal
import stat
import sys
import time
import traceback
import zipfile

MIB=1024*1024
START=time.monotonic()
ASSERTIONS=0
OUTPUT_OWNED=False
R0_PROTOCOL='a75188de42c34505d2e53f8652ccf3b351d8a4befb11dc53d0f176577cc1c2dd'
R0_FREEZE='95f5405fb969f2caaf063e4d46b7cc20f28f48afd034e7327fcdf9ce4674debc'
COMPILER='dc7c2d68440cc030426054e19665b6f20a85290a'
COMPILER_INVENTORY='dc4acae04d2af74499192c661918873467ba9d72b0b39e83f58d196e81031954'
EXPORTS=['add64','f0','gp_predict_minus','mish_log32_shrjam_r46_v1','mul64','multiply_high','pack64','shrjam']
FUNCTIONS=['f0','gp_forecast','add64','mish_log32_shrjam_r46_v1','mul64','multiply_high','pack64','shrjam',
           'gp_pairwise','gp_scan_range','gp_equal_words','gp_copy_words','gp_predict_minus','gp_model_valid']
ORIGINALS={
 'model.bin':(1712,'49527fd80942777109b922a5168c85e4375a3e8a1cf5a543ea0aaece2c643525'),
 'native_seed.bin':(17584,'606fa06fb33cdf953bcff0238e98ec66e38973c9cfc60b28994a03410dfac2c5'),
 'native_t1.bin':(17584,'dbf6c2beb9416588cb523520899bdf4b83472e71dc224ac6219a28f5d1fd03ea'),
 'native_t64.bin':(17584,'3923d900f7626364c021d68177c63d68b6a275f02a42be6e9869ab01cc5bf273')}


def need(condition,message):
    global ASSERTIONS
    ASSERTIONS+=1
    if not condition:raise ValueError(message)
    if time.monotonic()-START>=90:raise TimeoutError('independent reader wall limit')


def digest(raw):return hashlib.sha256(raw).hexdigest()


def ident(raw):return {'bytes':len(raw),'sha256':digest(raw)}


def same(a,b):
    if type(a) is not type(b):return False
    if type(a) is dict:return set(a)==set(b) and all(same(a[k],b[k]) for k in a)
    if type(a) in (tuple,list):return len(a)==len(b) and all(same(x,y) for x,y in zip(a,b))
    return a==b


def strict(raw):
    def pairs(items):
        result={}
        for key,value in items:
            need(key not in result,'duplicate JSON key')
            result[key]=value
        return result
    def bad(value):raise ValueError('nonfinite JSON token '+value)
    def finite(token):
        value=float(token);need(math.isfinite(value),'nonfinite JSON exponent');return value
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad,parse_float=finite)


def canonical(value):return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()


def relative(name):
    need(type(name) is str and 0<len(name)<=256 and name.isascii()
         and all(ord(c)>=32 for c in name) and '\\' not in name and '\0' not in name,'path string')
    p=PurePosixPath(name)
    need(not p.is_absolute() and p.as_posix()==name and p.parts
         and all(x not in ('','.','..') for x in p.parts),'canonical member path')
    return p


def read_original(path,wanted,cap=16*MIB):
    path=Path(path)
    first=path.lstat()
    need(stat.S_ISREG(first.st_mode) and 0<=first.st_size<=cap,'ordinary bounded original')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    with os.fdopen(fd,'rb') as stream:
        opened=os.fstat(stream.fileno())
        raw=stream.read(cap+1)
        end=os.fstat(stream.fileno())
    last=path.lstat()
    key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    need(key(first)==key(opened)==key(end)==key(last) and len(raw)==first.st_size,'original read stability')
    need(same(ident(raw),wanted),'complete original byte pin')
    return raw


def write_new(path,raw):
    need(type(raw) is bytes and len(raw)<=4*MIB,'reader output cap')
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    read_original(path,ident(raw),4*MIB)
    sync_dir(Path(path).parent)


def sync_dir(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)


class Archive:
    def __init__(self,raw):
        self.members={}
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            infos=archive.infolist()
            need(1<len(infos)<=1024,'archive member count')
            total=0
            for info in infos:
                relative(info.filename)
                need(info.filename not in self.members and not info.is_dir()
                     and not info.flag_bits&1 and not stat.S_ISLNK(info.external_attr>>16)
                     and info.compress_type in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED)
                     and 0<=info.file_size<=3*MIB,'ordinary bounded ZIP member')
                total+=info.file_size
                need(total<=16*MIB,'complete raw cap including index')
                with archive.open(info) as stream:data=stream.read(info.file_size+1)
                need(len(data)==info.file_size,'full member extent and CRC')
                self.members[info.filename]=data
            need(archive.testzip() is None,'all original CRC')
        index=self.json('CLOSED_MEMBER_INDEX.json')
        need(index['schema']=='forecast.closed-members.r1','original close schema')
        rows=index['files']
        need(type(rows) is list and len(rows)+1==len(self.members),'whole close inventory')
        need([r['path'] for r in rows]+['CLOSED_MEMBER_INDEX.json']==list(self.members),'exact original close order')
        for row in rows:
            need(set(row)=={'path','bytes','sha256'} and same(ident(self[row['path']]),
                 {k:row[k] for k in ('bytes','sha256')}),'complete member pin')
        self.index=index
        self.raw_total=total
        self.payload_total=total-len(self['CLOSED_MEMBER_INDEX.json'])

    def __getitem__(self,name):
        need(name in self.members,'required saved member '+name)
        return self.members[name]

    def json(self,name):return strict(self[name])


def original_inputs(archive,execution_binding_sha):
    freeze_raw=archive['inputs/source/SOURCE_FREEZE_R0.json']
    need(digest(freeze_raw)==R0_FREEZE,'immutable R0 source freeze')
    freeze=strict(freeze_raw)
    need(freeze['schema']=='gaussian-causal-forecast.source-freeze.r0','R0 freeze schema')
    source_names=set()
    for row in freeze['files']:
        name='inputs/source/'+row['path'];source_names.add(name)
        data=archive[name]
        need(same(ident(data),{k:row[k] for k in ('bytes','sha256')}),'all original source bytes')
        git=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
        need(git==row['computed_git_blob'],'original Git content identity')
    source_names.add('inputs/source/SOURCE_FREEZE_R0.json')
    need(len(source_names)==21 and {n for n in archive.members if n.startswith('inputs/source/')}==source_names,
         'all and only original 21 source files')
    protocol=archive.json('inputs/source/PROTOCOL_R0.json')
    need(digest(archive['inputs/source/PROTOCOL_R0.json'])==R0_PROTOCOL,'original protocol byte pin')
    need(protocol['planned_calls']['total_native_calls']==46 and protocol['execution_authorized_by_this_document'] is False,
         'retained source-only snapshot')
    binding_raw=archive['inputs/EXECUTION_BINDING_R1.private.json']
    need(digest(binding_raw)==execution_binding_sha,'independent execution binding pin')
    binding=strict(binding_raw)
    need(binding['schema']=='gaussian-forecast.execution-binding.r1'
         and binding['status']=='frozen_reviewed_for_one_execution','reviewed original binding')
    actual={n.removeprefix('inputs/'):ident(raw) for n,raw in archive.members.items()
            if n.startswith('inputs/') and n!='inputs/EXECUTION_BINDING_R1.private.json'}
    need(same(actual,binding['files']),'entire original execution input namespace')
    execution=archive.json('inputs/EXECUTION_PROTOCOL_R1.json')
    need(execution['schema']=='gaussian-forecast.execution-protocol.r1'
         and execution['source_protocol_sha256']==R0_PROTOCOL and execution['native_calls']==46
         and same(execution['foreign_buffer_exports'],[['f0',19329]])
         and same(execution['exports'],EXPORTS),'execution supplement and ABI extent')
    originals={}
    for name,(length,sha) in ORIGINALS.items():
        raw=archive['inputs/source/inputs/'+name]
        need(len(raw)==length and digest(raw)==sha,'fixed original captured fixture')
        originals[name]=raw
    return binding,execution,originals


def successful_process(archive,prefix,deadline):
    value=archive.json(prefix+'PROCESS_TERMINAL.private.json')
    intent=archive.json(prefix+'PROCESS_INTENT.private.json')
    identity=archive.json(prefix+'PROCESS_IDENTITY.private.json')
    need(same(value['returncode'],0) and value['failure'] is None and value['cleanup'] is None
         and value['leader_reaped'] is True and value['group_observed_empty'] is True
         and value['automatic_retries']==0 and 0<=value['elapsed_seconds']<=deadline,'original process terminal')
    need(intent['start_new_session'] is True and intent['automatic_retries']==0
         and intent['held_until_complete_group_observation'] is True
         and intent['escaping_descendant_isolation_qualified'] is False
         and intent['wall_seconds']==deadline,'held-leader original process intent')
    need(type(identity['pid']) is int and identity['pid']>1
         and identity['pid']==identity['pgid']==identity['sid'],'original group identity')
    observations=value['observations']
    need(len(observations)==2,'two complete final held-leader scans')
    for scan in observations:
        need(0<=scan['elapsed_seconds']<0.5 and 1<=scan['scanned_processes']<=65536
             and 0<scan['stat_bytes']<=8*MIB and len(scan['members'])==1,'complete bounded group observation')
        member=scan['members'][0]
        need(member['pid']==identity['pid'] and member['pgid']==member['sid']==identity['pid']
             and member['start_ticks']==identity['start_ticks'] and member['state']=='Z',
             'same exited unreaped leader, no other observed group member')
    stdout,stderr=archive[prefix+'stdout.bin'],archive[prefix+'stderr.bin']
    need(len(stdout)+len(stderr)<=(65536 if deadline==2 else 2*MIB),'original combined process output cap')
    return value,intent


def stored_runtime(archive,binding,record,artifact_allowed):
    env=archive.json('inputs/ENVIRONMENT_OBSERVATION.json')
    helper=archive.json('inputs/HELPER_STARTUP_OBSERVATION.json')
    cache=archive.json('inputs/BYTECODE_OBSERVATION.json')
    compiler=archive.json('inputs/COMPILER_SOURCE_INVENTORY.json')
    approved={}
    def add(path,row):
        pin={k:row[k] for k in ('bytes','sha256')}
        need(path not in approved or same(approved[path],pin),'consistent approved runtime identities')
        approved[path]=pin
    for row in (env['complete_stdlib_py_and_extension_inventory']+env['mapped_binary_files']
                +env['linker_dependencies']+helper['loaded_runtime_files']+helper['mapped_binary_files']
                +helper['site_pth_files']):add(row.get('resolved',row['path']),row)
    executable=env['python']['executable'];add(executable['resolved'],executable)
    for row in cache['cache_candidates']+cache['python_path_archives']:
        if row['exists']:add(row.get('resolved',row['path']),row)
    compiler_root=binding['compiler']['path'].rstrip('/')
    for row in compiler['files']:add(compiler_root+'/'+row['path'],row)
    inputs_root=binding['execution_root'].rstrip('/')+'/inputs'
    for name,row in binding['files'].items():add(inputs_root+'/'+name,row)
    if artifact_allowed:
        build=archive.json('evidence/BUILD_RECEIPT.private.json')
        add(binding['execution_root'].rstrip('/')+'/evidence/forecast.so',
            {'bytes':build['artifact_bytes'],'sha256':build['artifact_sha256']})
    need(same(record['python'],env['python']) and same(record['platform'],env['platform'])
         and same(record['affinity'],env['affinity']) and record['artifact_permitted'] is artifact_allowed,
         'stored process/runtime identity')
    need(len(record['loaded_files'])<=512 and len(record['mapped_files'])<=128,'saved runtime row bounds')
    for row in record['loaded_files']+record['mapped_files']:
        need(row['resolved'] in approved and same({k:row[k] for k in ('bytes','sha256')},approved[row['resolved']]),
             'saved loaded/mapped full byte identity')
    need(len({row['module'] for row in record['loaded_files']})==len(record['loaded_files'])
         and len({row['resolved'] for row in record['mapped_files']})==len(record['mapped_files']),
         'unique saved module/map inventory')
    return {r['module'] for r in record['loaded_files']}


def original_guards(archive,binding):
    before=archive.json('custody/INPUT_ENVIRONMENT_BEFORE.private.json')
    after=archive.json('custody/INPUT_ENVIRONMENT_AFTER.private.json')
    expected={'commit':COMPILER,'files':3546,'bytes':97229285,'sha256':COMPILER_INVENTORY}
    for record,allowed in ((before,False),(after,True)):
        need(same(record['payloads'],binding['files']) and same(record['compiler'],expected),'full stored source/compiler guard')
        stored_runtime(archive,binding,record['environment'],allowed)
        need(record['environment']['stdlib_files']==binding['runtime']['stdlib_count'],'full stdlib count guard')
    raw=archive['inputs/COMPILER_SOURCE_INVENTORY.json']
    need(digest(raw)==COMPILER_INVENTORY,'whole compiler inventory original bytes')
    compiler=strict(raw)
    names=[row['path'] for row in compiler['files']]
    need(names==sorted(set(names),key=PurePosixPath) and len(names)==3546
         and sum(row['bytes'] for row in compiler['files'])==97229285
         and compiler['commit']==COMPILER,'Path-component ordering, whole compiler count/bytes')
    for name in names:relative(name)
    for role,file in (('environment','ENVIRONMENT_OBSERVATION.json'),('helper','HELPER_STARTUP_OBSERVATION.json'),
                      ('bytecode','BYTECODE_OBSERVATION.json')):
        need(same(ident(archive['inputs/'+file]),binding['runtime'][role]),'entire observed runtime document')
    need(same(ident(raw),binding['compiler']['inventory']),'binding/compiler full inventory relation')
    need(before['compiler']==after['compiler'] and same(before['payloads'],after['payloads']),
         'unchanged original source/compiler before-after')


def original_build(archive,binding):
    calls=archive.json('evidence/COMPILER_CALLS.json')
    expected={name+suffix:count for name,count in
        (('assemble_program',1),('emit_program_machine',2),('compile_program_machine',1),('verify_program',5))
        for suffix in ('_entered','_returned')}
    need(same(calls,expected),'all explicit and implicit original compiler calls')
    core=archive.json('evidence/CANONICAL_CORE.json')
    need(core['schema']=='hepta.hia.program.v9' and core['module']=='gaussian_pairwise_forecast'
         and [f['name'] for f in core['functions']]==FUNCTIONS,'whole canonical program identity')
    need(sum(len(f['blocks']) for f in core['functions'])==118
         and sum(len(b['ops'])+1 for f in core['functions'] for b in f['blocks'])==735,'canonical graph shape')
    machine=archive.json('evidence/MACHINE_ABI_BEFORE_CHECK.json')
    build=archive.json('evidence/BUILD_RECEIPT.private.json')
    profile='hepta.hia.program.direct-linux-x86_64-borrowed-bytes.v1'
    need(same(machine['exports'],EXPORTS) and machine['profile']==profile
         and same(machine['foreign_buffer_exports'],[['f0',19329]]),'recorded precheck ABI')
    for name,key in (('MACHINE_OBJECT.o','object'),('MACHINE_TEXT.bin','text')):
        need(same(ident(archive['evidence/'+name]),machine[key]),'complete emitted object/text')
    need(build['schema']=='hepta.hia.program.direct-native.v1' and build['ok'] is True
         and build['status']=='native_emitted_not_executed' and build['kind']=='shared'
         and build['profile']==profile and build['target']=='x86_64-unknown-linux-gnu'
         and same(build['exports'],EXPORTS) and same(build['foreign_buffer_exports'],[['f0',19329]])
         and build['claims']['native_execution_qualified'] is False
         and build['parent_death_guarded_linker'] is True,'original official build receipt')
    need(build['core_sha256']==digest(archive['evidence/CANONICAL_CORE.json'])
         and build['object_sha256']==digest(archive['evidence/MACHINE_OBJECT.o'])
         and build['machine_text_sha256']==digest(archive['evidence/MACHINE_TEXT.bin']),
         'canonical/object/text receipt bytes')
    artifact=ident(archive['evidence/forecast.so'])
    need(same(artifact,{'bytes':build['artifact_bytes'],'sha256':build['artifact_sha256']})
         and artifact['bytes']<=MIB,'complete original linked artifact')
    abi=build['binary_inventory']
    need(abi['schema']=='hepta.elf-shared-abi.v1' and abi['format']=='ELF64' and abi['machine']==62
         and abi['kind']=='ET_DYN' and same(abi['dynamic_exports'],EXPORTS)
         and abi['source_exports_rechecked'] is True,'official checked dynamic ABI')
    imports=abi['unresolved_imports']
    need(imports==sorted(set(imports)) and set(imports)<=
         {'abort','calloc','malloc','free','memset','memcpy','memmove'},'bounded original owned libc imports')
    commands=archive.json('evidence/LINK_COMMANDS.private.json')
    need(len(commands)==2,'two original linker subprocesses')
    for command in commands:
        need(command['status']=='completed' and same(command['returncode'],0)
             and command['process_guard']['profile']=='linux-pdeathsig-sigkill-exec-v1','bounded original linker terminal')
    need(commands[0]['argv'][1:]==['--version'] and build['toolchain']['mode']=='gnu-ld'
         and build['toolchain']['sha256']==binding['linker']['sha256'],'frozen GNU ld identity')
    need(archive['evidence/forecast.so'][:6]==b'\x7fELF\x02\x01'
         and int.from_bytes(archive['evidence/forecast.so'][16:18],'little')==3,
         'whole original ET_DYN, never loaded by this reader')
    return artifact,calls,build


def audit_case(archive,binding,expected,panel,artifact):
    ordinal=expected['ordinal'];base=f'evidence/calls/{ordinal:02d}/'
    need(same(panel['ordinal'],ordinal) and same(panel['repeat'],expected['repeat'])
         and panel['name']==expected['name'] and panel['classification']==expected['classification']
         and same(panel['core_expected'],expected['code'])
         and same(panel['out_length'],expected['out_length'])
         and same(panel['work_length'],expected['work_length']),'frozen case labels and typed lengths')
    raw=expected['source']
    need(panel['input_file']==f'{ordinal:02d}.input.bin'
         and same({'bytes':panel['source_bytes'],'sha256':panel['source_sha256']},ident(raw))
         and archive['evidence/panel/'+panel['input_file']]==raw,'independently rebuilt complete input')
    if expected['code']==0:
        need(same(panel['expected'],expected['expected']),'whole independent per-node and output oracle')
    else:
        need(same(panel['expected']['core_rejection'],expected['code'])
             and type(panel['expected']['reason']) is str,'independently checked refusal code')
    request=archive.json(base+'CALL_REQUEST.json')
    want={'schema':'forecast.native-one-request.r1','ordinal':ordinal,'panel_input':panel['input_file'],
          'source':ident(raw),'output_bytes':expected['out_length'],'work_bytes':expected['work_length'],
          'artifact':artifact}
    need(same(request,want),'native request excludes oracle data and binds artifact/source')
    terminal,intent=successful_process(archive,base,2)
    need(same(intent['env'],binding['child_environment']) and intent['cwd']==binding['execution_root'],
         'full original native process environment')
    before_parts={'source':raw,'output':b'\xa5'*expected['out_length'],'work':b'\xa5'*expected['work_length']}
    after={}
    for name,payload in before_parts.items():
        original=b'\xc7'*32+payload+b'\xc7'*32
        need(archive[base+name+'_before.bin']==original,'full original allocated before bytes')
        after[name]=archive[base+name+'_after.bin']
        need(len(after[name])==len(original) and after[name][:32]==original[:32]
             and after[name][-32:]==original[-32:],'entire live allocation redzones')
        if name in ('source','work'):need(after[name]==original,'complete model/state/work unchanged')
    wanted_output=(expected['expected']['probability_bits'].to_bytes(8,'little') if expected['code']==0
                   else before_parts['output'])
    need(after['output']==b'\xc7'*32+wanted_output+b'\xc7'*32,'all actual output bytes, including rejection sentinel')
    entered=archive.json(base+'CALL_ENTERED.json');returned=archive.json(base+'CALL_RETURN.json')
    child=archive.json(base+'NATIVE_CHILD_RESULT.json')
    needed_return={0:8,10:0xffffffff,11:0xfffffffd}[expected['code']]
    need(same(entered['ordinal'],ordinal) and same(entered['native_entered'],1)
         and entered['artifact_sha256']==artifact['sha256']
         and same((entered['source_bytes'],entered['output_bytes'],entered['work_bytes']),
                  (len(raw),expected['out_length'],expected['work_length']))
         and entered['zero_work_has_independent_live_redzone_allocation'] is True
         and entered['unsafe_alias'] is False,'original call boundary record')
    need(same(returned['ordinal'],ordinal) and same(returned['native_entered'],1)
         and same(returned['native_returned'],1) and returned['raw_return']==str(needed_return)
         and same(returned['abi_status'],0) and same(returned['result_u32'],needed_return)
         and returned['source_unchanged'] is True and returned['all_redzones_unchanged'] is True,
         'original observed ABI/core return and retained source')
    for key in ('native_elapsed_ns','native_cpu_ns'):
        need(type(returned[key]) is str and returned[key].isdecimal()
             and 0<=int(returned[key])<=2_000_000_000,'bounded original per-call cost')
    need(child['status']=='returned_pending_parent' and same(child['ordinal'],ordinal)
         and same(child['native_entered'],1) and same(child['native_returned'],1)
         and child['source_and_redzones_ok'] is True,'original complete child custody result')
    need(same(archive.json(base+'PARENT_COUNTS.json'),{'native_entered':ordinal+1,'native_returned':ordinal+1}),
         'monotone actual original counts')
    for filename,allowed in (('RUNTIME_BEFORE.private.json',False),('RUNTIME_AFTER.private.json',True)):
        modules=stored_runtime(archive,binding,archive.json(base+filename),allowed)
        need(not any(m=='forecast_reference' or m=='materialize_panel' or m=='hepta' or m.startswith('hepta.')
                     for m in modules),'native child did not import compiler or oracle')
    return {'ordinal':ordinal,'name':expected['name'],'repeat':expected['repeat'],'core_expected':expected['code'],
        'probability_bits':None if expected['code'] else expected['expected']['probability_bits'],
        'source':ident(raw),'actual_return':returned['raw_return'],'allocated_output':ident(after['output']),
        'allocated_workspace':ident(after['work']),'native_elapsed_ns':returned['native_elapsed_ns'],
        'native_cpu_ns':returned['native_cpu_ns'],'child_wall_seconds':terminal['elapsed_seconds']}


def select_original(document,steps):
    need(type(steps) is list and 1<=len(steps)<=16,'frozen terminal selector extent')
    value=document
    for step in steps:
        need(type(step) is dict and len(step)==1,'exact selector operation')
        if 'key' in step:
            need(type(value) is dict and type(step['key']) is str and step['key'] in value,'original terminal field')
            value=value[step['key']]
        elif 'index' in step:
            need(type(value) is list and type(step['index']) is int and 0<=step['index']<len(value),'terminal array index')
            value=value[step['index']]
        else:
            need(same(step,{'strict_json':True}) and type(value) is str,'decode original nested JSON string')
            value=strict(value)
    return value


def authority(review,original_files,archive_identity):
    contract=review['terminal_contract']
    need(contract['status']=='frozen_against_actual_control_schema_before_execution',
         'actual API terminal schema must be frozen, no guessed success adapter')
    expectations={'controller_exit':0,'controller_output_complete':True,'provider_exit':0,
                  'provider_status':'succeeded','provider_stopped':True,'provider_group_alive':False}
    need(set(contract['checks'])==set(expectations),'all original control/provider terminal layers')
    for name,expected in expectations.items():
        test=contract['checks'][name]
        need(set(test)=={'file','selector'} and test['file'] in original_files,'fixed original terminal document')
        observed=select_original(strict(original_files[test['file']]),test['selector'])
        need(same(observed,expected),'original authoritative '+name)
    anchors=contract['identity_equalities']
    need(type(anchors) is list and len(anchors)>=2,'original submit/run/terminal identity relations')
    for pair in anchors:
        need(type(pair) is list and len(pair)==2,'identity pair')
        values=[select_original(strict(original_files[part['file']]),part['selector']) for part in pair]
        need(same(values[0],values[1]) and type(values[0]) is str and bool(values[0]),'same original provider/request identity')
    artifact=contract['archive']
    need(artifact['file'] in original_files,'original provider artifact record')
    doc=strict(original_files[artifact['file']])
    need(same(select_original(doc,artifact['bytes_selector']),archive_identity['bytes'])
         and same(select_original(doc,artifact['sha256_selector']),archive_identity['sha256']),
         'original provider artifact matches complete local ZIP')
    return {'original_controller_exit':0,'original_provider_exit':0,'original_provider_stopped':True,
            'original_provider_group_alive':False,'original_archive_identity_bound':True}


def audit(archive,binding_sha,math_module):
    need(not any('FAILURE' in name for name in archive.members),'no original failure artifact')
    binding,protocol,originals=original_inputs(archive,binding_sha)
    original_guards(archive,binding)
    artifact,compiler,build=original_build(archive,binding)
    expected=math_module.schedule(originals)
    panel=archive.json('evidence/panel/PANEL.json')
    need(panel['schema']=='gaussian-causal-forecast.predeclared-panel.r0' and len(panel['cases'])==46,
         'original full panel schema')
    for key,value in (('distinct_positive_cases',6),('positive_native_calls',12),('negative_native_calls',34),
                      ('total_native_calls',46),('native_execution_by_materializer',0),('new_state_generation',0),
                      ('new_observations',0),('old_transition_execution',0),('unsafe_alias_call',0),('original_owner_or_adoption',0)):
        need(same(panel[key],value),'panel scope/count '+key)
    need(same(panel['reference_arithmetic_actual'],math_module.COUNTS),'independent full reference operation counts')
    need(sum(math_module.COUNTS.values())<=1000000,'whole independent arithmetic budget')
    cases=[audit_case(archive,binding,row,stored,artifact) for row,stored in zip(expected,panel['cases'])]
    first={row['name']:row for row in expected if row['repeat']==0 and row['code']==0}
    bits=lambda name:first[name]['expected']['probability_bits']
    need(bits('original_seed')==int.from_bytes(originals['native_t1.bin'][136:144],'little'),
         'saved first-observation forecast equality without a step call')
    need(bits('original_t1')==bits('metadata_sequence_max')==bits('changed_weight_same_tag')
         and bits('original_t64')==bits('t64_history_high_bit'),'declared metadata independence only')
    result=archive.json('evidence/DRIVER_RESULT.json')
    need(result['status']=='passed_pending_outer' and same(result['native_counts'],{'native_entered':46,'native_returned':46})
         and same(result['compiler_counts'],compiler) and same(result['reference_arithmetic'],math_module.COUNTS)
         and same(result['inputs_before'],binding['files']) and same(result['inputs_after'],binding['files'])
         and same(result['artifact'],artifact) and len(result['cases'])==46,'whole original driver result')
    for row,stored in zip(cases,result['cases']):
        need(stored['ordinal']==row['ordinal'] and stored['name']==row['name'] and stored['repeat']==row['repeat']
             and same(stored['source'],row['source']) and stored['actual']['raw_return']==row['actual_return']
             and same(stored['output_complete'],row['allocated_output'])
             and same(stored['work_complete'],row['allocated_workspace']),'driver/capture complete relations')
    for key in ('new_observations','state_transitions','Core_VM','fits','owner_adoptions','unsafe_alias_calls'):
        need(same(result[key],0),'original zero scope '+key)
    worker=archive.json('custody/GUARDED_WORKER_RESULT.json')
    need(worker['success_pending_outer'] is True and same(worker['driver_executions'],1)
         and worker['driver_error'] is None and worker['after_guard_error'] is None,'original guarded worker')
    terminal,intent=successful_process(archive,'custody/',180)
    need(same(intent['env'],binding['child_environment']) and intent['cwd']==binding['execution_root'],'original worker env')
    log_bytes=sum(len(data) for name,data in archive.members.items() if name.endswith(('/stdout.bin','/stderr.bin')))
    for command in archive.json('evidence/LINK_COMMANDS.private.json'):
        for name in ('stdout','stderr'):
            captured=bytes.fromhex(command[name+'_hex'])
            need(command[name+'_complete'] is True and same(command[name+'_total_bytes'],len(captured)),
                 'complete original raw linker output')
            log_bytes+=len(captured)
    need(log_bytes<=2*MIB,'entire captured stdout/stderr combined cap including linker outputs')
    return {'scope':'independent_saved_bytes_and_exact_RNE_not_new_native_execution',
        'native_calls_observed_original':46,'positive_observed_original':12,'negative_observed_original':34,
        'source_protocol_sha256':R0_PROTOCOL,'original_compiler_counts':compiler,
        'independent_arithmetic_operations':dict(math_module.COUNTS),'cases':cases,
        'all_original_state_model_bytes_unchanged':True,'empty_work_allocation_complete':True,
        'new_candidate_imports':0,'new_compiler_calls':0,'new_VM_calls':0,'new_native_calls':0,
        'new_observations':0,'old_state_transitions':0,'fits':0,'owner_adoptions':0,
        'runtime_guards_reviewed_from_original_saved_records_not_reexecuted':True,
        'finite_46_case_qualification_not_universal_backend_or_owner_proof':True}


def main(args):
    global OUTPUT_OWNED
    need(sys.flags.isolated==sys.flags.no_site==sys.flags.ignore_environment==1 and sys.dont_write_bytecode,
         'isolated read-only reviewer invocation')
    signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.signal(signal.SIGXCPU,signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU})
    signal.setitimer(signal.ITIMER_REAL,90)
    resource.setrlimit(resource.RLIMIT_CPU,(60,65));resource.setrlimit(resource.RLIMIT_AS,(512*MIB,512*MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*MIB,4*MIB));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    spec_path=Path(args.review_binding)
    raw=read_original(spec_path,{'bytes':args.review_binding_bytes,'sha256':args.review_binding_sha256},2*MIB)
    spec=strict(raw)
    need(spec['schema']=='forecast.saved-review-binding.r1' and spec['status']=='frozen_reviewed_for_one_read',
         'independently frozen saved-reader input contract')
    root=spec_path.parent
    original_files={}
    for name,row in spec['original_files'].items():
        relative(name);original_files[name]=read_original(root/name,row)
    need('CLOSED_RAW.zip' in original_files and 'OUTER_RESULT.json' in original_files,'both complete primary outputs')
    current=Path(__file__).resolve().parent
    need(set(spec['reader_sources'])=={'review_saved_r1.py','saved_numeric_r1.py'},'two exact independent reader sources')
    for name,row in spec['reader_sources'].items():read_original(current/name,row,2*MIB)
    sys.path.insert(0,str(current))
    import saved_numeric_r1 as independent
    need(Path(independent.__file__).resolve()==current/'saved_numeric_r1.py','explicit independent arithmetic module')
    archive=Archive(original_files['CLOSED_RAW.zip'])
    output=Path(args.output)
    need(output.is_absolute() and not output.exists() and not output.is_symlink() and output.parent.is_dir(),
         'create-only independent review output')
    output.mkdir(mode=0o700)
    OUTPUT_OWNED=True
    outer=strict(original_files['OUTER_RESULT.json'])
    need(outer['status']=='passed_pending_authoritative_exit' and same(outer['worker_exit'],0)
         and outer['worker_reaped'] is True and outer['worker_group_observed_empty'] is True
         and outer['error'] is None and outer['custody_error'] is None and outer['cancellation'] is None
         and outer['binding_sha256']==spec['execution_binding_sha256']
         and same(outer['native_counts'],{'native_entered':46,'native_returned':46}),'actual outer result')
    arc=outer['archive']
    need(same({k:arc[k] for k in ('bytes','sha256')},ident(original_files['CLOSED_RAW.zip']))
         and arc['members']==len(archive.members) and arc['raw_payload_bytes']==archive.payload_total
         and arc['full_member_readback'] is True,'outer complete closure receipt')
    terminals=authority(spec,original_files,ident(original_files['CLOSED_RAW.zip']))
    # Authoritative success is a prerequisite to the positive numerical audit.
    # Unknown or failed original execution does not reach schedule/evaluate.
    report=audit(archive,spec['execution_binding_sha256'],independent)
    # Re-read all original bytes after numerical review. Never write to them.
    for name,row in spec['original_files'].items():
        need(read_original(root/name,row)==original_files[name],'original input unchanged after saved review')
    for name,row in spec['reader_sources'].items():read_original(current/name,row,2*MIB)
    report.update(schema='forecast.independent-saved-review-result.r1',status='passed_pending_reader_exit',
        original_terminal_layers=terminals,original_archive=ident(original_files['CLOSED_RAW.zip']),
        assertions_so_far=ASSERTIONS,wall_before_result_seconds=time.monotonic()-START,
        CPU_before_result_seconds=time.process_time(),max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    result=canonical(report);write_new(output/'RESULT.json',result)
    write_new(output/'FINAL.json',canonical({'schema':'forecast.saved-review-final.r1','result':ident(result),
        'original_input_after_pins':spec['original_files'],'reader_source_after_pins':spec['reader_sources'],
        'authoritative_original_terminal_required_and_checked':True,'new_native_calls':0,'new_scientific_runs':0}))
    for name,row in spec['reader_sources'].items():read_original(current/name,row,2*MIB)
    need(read_original(spec_path,{'bytes':args.review_binding_bytes,'sha256':args.review_binding_sha256},2*MIB)==raw,
         'reader binding unchanged after final receipt')
    sync_dir(output);sync_dir(output.parent)
    need(time.monotonic()-START<90,'final receipt and fsync within original reader deadline')
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--review-binding',required=True)
    parser.add_argument('--review-binding-bytes',required=True,type=int)
    parser.add_argument('--review-binding-sha256',required=True)
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    try:main(args)
    except BaseException as error:
        traceback.print_exc()
        destination=Path(args.output)
        try:
            if OUTPUT_OWNED and destination.is_dir() and not (destination/'FAILURE.json').exists():
                write_new(destination/'FAILURE.json',canonical({'type':type(error).__name__,'error':str(error),
                    'traceback':traceback.format_exc(),'assertions_completed':ASSERTIONS,
                    'candidate_imports':0,'native_calls':0,'scientific_runs':0}))
        except BaseException:pass
        raise SystemExit(1)
