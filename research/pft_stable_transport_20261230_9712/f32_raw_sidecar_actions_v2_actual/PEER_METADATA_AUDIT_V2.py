"""Read-only stdlib verification of saved V2 records; never imports product code."""
from pathlib import Path, PurePosixPath
import hashlib, json, os, resource, signal, stat, time, zipfile, zlib

P = Path('/tmp/pft971240-f32-raw-sidecar-actual-v2')
BASE = 'pft971240-f32-raw-sidecar-actions-v2-53132102668'
R = P / 'original' / BASE
V1 = Path('/tmp/pft971240-f32-raw-sidecar-actual-v1/original/pft971240-f32-raw-sidecar-actions-v1-53127722531')
resource.setrlimit(resource.RLIMIT_CPU, (30, 35))
resource.setrlimit(resource.RLIMIT_AS, (512*1024*1024, 512*1024*1024))
signal.alarm(45)
t0, c0 = time.monotonic(), time.process_time()
checks, originals, errors = [], {}, []

def need(test, name):
    checks.append({'check': name, 'passed': bool(test)})
    if not test:
        raise ValueError(name)

def ident(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def file_identity(path):
    st = path.stat(follow_symlinks=False)
    need(stat.S_ISREG(st.st_mode), 'regular:' + str(path.relative_to(P) if path.is_relative_to(P) else path))
    h, n = hashlib.sha256(), 0
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024*1024), b''):
            h.update(chunk); n += len(chunk)
    value = {'bytes': n, 'sha256': h.hexdigest()}
    originals[str(path)] = (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns, value)
    need(n == st.st_size, 'size_stable:' + path.name)
    return value

def read_json(path):
    value = file_identity(path)
    raw = path.read_bytes()
    need(ident(raw) == value, 'json_read_identity:' + path.name)
    return json.loads(raw), raw

def pin(path, expected, label):
    actual = file_identity(path)
    need(actual == {k: expected[k] for k in ('bytes', 'sha256')}, label)
    return actual

def archive(path, local_root, inner=False):
    inventory = {}
    with zipfile.ZipFile(path) as z:
        entries = z.infolist()
        need(len({i.filename for i in entries}) == len(entries), path.name + ':unique_names')
        for i in entries:
            q = PurePosixPath(i.filename)
            need(not q.is_absolute() and '..' not in q.parts and '\\' not in i.filename and not i.is_dir(), path.name + ':safe_path:' + i.filename)
            need(i.compress_type == zipfile.ZIP_STORED and not (i.flag_bits & 1), path.name + ':stored_unencrypted:' + i.filename)
            h, crc, n = hashlib.sha256(), 0, 0
            with z.open(i) as f:
                for chunk in iter(lambda: f.read(1024*1024), b''):
                    h.update(chunk); crc = zlib.crc32(chunk, crc); n += len(chunk)
            got = {'bytes': n, 'sha256': h.hexdigest()}
            need(n == i.file_size and (crc & 0xffffffff) == i.CRC, path.name + ':full_crc:' + i.filename)
            local = R/'public/FILESYSTEM_ENTRIES.json' if inner and i.filename == 'FILESYSTEM_ENTRIES.json' else local_root / i.filename
            need(file_identity(local) == got, path.name + ':local_bytes:' + i.filename)
            inventory[i.filename] = dict(got, crc32=i.CRC)
    return inventory

