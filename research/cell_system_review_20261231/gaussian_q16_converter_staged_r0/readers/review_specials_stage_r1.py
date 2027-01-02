"""Independent full saved-special audit, no candidate/native/compiler invocation.
Only the eleven previously unentered cases are checked. The original failed
whole gate and separately verified standard stream remain separate evidence.
"""
from __future__ import annotations
import argparse,ast,collections,hashlib,importlib.util,io,json,os,resource,signal,stat,sys,time,traceback,zipfile
from pathlib import Path
MIB=1<<20
READER_SHA="29579b2a484e5a29d80dbf4b030fec7dcc1ccacdeac1ca80a9b6f9e09da679bc"
BINDING_SHA="aed844590303fdd50654127ab95e5ffc341f0d2fc32cc5f73f2d76184b632430"
REQUEST_SHA="37424cbdc629507cd549be020b05f1e6df853c539d799edbe8ccba9987126d83"
START=time.monotonic()

def require(value, message):
    if not value:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def decode(data):
    return json.loads(data, object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def identity(data):
    return {"bytes": len(data), "sha256": sha(data)}


def stable_bytes(path, cap):
    path = Path(path)
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= cap,
            "ordinary bounded original: " + path.name)
    key = lambda value: (value.st_dev, value.st_ino, value.st_size,
                         value.st_mtime_ns, value.st_ctime_ns)
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC), "rb") as stream:
        opened = os.fstat(stream.fileno())
        data = stream.read(cap + 1)
        ended = os.fstat(stream.fileno())
    require(key(before) == key(opened) == key(ended) == key(path.lstat())
            and len(data) == before.st_size, "original changed during read")
    return data


def original_tool_result(data):
    value = decode(data)
    if value.get("status") == "fulfilled":
        value = value["value"]
    if value.get("structuredContent") is not None:
        return value["structuredContent"]
    return decode("\n".join(row["text"] for row in value["content"] if row["type"] == "text"))


def load_independent_reader(path):
    data = stable_bytes(path, MIB)
    require(len(data) == 22107 and sha(data) == READER_SHA, "exact original independent reader")
    tree = ast.parse(data, filename="original_independent_reader.py")
    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            modules.add(node.module)
    require(modules == {"__future__", "argparse", "collections", "fractions", "hashlib",
                        "io", "json", "os", "pathlib", "struct", "zipfile"},
            "only frozen reader stdlib imports")
    spec = importlib.util.spec_from_file_location("original_saved_reader_frozen", path)
    require(spec is not None and spec.loader is not None, "reader module specification")
    reader = importlib.util.module_from_spec(spec)
    exec(compile(data, str(path), "exec"), reader.__dict__)
    require(reader.ROW.size == 416, "record layout")
    return reader


