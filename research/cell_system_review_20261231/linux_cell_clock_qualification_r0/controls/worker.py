"""One original clock-only preparation/build/seven-test service; no retry."""
import os
from pathlib import Path
import resource
import signal
import time
import traceback
import custody as C
import source_guard as Q
import clock_common as K
import prepare
import graph_guard as G
import saved_results as S
import archive_stream as A

def main(capsule,msha):
    started=time.monotonic();capsule,_,binding,protocol=K.load_capsule(capsule,msha)
    signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.signal(signal.SIGXCPU,signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU})
    C.need(not ({signal.SIGALRM,signal.SIGXCPU}&signal.pthread_sigmask(signal.SIG_BLOCK,set())),'unmasked worker observer and CPU signals')
    work=Path(os.environ['CLOCK_WORK']).resolve(strict=True);root=work/'evidence'
    source=Path(os.environ['CLOCK_SOURCE']).resolve(strict=True);target=work/'target';products=work/'products'
    permit=root/'ORIGINAL_SERVICE_PERMIT.json'
    while not permit.exists():C.need(time.monotonic()-started<15,'original service handshake');time.sleep(.02)
    auth=C.strict(C.read(permit));C.need(auth['main_pid']==os.getpid() and auth['manifest_sha256']==msha and auth['observed_running'] is True,'original bound worker permit')
    frozen=C.strict(C.read(root/'FROZEN_ENVIRONMENT.private.json',4*C.MiB))
    C.need(all(os.environ.get(k)==v for k,v in frozen['environment'].items()),'same worker environment')
    sinv=C.strict(C.read(root/'SOURCE_FINAL_INVENTORY.json',32*C.MiB));mutable=C.strict(C.read(root/'source/MUTABLE_BEFORE.json',32*C.MiB))
    import held_commands as H
    H.START=started;H.DEADLINE=started+7185
    T={k:v['selected_path'] for k,v in frozen['tools'].items()}
    phases=[];graphs={};runtime_outputs={};state={'schema':'hepta.clock4.worker-result.r0','status':'running',
      'HIA_B3_builds':0,'application_ACT_forecast_prior_calls':0,'worker_dispatches':0,'owner_adoptions':0,
      'ordinary_default_lib_build_attempts':0,'ordinary_default_lib_builds_completed':0,'nextest_list_invocations':0,
      'test_runner_invocations':0,'clock_test_calls_observed':0,'automatic_retries':0}

    def phase(label,argv,seconds,cpu=(1800,1900),as_bytes=None,cwd=source/'codex-rs'):
        K.free_guard(work);Q.verify_tools(frozen['tools'])
        request={'schema':'fee-act.production.phase-request.r0','phase_scope':'clock4-only','argv':[str(x) for x in argv],'CPU_soft_hard':list(cpu),
                 'AS_bytes':as_bytes,'file_bytes':C.GiB,'wall_seconds':seconds,'retry':0}
        path=root/'stages'/(label+'.phase.json');C.save(path,request)
        state['last_phase_intent']=label
        before=resource.getrusage(resource.RUSAGE_CHILDREN)
        code=H.run(label,[T['python3'],'-I','-S','-B',capsule/'controls/stage_entry.py',path],seconds+2,cwd=cwd)
        after=resource.getrusage(resource.RUSAGE_CHILDREN)
        r={'label':label,'returncode':code,'children_user_cpu_delta':after.ru_utime-before.ru_utime,
           'children_system_cpu_delta':after.ru_stime-before.ru_stime,'maximum_children_rss_kib':after.ru_maxrss,'limits':request}
        phases.append(r);C.save(root/'stages'/(label+'.resource.json'),r)
        C.need(code==0,'original phase failed; no retry: '+label);return root/'stages'/(label+'.stdout')

    def graph(mode):
        end=min(started+6945,time.monotonic()+300)
        args=['--no-default-features','--features',K.FEATURE] if mode=='clock' else []
        def remaining():C.need(time.monotonic()<end-3,'original300s aggregate graph window');return min(298,end-time.monotonic()-2)
        meta=phase('graph_'+mode+'_metadata',[T['cargo'],'metadata','--format-version','1','--locked',
             '--manifest-path',source/'codex-rs/hepta-infer-worker-host/Cargo.toml','--filter-platform',K.TARGET,*args],remaining(),cpu=(300,310))
        tree=phase('graph_'+mode+'_tree',[T['cargo'],'tree','--locked','--target',K.TARGET,'-p',K.PACKAGE,
             '--edges','normal,build,dev' if mode=='clock' else 'normal,build','--prefix','none',
             '--format','{p}\t{f}','--color','never',*args],remaining(),cpu=(300,310))
        result=G.audit(C.read(meta,32*C.MiB),C.read(tree,32*C.MiB),capsule,source,work/'cargo',root,mode,H.ENV,T['git'],end)
        C.need(time.monotonic()<end,'all graph/resolver/source audit within same300s')
        graphs[mode]=result;return meta

    try:
        C.save(root/'ENVIRONMENT_BEFORE.json',prepare.audit_environment(frozen))
        C.save(root/'SOURCE_BEFORE.json',Q.recheck_inventory(source,sinv))
        # Both actual selected graphs and full selected dependency sources precede even fix/clippy.
        metadata=graph('clock');graph('default');H.ENV['CARGO_NET_OFFLINE']='true'
        C.save(root/'graphs/BUILD_RELEASE.json',{'clock':C.pin(C.encode(graphs['clock'])),'default':C.pin(C.encode(graphs['default'])),
               'Rust_builds_before_release':0,'HIA_V8_rejected':True,'builds_offline_after_both_graphs':True})
        scoped=['-p',K.PACKAGE,'--no-default-features','--features',K.FEATURE,'--locked','--offline','--lib','--target',K.TARGET]
        # Original just recipes add --tests. This can type-check unselected test
        # targets, but cannot execute them; the full dev graph was checked above.
        phase('scoped_fix',[T['just'],'fix',*scoped],2400)
        K.source_inventory_after(source,sinv,root,'after_fix',started+6945,mutable)
        phase('changed_fmt',[T['just'],'fmt','--base',Q.SOURCE_REVISION],600)
        K.source_inventory_after(source,sinv,root,'after_fmt',started+6945,mutable)
        phase('bazel_lock_update',[T['just'],'bazel-lock-update'],900,cwd=source)
        final=K.source_inventory_after(source,sinv,root,'after_locks',started+6945,mutable)
        K.changed_proposal(source,sinv,mutable,final,root)
        phase('changed_fmt_check',[T['just'],'fmt','--check','--base',Q.SOURCE_REVISION],600)
        phase('bazel_lock_check',[T['just'],'bazel-lock-check'],300,cwd=source)
        C.need(not final['changes'],'PREPARATION_REVIEW_REQUIRED: actual changed source/locks need new fixed review')
        Q.recheck_inventory(source,sinv)
        C.save(root/'SOURCE_RELEASE.json',{'reviewed_bytes_unchanged':True,'source':C.pin(C.encode(sinv)),
               'format_fix_Bazel_completed':True,'no_in_job_semantic_blessing':True})
        state['ordinary_default_lib_build_attempts']+=1
        log=phase('ordinary_default_lib_build',[T['cargo'],'build','-p',K.PACKAGE,'--lib','--locked','--offline',
                 '--target',K.TARGET,'--message-format','json'],1800)
        paths,artifact=S.default_library_artifacts(C.read(log,32*C.MiB),source,target)
        library=[]
        for index,p in enumerate(paths):
            destination=products/'default_library'/('file_'+str(index)+p.suffix)
            library.append({'original_path':str(p),'saved_path':destination.relative_to(products).as_posix(),
                            **K.product_copy(p,destination,A.ELF_CAP,started+7185)})
        C.save(root/'DEFAULT_LIBRARY_PRODUCTS.json',{'cargo_record':artifact,'full_original_files':library},8*C.MiB)
        state['ordinary_default_lib_builds_completed']=1
        phase('clock_clippy',[T['just'],'clippy',*scoped],1800)
        Q.recheck_inventory(source,sinv)
        state['nextest_list_invocations']+=1
        listing=phase('nextest_exact_list',[T['cargo'],'nextest','list','--message-format','json',
             '--cargo-metadata',metadata,*scoped,'-E',protocol['expected_tests']['filter']],1800)
        listed=S.listing(C.read(listing,32*C.MiB),protocol)
        binary=Path(listed['binary_path']).resolve(strict=True);C.need(binary.is_relative_to(target),'test ELF in original private target')
        with binary.open('rb') as f:C.need(f.read(4)==b'\x7fELF','actual Linux test ELF')
        testpin=K.product_copy(binary,products/'test_library.elf',A.ELF_CAP,started+7185)
        listed['binary']=testpin;listed['full_original_bytes_included']=True;C.save(root/'EXACT_TEST_LIST.json',listed,8*C.MiB)
        state['test_runner_invocations']+=1
        phase('nextest_exact_run',[T['just'],'test',*scoped,'--retries','0','--test-threads','1',
             '--success-output','immediate','--failure-output','immediate','-E',protocol['expected_tests']['filter']],600,cpu=(120,125))
        C.need(A.stream_pin(binary,A.ELF_CAP,started+7185)==testpin,'same actual test ELF after7')
        junit=source/'codex-rs/target/nextest/local/junit.xml'
        xml=C.read(junit,16*C.MiB);C.write_new(root/'CLOCK_TESTS.junit.xml',xml,16*C.MiB)
        runtime_outputs['codex-rs/target/nextest/local/junit.xml']=C.pin(xml)
        accepted=S.junit_and_logs(xml,C.read(root/'stages/nextest_exact_run.stdout',32*C.MiB),
                                  C.read(root/'stages/nextest_exact_run.stderr',32*C.MiB),listed)
        C.save(root/'CLOCK_TESTS_ACCEPTANCE.json',accepted);state['clock_test_calls_observed']=7

        C.save(root/'SOURCE_RUNTIME_OUTPUTS.json',runtime_outputs)
        C.save(root/'SOURCE_AFTER.json',Q.recheck_inventory(source,sinv,runtime_outputs))
        dependency_after={mode:G.recheck_saved_sources(g,source,work/'cargo',started+7185) for mode,g in graphs.items()}
        C.save(root/'DEPENDENCY_SOURCES_AFTER.json',dependency_after)
        C.save(root/'ENVIRONMENT_AFTER.json',prepare.audit_environment(frozen))
        C.save(root/'LOG_BOUNDS_BEFORE_PRODUCTS.json',K.log_bounds(root))
        complete=A.seal_tree(products,root/'products/COMPLETE_PRODUCTS.zip',started+7185)
        C.save(root/'products/PRODUCT_CUSTODY.json',complete)
        C.save(root/'PRE_REVIEW_RESULT.json',dict(state,phases=phases,status='candidate-stages-completed',
              exact_test_identities=listed['selected'],selected_test_ELF=testpin,product_custody=complete))
        phase('saved_reader',[T['python3'],'-I','-S','-B',capsule/'controls/entry.py','read_saved',capsule,msha,root],
              180,cpu=(120,125),as_bytes=512*C.MiB,cwd=source)
        saved=C.strict(C.read(root/'SAVED_REVIEW_RESULT.json',8*C.MiB))
        C.need(saved['status']=='passed' and saved['clock_tests']==7 and saved['full_test_ELF_verified'] is True,'complete independent saved output checks')
        expected=['graph_clock_metadata','graph_clock_tree','graph_default_metadata','graph_default_tree',
          'scoped_fix','changed_fmt','bazel_lock_update','changed_fmt_check','bazel_lock_check',
          'ordinary_default_lib_build','clock_clippy','nextest_exact_list','nextest_exact_run','saved_reader']
        C.need([p['label'] for p in phases]==expected,'all fixed original phases once')
        C.need(time.monotonic()-started<7185,'complete worker wall')
        state.update(status='passed',phases=phases,clock_tests=7,selected_tests=listed['selected'],
                     full_test_ELF_verified=True,ordinary_default_lib_builds_completed=1,
                     elapsed_seconds=time.monotonic()-started,original_source_unchanged=True)
        C.save(root/'LOG_BOUNDS_FINAL_WORKER.json',K.log_bounds(root))
        C.save(root/'WORKER_RESULT.json',state,8*C.MiB)
        for p in (root/'source',root/'graphs',root/'products',root/'stages',root):C.fsync_dir(p)
        C.need(time.monotonic()-started<7185,'final worker fsync wall')
    except BaseException as error:
        # No retry or extra build. Best-effort reads of already produced bytes
        # remain inside the original wall, byte and disk ceilings.
        partial={}
        if time.monotonic()<started+7160:
            try:
                j=source/'codex-rs/target/nextest/local/junit.xml'
                if j.exists() and not (root/'CLOCK_TESTS.junit.xml').exists():
                    raw=C.read(j,16*C.MiB);C.write_new(root/'PARTIAL_CLOCK_TESTS.junit.xml',raw,16*C.MiB)
                capture_end=min(started+7175,time.monotonic()+220)
                partial={'source_snapshot':K.failure_source_capture(source,sinv,mutable,root,capture_end),
                         'remaining_seconds':max(0,started+7185-time.monotonic())}
            except BaseException as e:partial={'error':type(e).__name__+': '+str(e)}
        state.update(status='failed',phases=phases,error={'type':type(error).__name__,'message':str(error),'traceback':traceback.format_exc()},
                     partial_custody=partial,elapsed_seconds=time.monotonic()-started)
        C.save(root/'FAILURE.json',state,8*C.MiB);raise
