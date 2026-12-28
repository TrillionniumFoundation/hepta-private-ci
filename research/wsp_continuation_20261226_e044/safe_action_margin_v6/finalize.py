"""Research-copy quality decision, immutable evidence and full-before rollback."""
import os
import time
import checkpoint_edit as edit
import research_io as iohelper


def finalize(root,expected_aggregate,expected_support,expected_statistics):
    start=time.monotonic();cpu=time.process_time();p,_,_=iohelper.checked(root,allow_full=True)
    for name,expected in [('GLOBAL_TEST_ENCLOSURE.json',expected_aggregate),
                          ('GLOBAL_SUPPORT_CERTIFICATE.json',expected_support),('STATISTICS.json',expected_statistics)]:
        assert iohelper.pin((root/name).read_bytes())==expected
    aggregate=iohelper.load(root/'GLOBAL_TEST_ENCLOSURE.json')
    support=iohelper.load(root/'GLOBAL_SUPPORT_CERTIFICATE.json');statistics=iohelper.load(root/'STATISTICS.json')
    assert support['global_aggregate']==statistics['global_enclosure']==expected_aggregate
    assert aggregate['worlds']==statistics['worlds']==p['test_worlds']
    assert aggregate['runtime']==support['runtime']==statistics['runtime']==iohelper.runtime()
    mat=iohelper.load(root/'FULL_MATERIALIZATION.json');seal=iohelper.load(root/'CANDIDATES_SEALED.json')
    assert mat['seal']==iohelper.pin((root/'CANDIDATES_SEALED.json').read_bytes())
    before=iohelper.read_pinned(root,'FULL_BASE.private.json.gz',p['checkpoint'])
    decisions={}
    for label in iohelper.SELECTED:
        stage=mat['staging'][label]
        if stage is None:
            decisions[label]={'status':'unavailable_control_no_staging','immutable_arm_failure_retained':True};continue
        current=iohelper.read_pinned(root,stage['file'],stage['identity'])
        failure={law:[key for key,passed in support['research_test_gates'][law][label].items() if not passed]
                 for law in ('learned','independent')}
        path=root/stage['file']
        if current==before:
            status='no_edit_original_bytes'
        elif any(failure.values()):
            restored=edit.restore(current,before,stage['edit'])
            temporary=path.with_suffix(path.suffix+'.inverse.tmp')
            with temporary.open('xb') as stream:stream.write(restored);stream.flush();os.fsync(stream.fileno())
            os.replace(temporary,path);assert path.read_bytes()==before
            status='rejected_and_restored_complete_before_gzip'
        else:
            status='retained_research_candidate_without_production_adoption'
        decisions[label]={'status':status,'failed_finite_test_gates':failure,
            'before':iohelper.pin(before),'immutable_candidate':iohelper.pin(current),
            'after':iohelper.pin(path.read_bytes()),'candidate_results_retained':True}
    result={'schema':'hepta-safe-margin-final-v6','completed':True,'selected':seal['selected'],
        'metrics':aggregate['metrics'],'contrasts':aggregate['contrasts'],
        'support':support['summaries'],'finite_test_gates':support['research_test_gates'],'rollback':decisions,
        'identities':{'global_aggregate':expected_aggregate,'support':expected_support,'statistics':expected_statistics,
            'seal':iohelper.pin((root/'CANDIDATES_SEALED.json').read_bytes()),
            'materialization':iohelper.pin((root/'FULL_MATERIALIZATION.json').read_bytes())},
        'primary':statistics['primary'],'test_worlds':p['test_worlds'],
        'production_adoption':False,'new_market_data':False,'joint_population_confirmation_claimed':False,
        'scope':'frozen finite E6 learned/independent-law research, selected models and fixed mechanism controls',
        'runtime':iohelper.runtime(),'source_manifest':p['sources'],**iohelper.timing(start,cpu)}
    iohelper.save(root/'RESULT.json',result)
    return result
