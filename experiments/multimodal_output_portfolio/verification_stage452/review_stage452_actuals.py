"""Root readback of saved actuals; no candidate imports or scientific calls."""
from pathlib import Path
import json, math, struct, zipfile
from review_stage449_actuals import pin, tool, normal, write
B=Path(__file__).resolve().parent

def hard_ndu():
    r=B/'root_hard_ndu_actual_v1'
    streams=normal(tool(r/'FIRST_READ_0.original.json'),tool(r/'FIRST_READ_1.original.json'),
                   '1a2b5b767aa-d253-3964f',(932,0))
    originals={}
    for f in ['RECEIPTS_TOOL.original.json','SMALL_RESULTS_TOOL.original.json']:
        d=tool(r/f);assert not d['truncated']
        for row in d['files']:
            b=row['text'].encode();assert row['eof'] and pin(b)=={'bytes':row['size'],'sha256':row['sha256']}
            name=Path(row['path']).name
            assert name not in originals
            originals[name]=b
    out=r/'originals';out.mkdir(exist_ok=True)
    for n,b in originals.items():(out/n).write_bytes(b)
    get=lambda n:json.loads(originals[n])
    receipt=get('first_hard_ndu_q1.OUTER_RECEIPT.json')
    assert receipt==json.loads(streams['stdout'])
    for x in [receipt,get('science.RECEIPT.json')]:
        assert x['passed'] and x['error'] is None and x['finalization_errors']==[]
        assert x['archive']['preservation_passed'] and x['archive']['full_member_sha_and_eof_crc_checked']
        assert x['archive']['within_fixed_cap'] and not x['archive']['errors']
    result,kernel,proc,close,outer=[get(n) for n in ['RESULT.json','KERNEL_SUMMARY.json','PROCESS.json','CLOSE_RETURN.original.json','OUTER_RESULT.json']]
    assert result['passed'] and result['kernel_file']==pin(originals['KERNEL_SUMMARY.json'])
    assert result['published_commit']=='44133e5c7e31363d328297cdafa218616e08c344'
    assert result['source_manifest_sha256']=='b810e02da3c7fa4e73d0ab21c0b6def2204a1da91b415d4835276e5b4b9c6381'
    assert result['input_sha256']==pin((r/'ROOT_INPUT_BINDING.json').read_bytes())['sha256']
    assert proc['status']=='PASSED' and proc['error'] is None and not proc['finalization_errors']
    assert all(proc['setup'].values()) and proc['scientific_return_received']
    assert proc['work_wall_seconds']==result['work_wall_seconds']<120
    assert outer['passed_before_archive'] and outer['error'] is None and not outer['finalization_errors']
    assert outer['child']['exit_code']==0 and not outer['child']['timed_out']
    assert outer['science_receipt']==get('science.RECEIPT.json')
    assert close['status']=='ACKNOWLEDGED_COMPLETE' and close['error'] is None
    assert close['captures_durable']==close['captures_recorded']==757
    assert close['events_durable']==close['events_recorded']==2
    assert close['frontier']['durable_frames']==close['frontier']['completed_frames']==759
    assert close['frontier']['closed'] and not close['frontier']['poisoned']
    assert not close['pending_capture_names'] and close['pending_content_records']==0
    assert kernel['new_linearize']==100 and kernel['new_VJP']==20 and kernel['parameter_bar_words']==72
    assert kernel['parameter_updates']==0 and kernel['original_G_status']=='FAILED'
    shapes={'actor_w':[15,3],'actor_b':[3],'actor_mass':[8,3]};bars={}
    for n,sh in shapes.items():
        d=kernel['parameter_bars'][n];raw=bytes.fromhex(d['raw_le_hex']);count=math.prod(sh)
        assert d['shape']==sh and d['dtype']=='<f8' and len(raw)==8*count
        bars[n]=struct.unpack('<'+'d'*count,raw)
        assert all(math.isfinite(v) for v in bars[n])
        assert tuple(float.fromhex(v) for v in d['word_hex'])==bars[n]
    ds=[math.fsum(v*d for v,d in zip(bars['actor_b'],[1,-.5,-.5])),
        math.fsum([v*d for v,d in zip(bars['actor_w'][42:45],[1,-.5,-.5])]+
                  [v*[1/64,-1/128,-1/128][i%3] for i,v in enumerate(bars['actor_mass'])])]
    contract=result['FD_contract'];assert contract['step']==2**-12
    assert len(kernel['FD'])==2
    for j,fd in enumerate(kernel['FD']):
        assert abs(ds[j]-fd['analytic'])<=2**-52
        assert fd['finite_difference']==(fd['plus_root']-fd['minus_root'])/(2*contract['step'])
        assert fd['absolute_error']==abs(fd['finite_difference']-fd['analytic'])
        assert fd['threshold']==contract['absolute_tolerance']+contract['relative_tolerance']*max(abs(fd['analytic']),abs(fd['finite_difference']))
        assert fd['finite'] and fd['nonzero_signal'] and fd['within_frozen_tolerance']
        assert abs(fd['analytic'])>=contract['minimum_absolute_analytic_signal'] and fd['absolute_error']<=fd['threshold']
    assert kernel['baseline_minus_static']==kernel['baseline_recursive_NDU']-kernel['same_owner_saved_static_NDU']
    report={'schema':'ndu.hard-native.root-actual-small-review.v1','passed':True,
        'job_id':'1a2b5b767aa-d253-3964f','complete_durable_stream_bytes':[932,0],
        'full_small_originals':len(originals),'baseline_recursive_NDU':kernel['baseline_recursive_NDU'],
        'same_owner_saved_static_NDU':kernel['same_owner_saved_static_NDU'],'baseline_minus_static':kernel['baseline_minus_static'],
        'fixed_direction_checks':kernel['FD'],'72_gradient_words_read_from_original':True,
        'linearize':100,'VJP':20,'captures':757,'frames':759,'work_seconds':result['work_wall_seconds'],
        'outer_archive':receipt['archive']['archive_record'],'science_archive':get('science.RECEIPT.json')['archive']['archive_record'],
        'complete_native_and_typed_payload_independent_review':'pending separate same-job read-only audit',
        'root_new_scientific_calls':0,'parameter_updates':0,'full_coordinate_or_population_gain_claimed':False,
        'original_G_failed_preserved':True}
    write(r/'ROOT_ACTUAL_SMALL_REVIEW.json',report)
    return {'hard_ndu':'PASS','baseline':report['baseline_recursive_NDU'],'static':report['same_owner_saved_static_NDU'],'FD_absolute_errors':[x['absolute_error'] for x in kernel['FD']]}

