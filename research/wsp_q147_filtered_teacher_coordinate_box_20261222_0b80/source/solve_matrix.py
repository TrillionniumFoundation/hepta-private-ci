"""Unexecuted isolated, single-call solver stage. No world/tensor input roles."""
from pathlib import Path
from bounded_io import need, unique
from lp_proposal import propose_once


def run(matrix_ref, reader, writer, budget, ledger):
    import numpy as np
    seal = unique(reader.read(matrix_ref))
    need(seal['schema'] == 'hepta.filtered-teacher-single-LP-matrix.v1' and seal['complete'] is True and
        seal['LP_should_start'] is True and seal['single_row_box_obstructions'] == 0 and
        seal['worlds'] == 177 and seal['variables'] == 147 and
        0 <= seal['rows'] <= 107085 and 0 <= seal['nonzeros'] <= 10494330,
        'one completed fixed matrix without an exact single-row obstruction')
    refs = seal['rows_artifacts']
    names = ('CSR_DATA.f64le','CSR_COLUMNS.i32le','CSR_ROWPTR.i32le','BOUNDS.f64le')
    origin=Path(matrix_ref['path']).parent
    need(all(refs[name]['path']==str(origin/name) for name in names) and
        seal['objective']['path']==str(origin/'OBJECTIVE.f64le'),'owned sealed matrix artifacts only')
    reader.scope.reads.update(refs[name]['path'] for name in names)
    reader.scope.reads.add(seal['objective']['path'])
    expected = dict(zip(names,(8*seal['nonzeros'],4*seal['nonzeros'],4*(seal['rows']+1),8*seal['rows'])))
    for name, size in expected.items():
        need(refs[name]['bytes'] == size, 'sealed numerical extent')
    data = np.frombuffer(reader.read(refs[names[0]]),dtype='<f8')
    columns = np.frombuffer(reader.read(refs[names[1]]),dtype='<i4')
    rowptr = np.frombuffer(reader.read(refs[names[2]]),dtype='<i4')
    bounds = np.frombuffer(reader.read(refs[names[3]]),dtype='<f8')
    objective = np.frombuffer(reader.read(seal['objective']),dtype='<f8')
    budget(); ledger['phase']='sole_solver_call_started'
    writer.json('SOLVER_CALL_STARTED.json',dict(matrix=matrix_ref, calls_started=1,
        calls_completed=0, source_rows=seal['rows'], scientific_world_roles_admitted=0))
    writer.sync_directory()
    result = propose_once(data,columns,rowptr,bounds,objective,seal['active_directions'])
    ledger['phase']='sole_solver_call_returned'
    budget()
    ref = writer.json('SOLVER_PROPOSAL.json',result,terminal=True)
    readback = type(reader)(reader.scope,budget,file_cap=8<<20,bytes_cap=8<<20,reads_cap=1)
    need(unique(readback.read(ref)) == result, 'entire single proposal exact readback')
    writer.sync_directory()
    return dict(complete=True,proposal=ref,matrix=matrix_ref,
        proposal_status=result['status'],solver_success=result['success'],
        eligible_for_exact_check=result['eligible_for_exact_check'],solver_calls_started=1,
        solver_calls_completed=1,exact_feasibility_proven=False,actual_head_calls=0,
        world_or_tensor_reads=0,input_reads=reader.log,proposal_readback=readback.log)
