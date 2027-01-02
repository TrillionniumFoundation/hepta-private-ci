def functional_delivery(p,inputs,f):
    proof=p.parse(fixed(p,inputs,PROOF));regression=p.parse(fixed(p,inputs,REGRESSION))
    donor=p.zip_items(fixed(p,inputs,DONOR));merged=p.zip_items(fixed(p,inputs,CANDIDATE));old=f['classes']
    need(proof['schema']=='hepta.031.current-history-method-overlay.v1' and proof['passed'] is True
         and proof['actual030']==p.pin(inputs.read(f['parent']['compiled_jar'],32*1024*1024))
         and proof['candidate']=={k:frozen(CANDIDATE)[k] for k in ('bytes','sha256')}
         and proof['donor']=={k:frozen(DONOR)[k] for k in ('bytes','sha256')},'exact actual030 overlay proof required')
    need(set(donor)==TARGETS|ADDED and set(merged)==set(old)|ADDED
         and {n for n in old if old[n]!=merged[n]}==TARGETS
         and all(merged[n]==donor[n] for n in TARGETS|ADDED),'four production classes only')
    need(len(proof['classes'])==3 and {r['entry'] for r in proof['classes']}==TARGETS
         and proof['new_class'] in ADDED and proof['new_class_pin']==p.pin(donor[proof['new_class']]),'exact helper class proof')
    methods={
      PREFIX+'ProfileOwnedTask.class':('currentRecentsOnce(Lorg/trillionnium/hepta/background/BackgroundOwnedSingleTask$Task;Lorg/trillionnium/hepta/background/BackgroundOwnedSingleTask$Task;Lorg/trillionnium/hepta/background/ProfilePermissionTransient$Proof;ZJJ)Lorg/trillionnium/hepta/background/ProfileTaskPolicy$Recents;',1,False,209),
      PREFIX+'ProfileTaskPlatform.class':('openCurrentHistoryRead(JJ)Lorg/trillionnium/hepta/background/PublicCurrentHistoryRead;',0,True,59),
      PREFIX+'BackgroundTaskOrganizer.class':('currentHistoryTaskRead(Ljava/lang/Object;JJLjava/util/function/LongSupplier;)Lorg/trillionnium/hepta/background/BackgroundTaskOrganizer$PublicTaskRead;',0,True,54)}
    for row in proof['classes']:
        name=row['entry'];method,changed,added,unchanged=methods[name]
        need(row['before']==p.pin(old[name]) and row['after']==p.pin(donor[name])
             and row['method']==method and row['modified_old_methods']==changed
             and row['new_method'] is added and row['unchanged_old_methods']==unchanged,'exact method donor linkage: '+name)
    need(proof['unchanged_original_entries']==2826 and proof['unchanged_old_methods']==322
         and proof['old_methods_modified']==1 and proof['old_class_methods_added']==2
         and proof['original_read_started_not_rebased'] is True
         and proof['original_1500ms_and_rpc_bounds_preserved'] is True
         and proof['reader_schedule_and_validator_bytecode_unchanged'] is True
         and proof['main028_async029_monitor030_and_prepared_input_overlays_preserved'] is True
         and proof['phone_operations']==0 and proof['business_goal_verified'] is False,'preservation boundary differs')
    need(regression['schema']=='hepta.031.history-test-build.v1' and regression['passed'] is True
         and regression['phone_operations']==0,'actual production-class regression required')
    commands=regression['commands'];need([r['name'] for r in commands]==['compile','baseline','fixed'],'regression cohort differs')
    for row in commands:need(row['exit_code']==0,'regression command failed')
    need(commands[0]['argv'][0]==str(f['tools']['javac']) if 'javac' in f['tools'] else
         commands[0]['argv'][0]==str(f['tools']['java'].with_name('javac')),'original javac required')
    expected_scope='actual merged routing/prefix lifecycle/deadline and unchanged schedule; Android/PM fixtures; no device or full foreign-census acceptance'
    for row in commands[1:]:
        name=row['name'];jar=f['parent']['compiled_jar']['path'] if name=='baseline' else str(CANDIDATE)
        need(row['argv']==[str(f['tools']['java']),'-Xverify:all','-cp',str(FIX/'test-r3/classes')+':'+jar+':'+str(f['tools']['android_jar']),
             'org.trillionnium.hepta.background.CurrentHistoryReadTest',name] and row['stderr']=='','actual verifier execution differs')
        outcome=p.parse(row['stdout'].splitlines()[0].encode())
        need(outcome=={'schema':'hepta.031.actual-class-history-tests.v1','passed':True,'revision':name,
             'checks':8 if name=='baseline' else 61,'expected_refusals':0 if name=='baseline' else 29,
             'phone_operations':0,'scope':expected_scope},'actual regression outcome differs')
    source_raw=inputs.read({'path':str(SOURCES),'bytes':8472,'sha256':SOURCES_SHA});sources=p.parse(source_raw)
    need(sources['schema']=='hepta.031.production-overlay-source-pins.v1' and len(sources['sources'])==14
         and len(sources['fixtures'])==11 and sources['test_fixtures_are_live_authority'] is False,'exact source manifest')
    for row in sources['sources']+sources['fixtures']:inputs.check(row)
    compiled=p.parse(fixed(p,inputs,COMPILE));overlay_run=p.parse(fixed(p,inputs,OVERLAY_RUN))
    need(compiled['schema']=='hepta.031.current-history-compile.v1' and compiled['passed'] is True
         and compiled['phone_operations']==0 and [r['name'] for r in compiled['commands']]==['baseline','candidate']
         and all(r['exit_code']==0 and r['stderr']=='' for r in compiled['commands']),'actual frontend compile')
    need(overlay_run['schema']=='hepta.031.current-history-overlay-build.v1' and overlay_run['passed'] is True
         and overlay_run['phone_operations']==0 and [r['name'] for r in overlay_run['commands']]==['compile-overlay','overlay']
         and all(r['exit_code']==0 and r['stderr']=='' for r in overlay_run['commands'])
         and p.parse(overlay_run['commands'][1]['stdout'].encode())==proof,'actual ASM output required')
    f.update(donor=donor,method_proof=proof,regression=regression,
        delivery={'schema':'hepta.031.same-census-history-donor.v1','scope':SCOPE,'donor':frozen(DONOR),'tested_candidate':frozen(CANDIDATE),
          'refs':{'method_proof':frozen(PROOF),'host_regression':frozen(REGRESSION),'source_compile':frozen(COMPILE),'overlay_build':frozen(OVERLAY_RUN)},
          'sources':sources['sources'],'source_manifest':ref(p.file_id(SOURCES)),'phone_qualified':False,'signed':False,'installed':False,
          'original_1500ms_deadline_preserved':True,'same_original_binder_and_raw_recents_only':True})
    return f
def preflight(p,inputs):return functional_delivery(p,inputs,parent030(p,inputs))
