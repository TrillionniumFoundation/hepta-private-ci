"""Separate complete saved equations, partition and negative-input reader."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
import cell_runtime as Runtime


def body(rt):
    sys.path.insert(0,str(rt.source/'vendor'))
    import cell_reader as Reader
    import cell_read_negatives as Negative
    import cell_contract as K
    import cell_io as I
    import q4_read_exact as R
    parent=rt.parent
    review,baseline,order=Reader.verify(rt.input_raw,parent.fetch,rt.clock.guard)
    rt.clock.phase_set('independent_negative_relations')
    negative=Negative.verify(parent.fetch,baseline,rt.clock.guard)
    summary=baseline['summary']
    expected={'schema':'ndu.q4.cell-producer-result.v1','passed':True,'operator_id':K.OPERATOR,
        'input_sha256':K.INPUT_SHA,'points':summary['completed_points'],
        'value_tables':summary['value_tables'],'events':summary['events'],
        'value_root_pairs':summary['value_root_pairs'],'negative_originals':16,
        'math_index':K.pin(parent.fetch('MATH_INDEX.json')),'summary':K.pin(parent.fetch('SUMMARY.json')),
        'negative_index':K.pin(parent.fetch('NEGATIVE_INDEX.json')),'math_status':summary['status'],
        'search_complete':True,'producer_commit_is_only_a_proposal':True,
        'independent_reader_admission':False,'continuous_gap_actual_qualified':False,
        'new_project_weights':False,'actual':None}
    I.need(I.same(parent.json('RESULT.json'),expected),'Full producer result reconstructed from independent equations')
    controls={'ROOT_REVIEW.original.json','SOURCE_BEFORE.json','SOURCE_AFTER.json','SOURCE_ORIGINALS.zip',
        'INPUT_SNAPSHOTS_BEFORE.json','INPUT_SNAPSHOTS_AFTER.json','REQUEST.json',
        'RESULT.json','PROCESS.json','OUTPUT_MANIFEST.json','RECEIPT.json'}
    all_math=set(order)|{'MATH_INDEX.json','NEGATIVE_INDEX.json'}|{'negative/N%02d.json'%i for i in range(1,17)}
    I.need(set(parent.snapshot['files'])==controls|all_math,'All parent positive, negative and control originals accounted for')
    forbidden={'cell_producer','cell_bounds','cell_negatives','physical_model','gplus_kernel',
               'as2_exact','as2_support','dc_control','q4_control','q4_boxes'}
    I.need(not forbidden.intersection(sys.modules),'No producer, graph-builder or square-root solver imports')
    rt.emit('INDEPENDENT_REVIEW.json',I.encode(R.pack(review)))
    rt.emit('NEGATIVE_REVIEW.json',I.encode(R.pack(negative)))
    rt.emit('SOURCE_AND_ORIGINAL_JOINS.json',I.encode({'schema':'ndu.q4.cell-reader-origin-review.v1',
        'source_manifest_sha256':rt.source_sha,'producer_admission':K.pin(parent.admission_raw),
        'parent_artifacts':parent.artifacts,'math_files':sorted(all_math),'control_files':sorted(controls),
        'all_declared_originals_joined':True,'external_tool_semantics_admitted_by_root':True,
        'exact_external_exit_and_stdout_stderr_checked':True,'new_root_calls':0,'producer_imports':0,'actual':None}))
    return {'schema':'ndu.q4.cell-reader-result.v1','passed':True,'operator_id':K.OPERATOR,
        'input_sha256':K.INPUT_SHA,'points':review['points'],'value_tables':review['value_tables'],
        'complete_splits':review['complete_splits'],'status':review['status'],
        'continuous_epsilon_certified':review['continuous_epsilon_certified'],
        'complete_cover_and_bounds_checked':True,'all_16_negative_relations_rejected':True,
        'independent_review':rt.records['INDEPENDENT_REVIEW.json'],
        'negative_review':rt.records['NEGATIVE_REVIEW.json'],
        'source_and_original_joins':rt.records['SOURCE_AND_ORIGINAL_JOINS.json'],
        'new_root_calls':0,'producer_imports':0,'external_reader_exit_and_full_logs_still_required':True,
        'shared_neural_actor_realizability_claimed':False,'actual':None}


if __name__=='__main__':raise SystemExit(Runtime.dispatch('reader',body))
