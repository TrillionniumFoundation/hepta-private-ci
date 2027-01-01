"""Saved-artifact audit only. No model, optimizer, NumPy, Torch, RNG or official code import."""
import ast, collections, hashlib, io, json, math, os, resource, signal, stat, struct, sys, time, zipfile
from pathlib import Path, PurePosixPath
BASE = Path('/dev/shm/bd719729_wsp')
ORIGINAL_ZIP = BASE/'SCAN_Exposure_Adam_Actual_20270101_bd7197.zip'
MEMBERS_ROOT = BASE/'scan_exposure_actual'
OUTPUT = BASE/'scan_exposure_independent_actual_audit_v1'/'audit_once'
ZIP_SHA = 'b571b1b9a1ab3e4fa6827790f6bf4901e1fe65e37567c4c6cc9799989e3d6b6a'
EXPECTED_RESULT = 'f02843eeb3125de5fff67050f03f889e7012a0c28af4fe659c70fa3dd05257ac'
EXPECTED_OWNER = '462abb95048070ee1eabca2f308cfe04aac78fe40efa2b1fd34af3f3354a1806'
START = time.monotonic()
CHECKS = []
COUNTS = collections.Counter()
def need(ok, message):
    if not ok: raise AssertionError(message)
def checked(name, ok):
    need(ok, name); CHECKS.append(name)
def digest(b): return hashlib.sha256(b).hexdigest()
def durable(path, obj):
    raw=(json.dumps(obj,ensure_ascii=False,allow_nan=False,indent=2)+'\n').encode()
    with path.open('xb') as f: f.write(raw); f.flush(); os.fsync(f.fileno())
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
    return {'bytes':len(raw),'sha256':digest(raw)}
def stop(signum, frame): raise TimeoutError('audit resource boundary '+str(signum))
def safe_name(name):
    p=PurePosixPath(name)
    return bool(name) and not name.startswith('/') and '\\' not in name and '\x00' not in name and all(x not in ('','..','.') for x in p.parts) and str(p)==name
def verify_descriptor(b,d):
    need(len(b)==d['bytes'] and digest(b)==d['sha256'],'descriptor bytes/SHA')
def parse_npy(raw):
    need(raw[:6]==b'\x93NUMPY','NPY magic')
    version=tuple(raw[6:8])
    need(version in ((1,0),(2,0),(3,0)),'NPY version')
    k=2 if version==(1,0) else 4
    n=int.from_bytes(raw[8:8+k],'little')
    need(0<n<=4096 and len(raw)>=8+k+n,'NPY header limit')
    hdr=ast.literal_eval(raw[8+k:8+k+n].decode('utf8' if version==(3,0) else 'latin1'))
    need(set(hdr)=={'descr','fortran_order','shape'} and hdr['fortran_order'] is False,'NPY C order exact header')
    dtype=hdr['descr']; shape=hdr['shape']
    widths={'<i8':8,'|i1':1,'|b1':1,'<f4':4}
    need(dtype in widths and isinstance(shape,tuple) and all(type(x)is int and 0<=x<=2000000 for x in shape),'fixed scalar NPY type/shape')
    data=raw[8+k+n:]
    need(len(data)==math.prod(shape)*widths[dtype],'NPY body exact bytes')
    COUNTS['npy_arrays_decoded']+=1
    COUNTS['npy_body_bytes_verified']+=len(data)
    return {'dtype':dtype,'shape':list(shape),'data':data}
def npz(b, d):
    verify_descriptor(b,d['file'])
    result={}
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        names=[x.filename for x in z.infolist()]
        need(len(names)==len(set(names)) and len(names)==len(d['arrays']),'NPZ unique exact member count')
        for info in z.infolist():
            need(safe_name(info.filename) and '/' not in info.filename and info.filename.endswith('.npy') and not info.flag_bits&1,'NPZ safe NPY member')
            key=info.filename[:-4]
            need(key in d['arrays'] and info.file_size<=20*1024*1024,'NPZ binding/limit')
            a=parse_npy(z.read(info)); expected=d['arrays'][key]
            need(a['dtype']==expected['dtype'] and a['shape']==expected['shape'] and len(a['data'])==expected['bytes'],'NPZ published dtype/shape/bytes')
            result[key]=a
    h=hashlib.sha256()
    for key,a in sorted(result.items()):
        h.update(key.encode()+b'\0'+a['dtype'].encode()+b'\0'+','.join(map(str,a['shape'])).encode()+b'\0'+a['data'])
    need(h.hexdigest()==d['canonical_sha256'],'original canonical NPZ identity independently recomputed')
    COUNTS['npz_archives_verified']+=1
    return result
