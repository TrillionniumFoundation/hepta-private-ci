"""Reconcile every original CLI byte and every native result without executing either."""
import collections
import hashlib
import json
from pathlib import Path
import struct

from learning_ledger_support import record, require

INVALID=0xffffffff
CAPACITY=0xfffffffe

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def exact_record(expected):
    actual=record(expected['path'],expected['sha256'])
    require(all(actual.get(key)==value for key,value in expected.items() if key in actual),
            'completed original identity differs: '+expected['path'])
    return actual

def framed(raw,offset,maximum):
    require(0<=offset<=len(raw)-8,'length prefix bounds')
    size=struct.unpack_from('<Q',raw,offset)[0]
    require(size<=maximum and size<=len(raw)-offset-8,'complete frame bounds')
    return raw[offset+8:offset+8+size],offset+8+size

def verify_journal(worker, worker_execution, oracle, native_libraries, root):
    root=Path(root)
    require(worker['schema']=='codex.hia.learning-ledger.byte-worker.v1'
            and worker['passed'] is True and worker['failure'] is None
            and not worker['mismatches'] and not worker['post_errors']
            and worker['original_rust_count_complete'] is True
            and worker['native_count_complete'] is True
            and worker['original_cases_executed']==5502 and worker['candidate_native_calls']==11046,
            'actual complete joint worker result')
    require(worker['inputs_before']==worker['inputs_after'],'worker input custody')
    for item in worker['inputs_before']+worker['output_records']:exact_record(item)
    commands={x['label']:x for x in worker['commands']}
    require(len(commands)==89,'unique original CLI commands')
    worker_pid=worker_execution['pid']
    require(isinstance(worker_pid,int) and worker_pid>0 and worker_execution['passed'] is True,
            'actual native worker PID and terminal')
    for cmd in commands.values():
        require(cmd['argv']==[oracle,'--batch'] and cmd['pid']>0 and cmd['returncode']==0 and
                cmd['timeout_seconds']==120 and cmd['attempted'] is True and
                cmd['response_count_complete'] is True and cmd['stderr']['bytes']==0 and
                cmd['requested_case_count']==cmd['response_count'],'actual original command identity')
        for key in ('input','stdout','stderr'):exact_record(cmd[key])
    libraries={}
    for row in native_libraries:
        exact_record(row['file'])
        key=(row['family'],row['symbol'])
        require(key not in libraries,'duplicate native symbol')
        libraries[key]=row['file']['sha256']
    require(len(libraries)==4,'both actual symbols for both modules')
    require({(row['symbol'],row['file']['path'],row['file']['sha256']) for row in worker['native_libraries']}
            =={(row['symbol'],row['file']['path'],row['file']['sha256']) for row in native_libraries},
            'worker loaded the same four current native inputs')
    cases={};answers={};abi={};attempts={};seen_results=set();calls=collections.Counter()
    request_offsets=collections.defaultdict(int);response_offsets=collections.defaultdict(int)
    request_counts=collections.Counter();response_counts=collections.Counter();case_batches={}
    kind_counts=collections.Counter();cache={};native_offset=0;abi_number=0;tags=collections.Counter()
    def raw_batch(label,key):
        k=(label,key)
        if k not in cache:
            if label not in {x[0] for x in cache}:cache.clear()
            cache[k]=Path(commands[label][key]['path']).read_bytes()
        return cache[k]
    with (root/'native-outputs.bin').open('rb') as bodies,(root/'execution.jsonl').open('rb') as journal:
        for line_number,line in enumerate(journal,1):
            require(line.endswith(bytes([10])) and len(line)<65536,'complete bounded journal line')
            row=json.loads(line);event=row['event'];kind_counts[event]+=1
            if event=='original-request':
                label=row['batch'];case=row['case'];cid=case['id']
                require(label in commands and cid not in cases and cid not in abi,'unique original case')
                offset=row['request_offset'];require(offset==request_offsets[label],'request cursor gap')
                raw=raw_batch(label,'input');frame,end=framed(raw,offset,1048576+24)
                require(len(frame)>=24 and end-offset==row['request_bytes'],'original request shape')
                family,op,cap=struct.unpack_from('<QQQ',frame);source=frame[24:]
                require((family,op,cap)==(case['family'],case['op'],case['capacity']) and
                        len(source)==case['source_bytes'] and digest(source)==case['source_sha256'] and
                        len(source)<=1048576 and cap<=1048576,'original request exact bytes')
                cases[cid]=case;case_batches[cid]=label;request_offsets[label]=end;request_counts[label]+=1
                if label=='0001-typed-ten-tag-seeds':tags[case['tag']]+=1
            elif event=='original-response':
                cid=row['case_id'];label=row['batch']
                require(cid in cases and cid not in answers and label in commands and case_batches[cid]==label,'original response identity')
                offset=row['response_offset'];require(offset==response_offsets[label],'response cursor gap')
                raw=raw_batch(label,'stdout');frame,end=framed(raw,offset,1048576+8)
                require(len(frame)>=8 and end-offset==row['response_bytes'],'original response shape')
                code=struct.unpack_from('<Q',frame)[0];body=frame[8:]
                require(code==row['code'] and len(body)==row['body_bytes'] and digest(body)==row['body_sha256'],'original response complete bytes')
                require((not body if code in (INVALID,CAPACITY) else code==len(body) and code<=cases[cid]['capacity']),'original response code')
                answers[cid]={'code':code,'body':body,'batch':label,'response_offset':offset}
                response_offsets[label]=end;response_counts[label]+=1
            elif event=='native-only-input':
                case=row['case'];cid=case['id'];abi_number+=1
                require(cid not in cases and cid not in abi,'unique native-only control')
                source=(root/f'abi-source-{abi_number:03d}.bin').read_bytes()
                require(len(source)==case['source_bytes'] and digest(source)==case['source_sha256'],'native-only actual input bytes')
                abi[cid]=case
            elif event=='native-call-attempt':
                number=row['number'];case=row['case'];cid=case['id'];native_only=row['native_only_abi_control']
                require(number==len(attempts)+1 and row['pid']==worker_pid and number not in attempts,'actual native attempt sequence/PID')
                if native_only:
                    require(cid in abi and case==abi[cid] and cid not in answers,'explicit native-only control')
                    answer={'code':INVALID,'body':b'','batch':None,'response_offset':None}
                else:
                    require(cid in cases and case==cases[cid] and cid in answers,'actual original-answer native case')
                    answer=answers[cid]
                require(row['original_batch']==answer['batch'] and row['original_response_offset']==answer['response_offset'] and
                        row['expected_code']==answer['code'] and row['expected_body_sha256']==digest(answer['body']),
                        'native expected answer is actual original bytes')
                key=(case['family'],row['symbol'])
                require(key in libraries and row['library_sha256']==libraries[key],'actual native library/symbol')
                require(calls[(cid,row['symbol'])]==0,'duplicate symbol for same case')
                calls[(cid,row['symbol'])]+=1;attempts[number]=(row,answer)
            elif event=='native-call-result':
                number=row['number'];require(number in attempts and number not in seen_results,'native result sequence')
                attempt,answer=attempts[number];case=attempt['case']
                require(row['case_id']==case['id'] and row['symbol']==attempt['symbol'] and row['pid']==worker_pid and
                        row['result_u64']==answer['code'] and row['abi_status']==0 and row['code']==answer['code'] and
                        row['passed'] is True and not row['errors'],'actual native return')
                require(row['body_offset']==native_offset,'native output cursor gap')
                prefix=bodies.read(8);require(len(prefix)==8,'native complete output prefix')
                size=struct.unpack('<Q',prefix)[0];require(size<=1048576,'native body size')
                body=bodies.read(size)
                require(len(body)==size and body==answer['body'] and digest(body)==row['body_sha256'] and
                        row['body_frame_bytes']==size+8,'native full output equals actual original response')
                native_offset+=size+8
                for key in ('source_unchanged','output_guards_unchanged','workspace_guards_unchanged','control_unchanged','output_suffix_unchanged'):
                    require(row[key] is True,'native buffer contract '+key)
                if row['code'] in (INVALID,CAPACITY):
                    require(row['output_unchanged'] is True and row['workspace_unchanged'] is True and
                            row['output_before_sha256']==row['output_after_sha256'] and
                            row['workspace_before_sha256']==row['workspace_after_sha256'],'failure writes no bytes')
                elif case['family']==0:
                    require(row['workspace_unchanged'] is True and row['workspace_before_sha256']==row['workspace_after_sha256'],'event workspace read-only')
                seen_results.add(number)
            else:raise ValueError('unknown original journal event: '+event)
        require(bodies.read(1)==b'','native output trailing bytes')
    require(kind_counts=={'original-request':5502,'original-response':5502,'native-only-input':21,
                         'native-call-attempt':11046,'native-call-result':11046},'exact complete event accounting')
    require(len(cases)==len(answers)==5502 and len(abi)==21 and len(attempts)==len(seen_results)==11046,'complete case/result sets')
    require(tags=={i:3 for i in range(10)},'actual ten-tag three-seed corpus')
    for label,cmd in commands.items():
        require(request_offsets[label]==cmd['input']['bytes'] and response_offsets[label]==cmd['stdout']['bytes'] and
                request_counts[label]==response_counts[label]==cmd['requested_case_count'],'all original stream bytes consumed')
    for cid,case in list(cases.items())+list(abi.items()):
        name='learning_ledger_event' if case['family']==0 else 'learning_ledger_envelope'
        require(calls[(cid,'f0')]==calls[(cid,'codex_hia_'+name)]==1,'two complete actual symbols per case')
    modules={name:{'original_requests':sum(case['family']==family for case in cases.values()),
                   'native_only_controls':sum(case['family']==family for case in abi.values()),
                   'native_calls':sum(row['case']['family']==family for row,answer in attempts.values())}
             for family,name in ((0,'learning_ledger_event'),(1,'learning_ledger_envelope'))}
    return {'schema':'codex.hia.learning-ledger.read-only-original-byte-accounting.v1','passed':True,'new_execution':0,
            'modules':modules,'original_requests':len(cases),'original_responses':len(answers),'original_processes':len(commands),
            'native_only_controls':len(abi),'native_calls':len(seen_results),'journal_lines':sum(kind_counts.values()),
            'event_counts':dict(kind_counts),'native_body_bytes':native_offset,
            'all_original_stream_bytes_consumed':True,'all_native_bodies_equal_actual_original_bytes':True,
            'ten_tags_three_seeds':True,'production_rust_candidate_caller_executed':False,'whole_crate_tests':0}