result = {'schema': 'pft.f32-raw.sidecar.independent-saved-record-review.v2', 'audit_kind': 'read-only_saved_bytes_and_metadata', 'test_reruns': 0, 'compilations': 0, 'product_source_imports': 0, 'model_calls': 0, 'H_calls': 0, 'new_controls': 0}
try:
    outer_path = P/'PFT_F32_Raw_Sidecar_V2_Run_53132102668.zip'
    result['outer_zip_identity'] = pin(outer_path, {'bytes': 59814966, 'sha256': '8bb4e9c65a6af6e5e424dd1719c71ce7f54f64516efc64ac47fb00f1c250b7de'}, 'outer_zip_fixed_pin')
    outer = archive(outer_path, P/'original')
    need(len(outer) == 131, 'outer_131_members')
    receipt, receipt_raw = read_json(R/'public/RUN_RECEIPT.json')
    need(ident(receipt_raw) == {'bytes': 63355, 'sha256': '19961c03560c3b10e792d6d49975608b9f1225ad2542524f7c23c8e9100fb9d5'}, 'run_receipt_fixed_pin')
    seal, seal_raw = read_json(P/'original'/(BASE+'.ARTIFACT_SEAL.json'))
    fs, _ = read_json(R/'public/FILESYSTEM_ENTRIES.json')
    result['receipt_identity'], result['seal_identity'] = ident(receipt_raw), ident(seal_raw)
    need(seal['full'] is True and seal['inventory_complete'] is True and seal['errors'] == [], 'seal_complete_no_errors')
    seal_names = set()
    for e in seal['entries']:
        name = BASE + '.' + e['path'] if e['path'] in ('owner.stdout', 'owner.stderr') else BASE + '/' + e['path']
        seal_names.add(name)
        expected = e['followed_upload_identity'] if e['type'] == 'link' else e
        need({k: outer[name][k] for k in ('bytes','sha256')} == {k:expected[k] for k in ('bytes','sha256')}, 'sealed_outer:' + e['path'])
    need(set(outer) == seal_names | {BASE+'.ARTIFACT_SEAL.json'}, 'outer_exact_sealed_roster')
    need(len(seal_names) == 130, 'seal_130_entries')
    need(sum(x['bytes'] for n,x in outer.items() if n != BASE+'.ARTIFACT_SEAL.json') == seal['logical_upload_bytes'], 'seal_logical_byte_sum')
    result['outer_member_count'] = len(outer)
    result['outer_all_members_crc_sha_and_local_bytes_verified'] = True
    result['seal_symlinks'] = [e for e in seal['entries'] if e['type']=='link']
    inner_path = R/'public/RESULTS_ARCHIVE.zip'
    result['inner_zip_identity'] = pin(inner_path, receipt['archive'], 'inner_zip_receipt_pin')
    inner = archive(inner_path, R/'retained', True)
    regular = [e for e in fs['entries'] if e['kind']=='regular']
    links = [e for e in fs['entries'] if e['kind']=='symlink']
    need(len(inner)==125 and len(regular)==124 and len(links)==1, 'inner_and_filesystem_counts')
    need(set(inner)=={e['path'] for e in regular}|{'FILESYSTEM_ENTRIES.json'}, 'inner_exact_regular_roster')
    for e in regular:
        need({k:inner[e['path']][k] for k in ('bytes','sha256')}=={k:e[k] for k in ('bytes','sha256')}, 'filesystem_hash:'+e['path'])
    need(sum(e['bytes'] for e in regular)==fs['regular_bytes'], 'filesystem_regular_total')
    for e in links:
        s = next(x for x in result['seal_symlinks'] if x['path']=='retained/'+e['path'])
        target = bytes.fromhex(e['target_bytes_hex']).decode('utf-8')
        need(target==s['target_text'], 'symlink_target_text_preserved')
    result['inner_member_count'] = len(inner)
    result['inner_all_members_crc_sha_and_local_bytes_verified'] = True
    result['filesystem_regular_entries'] = len(regular)
    result['filesystem_link_entries'] = len(links)
    result['original_link_inode_preservation_claim'] = False
    result['link_boundary'] = 'Inner archive retains the symlink target text in FILESYSTEM_ENTRIES, not a symlink member. Outer uploaded member is the 4-byte followed payload, explicitly identified by the seal. Original inode/link topology is not recreated by this download.'
    prep=R/'retained/prepared'
    freeze,_=read_json(prep/'SOURCE_FREEZE_ACTIONS_V2.json')
    binding,_=read_json(prep/'BASELINE_BINDINGS_V2.json')
    closure,_=read_json(prep/'COMPILE_INPUT_CLOSURE_V2.json')
    need(len(freeze['files'])==14, 'prepared_14_sources')
    for f in freeze['files']: pin(prep/f['path'],f,'prepared_freeze:'+f['path'])
    need(receipt['prepared_sources_before']==freeze['files'], 'prepared_before_full_freeze_equal')
    need(receipt['prepared_sources_after_equal'] is True, 'prepared_after_reported_equal')
    for f in binding['unchanged_files']+binding['modified_originals']:
        pin(R/'retained/baseline_originals'/f['path'],f,'retained_original:'+f['path'])
    for f in binding['candidate_files']:
        pin(prep/'candidate'/f['path'],f,'candidate:'+f['path'])
        pin(V1/'retained/prepared/candidate'/f['path'],f,'v1_candidate_unchanged:'+f['path'])
    pin(V1/'retained/prepared/owned_children.py', file_identity(prep/'owned_children.py'), 'v1_owned_helper_unchanged')
    expected=[{k:f[k] for k in ('bytes','path','sha256')} for f in binding['unchanged_files']+binding['candidate_files']]
    state_lists=[]
    for n in ('SOURCE_after_overlay.json','SOURCE_after_build.json','SOURCE_final.json'):
        d,_=read_json(R/'retained'/n); state_lists.append(d)
        need(d==expected, 'effective_source22:'+n)
    need(receipt['sources_after']==expected and receipt['sources_after_overlay']==expected,'receipt_source22_equal')
    need(len(closure['required_fixture_files'])==8, 'eight_hia_required_include_files')
    for f in closure['required_fixture_files']: pin(R/'retained/baseline_originals'/f['path'],f,'hia_fixture:'+f['path'])
    result['source_checks']={'prepared_files':14,'effective_source_files':22,'unchanged_baseline_files':17,'candidate_files':5,'unchanged_v1_candidate_files':5,'required_hia_fixture_files':8,'closure_manifest_effective_identities':len(closure['effective_source_identities']),'all_121_closure_source_bytes_retained_or_reread':False}
    stdout_path=P/'original'/(BASE+'.owner.stdout')
    stdout=stdout_path.read_bytes()
    begin=b'PFT_F32_RAW_RUN_RECEIPT_BEGIN\n'; end=b'PFT_F32_RAW_RUN_RECEIPT_END\n'
    need(stdout==begin+receipt_raw+end, 'owner_stdout_exact_single_receipt_encoding')
    need(stdout.count(begin)==1 and stdout.count(end)==1, 'owner_receipt_markers_once')
    need(receipt['status']=='completed_passed' and receipt['completed'] is True and receipt['controls_passed'] is True, 'receipt_success')
    need(receipt['errors']==[] and receipt['terminal_unknown'] is False, 'receipt_no_errors_no_unknown')
    need(receipt['original_lock_preserved'] is True and receipt['original_workspace_preserved'] is True, 'actual_source_postchecks_true')
    need(receipt['lock_postcheck']['status']=='matched' and receipt['workspace_postcheck']['status']=='matched', 'tristate_observed_matched')
    need(receipt['source_unchanged'] is True and receipt['inventory_complete'] is True, 'source_and_inventory_complete')
    phases=[]
    for ph in receipt['phases']:
        saved,_=read_json(R/'retained'/('PHASE_'+ph['name']+'.json'))
        need(saved==ph, 'phase_full_record_equal:'+ph['name'])
        for stream in ('stdout','stderr'): pin(R/'retained/logs'/(ph['name']+'.'+stream),ph[stream],'phase_log:'+ph['name']+'.'+stream)
        need(ph['completed'] is True and ph['primary_terminal_received'] is True and ph['primary_exit_code']==0 and ph['owned_tree_empty'] is True and ph['terminal_unknown'] is False and ph['complete_owned_cost_available'] is True and ph['cleanup_errors']==[] and ph['errors']==[], 'phase_terminal_and_cost:'+ph['name'])
        need(all(os.waitstatus_to_exitcode(x['status'])==x['exit_code']==0 for x in ph['wait4']), 'wait4_exit:'+ph['name'])
        cpu=sum(x['user_seconds']+x['system_seconds'] for x in ph['wait4'])
        need(abs(cpu-ph['raw_wait4_cpu_sum_seconds'])<1e-12 and abs(cpu-ph['whole_owned_cpu_seconds'])<1e-12, 'phase_cost_sum:'+ph['name'])
        need(ph['wall_seconds_through_cleanup']<=ph['wall_limit_seconds'], 'phase_wall:'+ph['name'])
        phases.append({k:ph[k] for k in ('name','primary_exit_code','whole_owned_cpu_seconds','raw_wait4_peak_rss_max_kib','wall_seconds_through_cleanup','wall_limit_seconds','limits','wait4','terminal_unknown')})
    need(len(phases)==10, 'ten_owner_phases')
    result['phases']=phases
    result['sum_ten_phase_owned_cpu_seconds']=sum(p['whole_owned_cpu_seconds'] for p in phases)
    result['phase_peak_rss_max_kib']=max(p['raw_wait4_peak_rss_max_kib'] for p in phases)
    result['parent_cost_through_receipt_encoding']={k:receipt[k] for k in ('parent_cpu_seconds_through_receipt_encoding','parent_wall_seconds_through_receipt_encoding','parent_max_rss_kib')}
    controls_out=(R/'retained/logs/controls.stdout').read_text()
    emitted=[json.loads(line.split('F32_RAW_CONTROL ',1)[1]) for line in controls_out.splitlines() if 'F32_RAW_CONTROL ' in line]
    need(len(emitted)==12 and len({x['name'] for x in emitted})==12,'twelve_emitted_control_records')
    need('test result: ok. 12 passed; 0 failed; 1 ignored; 0 measured; 178 filtered out;' in controls_out,'rust_test_summary_exact_scope')
    cases=[]
    for entry in receipt['control_results']:
        case_path=R/'retained/cases'/entry['directory']/'CASE_RESULT.json'
        case,raw=read_json(case_path)
        need(ident(raw)==entry['identity'] and case==entry['result'],'case_receipt_full_equal:'+entry['directory'])
        need(case==next(e for e in emitted if e['name']==case['name']),'case_stdout_semantic_equal:'+entry['directory'])
        need(case['status']=='passed' and case['authority_claim'] is False and case['model_calls']==0 and case['native_calls']==0,'case_scope:'+entry['directory'])
        cases.append({'directory':entry['directory'],'identity':ident(raw),'result':case})
    result['case_records']=cases
    expectations={'after_intent':('admitted','Missing',None,False),'after_raw_chunk':('writing','Partial',65536,False),'after_raw_sync':('writing','Exact',201216,False),'after_commit':('retained','Exact',201216,True)}
    for stage,(phase,status,n,complete) in expectations.items():
        f=next(c['result']['facts'] for c in cases if c['directory']==stage); rb=f['readback']
        need(f['signal']==9 and f['signals_sent']==1 and f['wait_status']=='signal: 9 (SIGKILL)' and f['producer_callbacks']==0 and f['automatic_replay'] is False and f['child_cpu_us'] is None and f['child_peak_rss_bytes'] is None,'owned_sigkill:'+stage)
        need((rb['record']['phase'],rb['file_status'],rb['returned_bytes'],rb['complete_retention_verified'])==(phase,status,n,complete),'crash_recovery_distinction:'+stage)
        need(rb['native_validated'] is False and rb['execution_authorized'] is False and rb['redispatch_allowed'] is False,'crash_no_authority:'+stage)
        child,_=read_json(R/'retained/cases'/stage/'CHILD_INTENT.json')
        need(child=={'stage':stage,'producer_callbacks':0,'source':'durable_control::f32_raw::tests::crash_child'},'crash_child_intent:'+stage)
        need((R/'retained/cases'/stage/'READY').read_bytes()==stage.encode(),'crash_ready_stage:'+stage)
    result['control_counts']=receipt['control_counts']
    need(receipt['control_counts']=={'failed':0,'ignored_child_entry':1,'model_calls':0,'native_calls':0,'owned_sigkill_children':4,'passed':12}, 'fixed_control_counts')
    need(receipt['control_attempts']==1 and receipt['H_calls']==0 and receipt['old_controls_executed']==0 and receipt['model_calls']==0 and receipt['native_calls']==0,'actual_scope_counts')
    need((R/'retained/logs/rustc_version.stdout').read_text()==receipt['exact_rustc_version'] and (R/'retained/logs/cargo_version.stdout').read_text()==receipt['exact_cargo_version'],'toolchain_version_raw_matches')
    need('release: 1.96.0\n' in receipt['exact_rustc_version'],'rust_196')
    pin(R/'retained/RUSTUP_CHANNEL_MANIFEST.toml',receipt['toolchain_manifest'],'rust_channel_manifest')
    compiled=next(x for x in (R/'retained/compiled').iterdir() if x.is_file())
    result['compiled_test_binary_identity']=file_identity(compiled)
    v1,v1raw=read_json(V1/'public/RUN_RECEIPT.json')
    result['prior_v1_receipt_identity']=ident(v1raw)
    result['prior_v1_observed']={k:v1[k] for k in ('status','completed','control_attempts','original_lock_preserved','original_workspace_preserved','terminal_unknown')}
    result['prior_v1_build']=[{'name':p['name'],'exit_code':p['primary_exit_code']} for p in v1['phases'] if p['name']=='build']
    need(v1['control_attempts']==0 and result['prior_v1_build']==[{'name':'build','exit_code':101}], 'prior_v1_failure_not_rerun')
    result['status']='saved_record_checks_passed'
