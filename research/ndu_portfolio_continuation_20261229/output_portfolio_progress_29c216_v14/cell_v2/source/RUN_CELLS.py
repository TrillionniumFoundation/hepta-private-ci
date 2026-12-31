"""Producer only. It writes a proposed search, never independent admission."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
import cell_runtime as Runtime


def body(rt):
    # The only non-stdlib search path is the source-admitted, exact vendor set.
    sys.path.insert(0,str(rt.source/'vendor'))
    import cell_producer as Search
    import cell_negatives as Negative
    import cell_contract as K
    summary=Search.produce(rt.input_raw,rt.emit,rt.clock.guard,rt.clock.phase_set)
    rt.clock.phase_set('negative_originals')
    Negative.produce(rt.fetch_own,rt.emit,rt.clock.guard)
    return {'schema':'ndu.q4.cell-producer-result.v1','passed':True,'operator_id':K.OPERATOR,
        'input_sha256':K.INPUT_SHA,'points':summary['completed_points'],
        'value_tables':summary['value_tables'],'events':summary['events'],
        'value_root_pairs':summary['value_root_pairs'],'negative_originals':16,
        'math_index':rt.records['MATH_INDEX.json'],'summary':rt.records['SUMMARY.json'],
        'negative_index':rt.records['NEGATIVE_INDEX.json'],'math_status':summary['status'],
        'search_complete':True,'producer_commit_is_only_a_proposal':True,
        'independent_reader_admission':False,'continuous_gap_actual_qualified':False,
        'new_project_weights':False,'actual':None}


if __name__=='__main__':raise SystemExit(Runtime.dispatch('producer',body))
