#!/usr/bin/env python3
"""Independent byte/namespace/lifecycle joins only; imports no project module.

Reads all saved physical and logical bytes.  It does not reconstruct roots,
evaluate models, re-run either child, or certify continuous optimization.
"""
from pathlib import Path, PurePosixPath
import hashlib, io, json, math, os, re, stat, struct, sys, zipfile, zlib

B = Path('/workspace/library-files/hepta_private_ci_29c216_restored')
R = Path('/workspace/library-files/hepta_private_ci_29c216_recovery2')
OUTER = B / 'q4_joint_policy_parameter_local_v3'
A = OUTER / 'actual_v1'
S = B / 'ndu_theory/q4_joint_policy_parameter_owner_recovery_v3/source_package'
D = B / 'ndu_theory/q4_joint_policy_parameter_owner_recovery_v3_delivery'
DEST = R / 'runtime_hia/joint_v3_actual_peer_v1'
MF = '4826e816cc33eb8e6dcea225a4ff561e0eefe6b7e89655737db1aab52d8a724f'
MMF = '27e7e98ca147004fddfbd748a436093b05eb564f3559d665c4725dc1c8b53e98'
TASK = 'ndu-q4-joint-policy-parameter-29c21622-v3'
CHECKS = []
READSET = {}
ZIP_READS = {}

def require(test, label):
    if not test:
        raise ValueError(label)
    CHECKS.append(label)

def encode(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)

def equal(x, y, label):
    def same(a, b):
        if type(a) is not type(b):
            return False
        if isinstance(a, dict):
            return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
        if isinstance(a, (list, tuple)):
            return len(a) == len(b) and all(same(v, w) for v, w in zip(a, b))
        return a == b
    require(same(x, y), label)

def integer(x, label, upper=None):
    require(type(x) is int and x >= 0 and (upper is None or x <= upper), label)
    return x

def pairs(xs):
    out = {}
    for k, v in xs:
        if k in out:
            raise ValueError('duplicate JSON key: ' + k)
        out[k] = v
    return out

def finite(s):
    x = float(s)
    if not math.isfinite(x):
        raise ValueError('nonfinite JSON number')
    return x

def parse(b):
    return json.loads(b, object_pairs_hook=pairs, parse_float=finite,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))

def pin(b):
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}

def check_pin(x, label):
    require(type(x) is dict and set(x) == {'bytes', 'sha256'}, label + '.keys')
    integer(x['bytes'], label + '.bytes')
    require(type(x['sha256']) is str and re.fullmatch('[0-9a-f]{64}', x['sha256']) is not None, label + '.sha256')

def token(s):
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_nlink]

def read(p):
    p = Path(p)
    require(p.is_absolute() and p.resolve() == p, 'canonical path ' + str(p))
    st = p.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_uid == os.geteuid(), 'owned single regular ' + str(p))
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        t = os.fstat(fd)
        chunks = []
        while True:
            b = os.read(fd, 1 << 20)
            if not b:
                break
            chunks.append(b)
        after = os.fstat(fd)
    finally:
        os.close(fd)
    b = b''.join(chunks)
    equal(token(st), token(t), 'open token ' + str(p))
    equal(token(t), token(after), 'EOF token ' + str(p))
    equal(token(t), token(p.lstat()), 'current token ' + str(p))
    require(len(b) == t.st_size, 'complete file ' + str(p))
    entry = {'pin': pin(b), 'token': token(t)}
    if str(p) in READSET:
        equal(entry, READSET[str(p)], 'repeat byte identity ' + str(p))
    READSET[str(p)] = entry
    return b

def obj(p):
    return parse(read(p))

def inventory(root):
    root = Path(root)
    require(root.resolve() == root and root.is_dir(), 'inventory root ' + str(root))
    out = {}
    for p in sorted(root.rglob('*')):
        require(not p.is_symlink(), 'no symlink ' + str(p))
        if p.is_dir():
            continue
        read(p)
        out[p.relative_to(root).as_posix()] = READSET[str(p)]
    return out

def pins(inv):
    return {k: v['pin'] for k, v in inv.items()}

def safe_name(n):
    return type(n) is str and n and not n.endswith('/') and '\\' not in n and '\x00' not in n and not n.startswith('/') and all(x not in ('', '.', '..') for x in n.split('/')) and str(PurePosixPath(n)) == n