def values(a):
    fmt={'<i8':'q','|i1':'b','|b1':'B','<f4':'f'}[a['dtype']]
    return memoryview(a['data']).cast(fmt)
def main():
    need(sys.byteorder=='little','little-endian audit host')
    allowed=os.sched_getaffinity(0); os.sched_setaffinity(0,{min(allowed)})
    signal.signal(signal.SIGALRM,stop); signal.signal(signal.SIGXCPU,stop)
    resource.setrlimit(resource.RLIMIT_CPU,(30,31))
    resource.setrlimit(resource.RLIMIT_AS,(512*1024*1024,512*1024*1024))
    signal.setitimer(signal.ITIMER_REAL,40)
    OUTPUT.mkdir(parents=True,exist_ok=False)
    durable(OUTPUT/'INTENT.json',{'schema':'hepta.scan.exposure.saved-audit-intent.v1','zip_sha256':ZIP_SHA,'limits':{'wall_s':40,'cpu_soft_hard_s':[30,31],'address_space_bytes':512*1024*1024,'affinity_cores':1},'new_models_forwards_gradients_rng_reference_calls':0,'test_gold_available':False,'automatic_retry':False})
    failure=None; report=None; exitcode=1
    try:
        rawzip=ORIGINAL_ZIP.read_bytes()
        checked('original_zip_identity',len(rawzip)==954165 and digest(rawzip)==ZIP_SHA)
        blobs={}; index=[]
        with zipfile.ZipFile(io.BytesIO(rawzip)) as z:
            infos=z.infolist(); names=[v.filename for v in infos]
            checked('archive_exact_safe_unique_namespace',len(infos)==63 and len(set(names))==63 and all(safe_name(v) for v in names))
            need(sum(v.file_size for v in infos)<=64*1024*1024,'archive expansion limit')
            for v in infos:
                need(not v.is_dir() and not v.flag_bits&1 and v.file_size<=20*1024*1024,'regular bounded ZIP entry')
                mode=v.external_attr>>16
                need(not stat.S_ISLNK(mode),'no zip symlink')
                b=z.read(v)
                local=MEMBERS_ROOT/v.filename
                need(local.is_file() and not local.is_symlink() and local.read_bytes()==b,'exact local custody '+v.filename)
                blobs[v.filename]=b;index.append({'path':v.filename,'bytes':len(b),'sha256':digest(b),'crc_verified':True})
                COUNTS['zip_members_verified']+=1
        checked('local_namespace_matches_zip',sorted(str(p.relative_to(MEMBERS_ROOT)) for p in MEMBERS_ROOT.rglob('*') if p.is_file())==sorted(blobs))
        def j(name):return json.loads(blobs[name])
        q=j('execution_once/outputs/RESULT.json'); o=j('execution_once/OWNER_TERMINAL.json')
        checked('two_original_terminal_identities',digest(blobs['execution_once/outputs/RESULT.json'])==EXPECTED_RESULT and digest(blobs['execution_once/OWNER_TERMINAL.json'])==EXPECTED_OWNER)
        manifest=j('execution_once/ARTIFACT_MANIFEST.json')
        checked('artifact_manifest_bound_by_owner',o['artifact_manifest']['sha256']==digest(blobs['execution_once/ARTIFACT_MANIFEST.json']))
        mnames=[]
        for d in manifest['files']:
            rel='execution_once/'+d['relative_path'];need(safe_name(rel) and rel in blobs,'manifest member closure')
            verify_descriptor(blobs[rel],d);mnames.append(rel)
        checked('48_manifest_items_exclude_only_two_later_files',len(mnames)==len(set(mnames))==48 and set(k for k in blobs if k.startswith('execution_once/'))==set(mnames)|{'execution_once/ARTIFACT_MANIFEST.json','execution_once/OWNER_TERMINAL.json'})
        freeze=j('source_bundle/SOURCE_FREEZE.json')
        for d in freeze['files']: verify_descriptor(blobs['source_bundle/'+d['relative_path']],d)
        checked('six_frozen_source_members_exact',len(freeze['files'])==6 and digest(blobs['source_bundle/SOURCE_FREEZE.json'])==q['source_freeze']['sha256'])
        for d in j('preparation/PREPARATION_RESULT.json')['files']:
            suffix=d['path'].split('wsp-weightcode-scan-exposure-adam-bd719729-v1/',1)[1]
            verify_descriptor(blobs['source_bundle/'+suffix],d)
        checked('all11_materialized_source_and_review_files',len(j('preparation/PREPARATION_RESULT.json')['files'])==11)
        provider=j('PROVIDER_TERMINAL.public.json'); worker=j('execution_once/outputs/WORKER_TERMINAL.json')
        checked('provider_completed_zero',provider['job_id']=='1a2d0eca69b-5600-4d4' and provider['request_digest']=='59fdb348e534cd7b826eaab01faac15d6c8d488f308d3ae310179b3ce7ee4efd' and provider['state']=='succeeded' and provider['exit_code']==0 and provider['output_complete'] and provider['output_durable'] and provider['terminal_publication_confirmed'] and not provider['timed_out'] and not provider['cancelled'])
        checked('worker_owner_success_and_reap',worker['status']==q['status']==o['status']=='completed' and worker['failure'] is None and o['failure'] is None and o['cleanup']['worker_reaped'] and o['cleanup']['all_direct_children_reaped'] and o['cleanup']['worker_returncode']==0 and o['worker_spawn_attempts']==1)
        checked('worker_result_counts_identical',worker['counts']==q['counts'] and worker['parent_integrity']==q['parent_integrity'])

        ds=q['teacher_dataset']; td=npz(blobs['execution_once/outputs/teacher_dataset.npz'],ds['dataset_archive'])
        schedule=npz(blobs['execution_once/outputs/batch_schedule.npz'],ds['batch_schedule'])
        checked('separate_teacher_summary_matches_result',j('execution_once/outputs/TEACHER_DATASET.json')==ds)
        rowmap=j('execution_once/outputs/TEACHER_ROW_MAP.json')
        rows=rowmap['rows'];need(len(rows)==14232,'row map count')
        x,y,mask,kind=(values(td[k]) for k in ('x','y','supervised_mask','source_kind'))
        old,rx,rp,rc=(values(td[k]) for k in ('old_parent_argmax','jump_reference_x','jump_reference_parent_argmax','jump_reference_class'))
        need(len(x)==len(y)==len(mask)==14232*59,'flattened dataset size')
        supervised=0
        tokens=ds['tokens'];classes=ds['class_names']; inverse={v:k for k,v in tokens.items()}
        need(tokens['OUT']==3 and len(tokens)==17 and len(inverse)==17 and classes[3]=='I_JUMP','token/class identity')
        for i in range(14232):
            m=rows[i]; need(m['row']==i,'row map order')
            off=i*59; xx=x[off:off+59]
            need(all(0<=v<17 for v in xx) and xx[0]==tokens['BOS'],'saved token row range')
            sep=[k for k,v in enumerate(xx) if v==tokens['SEP']]
            need(len(sep)==1,'one saved command separator')
            command=' '.join(inverse[v] for v in xx[1:sep[0]])
            need(command==m['command'],'row-map saved command equality')
            need(sum(v==3 for v in xx)==48,'48 original output slots')
            need(kind[i]==(0 if i<13203 else 1 if i<14167 else 2),'source kind order')
            if i<13203:
                need(m['role']=='old_parent_pseudolabel' and m['teacher_input']==command and m['original_old_grammar_index']==i and 'jump' not in command.split(),'old role metadata')
            elif i<14167:
                k=i-13203; primitive=[p for p in ('walk','look','run') if p not in command.split()][0]
                refcommand=' '.join(primitive if v=='jump' else v for v in command.split())
                need(m['role']=='jump_mapped_parent_pseudolabel' and m['absent_primitive']==primitive and m['teacher_input']==refcommand and m['mapped_class']==3 and m['reference_class']==rc[k]==classes.index('I_'+primitive.upper()),'saved reference mapping metadata')
                rrow=rx[k*59:(k+1)*59];rs=[p for p,v in enumerate(rrow) if v==tokens['SEP']]
                need(len(rs)==1 and ' '.join(inverse[v] for v in rrow[1:rs[0]])==refcommand,'reference saved command')
            else:
                need(m['original_evidence_row']==i-14167 and m['role']==('official_gold_primitive' if i==14167 else 'official_gold_old'),'gold provenance index')
            for t,v in enumerate(xx):
                at=off+t; isout=v==3
                need(mask[at] in (0,1) and bool(mask[at])==isout,'supervised mask exactly OUT')
                need((0<=y[at]<7) if isout else y[at]==-1,'stored target range/IGNORE')
                supervised+=int(isout)
                if i<13203:
                    expected=old[at] if isout else -1
                    need(0<=old[at]<7 and y[at]==expected,'saved old teacher argmax target')
                elif i<14167:
                    k=i-13203; jx=k*59+t
                    need(0<=rp[jx]<7 and (rx[jx]==3)==isout,'reference argmax/slot range')
                    expected=(3 if rp[jx]==rc[k] else rp[jx]) if isout else -1
                    need(y[at]==expected,'saved jump teacher class replacement')
            COUNTS['saved_teacher_rows_verified']+=1
        checked('saved_teacher_mapping_and_masks',supervised==ds['supervised_tokens']==683136 and len(set(r['command'] for r in rows))==ds['distinct_command_count']==14168)
        p0,p1,batch=(values(schedule[k]) for k in ('permutation_0','permutation_1','batch_row_indices'))
        need(len(p0)==len(p1)==14232 and len(batch)==19500,'schedule dimensions')
        expected_set=set(range(14232))
        checked('both_saved_permutations_are_complete',set(p0)==set(p1)==expected_set)
        checked('saved_schedule_exact_concatenation',all(batch[i]==(p0[i] if i<14232 else p1[i-14232]) for i in range(19500)))
        checked('batch219_crosses_original_epoch_boundary',14232-218*65==62 and list(batch[218*65:219*65])==list(p0[218*65:])+list(p1[:3]))
        COUNTS['saved_schedule_indices_verified']=19500
        for g in q['gradient_diagnostics']:
            d=g['archive']; a=npz(blobs['execution_once/outputs/'+Path(d['file']['path']).name],d)
            grad=values(a['masked_gradient_f32']); ids=values(a['batch_row_indices']);step=g['step']
            need(len(grad)==257 and all(math.isfinite(v) for v in grad),'saved finite gradient words')
            need(sum(v!=0 for v in grad)==g['masked_gradient_nonzero_words']==257,'saved nonzero gradient count')
            need(list(ids)==list(batch[(step-1)*65:step*65]),'saved diagnostic uses declared batch')
            COUNTS['saved_gradient_words_verified']+=len(grad)
        for arm in q['adam']:
            d=arm['coordinate_archive'];a=npz(blobs['execution_once/outputs/'+Path(d['file']['path']).name],d)
            need(set(a)=={'tok_emb_jump','head_jump','bias_jump'},'coordinate member set')
            flat=[v for aa in a.values() for v in values(aa)]
            need(len(flat)==257 and all(math.isfinite(v) for v in flat) and d['replacement_not_rounded_additive_delta'],'saved finite replacement coordinates')
            fit=j('execution_once/outputs/'+arm['tag']+'.fit.json')
            need(fit['tag']==arm['tag'] and fit['coordinate_archive']==arm['coordinate_archive'],'individual fit descriptor')
            per=j('execution_once/outputs/'+arm['tag']+'.json')
            need(per==arm,'individual evaluated arm exactly equals RESULT')
            COUNTS['saved_coordinate_words_verified']+=257
        predictions=npz(blobs['execution_once/outputs/predictions.npz'],q['prediction_archive'])
        expected_names={tag+'_'+split for tag in ['base','published_child']+[a['tag'] for a in q['adam']] for split in ('new','old')}
        checked('20_prediction_arrays_structure',set(predictions)==expected_names and all(all(0<=v<7 for v in values(a)) for a in predictions.values()))
        COUNTS['prediction_elements_structurally_checked']=sum(len(values(a)) for a in predictions.values())
        checked('exact15_archive_closure',COUNTS['npz_archives_verified']==15 and set(n for n in blobs if n.endswith('.npz'))=={k for k in mnames if k.endswith('.npz')})
        ev=[json.loads(line) for line in blobs['execution_once/outputs/EVENTS.jsonl'].splitlines()]
        kinds=collections.Counter(e['event'] for e in ev)
        expected_events={'parity_intent':1,'numpy_forward_intent':55,'numpy_forward_return':55,'parity_return':1,'evidence_cache_replay':1,'teacher_targets_completed':14,'adam_fit_intent':2,'train_forward_intent':600,'train_forward_return':600,'backward_intent':600,'backward_return':600,'optimizer_step_intent':600,'optimizer_step_return':600,'checkpoint_forward_intent':8,'checkpoint_forward_return':8,'adam_snapshot_persisted':8,'adam_trajectory_return':2,'test_builder_intent':1,'test_builder_return':1}
        checked('3757_events_exact_types_and_counts',dict(kinds)==expected_events and len(ev)==3757)
        checked('event_elapsed_monotone',all(math.isfinite(e['elapsed_s']) and e['elapsed_s']>=0 for e in ev) and all(b['elapsed_s']>=a['elapsed_s'] for a,b in zip(ev,ev[1:])))
        pos_test=next(i for i,e in enumerate(ev) if e['event']=='test_builder_intent')
        checked('all_fit_returns_and_snapshots_precede_test_gold',sum(e['event']=='adam_trajectory_return' for e in ev[:pos_test])==2 and sum(e['event']=='adam_snapshot_persisted' for e in ev[:pos_test])==8 and not any(e['event'] in ('adam_trajectory_return','adam_snapshot_persisted') for e in ev[pos_test:]))
        for lr in (.001,.01):
            for step in range(1,301):
                ordered=[e['event'] for e in ev if e.get('lr')==lr and e.get('step')==step and e['event'] in ('train_forward_intent','train_forward_return','backward_intent','backward_return','optimizer_step_intent','optimizer_step_return')]
                need(ordered==['train_forward_intent','train_forward_return','backward_intent','backward_return','optimizer_step_intent','optimizer_step_return'],'one ordered existing training batch')
                COUNTS['existing_training_event_groups_verified']+=1
        ni=[e for e in ev if e['event']=='numpy_forward_intent'];nr=[e for e in ev if e['event']=='numpy_forward_return']
        need(len(q['forward_events'])==55,'forward ledger length')
        for i,(a,b,c) in enumerate(zip(ni,nr,q['forward_events'])):
            need(a['index']==b['index']==c['index']==i and all(a[k]==b[k]==c[k] for k in ('phase','arm','rows','input_shape')) and b['output_shape']==[c['rows'],59,7],'saved NumPy event identity')
        checked('55_forwards_49912_rows_109_source_inferred_chunks',sum(x['rows'] for x in nr)==49912 and sum(math.ceil(x['rows']/512) for x in nr)==109)
        checked('same_two_saved_trajectory_records',all(j('execution_once/outputs/adam_lr'+str(t['lr'])+'.trajectory.json')==t for t in q['trajectories']))
        checked('fixed_primary_not_test_selected',q['primary_reference']=={'tag':'adam_lr0.001_step300','predeclared':True} and q['selection']['test_based_selection'] is False and q['selection']['selected_winner'] is None)

        checked('parent_integrity_saved_three_points',all(x=='9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc' for x in q['parent_integrity'].values()))
        checked('input_preservation_saved_count355',q['input_files_preserved']==355)
        checked('cpu4_memory2GiB_actual_cgroup',o['actual_cgroup']['cpu_max']=='400000 100000' and o['actual_cgroup']['memory_max']==2147483648)
        checked('overlapping_prefix_intervals_within_limit',0<q['elapsed_before_result_fsync_s']<=worker['elapsed_before_terminal_fsync_s']<=o['elapsed_before_terminal_fsync_s']<600)
        checked('original_zip_unchanged_after_audit',digest(ORIGINAL_ZIP.read_bytes())==ZIP_SHA)
        rowsout=[]
        for label,readout in [('base',q['base']),('published_child',q['published_child'])]+[(a['tag'],a['readout']) for a in q['adam']]:
            new,old=readout['new'],readout['old']
            need(new['n']==2568 and old['n']==1000,'reported test sizes')
            # This reconciles producer summary integers, not prediction-vs-gold correctness.
            need(abs(new['em_child']-(new['fixed']-new['broken'])/2568)<1e-12,'reported new metric arithmetic')
            need(abs(old['em_child']-(996+old['fixed']-old['broken'])/1000)<1e-12,'reported old metric arithmetic')
            rowsout.append({'tag':label,'new_correct_reported':new['fixed']-new['broken'],'new_n':2568,'old_correct_reported':996+old['fixed']-old['broken'],'old_n':1000,'independently_recomputed_against_gold':False})
        checked('reported_integer_metric_arithmetic_only',len(rowsout)==10)
        COUNTS['saved_teacher_positions_verified']=14232*59
        idx_desc=durable(OUTPUT/'ARTIFACT_IDENTITY_INDEX.json',{'schema':'hepta.scan.exposure.archive-identity-index.v1','zip_sha256':ZIP_SHA,'members':index})
        report={'schema':'hepta.weightcode.scan.exposure-saved-artifact-audit.v1','status':'completed','review_pass':True,
          'scope':'Existing complete archive, unchanged sources, saved arrays, recorded events and reported summary arithmetic. No model/optimizer/reference/RNG rerun.',
          'original_zip':{'bytes':954165,'sha256':ZIP_SHA,'members':63},
          'original_result_sha256':EXPECTED_RESULT,'original_owner_sha256':EXPECTED_OWNER,
          'provider_public_receipt_sha256':digest(blobs['PROVIDER_TERMINAL.public.json']),
          'artifact_manifest_sha256':digest(blobs['execution_once/ARTIFACT_MANIFEST.json']),
          'artifact_identity_index':idx_desc,'checks':CHECKS,'counts':dict(COUNTS),
          'execution_counts_saved':q['counts'],'event_type_counts_verified':dict(kinds),
          'metric_rows_from_producer_summary':rowsout,
          'independent_array_verification':{'all15_npz_byte_and_canonical_identity':True,'all63_npy_header_shape_dtype_body_identity':COUNTS['npy_arrays_decoded']==63,'teacher_saved_argmax_mapping_and_OUT_masks':True,'original65_gold_evidence_truth_separately_retrieved':False,'two_saved_permutations_and_batch_concatenation':True,'random_permutations_regenerated':False,'saved_gradient_finite_nonzero_words':1028,'new_gradient_computations':0,'saved_coordinate_finite_words':2056,'prediction_structure_only':True},
          'evidence_limits':{'official_test_gold_present':False,'test_EM_or_token_accuracy_recomputed':False,'complete_parent_or_child_model_arrays_in_local_archive':False,'parent_canonical_sha_independently_recomputed':False,'outside257_identity_basis':'Recorded producer checks plus previously reviewed exact source; full original model binaries are not present in this local archive.','actual355_remote_input_bytes_read_by_this_auditor':False,'actual355_inputs_preservation_basis':'Original metadata and success receipts, with input manifest exact bytes bound.','formal_test_sample_independence_claimed':False,'source_internal_numpy_chunks_separately_instrumented':False,'no_new_H_or_forward_backward_optimizer_RNG_reference_calls':True},
          'interpretation':{'fixed_primary':'adam_lr0.001_step300','all8_dependent_checkpoints_preserved':True,'test_selected_winner':None,'exposure_overlap_reported_not_independently_recomputed_here':q['comparability']['training_input_overlap_with_test_counted_after_training'],'exact_information_or_compute_match':False,'Hepta_NDU_profit_or_production_conclusion':False},
          'cost':{'science_worker_before_result_fsync_s':q['elapsed_before_result_fsync_s'],'science_worker_before_terminal_fsync_s':worker['elapsed_before_terminal_fsync_s'],'science_owner_before_terminal_fsync_s':o['elapsed_before_terminal_fsync_s'],'cgroup_cpu_before_terminal_fsync_usec':o['cgroup_cpu_before_terminal_fsync_usec'],'overlapping_intervals_not_added':True,'science_end_to_end_total_s':None,'audit_elapsed_before_report_fsync_s':time.monotonic()-START,'audit_cpu_s':time.process_time(),'audit_peak_rss_KiB_linux':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}
        durable(OUTPUT/'AUDIT_RESULT.json',report);exitcode=0
    except BaseException as e:
        failure={'type':type(e).__name__,'message':str(e)}
        durable(OUTPUT/'AUDIT_FAILURE.json',{'status':'failed','failure':failure,'completed_checks':CHECKS,'counts':dict(COUNTS),'new_science_calls':0,'automatic_retry':False})
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
    terminal={'schema':'hepta.scan.exposure.saved-audit-terminal.v1','status':'completed' if exitcode==0 else 'failed','exit_code':exitcode,'failure':failure,'elapsed_before_terminal_fsync_s':time.monotonic()-START,'completed_checks':len(CHECKS),'new_model_forward_backward_optimizer_rng_calls':0,'automatic_retry':False}
    durable(OUTPUT/'AUDIT_TERMINAL.json',terminal)
    print(json.dumps(terminal,allow_nan=False))
    return exitcode
if __name__=='__main__': raise SystemExit(main())