except Exception as e:
    errors.append({'type':type(e).__name__,'message':str(e)})
    result['status']='saved_record_audit_failed'
finally:
    source_changes=[]
    for path,(dev,ino,size,mtime,ctime,identity) in originals.items():
        s=Path(path).stat(follow_symlinks=False)
        if (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)!=(dev,ino,size,mtime,ctime): source_changes.append(path)
    result['input_stat_changes']=source_changes
    result['originals_opened_for_write']=0
    result['originals_metadata_count']=len(originals)
    result['errors']=errors
    result['checks']=checks
    result['checks_passed']=sum(x['passed'] for x in checks)
    result['checks_total']=len(checks)
    result['audit_cost_through_report_encoding']={'cpu_seconds':time.process_time()-c0,'wall_seconds':time.monotonic()-t0,'max_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'scope':'This metadata audit only; does not add scientific controls or repeat tests. Excludes this report final encoding/write.'}
    result['audit_source_identity']=ident(Path(__file__).read_bytes())
    raw=(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
    out=P/'PEER_ACTUAL_REVIEW_V2.json'
    with out.open('xb') as f: f.write(raw); f.flush(); os.fsync(f.fileno())
    print(json.dumps({'status':result['status'],'checks':result['checks_total'],'passed':result['checks_passed'],'errors':errors,'input_stat_changes':source_changes,'report':str(out),**ident(raw)},sort_keys=True))