def zip_members(raw, label):
    require(len(raw) >= 22 and raw[-22:-18] == b'PK\x05\x06', label + '.EOCD at EOF')
    tail = struct.unpack('<4s4H2LH', raw[-22:])
    require(tail[1:3] == (0, 0) and tail[3] == tail[4] and tail[7] == 0, label + '.single disk no comment')
    require(tail[5] + tail[6] == len(raw) - 22, label + '.central extent')
    records, contents = {}, {}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        ii = z.infolist()
        require(len(ii) == tail[4] and len({i.filename for i in ii}) == len(ii), label + '.unique full namespace')
        for i in ii:
            require(safe_name(i.filename) and not i.is_dir() and not i.flag_bits & 1, label + '.member ' + i.filename)
            data = z.read(i)
            require(len(data) == i.file_size and zlib.crc32(data) & 0xffffffff == i.CRC, label + '.CRC ' + i.filename)
            records[i.filename] = {'pin': pin(data), 'crc32': i.CRC, 'compressed_bytes': i.compress_size, 'compression': i.compress_type}
            contents[i.filename] = data
        require(z.testzip() is None, label + '.all CRC')
    ZIP_READS[label] = {'pin': pin(raw), 'members': records}
    return contents

def source(root, expected, expected_count):
    inv = inventory(root)
    mraw = read(root / 'SOURCE_MANIFEST.json')
    require(pin(mraw)['sha256'] == expected, 'source MF ' + str(root))
    m = parse(mraw)
    require(type(m['files']) is dict, 'source file map ' + str(root))
    equal(sorted(inv), sorted([*m['files'], 'SOURCE_MANIFEST.json']), 'source namespace ' + str(root))
    require(len(inv) == expected_count, 'source count ' + str(root))
    for n, p in m['files'].items():
        require(safe_name(n), 'source safe name ' + n)
        check_pin(p, 'source pin ' + n)
        equal(inv[n]['pin'], p, 'source payload ' + str(root / n))
    return inv

def snapshot_pair(before, after, expected, label):
    equal(obj(before), expected, label + '.before')
    equal(obj(after), expected, label + '.after')
    equal(read(before), read(after), label + '.identical raw')