def audit_saved_guards(archive, binding, compiler_result):
    get = lambda name: decode(archive.read("inputs/" + name))
    env, helper, cache, inventory = (get(name) for name in (
        "ENVIRONMENT_OBSERVATION.json", "HELPER_STARTUP_OBSERVATION.json",
        "BYTECODE_OBSERVATION.json", "COMPILER_SOURCE_INVENTORY.json"))
    approved = {}

    def add(row, path=None):
        key = path if path is not None else row["resolved"]
        actual = {"bytes": row["bytes"], "sha256": row["sha256"]}
        require(key not in approved or approved[key] == actual, "consistent approved file identity")
        approved[key] = actual

    add(env["python"]["executable"])
    for field in ("loaded_runtime_files", "mapped_binary_files", "linker_dependencies",
                  "complete_stdlib_py_and_extension_inventory"):
        for row in env[field]:
            add(row)
    for field in ("loaded_runtime_files", "mapped_binary_files", "site_pth_files"):
        for row in helper[field]:
            add(row)
    for row in cache["cache_candidates"] + cache["python_path_archives"]:
        if row["exists"]:
            add(row)
    for row in inventory["files"]:
        add(row, binding["compiler"]["path"].rstrip("/") + "/" + row["path"])
    input_root = binding["execution_identity"]["cwd"] + "/gaussian_probability_q16_r0/inputs/"
    for name, row in binding["files"].items():
        add(row, input_root + name)
    artifact_path = binding["execution_identity"]["cwd"] + "/gaussian_probability_q16_r0/attempt/evidence/converter.so"
    artifact = compiler_result["artifact"]
    reports = {}
    expected_compiler = {key: binding["compiler"][key] for key in ("bytes", "commit", "files", "inventory_sha256")}
    for phase in ("INPUT_ENVIRONMENT_BEFORE", "INPUT_ENVIRONMENT_AFTER"):
        report = decode(archive.read("custody/" + phase + ".private.json"))
        require(report["phase"] == phase and report["payloads"] == binding["files"] and
                report["compiler"] == expected_compiler, "original full source guard " + phase)
        actual = report["environment"]
        require(actual["python"] == env["python"] and actual["platform"] == env["platform"] and
                actual["affinity"] == env["affinity"] and actual["stdlib_files"] == 677 and
                actual["cache_candidates"] == 629 and actual["existing_cache_files"] == 628 and
                actual["original_helper_flags"] == helper["flags"] and
                actual["empty_driver_bytecode_prefix"] is True, "original runtime summary " + phase)
        local = dict(approved)
        if phase.endswith("AFTER"):
            require(actual["native_artifact"] == {"path": artifact_path, "resolved": artifact_path, **artifact},
                    "only original artifact admitted after execution")
            local[artifact_path] = artifact
        else:
            require(actual["native_artifact"] is None, "no reused artifact mapped before this execution")
        require(len(actual["loaded_files"]) <= 512 and len(actual["mapped_files"]) <= 128,
                "bounded original saved runtime observations")
        for row in actual["loaded_files"] + actual["mapped_files"]:
            require(row["resolved"] in local and
                    {"bytes": row["bytes"], "sha256": row["sha256"]} == local[row["resolved"]],
                    "every original loaded/mapped file bound " + phase)
        reports[phase] = {"loaded_files": len(actual["loaded_files"]),
                          "mapped_files": len(actual["mapped_files"]),
                          "elapsed_seconds": report["elapsed_seconds"]}
    launcher = decode(archive.read("custody/GUARDED_LAUNCHER_RESULT.json"))
    require(launcher["candidate_driver_executions"] == 1 and launcher["after_guard_error"] is None and
            launcher["success_pending_outer"] is True and launcher["driver_error"] is None,
            "original special driver success and completed after-guard")
    return {"before_after": reports, "after_guard_error": None,
            "original_driver_executions": 1, "original_launcher_cost": {
                name: launcher[name] for name in ("process_cpu_seconds_cumulative",
                "children_cpu_seconds_cumulative", "wall_through_after_guard_seconds")}}