def worker():
    r=B/'root_worker_actual_review_v4';a=B/'runtime_hia_bounded_numeric_worker_v1/artifacts'
    hand=json.loads((a/'ACTUAL_HANDOFF.json').read_text());raw=(a/'ACTUAL_COMPACT.zip').read_bytes()
    assert pin(raw)=={k:hand['compact_archive'][k] for k in ['bytes','sha256']}
    end=raw.rfind(b'PK\x05\x06');assert end>=0 and end+22+struct.unpack_from('<H',raw,end+20)[0]==len(raw)
    info=tool(r/'ARCHIVE_INFO_TOOL.original.json')
    assert {'bytes':info['size'],'sha256':info['sha256']}=={k:hand['original_full_archive']['archive'][k] for k in ['bytes','sha256']}
    verified=[];direct=0
    with zipfile.ZipFile(a/'ACTUAL_COMPACT.zip') as z,zipfile.ZipFile(a/'SOURCE_PACKET_v4.zip') as source:
        names=z.namelist();assert len(names)==len(set(names))==296 and z.testzip() is None
        mf=json.loads(z.read('COMPACT_FILE_MANIFEST.json'));rows={x['name']:x for x in mf['members']}
        assert set(names)==set(rows)|{'COMPACT_FILE_MANIFEST.json'}
        full=json.loads(z.read('actual/EVIDENCE_FILE_MANIFEST.original.json'))
        original={x['name']:x for x in full['members']};assert len(original)==1235
        for n in names:
            b=z.read(n);p=pin(b)
            if n in rows:assert p=={k:rows[n][k] for k in ['bytes','sha256']}
            if n.startswith('source/'):
                assert b==source.read(n[7:])
                assert p=={k:original[n][k] for k in ['bytes','sha256']}
            if n.startswith('actual/direct/'):
                ref=original['run_v1/'+n[len('actual/direct/'):]]
                assert p=={k:ref[k] for k in ['bytes','sha256']};direct+=1
            verified.append({'name':n,**p})
        assert len(source.namelist())==226
        def loadtool(n):
            q=json.loads(z.read(n));assert not q.get('isError')
            if 'content' not in q:return q
            return q.get('structuredContent') or json.loads(''.join(c['text'] for c in q['content'] if c['type']=='text'))
        streams=normal(loadtool('controls/COMPILE_STATUS.original.json'),loadtool('controls/COMPILE_LOGS.original.json'),
                       '1a2b5a3cfe9-d253-39489',(256,0))
        ret=json.loads(streams['stdout']);assert ret['passed'] and not ret['finalization_errors']
        result=json.loads(z.read('actual/RESULT.original.json'))
        assert pin(z.read('actual/RESULT.original.json'))=={k:ret['result'][k] for k in ['bytes','sha256']}
        assert result['passed'] and result['error'] is None and not result['finalization_errors']
        rr=result['result'];assert rr['tests_passed']==17 and rr['compiled_real_types'] and not rr['stub_types']
        assert rr['scientific_backend_dispatches']==rr['target_reads']==0 and rr['cargo_test']['exit_code']==0
        for stream in ['stdout','stderr']:
            assert pin(z.read('actual/direct/CARGO_TEST.'+stream+'.original'))=={k:rr['cargo_test'][stream][k] for k in ['bytes','sha256']}
        lines=z.read('actual/direct/CARGO_TEST.stdout.original').splitlines()
        assert sum(v.startswith(b'test ') and v.endswith(b' ... ok') for v in lines)==17
        assert any(b'test result: ok. 17 passed; 0 failed' in v for v in lines)
        checks=json.loads(z.read('actual/SAVED_EVIDENCE_CHECKS.json'));assert len(checks)==983 and all(x['passed'] for x in checks)
        domain='actual/direct/worker_test_runs/packing_domains/'
        d=json.loads(z.read(domain+'RESULT.json'));assert d['passed'] and (d['cases'],d['returns'],d['expected_rejections'])==(7,2,5)
        assert d['model_or_native_calls']==d['candidate_imports']==0
        for rec in d['records']:
            q=rec['request'];assert json.loads(z.read(domain+q['name']+'.REQUEST.json'))==q
            assert json.loads(z.read(domain+q['name']+'.RETURN.json'))==rec
            assert pin(bytes.fromhex(q['raw_hex']))==rec['original_words']
            assert (rec['error'] is not None)==q['expect_rejection']
            if not q['expect_rejection']:assert rec['result']['raw_words_unchanged']
    report={'schema':'ndu.worker.root-compact-actual-review.v4','passed':True,
        'job_id':'1a2b5a3cfe9-d253-39489','compact_archive':pin(raw),'members_verified':verified,
        'all_296_members_CRC_SHA_EOF_verified':True,'all_226_frozen_source_words_equal':True,
        'complete_original_index_members':1235,'direct_originals_crossbound_to_full_index':direct,
        'full_remote_archive_directly_pinned':{'bytes':info['size'],'sha256':info['sha256']},
        'whole_full_remote_archive_downloaded':False,'normal_complete_durable_bytes':[256,0],
        'actual_real_types_interface_tests':17,'packing_cases':7,'packing_expected_rejections':5,
        'retained_independent_checks':983,'new_root_science_or_compiles':0,
        'scientific_numeric_dispatch_or_main_registration_claimed':False}
    write(r/'ROOT_COMPACT_ACTUAL_REVIEW.json',report)
    return {'worker':'PASS','compact_members':296,'actual_tests':17,'direct_originals':direct}

if __name__=='__main__':print(json.dumps([hard_ndu(),worker()],ensure_ascii=False))
