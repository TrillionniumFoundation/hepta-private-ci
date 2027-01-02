"""In-job saved-output verifier. It never executes any test/clock binary."""
import os
from pathlib import Path
import signal
import time
import zipfile
import custody as C
import source_guard as Q
import clock_common as K
import archive_stream as A
import saved_results as S

LABELS=['graph_clock_metadata','graph_clock_tree','graph_default_metadata','graph_default_tree',
  'scoped_fix','changed_fmt','bazel_lock_update','changed_fmt_check','bazel_lock_check',
  'ordinary_default_lib_build','clock_clippy','nextest_exact_list','nextest_exact_run']

def phase_receipts(root,labels):
    out=[]
    for label in labels:
        req=C.strict(C.read(root/'stages'/(label+'.phase.json')))
        r=C.strict(C.read(root/'stages'/(label+'.receipt.private.json'),16*C.MiB))
        C.need(req['schema']=='fee-act.production.phase-request.r0' and req['phase_scope']=='clock4-only' and req['retry']==0,'frozen phase request')
        C.need(r['label']==label and r['returncode']==0 and r['failure'] is None and
               r['reaped'] is True and r['complete_original_group_closed'] is True,'actual terminal0 and held group')
        C.need(r['automatic_retries']==0 and r['start_new_session'] is True and r['held_original_leader'] is True,'original command ownership')
        for suffix in ('stdout','stderr'):
            C.need(Q.stream_pin(root/'stages'/(label+'.'+suffix),32*C.MiB)==r[suffix],'full original streams')
        out.append({'label':label,'elapsed_seconds':r['elapsed_seconds'],'actual_returncode':0})
    return out