def write_new(path, value):
    data = canonical(value)
    require(len(data) <= MIB, "reader result size")
    with Path(path).open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    directory = os.open(Path(path).parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def verified_zip(raw, expected_names, index_name, total_cap):
    archive=zipfile.ZipFile(io.BytesIO(raw))
    infos=archive.infolist();names=[info.filename for info in infos]
    require(len(names)==len(set(names)) and set(names)==set(expected_names),"exact closed original namespace")
    require(sum(info.file_size for info in infos)<=total_cap and all(
        not info.is_dir() and not info.flag_bits&1 and info.compress_type==zipfile.ZIP_DEFLATED
        and info.file_size<=176*MIB for info in infos),"original archive bounds")
    require(not any('FAILURE' in name for name in names),"no failure artifact")
    require(archive.getinfo(index_name).file_size<=MIB,"closed index size")
    index=decode(archive.read(index_name));rows={row['path']:row for row in index['files']}
    require(len(rows)==len(index['files'])==len(names)-1 and set(rows)==set(names)-{index_name},
            "complete saved member index")
    for name,row in rows.items():
        require(set(row)=={'path','bytes','sha256'},"exact member identity fields")
        digest=hashlib.sha256();size=0
        with archive.open(name) as stream:
            while data:=stream.read(MIB):digest.update(data);size+=len(data)
        require({'bytes':size,'sha256':digest.hexdigest()}=={key:row[key] for key in ('bytes','sha256')},
                "full member SHA and CRC: "+name)
    return archive,index


def audit_process(archive,outer,binding):
    intent=decode(archive.read('custody/OUTER_INTENT.private.json'))
    require(intent['binding_sha256']==BINDING_SHA and intent['input_files']==binding['files']
            and intent['source_protocol']==binding['source_protocol']
            and intent['outer_wall_seconds']==590 and intent['operator_runtime_wall_seconds']==600
            and intent['child_wall_seconds']==565 and intent['per_process_limits'] is True
            and intent['aggregate_CPU_bound_not_claimed'] is True
            and intent['operator_runtime_terminal_exit0_required'] is True
            and intent['automatic_retries']==0 and intent['descendant_escape_isolation_qualified'] is False,
            "original mandatory outer intent and unchanged finite limits")
    child=outer['child']
    require(child['returncode']==0 and child['leader_reaped'] is True
            and child['original_group_observed_empty'] is True and outer['original_leader_reaped'] is True,
            "successful original child and observed group closure")
    require(outer['cleanup'] is None and outer['failure'] is None and outer['cancel_signal'] is None
            and outer['automatic_retries']==0 and outer['descendant_escape_isolation_qualified'] is False,
            "original success scope, no cleanup failure or retry")
    require(outer['wall_through_archive_readback_seconds']<590 and child['elapsed_seconds']<565,
            "frozen outer and child deadlines")
    phase=decode(archive.read('custody/OUTER_PHASE_TERMINAL.private.json'))
    require(phase['pre_custody_exit_code']==0 and phase['failure'] is None and phase['cleanup'] is None
            and phase['child']==child and phase['original_leader_reaped'] is True
            and phase['qualification']==outer['qualification'],"pre-custody terminal agrees with final outer")
    intent=decode(archive.read('custody/CHILD_INTENT.private.json'))
    root=binding['execution_identity']['cwd']+'/gaussian_probability_q16_r0'
    require(intent['argv']==['/usr/bin/python3','-I','-S','-B','-X','pycache_prefix='+root+'/empty_bytecode',
            root+'/inputs/GUARDED_QUALIFICATION_R0.py','--root',root,'--binding-sha256',BINDING_SHA,
            '--parent-pid',str(decode(archive.read('custody/CHILD_IDENTITY.private.json'))['ppid'])]
            and intent['cwd']==root and intent['env']==binding['child_environment']
            and intent['native_calls_max_not_actual']==11 and intent['automatic_retries']==0
            and intent['start_new_session'] is True and intent['original_leader_held_until_group_observation'] is True,
            "exact original supervised request")
    leader=decode(archive.read('custody/CHILD_IDENTITY.private.json'))
    require(leader['pid']==leader['pgid']==leader['sid'] and type(leader['start_ticks']) is int,
            "original session leader identity")
    observations=decode(archive.read('custody/PROCESS_OBSERVATIONS.private.json'))
    rows=observations['complete_group_observations']
    require(3<=len(rows)==observations['scans']<=6144
            and observations['same_session_original_group_only'] is True
            and observations['escaped_descendant_isolation_qualified'] is False
            and observations['total_stat_bytes_read']==sum(row['stat_bytes'] for row in rows),
            "bounded original group observations")
    last_time=-1
    for row in rows:
        require(last_time<row['at_seconds']<590 and 0<=row['elapsed_seconds']<0.5
                and 0<row['stat_bytes']<=8*MIB,"original observation limits/order")
        last_time=row['at_seconds']
        original=[member for member in row['members'] if member['pid']==leader['pid']]
        require(len(original)==1 and all(original[0][key]==leader[key] for key in ('pid','pgid','sid','start_ticks'))
                and all(member['pgid']==member['sid']==leader['pid'] for member in row['members']),
                "held original leader and exact group")
    require(all(len(row['members'])==1 and row['members'][0]['state']=='Z' for row in rows[-2:]),
            "two final held-leader observations before reap")
    require(archive.read('custody/CHILD.stderr')==b'',"no original child stderr")
    return {'original_child_exit':0,'original_leader_reaped':True,'original_group_observed_empty':True,
            'complete_group_observations':len(rows),'escaped_descendant_isolation_qualified':False,
            'child_elapsed_seconds':child['elapsed_seconds']}


def audit_intents(inner,reader,artifact):
    lines=inner.read('SPECIAL_INTENTS.jsonl').splitlines();require(len(lines)==11,"eleven durable intents")
    previous=-1
    for index,line in enumerate(lines):
        row=decode(line)
        require(set(row)=={'index','sequence','lengths','allocation_indices','loan_offsets',
            'before_complete_sha256','artifact_sha256','native_entered_before','native_returned_before',
            'previous_special_saved','observed_before_call_ns'},"exact intent fields")
        lengths,owners,backing,loans,abi,core=reader.expected_special(index)
        require(row['index']==index and row['sequence']==395573+index
                and row['lengths']==lengths and row['allocation_indices']==owners
                and row['loan_offsets']==[16,16,16] and row['before_complete_sha256']==[sha(data) for data in backing]
                and row['artifact_sha256']==artifact['sha256'],"full independently reconstructed original request")
        require(all(type(row[name]) is int and row[name]==index for name in
                    ('native_entered_before','native_returned_before','previous_special_saved')),
                "serial call/capture frontier before each invocation")
        require(type(row['observed_before_call_ns']) is int and row['observed_before_call_ns']>previous,
                "strict serial monotonic intent time")
        previous=row['observed_before_call_ns']
    return {'intents':11,'first_original_sequence':395573,'last_original_sequence':395583,
            'independent_expected_backing_and_alias_relationships':True}


def audit(args):
    raw=stable_bytes(args.archive,31*MIB);require(sha(raw)==args.archive_sha256,"original closed artifact SHA")
    outer_raw=stable_bytes(args.outer,2*MIB);outer=decode(outer_raw)
    status_raw=stable_bytes(args.status,2*MIB);status=original_tool_result(status_raw)
    start_raw=stable_bytes(args.start,2*MIB);start=original_tool_result(start_raw)
    read_raw=stable_bytes(args.read,2*MIB);read=original_tool_result(read_raw)
    request_raw=stable_bytes(args.request,MIB);require(sha(request_raw)==REQUEST_SHA,"frozen unique request")
    request=decode(request_raw);job=start['job']
    require(start['reused'] is False and start['launch']['ok'] is True and job['launch_state']=='launched'
            and job['launch_error'] is None,"first unique actual launch")
    require(all(job[key]==request[key] for key in ('host','cwd','executable','args','idempotency_key')),
            "actual original launch corresponds to frozen request")
    require(status['job_id']==read['job_id']==job['id'] and status['state']=='succeeded' and status['exit_code']==0
            and status['automatic_retry'] is False and status['output_complete'] is True
            and status['output_durable'] is True and status['terminal_publication_confirmed'] is True
            and status['timed_out'] is False and status['cancelled'] is False,"authoritative actual terminal")
    logs={}
    for stream in ('stdout','stderr'):
        row=read[stream];data=bytes.fromhex(row['bytes_hex'])
        require(row['offset']==0 and row['eof'] is True and row['next_offset']==row['size']==len(data)
                and status['log_bytes'][stream]=={'seen':len(data),'stored':len(data)}
                and status['log_synced'][stream] is True and status['log_truncated'][stream] is False
                and status['log_errors'][stream] is None,"complete durable original control log")
        logs[stream]=data
    require(logs['stderr']==b'' and outer['exit_code_candidate']==0,"actual outer zero and empty stderr")
    printed=decode(logs['stdout']);require(printed['exit_code']==0
        and printed['qualified_pending_operator_runtime'] is True and printed['archive']==outer['archive'],
        "full original outer stdout and terminal agree")
    require({key:outer['archive'][key] for key in ('bytes','sha256')}==identity(raw),"outer binds exact original ZIP")
    with zipfile.ZipFile(io.BytesIO(raw)) as peek:
        require(peek.getinfo('inputs/EXECUTION_BINDING_R0.private.json').file_size<=2*MIB,
                "bounded frozen binding before decode")
        binding_raw=peek.read('inputs/EXECUTION_BINDING_R0.private.json')
        require(sha(binding_raw)==BINDING_SHA,"exact frozen stage binding")
        binding=decode(binding_raw)
    custody={'OUTER_INTENT.private.json','CHILD_INTENT.private.json','CHILD_IDENTITY.private.json','CHILD.stdout','CHILD.stderr',
        'INPUT_ENVIRONMENT_BEFORE.private.json','INPUT_ENVIRONMENT_AFTER.private.json',
        'GUARDED_LAUNCHER_RESULT.json','PROCESS_OBSERVATIONS.private.json','OUTER_PHASE_TERMINAL.private.json'}
    names={'inputs/'+name for name in binding['files']}|{'inputs/EXECUTION_BINDING_R0.private.json',
        'ENTRY_INTENT.private.json','original/CLOSED_RAW.zip','original/TERMINAL.json','OUTER_MEMBERS.json'}
    names|={'custody/'+name for name in custody}
    archive,index=verified_zip(raw,names,'OUTER_MEMBERS.json',256*MIB)
    with archive:
        require(index['primary_success_validated'] is True and outer['archive']['members']==len(names)
                and outer['archive']['primary_original_bytes_unchanged'] is True,"actual successful custody")
        for name,wanted in binding['files'].items():
            require(identity(archive.read('inputs/'+name))==wanted,"complete input byte pin: "+name)
        stage_raw=archive.read('inputs/SPECIALS_STAGE_PROTOCOL_R0.private.json');stage=decode(stage_raw)
        require(identity(stage_raw)==binding['stage_protocol'] and stage['new_native_calls']==11
                and stage['new_standard_calls']==stage['new_compile_emit_link_VM_calls']==0,
                "only the previously unentered eleven-case stage")
        entry=decode(archive.read('ENTRY_INTENT.private.json'))
        require(entry['binding_sha256']==BINDING_SHA and entry['candidate_executions_before_outer']==0
                and entry['automatic_retries']==0 and entry['materialized_files']=={
                    **binding['files'],'EXECUTION_BINDING_R0.private.json':identity(binding_raw)},
                "actual complete entry materialization and prior-zero frontier")
        process=audit_process(archive,outer,binding)
        guards=audit_saved_guards(archive,binding,{'artifact':stage['original_artifact']})
        terminal=decode(archive.read('original/TERMINAL.json'));inner_raw=archive.read('original/CLOSED_RAW.zip')
        require(terminal['status']=='passed_pending_outer' and terminal['archive']['members']==13
                and {key:terminal['archive'][key] for key in ('bytes','sha256')}==identity(inner_raw),
                "original inner terminal and complete closed ZIP")
        inner,inner_index=verified_zip(inner_raw,stage['closed_inner_members'],'CLOSED_MEMBER_INDEX.json',224*MIB)
        with inner:
            require(inner.read('EXECUTION_PROTOCOL.json')==archive.read('inputs/PROTOCOL_R0.json')
                    and inner.read('STAGE_PROTOCOL.private.json')==stage_raw,"both original and new protocol bytes")
            original=decode(inner.read('ORIGINAL_STANDARD_REVIEW.json'))
            require(identity(inner.read('ORIGINAL_STANDARD_REVIEW.json'))==stage['original_standard_review']
                    and original['standard']['records']==395573 and original['specials_executed_in_original']==0
                    and original['original_whole_gate']=={'operator_exit':1,'outer_exit':1,'child_exit':1,
                                                          'qualified_as_whole_gate':False},
                    "original failed stage and separate completed standard review")
            artifact=identity(inner.read('converter.so'))
            require(artifact==stage['original_artifact']==binding['original_artifact_reused']
                    and identity(inner.read('BUILD_RECEIPT.private.json'))==stage['original_build_receipt'],
                    "original 21944-byte image and receipt, no new compilation")
            origin=decode(inner.read('REUSED_BUILD_ORIGIN.json'))
            require(origin['artifact']==artifact and origin['new_compile_emit_link_calls']==0
                    and origin['original_compiler_calls_not_recounted'] is True
                    and origin['original_whole_gate_remains_failed'] is True,"explicit original artifact reuse")
            source=decode(inner.read('SOURCE_INPUTS.json'));rows={row['path']:row for row in source['files']}
            require(len(rows)==len(source['files'])==len(stage['source_inputs'])
                    and set(rows)==set(stage['source_inputs']),"complete original and new source retention")
            for name,row in rows.items():
                require(row['content'].encode()==archive.read('inputs/source/'+name)
                        and {key:row[key] for key in ('bytes','sha256')}==stage['source_inputs'][name],
                        "actual retained full source bytes")
            reader=load_independent_reader(args.original_reader)
            require(identity(stable_bytes(args.original_reader,MIB))==binding['files']['source/verify_saved_records.py'],
                    "same original independent special expectations")
            special,timing=reader.audit_special(inner)
            intents=audit_intents(inner,reader,artifact)
            result=decode(inner.read('RESULT.json'));calls={'native_entered':11,'native_returned':11,'standard_saved':0,'special_saved':11}
            require(result['calls']==terminal['calls']==outer['qualification']['calls']==calls
                    and result['special_counts']=={'total':11,'ABI_refusals':6,'Core_length_refusals':5}
                    and result['status']=='passed_pending_outer'
                    and result['inputs_before']==result['inputs_after']==stage['source_inputs']
                    and result['new_compile_emit_link_VM_calls']==result['new_standard_calls']==0
                    and result['original_whole_gate_remains_failed'] is True
                    and result['native_phase_elapsed_through_records_seconds']<360
                    and terminal['elapsed_through_archive_seconds']<540,"full actual eleven-case frontier and limits")
    require(stable_bytes(args.archive,31*MIB)==raw,"original archive unchanged after saved review")
    return {'schema':'hepta.probability-q16.specials-saved-review.r0','status':'passed',
        'actual_special_calls':11,'new_standard_calls':0,'new_compiler_emit_link_VM_calls':0,
        'actual_special_split':special,'all_original_backing_views_redzones_statuses_exact':True,
        'artifact':artifact,'original_standard_review':stage['original_standard_review'],
        'original_whole_gate_remains_exit1':True,'standard_reader_INTENT_original_missing':True,
        'no_standard_stream_reread_or_reexecution_in_this_reader':True,
        'request':identity(request_raw),'original_status':identity(status_raw),'original_start':identity(start_raw),
        'original_control_logs':{name:identity(data) for name,data in logs.items()},
        'original_outer':identity(outer_raw),'original_archive':{**identity(raw),'members':len(names)},
        'process_closure':process,'environment_guards':guards,'per_call_intents':intents,
        'actual_native_call_timings':timing,'original_whole_cost':{key:outer[key] for key in
            ('parent_CPU_seconds_cumulative','children_CPU_seconds_cumulative','wall_through_archive_readback_seconds')},
        'saved_reader_elapsed_seconds_before_result':time.monotonic()-START,
        'reader_candidate_compiler_VM_native_calls':0,'business_owner_adoption_qualified':False,
        'aggregate_CPU_bound_claimed':False}


def main():
    parser=argparse.ArgumentParser()
    for name in ('archive','archive-sha256','outer','status','start','read','request','original-reader','output'):
        parser.add_argument('--'+name,required=True)
    args=parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU,(90,100));resource.setrlimit(resource.RLIMIT_AS,(512*MIB,512*MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE,(2*MIB,2*MIB));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    def expired(*_):raise TimeoutError('special saved review 120-second wall trigger')
    signal.signal(signal.SIGALRM,expired);signal.setitimer(signal.ITIMER_REAL,120)
    write_new(args.output+'.INTENT.json',{'schema':'saved-special-review.intent.r0',
        'reader':identity(stable_bytes(__file__,MIB)),'expected_request_sha256':REQUEST_SHA,
        'expected_binding_sha256':BINDING_SHA,'original_archive_sha256':args.archive_sha256,
        'new_candidate_compiler_VM_native':0,'standard_replay':0,'original_whole_gate_stays_failed':True})
    try:
        result=audit(args);require(time.monotonic()-START<120,'saved review pre-result wall')
        write_new(args.output,result);require(time.monotonic()-START<120,'saved review post-fsync wall')
        print(json.dumps(result,sort_keys=True),flush=True)
    except BaseException as exc:
        write_new(args.output+'.FAILURE.json',{'error':repr(exc),'traceback':traceback.format_exc(),
            'original_whole_gate_stays_failed':True,'new_candidate_compiler_VM_native':0})
        raise
    finally:signal.setitimer(signal.ITIMER_REAL,0)


if __name__=='__main__':main()