def run():
    current = inventory(A)
    require(len(current) == 287, 'actual physical 287 files')
    fm = obj(A / 'FINAL_OUTPUT_MANIFEST.json')
    require(fm['passed'] is True and fm['complete_prefix_preserved'] is True and fm['root_actual_admission'] is None, 'final manifest scope')
    expected_names = set(current) - {'FINAL_OUTPUT_MANIFEST.json', 'RECEIPT.json'}
    equal(sorted(fm['files']), sorted(expected_names), 'final manifest exact 285 names')
    for n, record in fm['files'].items():
        equal(record, current[n], 'final physical pin/token ' + n)
    equal(fm['total_bytes'], sum(current[n]['pin']['bytes'] for n in expected_names), 'final physical total')

    src = source(S, MF, 27)
    installed = source(A / 'carrier_source', MF, 27)
    mathsrc = source(A / 'raw/math_source', MMF, 39)
    equal(pins(src), pins(installed), 'installed carrier complete source bytes')
    sraw = read(D / 'SOURCE_ORIGINALS.zip')
    equal(pin(sraw), {'bytes':975851, 'sha256':'87246d4d8a8e12739368d3d35729b0f791da234741c5607af7cf5458c208c1a8'}, 'frozen source archive')
    szip = zip_members(sraw, 'carrier_source_zip')
    equal({k:pin(v) for k,v in szip.items()}, pins(src), 'carrier ZIP exact full source')
    equal(read(A / 'raw/inputs/CARRIER_SOURCE.zip'), sraw, 'saved carrier archive raw')
    mraw = read(S / 'provenance/MATH_SOURCE.zip')
    mzip = zip_members(mraw, 'math_source_zip')
    equal({k:pin(v) for k,v in mzip.items()}, pins(mathsrc), 'math ZIP exact full source')
    iraw = read(S / 'provenance/INPUTS.zip')
    izip = zip_members(iraw, 'parent_inputs_zip')
    inputs = inventory(A / 'raw/parent_inputs')
    equal({k:pin(v) for k,v in izip.items()}, pins(inputs), 'three complete parent inputs')
    equal(sorted(inputs), ['FIXED_INPUTS.json','JOINT_INPUT.json','PHYSICAL_INPUT.original.json'], 'exact input namespace')

    normal = obj(OUTER / 'EXTERNAL_NORMAL.json')
    external = obj(OUTER / 'EXTERNAL_PROCESS.json')
    tool = obj(OUTER / 'ROOT_EXEC_ORIGINALS.json')
    plan = obj(OUTER / 'ROOT_PLAN.json')
    pplan = pin(read(OUTER / 'ROOT_PLAN.json'))
    argv = ['/usr/bin/timeout','--signal=TERM','--kill-after=5s','590s',
            '/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3',
            '-E','-s','-S','-B','-u',str(S/'RUN_OWNER.py'),'--out',str(A),'--source-sha',MF,
            '--source-zip',str(D/'SOURCE_ORIGINALS.zip'),'--review',str(OUTER/'ROOT_PLAN.json'),'--review-sha',pplan['sha256']]
    equal(normal['argv'], argv, 'canonical explicit local argv')
    equal(external['argv'], argv, 'external process argv')
    equal(normal['root_plan'], pplan, 'normal root plan pin')
    equal(external['normal'], pin(read(OUTER/'EXTERNAL_NORMAL.json')), 'process normal pin')
    require(normal['cwd'] == '/' and normal['new_namespace'] == str(A), 'normal cwd namespace')
    equal([normal['wall_timeout_seconds'],normal['kill_after_seconds']],[590,5], 'external timeout limits')
    equal([external['returncode'],external['outer_timeout']],[0,False], 'external terminal success')
    integer(external['elapsed_ns'], 'external elapsed', 600_000_000_000)
    equal(parse(tool['terminal_original']['output']), external, 'actual tool terminal full process')
    equal(tool['terminal_original']['exit_code'], 0, 'tool terminal exit0')
    equal([tool['request']['workdir'],tool['request']['shell'],tool['request']['login']],['/','/bin/bash',False], 'actual tool shell')
    require(str(OUTER) in tool['request']['cmd'] and "subprocess.Popen(n['argv']" in tool['request']['cmd'] and 'p.wait(timeout=600)' in tool['request']['cmd'], 'actual wrapper fixed normal and bounded wait')
    equal(tool['start_original']['session_id'], 86785, 'actual known exec session')
    equal(tool['start_original']['output'], '', 'initial empty captured output')
    for o in tool['observations_original']:
        equal(o['session_id'],86785,'same original session')
        equal(o['output'],'','complete intermediate output')
    require(plan['approved'] is True and set(plan['flags']) == {'exact_sources_and_inputs_reviewed','explicit_runtime_profile_reviewed','full_preservation_and_resources_reviewed','mechanical_reader_binding_authorized'} and all(v is True for v in plan['flags'].values()), 'exact root approval flags')
    equal([plan['runtime_kind'],plan['provider'],plan['account'],plan['resource_profile'],plan['future_actual']], ['root_local_process',None,None,None,None], 'explicit local noncloud plan')
    equal([plan['carrier_manifest_sha256'],plan['math_manifest_sha256'],plan['output_directory'],plan['task']], [MF,MMF,str(A),TASK], 'root plan complete identities')
    equal(plan['carrier_source_archive'], pin(sraw), 'root plan carrier ZIP')
    equal(plan['math_source_archive'], pin(mraw), 'root plan math ZIP')
    equal(plan['parent_inputs_archive'], pin(iraw), 'root plan input ZIP')
    equal(plan['entry'], src['RUN_OWNER.py']['pin'], 'root plan entry pin')
    equal(read(A/'raw/inputs/ROOT_PLAN.json'), read(OUTER/'ROOT_PLAN.json'), 'root review full saved raw')

    receipt = obj(A/'RECEIPT.json')
    for stream in ('stdout','stderr'):
        b = read(OUTER / ('EXTERNAL_'+stream.upper()+'.original'))
        equal(external[stream],pin(b),'external complete '+stream)
        equal(b,read(A/'RECEIPT.json') if stream=='stdout' else b'', 'external raw '+stream)
    equal(receipt['manifest'], pin(read(A/'FINAL_OUTPUT_MANIFEST.json')), 'owner receipt manifest')
    equal(receipt['owner_process'], pin(read(A/'raw/meta/OWNER_PROCESS.json')), 'owner receipt process')
    require(receipt['passed'] is True and receipt['root_actual_admission'] is None and receipt['external_exec_and_full_logs_required'] is True,'owner receipt boundary')
    owner = obj(A/'raw/meta/OWNER_PROCESS.json')
    request = obj(A/'raw/meta/OWNER_REQUEST.json')
    equal(request['argv'], argv[10:], 'owner argv external suffix')
    equal(request['root_plan'], pplan,'owner root plan join')
    equal(request['python_executable'],argv[4],'owner python')
    require(request['h_or_cloud_actual_claimed'] is False and request['self_reported_identity_requires_external_exec_join'] is True,'owner identity scope')
    equal(request['cwd'],'/','owner cwd')
    for x in (fm,receipt,owner,request):
        equal(x['task'],TASK,'task identity')
        equal(x['runtime_kind'],'root_local_process','runtime identity')
    equal(owner['started_ns'],request['started_ns'],'owner started join')
    equal([owner['work_seconds'],owner['close_seconds'],owner['absolute_seconds'],owner['cpu'],owner['as']], [550,20,570,[90,240],[805306368,805306368]], 'owner actual resource limits')
    require(owner['passed'] is True and owner['errors']==[] and owner['alarm'] is None and owner['root_actual_admission'] is None and owner['h_or_cloud_qualification'] is None,'owner success scope')
    require(owner['mechanical_rule_preapproved_not_future_human_observation'] is True,'mechanical authorization scope')
    require(owner['started_ns'] + owner['elapsed_ns'] <= owner['close_deadline_ns'] <= owner['started_ns'] + 570_000_000_000,'owner within nonextended absolute')
    snapshots = {'carrier':installed,'mathematics':mathsrc}
    snapshot_pair(A/'raw/meta/OWNER_SOURCE_BEFORE.json',A/'raw/meta/OWNER_SOURCE_AFTER.json',src,'original full source')
    snapshot_pair(A/'raw/meta/INSTALLED_SOURCE_BEFORE.json',A/'raw/meta/INSTALLED_SOURCE_AFTER.json',snapshots,'installed full source')
    expected_inputs = {key:{'path':str(path),**READSET[str(path)]} for key,path in [('archive',D/'SOURCE_ORIGINALS.zip'),('review',OUTER/'ROOT_PLAN.json')]}
    snapshot_pair(A/'raw/meta/OWNER_INPUTS_BEFORE.json',A/'raw/meta/OWNER_INPUTS_AFTER.json',expected_inputs,'owner original inputs')

    roledata = {}
    for role in ('producer','reader'):
        base=A/'raw'/role
        inv=inventory(base)
        index=obj(base/'INDEX.json'); rr=obj(base/'RECEIPT.json'); proc=obj(base/'PROCESS.json'); result=obj(base/'RESULT.json')
        equal(sorted(inv),sorted([*index['files'],'INDEX.json','RECEIPT.json']),role+' exact output namespace')
        for n,p in index['files'].items():
            check_pin(p,role+' index '+n);equal(p,inv[n]['pin'],role+' indexed full bytes '+n)
        require(len(inv)==(178 if role=='producer' else 16),role+' file count')
        for field,name in [('index','INDEX.json'),('process','PROCESS.json'),('result','RESULT.json')]:
            equal(rr[field],inv[name]['pin'],role+' receipt '+field)
        require(rr['passed'] is True and rr['external_exit_and_full_logs_required'] is True and result['passed'] is True,role+' receipt result success')
        nm=obj(A/f'raw/meta/{role}.NORMAL.json'); life=obj(A/f'raw/meta/{role}.LIFECYCLE.json')
        bindpath=A/f'raw/meta/{role.upper()}_BINDING.json'; binding=obj(bindpath); rq=obj(base/'REQUEST.json')
        equal(read(base/'BINDING.original.json'),read(bindpath),role+' original binding raw')
        expected_argv=[argv[4],'-E','-s','-S','-B','-u',str(A/'carrier_source/JOINT_CHILD.py'),'--role',role,'--binding',str(bindpath),'--binding-sha',pin(read(bindpath))['sha256']]
        equal(nm['argv'],expected_argv,role+' exact child argv')
        equal([nm['cwd'],nm['new_session'],nm['shell'],nm['timeout_seconds'],nm['term_to_kill_seconds']], [str(A),True,False,240 if role=='producer' else 300,5],role+' exact normal contract')
        equal(life['normal'],nm,role+' lifecycle exact normal')
        equal([life['complete'],life['returncode'],life['error'],life['term_sent'],life['kill_sent'],life['h_scheduler_observation_claimed']], [True,0,None,False,False,False],role+' complete successful local child')
        integer(life['pid'],role+' pid');integer(life['started_ns'],role+' lifecycle start');integer(life['ended_ns'],role+' lifecycle end')
        require(life['started_ns'] < life['ended_ns'] <= life['started_ns']+nm['timeout_seconds']*1_000_000_000,role+' lifecycle work limit')
        equal(set(life['streams']),{'stdout','stderr'},role+' stream keys')
        for stream in ('stdout','stderr'):
            rec=life['streams'][stream];data=read(A/f'raw/logs/{role}.{stream}')
            require(set(rec)=={'pin','seen','stored','eof'},role+' stream exact fields '+stream)
            integer(rec['seen'],role+' seen '+stream,8<<20);integer(rec['stored'],role+' stored '+stream,8<<20)
            equal([rec['seen'],rec['stored'],rec['eof'],rec['pin']], [len(data),len(data),True,pin(data)],role+' full stream '+stream)
            equal(data,read(base/'RECEIPT.json') if stream=='stdout' else b'',role+' stdout receipt or empty stderr '+stream)
        equal(rq['argv'],expected_argv[6:],role+' child argv request')
        equal(rq['binding'],pin(read(bindpath)),role+' request binding pin')
        equal([rq['cwd'],rq['python_executable'],rq['pid'],rq['started_ns']], [str(A),argv[4],life['pid'],proc['started_ns']],role+' request identity time')
        equal(proc['pid'],life['pid'],role+' process pid')
        equal([proc['status'],proc['preservation_errors'],proc['first_work_alarm'],proc['root_actual_admission']], ['COMPLETE',[],None,None],role+' process success scope')
        equal(proc['resource_observation'], {'affinity':[0],'as':[805306368,805306368],'cpu':[150,180] if role=='producer' else [210,240],'fsize':[4194304,4194304],'nice':15,'nofile':[64,64]},role+' observed limits')
        require(life['started_ns']<=proc['started_ns'] and proc['started_ns']+proc['elapsed_ns']<=life['ended_ns'],role+' child time nested')
        require(proc['close_deadline_ns']<=proc['started_ns']+(240 if role=='producer' else 300)*1_000_000_000,role+' absolute close bound')
        for record in (rr,proc,binding):
            equal(record['task'],TASK,role+' task')
            equal(record['math_manifest_sha256'],MMF,role+' math MF')
            equal(record['carrier_manifest_sha256'],MF,role+' carrier MF')
        equal(binding['out'],str(base),role+' binding out')
        equal([binding['math_root'],binding['inputs_root'],binding['root_plan']],[str(A/'raw/math_source'),str(A/'raw/parent_inputs'),pplan],role+' binding immutable roots')
        snapshot_pair(base/'SOURCE_BEFORE.json',base/'SOURCE_AFTER.json',snapshots,role+' complete sources')
        snapshot_pair(base/'INPUTS_BEFORE.json',base/'INPUTS_AFTER.json',inputs,role+' complete inputs')
        inp=obj(base/'INPUT_JOIN.json');equal(inp['inputs'],pins(inputs),role+' raw input join');require(inp['old_actual_inherited'] is False,role+' fresh scope')
        gate=obj(A/f'raw/meta/{role.upper()}_MECHANICAL_GATE.json')
        equal(gate,owner['roles'][role],role+' owner exact gate')
        equal(gate['inventory'],inv,role+' gate current full inventory')
        equal([gate['role'],gate['path']],[role,str(base)],role+' gate role path')
        for field,name in [('index','INDEX.json'),('process','PROCESS.json'),('receipt','RECEIPT.json'),('result','RESULT.json')]:equal(gate[field],inv[name]['pin'],role+' gate '+field)
        equal(gate['lifecycle'],pin(read(A/f'raw/meta/{role}.LIFECYCLE.json')),role+' gate lifecycle')
        for stream in ('stdout','stderr'):equal(gate[stream],pin(read(A/f'raw/logs/{role}.{stream}')),role+' gate '+stream)
        mathbytes=sum(v['pin']['bytes'] for n,v in inv.items() if n.startswith('math/'))
        metapre=sum(v['pin']['bytes'] for n,v in inv.items() if not n.startswith('math/') and n not in ('PROCESS.json','INDEX.json','RECEIPT.json'))
        equal(proc['reserved_before_process'],{'math':mathbytes,'meta':metapre},role+' successful write reservations before process')
        equal(index['reserved_before_index'],{'math':mathbytes,'meta':metapre+inv['PROCESS.json']['pin']['bytes']},role+' successful reservations before index')
        require(mathbytes<=48<<20 and sum(v['pin']['bytes'] for n,v in inv.items() if not n.startswith('math/'))<=512<<10,role+' saved output caps')
        roledata[role]={'inventory':inv,'normal':nm,'lifecycle':life,'process':proc,'result':result,'binding':binding,'gate':gate}
    p=roledata['producer'];r=roledata['reader']
    require(p['binding']['producer'] is None,'producer no parent execution')
    equal(r['binding']['producer'],{k:v for k,v in p['gate'].items() if k not in ('inventory','role')},'mechanical reader binding complete producer pins')
    require(p['lifecycle']['ended_ns']<r['lifecycle']['started_ns'],'fresh sequential reader after producer')
    require(request['started_ns']<p['lifecycle']['started_ns'] and r['lifecycle']['ended_ns']<owner['started_ns']+owner['elapsed_ns'],'owner brackets both children')
    originals=obj(A/'raw/reader/PRODUCER_ORIGINALS.json')
    equal(originals['path'],str(A/'raw/producer'),'reader producer exact path')
    equal(originals['before'],p['inventory'],'reader full producer originals before')
    equal(originals['after'],p['inventory'],'reader full producer originals after')

    li=obj(A/'raw/producer/LOGICAL_INDEX.json')
    equal([li['codec'],li['complete'],li['raw_chunk_bytes'],li['part_file_cap'],li['logical_cap'],li['total_cap'],li['encoded_total_cap'],li['reservation_refunds']],['zlib-level1-per-raw-chunk',True,2097152,3145728,33554432,536870912,50331648,0],'exact logical part contract')
    base_names=['INPUT.original.json','DURATION_INPUT.original.json','PHYSICAL_INPUT.original.json','STATE_BEFORE.json','BASELINE_FIXED_OWN.json','BASELINE_FIXED_DECOMPOSITION.json','FRESH_CALLS.json','CANDIDATE_RECORD.json','STATE_PENDING.json','SUMMARY.json','MATH_INDEX.json','NEGATIVE_INDEX.json']
    expected=base_names+[f'P{i:02d}.{kind}.json' for i in range(13) for kind in ('GRAPH','CHARGES','OPTIMAL','SELECTED_OWN','DECOMPOSITION','MOMENT','REVERSE')]+[f'N{i:02d}.json' for i in range(1,17)]
    equal(sorted(li['files']),sorted(expected),'119 exact registered logical files')
    logical = {}; summaries={}; part_names=[]; logical_bytes=0; encoded_bytes=0
    for name,rec in sorted(li['files'].items()):
        check_pin(rec['pin'],'logical pin '+name)
        require(set(rec)=={'pin','parts'} and type(rec['parts']) is list and len(rec['parts'])>0,'logical record '+name)
        h=hashlib.sha256(); offset=0; chunks=[]; rows=[]
        for j,part in enumerate(rec['parts']):
            require(set(part)=={'file','offset','pin','raw_pin'},'logical part keys '+name)
            fn=f'math/{name}.part{j:02d}'
            equal(part['file'],fn,'canonical chunk name '+fn)
            integer(part['offset'],'chunk offset '+fn);equal(part['offset'],offset,'continuous offset '+fn)
            check_pin(part['pin'],'encoded chunk pin '+fn);check_pin(part['raw_pin'],'raw chunk pin '+fn)
            rawlen=min(2097152,rec['pin']['bytes']-offset)
            equal(part['raw_pin']['bytes'],rawlen,'canonical raw chunk length '+fn)
            require(rawlen>0 and part['pin']['bytes']<=3145728,'bounded part '+fn)
            cb=read(A/'raw/producer'/fn);equal(pin(cb),part['pin'],'encoded complete bytes '+fn)
            dec=zlib.decompressobj(); rb=dec.decompress(cb,rawlen+1)
            require(dec.eof and not dec.unused_data and not dec.unconsumed_tail,'zlib complete stream EOF '+fn)
            equal(pin(rb),part['raw_pin'],'decoded complete bytes '+fn)
            h.update(rb);chunks.append(rb);offset+=len(rb);encoded_bytes+=len(cb);part_names.append(fn);rows.append(part)
        equal({'bytes':offset,'sha256':h.hexdigest()},rec['pin'],'whole logical SHA '+name)
        require(offset<=33554432,'logical per-file cap '+name)
        data=b''.join(chunks); x=parse(data)
        logical[name]={'pin':rec['pin'],'parts':rows}
        logical_bytes+=offset
        if name in base_names:
            summaries[name]=x
        elif '.GRAPH.' in name:
            require(len(x['nodes'])==564 and len(x['node_order'])==564 and len(set(x['node_order']))==564,'graph complete 564 nodes '+name)
            summaries[name]={'parameters':x['parameters'],'counts':x['counts']}
        elif '.OPTIMAL.' in name or '.SELECTED_OWN.' in name:
            equal([x['complete_nodes'],len(x['rows']),len(x['choices']),x['complete_action_slots']],[564,564,564,814],'full value table '+name)
            equal([x['kind'],x['own_children_only']],['OWN_POLICY',True] if '.SELECTED_OWN.' in name else ['OPTIMAL_ENCLOSURE',False],'own and optimal distinct '+name)
            summaries[name]={k:x[k] for k in ('root','choices')}
        elif '.MOMENT.' in name or '.REVERSE.' in name:
            summaries[name]={'policy_identity':x['policy_identity']}
    equal(sorted(part_names),sorted(n for n in p['inventory'] if n.startswith('math/')),'every encoded part indexed exactly once')
    require(len(part_names)==len(set(part_names)),'no duplicated physical part references')
    equal(logical_bytes,145596136,'all complete logical raw bytes')
    equal(logical_bytes,li['reserved_logical_bytes'],'logical nonrefundable reservation')
    equal(encoded_bytes,14588912,'all complete encoded math bytes')
    equal(p['process']['logical_reserved_bytes'],logical_bytes,'producer logical reservation')
    mi=summaries['MATH_INDEX.json']
    require(mi['actual_inherited'] is False,'fresh math index')
    equal([mi['fresh_points'],mi['logical_positive_files'],len(mi['files'])],[13,102,101],'positive file counts')
    equal(sorted(row['file'] for row in mi['files']),sorted(set(expected)-{'MATH_INDEX.json','NEGATIVE_INDEX.json'}-{f'N{i:02d}.json' for i in range(1,17)}),'positive full namespace')
    for row in mi['files']:equal(row['pin'],logical[row['file']]['pin'],'math positive pin '+row['file'])
    for inp,logicalname in [('JOINT_INPUT.json','INPUT.original.json'),('FIXED_INPUTS.json','DURATION_INPUT.original.json'),('PHYSICAL_INPUT.original.json','PHYSICAL_INPUT.original.json')]:equal(inputs[inp]['pin'],logical[logicalname]['pin'],'raw scientific input full copy '+inp)

    ni=summaries['NEGATIVE_INDEX.json'];nr=obj(A/'raw/reader/NEGATIVE_REVIEW.json')
    equal([ni['count'],ni['status'],ni['actual'],nr['count'],len(ni['cases']),len(nr['cases'])],[16,'CREATED_NOT_VERIFIED',None,16,16,16],'full negative registry and actual review')
    require(nr['all_full_non_noop_rejected'] is True and nr['exact_code_and_path_preregistered'] is True and nr['producer_negative_module_imported'] is False,'negative saved verification scope')
    equal(nr['new_root_constructions'],0,'negative reader no roots')
    for j,(reg,actual) in enumerate(zip(ni['cases'],nr['cases']),1):
        equal(reg['id'],f'N{j:02d}','negative stable order')
        equal({k:actual[k] for k in reg},reg,'complete negative registered record '+reg['id'])
        equal(actual['observed'],reg['expected'],'actual exact rejection code/path '+reg['id'])
        require(actual['rejected'] is True and reg['full_original_mutation'] is True and reg['non_noop'] is True,'negative flags '+reg['id'])
        equal(reg['pin'],logical[reg['file']]['pin'],'complete mutation body pin '+reg['id'])
        equal(reg['base_pin'],logical[reg['base']]['pin'],'complete original base pin '+reg['id'])
        require(reg['pin']!=reg['base_pin'],'mutation non-noop full raw '+reg['id'])

    summary=summaries['SUMMARY.json'];cand=summaries['CANDIDATE_RECORD.json'];pending=summaries['STATE_PENDING.json'];state=summaries['STATE_BEFORE.json']
    saved=obj(A/'raw/reader/INDEPENDENT_REVIEW.json');commit=obj(A/'raw/reader/JOINT_STATE_COMMIT.json')
    calls=summaries['FRESH_CALLS.json'];equal([calls['count'],len(calls['calls'])],[13,13],'13 registered new build receipts')
    equal(calls['calls'][0]['theta_id'],'baseline','first baseline')
    for i,row in enumerate(calls['calls']):
        equal([row['entry'],row['ordinal'],row['nodes'],row['actions'],row['old_graph_or_value_loaded']],['physical_model.build_graph',i+1,564,814,False],'fresh call receipt '+str(i))
    equal([summary['complete_graphs'],summary['physical_nodes'],summary['physical_action_slots'],summary['value_tables'],summary['value_point_calls'],summary['value_root_constructions'],summary['direction_root_constructions']],[13,7332,10582,27,5616,5616,1872],'saved complete scientific counters')
    equal([summary['actual'],summary['continuous_parameter_global_optimum_claimed'],summary['all_candidates_retained']],[None,False,True],'finite registry scope')
    equal([cand['continuous_parameter_global_optimum_claimed'],cand['registered_candidates'],len(cand['candidates']),cand['old_fixed_policy_ranking_used'],cand['ndu_gain_is_not_quality_gain']],[False,12,12,False,True],'candidate scope distinctions')
    equal(cand['parameter_gate'],'candidate own lower > baseline optimal upper','registered strict gate text')
    equal(cand['selected_id'],'theta3_plus_1_64','actual selected parameter id')
    equal(cand['selected_own_file'],'P09.SELECTED_OWN.json','selected own source table')
    equal(cand['baseline']['optimal_value'],summaries['P00.OPTIMAL.json']['root'],'baseline optimal join')
    equal(cand['baseline']['selected_own_value'],summaries['P00.SELECTED_OWN.json']['root'],'baseline own join')
    for i,row in enumerate(cand['candidates'],1):
        equal([row['index'],row['id'],row['theta']],[i,calls['calls'][i]['theta_id'],calls['calls'][i]['theta']],'candidate complete call identity '+str(i))
        equal(row['own_value'],summaries[f'P{i:02d}.SELECTED_OWN.json']['root'],'candidate own root '+str(i))
        equal(row['optimal_value'],summaries[f'P{i:02d}.OPTIMAL.json']['root'],'candidate optimal root '+str(i))
        equal(row['policy_identity'],summaries[f'P{i:02d}.MOMENT.json']['policy_identity'],'candidate moment policy '+str(i))
        equal(row['policy_identity'],summaries[f'P{i:02d}.REVERSE.json']['policy_identity'],'candidate reverse policy '+str(i))
        require(row['max_or_selection_differentiated'] is False,'no discrete max derivative '+str(i))
    selected=cand['candidates'][8]
    equal(cand['selected_value'],selected['own_value'],'selected actual own value')
    equal(cand['selected_theta'],selected['theta'],'selected actual theta')
    equal(pending['before'],state,'pending exact before state')
    equal(commit['before'],state,'committed exact before state')
    equal(commit['after'],pending['candidate'],'pending to committed exact state')
    equal(commit['after']['theta'],cand['selected_theta'],'state theta selected')
    equal(commit['after']['theta_id'],cand['selected_id'],'state parameter identity')
    equal(commit['after']['policy_choices'],summaries[cand['selected_own_file']]['choices'],'state complete 564-action policy')
    equal(commit['after']['policy_identity'],selected['policy_identity'],'state complete policy pin')
    equal(commit['same_objective_gain'],cand['gain_over_previous_reference'],'state same-objective gain saved')
    equal([pending['state_committed'],pending['status'],commit['state_committed'],commit['status'],commit['project_weights_modified']],[False,'AWAIT_INDEPENDENT_READER',True,'COMMITTED_REFERENCE_STATE',False],'two-stage reference state status')
    require(commit['valid_only_after_all_negative_relations_and_reader_lifecycle'] is True,'commit conditional lifecycle scope')
    for x in (summary,cand,pending,saved,commit):equal(x['selected_id'],cand['selected_id'],'selected identity across complete records')
    equal(saved['finite_registry_bound'],cand['finite_registry_optimum_enclosure'],'independent saved finite registry bound')
    equal(saved['submitted_registry_gap_upper'],cand['submitted_policy_registry_gap_upper'],'independent saved finite registry gap')
    equal([saved['complete_graphs'],saved['value_tables'],saved['frozen_policy_direction_pairs'],saved['direction_square_pairs'],saved['total_square_pairs'],saved['new_root_constructions'],saved['builder_or_producer_imports']],[13,27,13,1872,7488,0,0],'actual saved checker scope')
    equal(p['result']['summary'],logical['SUMMARY.json']['pin'],'producer full summary result pin')
    equal(p['result']['logical_index'],pin(read(A/'raw/producer/LOGICAL_INDEX.json')),'producer logical index result pin')
    equal([p['result']['logical_files'],p['result']['fresh_graph_calls'],p['result']['full_nodes'],p['result']['value_tables'],p['result']['point_calls'],p['result']['root_constructions'],p['result']['complete_negatives']],[119,13,7332,27,5616,7488,16],'producer result full counts')
    equal([r['result']['complete_graphs'],r['result']['complete_math_files'],r['result']['complete_negatives_rejected'],r['result']['full_nodes'],r['result']['value_tables'],r['result']['total_square_pairs'],r['result']['new_root_constructions']],[13,119,16,7332,27,7488,0],'reader result full counts')
    for field,name in [('independent_review','INDEPENDENT_REVIEW.json'),('joint_state_commit','JOINT_STATE_COMMIT.json'),('negative_review','NEGATIVE_REVIEW.json')]:
        equal(r['result'][field],pin(read(A/'raw/reader'/name)),'reader result complete '+field)
    require(r['result']['producer_mathematics_imported'] is False,'independent reader imports scope')
    equal(r['result']['joint_state_status'],commit['status'],'reader final committed state')

    for path,rec in list(READSET.items()):
        st=Path(path).lstat();equal(token(st),rec['token'],'final stable generation '+path)
    report={'schema':'hepta.ndu.joint-v3.independent-byte-metadata-peer.v1','passed':True,
            'scope':'Complete original bytes, namespaces, archive CRC/EOF, source/input generations, execution and saved-result joins; no new model, risk, root, gradient, or project code execution.',
            'root_actual_admission':None,'source_manifest_sha256':MF,'math_manifest_sha256':MMF,
            'external_process':external,'tool_originals':pin(read(OUTER/'ROOT_EXEC_ORIGINALS.json')),
            'counts':{'metadata_relations':len(CHECKS),'physical_actual_files':len(current),'indexed_physical_files':len(fm['files']),'physical_actual_bytes':sum(v['pin']['bytes'] for v in current.values()),'logical_files':len(logical),'logical_raw_bytes':logical_bytes,'encoded_parts':len(part_names),'encoded_math_bytes':encoded_bytes,'carrier_source_files':len(src),'mathematical_source_files':len(mathsrc),'parent_inputs':len(inputs),'graphs':13,'graph_nodes':7332,'value_tables':27,'registered_candidate_parameters':12,'baseline_parameters':1,'saved_negative_rejections':16},
            'reported_mathematical_actual':{'producer_root_constructions':7488,'saved_new_roots':0,'saved_total_square_pairs':7488,'selection_id':cand['selected_id'],'selection_status':cand['status'],'selected_value':cand['selected_value'],'same_objective_gain':commit['same_objective_gain'],'finite_registry_bound':saved['finite_registry_bound'],'submitted_registry_gap_upper':saved['submitted_registry_gap_upper'],'reference_state_committed':True,'project_weights_modified':False,'continuous_parameter_global_optimum_claimed':False},
            'roles':{k:{'lifecycle':v['lifecycle'],'process':v['process'],'result':v['result']} for k,v in roledata.items()},
            'all_checks':CHECKS,'readset':READSET,'physical_actual':current,'logical_complete_readback':logical,'zip_readbacks':ZIP_READS,
            'limitations':['Mathematical conclusions inherit the already executed independent saved checker; this script does not replay its tests.','Source snapshots and full local exec originals support this explicit local execution, not Colab/H attestation.','The reference-state change is not a write to model weights and the candidate scope is the 13-point finite registry.']}
    out=DEST/'VERIFICATION.json'
    with out.open('xb') as f:
        f.write((json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode());f.flush();os.fsync(f.fileno())
    print(json.dumps({'passed':True,'report':str(out),'pin':pin(out.read_bytes()),'counts':report['counts']},sort_keys=True))

if __name__=='__main__':
    run()
