"""Qualify explicit finite-anchor construction and algebraic head editing."""
import os
for _name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[_name]='1'
import argparse
import hashlib
import json
from pathlib import Path
import platform
import time
from unittest.mock import patch
import numpy as np
from constructive import construct,edit_head,DirectTargetPhase,MovingNetwork
HERE=Path(__file__).resolve().parent
BASE=HERE.parent
SOURCES=[HERE/'constructive.py',HERE/'qualify_constructive.py',
    HERE/'CONSTRUCTIVE.md',HERE/'qualify_capacity.py',
    BASE/'fixed_upper_moving_network_20261222/network.py',
    BASE/'fixed_upper_moving_network_20261222/direct_target.py',
    BASE/'fixed_upper_moving_phase_20261222/moving.py',
    BASE/'fixed_upper_cost_20261222/fixed_upper.py']
def hashes():
    return {str(p.relative_to(BASE)):hashlib.sha256(p.read_bytes()).hexdigest() for p in SOURCES}
def qualify(output):
    start,cpu=time.perf_counter(),time.process_time()
    source=hashes()
    points=np.array([[-2.,0.],[-1.,-.25],[0.,-.5],[.5,0.],[0.,.75],[1.,.5],[1.5,1.],[2.,2.]])
    targets=np.eye(3)[[0,1,2,2,0,1,0,2]]
    permutation=np.array([3,0,7,2,5,1,6,4])
    points,targets=points[permutation],targets[permutation]
    def forbidden(*args,**kwargs):
        raise AssertionError('unexpected neural/gradient computation')
    build_start=time.perf_counter()
    with patch.object(DirectTargetPhase,'step',forbidden),patch.object(DirectTargetPhase,'pullback',forbidden),patch.object(MovingNetwork,'vjp',forbidden):
        result=construct(points,targets,np.array([1.,2.]))
    build_seconds=time.perf_counter()-build_start
    net,parameters,initial=result['network'],result['parameters'],result['initial']
    counts={'cell_forward':0,'neural_reverse':0}
    original=DirectTargetPhase.step
    def counted(cell,state,control):
        counts['cell_forward']+=1
        return original(cell,state,control)
    records=[]
    evaluation_start=time.perf_counter()
    with patch.object(DirectTargetPhase,'step',counted),patch.object(DirectTargetPhase,'pullback',forbidden),patch.object(MovingNetwork,'vjp',forbidden):
        for point in points:
            records.append(net.step(initial,point,parameters))
    evaluation_seconds=time.perf_counter()-evaluation_start
    features=np.array([r.output.ravel() for r in records])
    design=np.c_[features,np.ones(len(points))]
    predictions=design@result['head']
    first_error=float(np.max(np.abs(predictions-targets)))
    assert first_error<2e-12
    meta=result['metadata']
    normalized=(meta['risk_amplitude']-features[:,1::2])/(meta['risk_amplitude']-meta['upper_risk'])
    expected=(np.arange(8)[:,None]>np.arange(7)[None,:]).astype(float)
    assert np.array_equal(normalized[np.asarray(meta['order'])],expected)
    assert counts['cell_forward']==56
    targets2=targets.copy()
    targets2[1]=[.2,-.3,1.1]
    targets2[6]=[-.4,.6,.9]
    edit_start=time.perf_counter()
    with patch.object(DirectTargetPhase,'step',forbidden),patch.object(DirectTargetPhase,'pullback',forbidden),patch.object(MovingNetwork,'vjp',forbidden),patch.object(type(net.phase.model),'solve_cost',forbidden):
        head2=edit_head(targets2,meta['order'],meta['risk_amplitude'],meta['upper_risk'])
    edit_seconds=time.perf_counter()-edit_start
    predictions2=design@head2
    edit_error=float(np.max(np.abs(predictions2-targets2)))
    retained_rows=[i for i in range(8) if i not in (1,6)]
    retention_error=float(np.max(np.abs(predictions2[retained_rows]-predictions[retained_rows])))
    assert max(edit_error,retention_error)<2e-12
    try:
        construct([[0.,0.],[2.,-1.]],[[0.],[1.]],[1.,2.])
    except ValueError as exc:
        assert 'projection collision' in str(exc)
    else:
        raise AssertionError('projection collision was not rejected')

    assert hashes()==source
    output.mkdir(parents=True,exist_ok=True)
    for suffix in ('json','npz'):
        assert not (output/('CONSTRUCTIVE_QUALIFICATION.'+suffix)).exists()
    retained=dict(points=points,targets=targets,edited_targets=targets2,features=features,
        normalized_risk=normalized,expected_gates_sorted=expected,
        head=result['head'],edited_head=head2,predictions=predictions,
        edited_predictions=predictions2,initial=initial[0],
        after=np.array([r.after[0] for r in records]),controls=np.array([r.controls[0] for r in records]))
    for key in parameters:
        retained['parameter_'+key]=parameters[key][0]
    np.savez_compressed(output/'CONSTRUCTIVE_QUALIFICATION.npz',**retained)
    report=dict(schema='hepta.hcsn.static-capacity.constructive-qualification.v1',
        status='passed',source_sha256=source,metadata=meta,configuration=net.configuration(),
        anchors=8,classes=3,construction='explicit supervised interpolation with supplied projection',
        initial_maximum_anchor_error=first_error,edited_maximum_anchor_error=edit_error,
        six_retained_anchor_maximum_change=retention_error,
        sorted_normalized_risk_matches_exact_triangular_gates=True,
        projection_collision_rejected=True,gradient_and_neural_reverse_calls=0,
        construction_neuron_forward_calls=0,construction_uses_physics_box_and_channel_setup=True,
        validation_cell_forward_calls=56,
        head_edit_neuron_forward_reverse_and_cost_inverse_calls=0,
        head_edit_uses_saved_order_and_amplitude=True,optimizer_iterations=0,
        real_data_read=False,stored_parameter_count=sum(v.size for key in parameters for v in parameters[key])+result['head'].size,
        timing=dict(construction_wall_seconds=build_seconds,
            anchor_evaluation_wall_seconds=evaluation_seconds,
            algebraic_head_edit_wall_seconds=edit_seconds,
            total_wall_seconds=time.perf_counter()-start,cpu_seconds=time.process_time()-cpu),
        timing_scope='single tiny synthetic construction; no BP benchmark or time-to-quality comparison',
        limitations=['width n-1, potentially large slopes','supplied labels and separating projection',
            'no independent-test or unseen-input quality assessment',
            'exact rational separation bound plus finite floating-point qualification; no interval implementation proof'],
        environment=dict(python=platform.python_version(),numpy=np.__version__,platform=platform.platform()),
        artifact_sha256=hashlib.sha256((output/'CONSTRUCTIVE_QUALIFICATION.npz').read_bytes()).hexdigest())
    (output/'CONSTRUCTIVE_QUALIFICATION.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:report[k] for k in ('status','initial_maximum_anchor_error',
        'edited_maximum_anchor_error','six_retained_anchor_maximum_change',
        'validation_cell_forward_calls','optimizer_iterations','timing')}))
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    qualify(parser.parse_args().out)