def audit(root,capsule,protocol,end,actual_source=None):
    K.log_bounds(root)
    phases=phase_receipts(root,LABELS);original=C.strict(C.read(root/'PRE_REVIEW_RESULT.json',8*C.MiB))
    C.need(original['status']=='candidate-stages-completed' and original['test_runner_invocations']==1 and
           original['nextest_list_invocations']==1 and original['clock_test_calls_observed']==7 and
           original['ordinary_default_lib_builds_completed']==1,'actual pre-review counters')
    for key in ('HIA_B3_builds','application_ACT_forecast_prior_calls','worker_dispatches','owner_adoptions','automatic_retries'):
        C.need(type(original[key]) is int and original[key]==0,'fixed zero count '+key)
    listed=S.listing(C.read(root/'stages/nextest_exact_list.stdout',32*C.MiB),protocol)
    observed=C.strict(C.read(root/'EXACT_TEST_LIST.json',8*C.MiB))
    for k,v in listed.items():C.need(observed[k]==v,'saved full listing interpretation')
    test=S.junit_and_logs(C.read(root/'CLOCK_TESTS.junit.xml',16*C.MiB),C.read(root/'stages/nextest_exact_run.stdout',32*C.MiB),
                          C.read(root/'stages/nextest_exact_run.stderr',32*C.MiB),listed)
    C.need(test==C.strict(C.read(root/'CLOCK_TESTS_ACCEPTANCE.json')),'exact original test acceptance')
    source=C.strict(C.read(root/'SOURCE_FINAL_INVENTORY.json',32*C.MiB));Q.source_link_rows(source)
    outputs=C.strict(C.read(root/'SOURCE_RUNTIME_OUTPUTS.json'));after=C.strict(C.read(root/'SOURCE_AFTER.json'))
    C.need(outputs=={'codex-rs/target/nextest/local/junit.xml':C.pin(C.read(root/'CLOCK_TESTS.junit.xml',16*C.MiB))},'one declared runtime source output')
    C.need(after['inventory_sha256']==C.pin(C.encode(source))['sha256'] and after['qualification_overlays']==outputs,'full saved source identity')
    release=C.strict(C.read(root/'SOURCE_RELEASE.json'));proposal=C.strict(C.read(root/'source/PREPARATION_PROPOSAL.json',32*C.MiB))
    C.need(release['reviewed_bytes_unchanged'] is True and release['format_fix_Bazel_completed'] is True and
           proposal['status']=='reviewed-bytes-unchanged' and proposal['actual_changes']==[],'no adaptive source blessing')
    for label in ('after_fix','after_fmt','after_locks'):
        rev=C.strict(C.read(root/'source'/(label+'.inventory.json'),32*C.MiB))
        C.need(rev['changes']==[] and rev['files']==source['files'],'full intermediate source snapshot')
    before=C.strict(C.read(root/'ENVIRONMENT_BEFORE.json'));after=C.strict(C.read(root/'ENVIRONMENT_AFTER.json'))
    C.need(before==after and before['kernel_domain_unchanged'] is True,'same environment scope')
    frozen=C.strict(C.read(root/'FROZEN_ENVIRONMENT.private.json',4*C.MiB))
    selected=C.strict(C.read(root/'FIXED_PYTHON_PREFLIGHT.private.json'))
    C.need(selected==frozen['fixed_python']==before['fixed_python'] and
           selected['implementation']=='CPython' and selected['version']==[3,12,16,'final',0] and
           selected['pointer_bits']==64 and selected['byteorder']=='little' and
           selected['executable']=={k:frozen['tools']['python3'][k] for k in ('path','bytes','sha256')} and
           frozen['environment']['LD_LIBRARY_PATH']==selected['LD_LIBRARY_PATH'] and
           frozen['environment']['CLOCK_SETUP_PYTHON_PATH']==selected['setup_output_path'],
           'saved fixed interpreter and loader path across source, service and terminal audits')
    for mode in ('clock','default'):
        g=C.strict(C.read(root/'graphs'/('ACTUAL_GRAPH_'+mode.upper()+'.json'),32*C.MiB))
        C.need(g['status']=='passed' and g['mode']==mode and g['unexpected_HIA_or_V8'] is False and
               g['Rust_candidate_builds_before_this_gate']==0 and g['package_count']==len(g['packages']),'both actual prebuild graphs')
        C.need(g['metadata']==C.pin(C.read(root/'stages'/('graph_'+mode+'_metadata.stdout'),32*C.MiB)) and
               g['tree']==C.pin(C.read(root/'stages'/('graph_'+mode+'_tree.stdout'),32*C.MiB)),'full original dependency outputs')

    dependency_after=C.strict(C.read(root/'DEPENDENCY_SOURCES_AFTER.json',8*C.MiB))
    for mode in ('clock','default'):
        g=C.strict(C.read(root/'graphs'/('ACTUAL_GRAPH_'+mode.upper()+'.json'),32*C.MiB))
        C.need(dependency_after[mode]=={'packages':g['package_count'],'files':g['external_source_files'],
            'bytes':g['external_source_bytes'],'same_full_saved_source_hashes':True},'full dependency after-read binding')
    custody=C.strict(C.read(root/'products/PRODUCT_CUSTODY.json'))
    archive=root/'products/COMPLETE_PRODUCTS.zip'
    checked=A.verify_zip(archive,custody['archive'],end)
    C.need(checked==custody and original['product_custody']==custody,'complete product custody exact')
    # The manifest and ELF header are read through one held fd, bracketed by
    # full archive hashes. No full ELF/ZIP allocation is made by this reader.
    fd=os.open(archive,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    before=os.fstat(fd)
    with os.fdopen(fd,'rb') as f:
        A.member_pin(f,custody['archive'],end);f.seek(0)
        with zipfile.ZipFile(f) as z:
            manifest=C.strict(A.read_small_member(z,'MANIFEST.json',32*C.MiB,end))
            members={r['path']:{k:r[k] for k in ('bytes','sha256')} for r in manifest['files']}
            C.need(members.get('test_library.elf')==observed['binary']==original['selected_test_ELF'],'same full executed test ELF')
            with z.open('test_library.elf') as test_elf:C.need(test_elf.read(4)==b'\x7fELF','actual saved test ELF header')
            default=C.strict(C.read(root/'DEFAULT_LIBRARY_PRODUCTS.json',8*C.MiB))
            files=default['full_original_files'];C.need(1<=len(files)<=8 and len({r['saved_path'] for r in files})==len(files),'all ordinary library outputs')
            C.need(set(members)=={'test_library.elf'}|{r['saved_path'] for r in files},'complete exact product namespace')
            for r in files:C.need(members[r['saved_path']]=={k:r[k] for k in ('bytes','sha256')},'ordinary lib full product binding')
            records=[C.strict(line) for line in C.read(root/'stages/ordinary_default_lib_build.stdout',32*C.MiB).splitlines() if line.startswith(b'{')]
            C.need(sum(r==default['cargo_record'] for r in records)==1,'same actual compiler-artifact record')
            C.need(sorted(default['cargo_record']['filenames'])==sorted(r['original_path'] for r in files),'all emitted root library filenames')
        f.seek(0);A.member_pin(f,custody['archive'],end)
        C.need(A.identity(os.fstat(f.fileno()))==A.identity(before)==A.identity(archive.lstat()),'same held original product archive')
    if actual_source is not None:
        C.need(Q.recheck_inventory(actual_source,source,outputs)['inventory_sha256']==after_source_sha(root),'actual same complete source after saved audit')
    K.log_bounds(root);A.deadline(end)
    return {'schema':'hepta.clock4.saved-original-review.r0','status':'passed','clock_tests':7,
        'full_test_ELF_verified':True,'ordinary_default_lib_builds':1,'selected_ignored':0,'selected_retries':0,
        'filtered_not_executed':test['filtered_not_executed'],'original_phase_receipts':phases,
        'product_custody':custody,'saved_source_inventory':C.pin(C.encode(source)),
        'both_actual_dependency_graphs_checked':True,'candidate_or_test_execution_by_this_reader':0,
        'HIA_B3_functions':0,'owner_adoptions':0}

def after_source_sha(root):
    return C.strict(C.read(root/'SOURCE_AFTER.json'))['inventory_sha256']

def main(capsule,msha,root):
    started=time.monotonic();end=started+180
    signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.signal(signal.SIGXCPU,signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU})
    C.need(not ({signal.SIGALRM,signal.SIGXCPU}&signal.pthread_sigmask(signal.SIG_BLOCK,set())),'unmasked bounded reader signals')
    signal.alarm(180)
    capsule,_,_,protocol=K.load_capsule(capsule,msha);root=Path(root).resolve(strict=True)
    K.free_guard(root)
    result=audit(root,capsule,protocol,end,Path(os.environ['CLOCK_SOURCE']).resolve(strict=True))
    result['elapsed_seconds']=time.monotonic()-started
    C.save(root/'SAVED_REVIEW_RESULT.json',result,8*C.MiB);C.fsync_dir(root)
    A.deadline(end);K.free_guard(root)
    signal.alarm(0)
