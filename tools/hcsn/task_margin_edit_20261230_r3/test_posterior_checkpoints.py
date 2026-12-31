"""Fault-inject persistence boundaries with a stub solver; zero real LP calls."""
import argparse
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
from types import SimpleNamespace
import uuid

import numpy as np

from . import posterior_reachability as target


def run(output_directory):
    root=Path(output_directory)
    root.mkdir(parents=True,exist_ok=False)
    rows=[dict(features={"hcsn":[0.]*24},scores={"unknown_bayes":0. if i<16 else .1},
               label=1,kind="static") for i in range(384)]
    plan=dict(rms=[1e-6]*24,constraint_row_indices=list(range(354)),
        constraint_row_ids=list(range(354)),constraint_signs=[1]*354,
        constraint_roles=["mock_fixture"]*354,required_margins=[.0001]*354,
        selected_seeds=[],selected_target_row_indices=list(range(8)))
    prior=np.zeros((2,24),dtype="<f4")
    joint=np.full((384,24),1/24.)
    rms=np.full(24,1/24.)
    original=(target.linprog,target.exact_dual_bound,target.certify)
    mock_calls=0
    def mock_solver(*args,**kwargs):
        nonlocal mock_calls
        mock_calls+=1
        return SimpleNamespace(status=0,success=True,message="stub solver only",nit=7,
            x=np.zeros(96),fun=0.,ineqlin=SimpleNamespace(marginals=np.zeros(450)))
    def fail(*args,**kwargs):
        raise RuntimeError("injected checkpoint failure")
    checks={}
    try:
        target.linprog=mock_solver
        for stage in ("dual_exception","post_materialization_exception"):
            directory=root/stage
            directory.mkdir()
            state,fields={"probes":{}},{}
            def save():
                (directory/"RESULTS.json").write_text(json.dumps(state)+"\n")
            def save_fields():
                stream=io.BytesIO()
                np.savez(stream,**fields)
                (directory/"FIELDS.npz").write_bytes(stream.getvalue())
            target.LP_CALLS=0
            target.exact_dual_bound=fail if stage=="dual_exception" else lambda *args: {"stub_only":True}
            target.certify=fail
            try:
                target.probe("hcsn",rows,prior,plan,joint,rms,state,fields,save,save_fields)
            except RuntimeError as error:
                assert str(error)=="injected checkpoint failure"
            else:
                raise AssertionError("Injected failure did not escape")
            disk=json.loads((directory/"RESULTS.json").read_text())["probes"]["hcsn"]
            assert disk["solver_status"]==0 and disk["solver_success"] and disk["simplex_iterations"]==7
            assert disk["solver_seconds"]>=0 and disk["normalized_coefficients"]==[0.]*48
            with np.load(directory/"FIELDS.npz",allow_pickle=False) as saved:
                assert np.array_equal(saved["hcsn_prior"],np.zeros((2,48),dtype="<f4"))
                if stage=="post_materialization_exception":
                    field=saved["hcsn_posterior_probe"]
                    assert field.dtype==np.dtype("<f4") and field.shape==(2,48)
                    assert hashlib.sha256(field.tobytes()).hexdigest()==disk["stored_field_sha256"]
                    assert disk["phase"]=="candidate_stored"
                else:
                    assert "hcsn_posterior_probe" not in saved
            checks[stage]=dict(persisted_solver_status=True,persisted_solver_time=True,
                persisted_beta=True,candidate_persisted=(stage=="post_materialization_exception"),
                expected_exception_observed=True)
    finally:
        target.linprog,target.exact_dual_bound,target.certify=original
    report=dict(schema="hepta.hcsn.posterior-checkpoint-fault-tests.v1",
        execution_id=str(uuid.uuid4()),utc=datetime.now(timezone.utc).isoformat(),
        source_sha256=hashlib.sha256(Path(target.__file__).read_bytes()).hexdigest(),
        test_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        real_scipy_lp_calls=0,mock_solver_calls=mock_calls,bank_replays=0,core_calls=0,new_seeds=0,
        real_task_rows_used=0,fixture="Deterministic zero-feature artificial rows, not the TRAIN matrix.",
        all_checks_pass=True,checks=checks)
    assert mock_calls==2
    (root/"CHECKPOINT_TEST_RESULTS.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output-directory",required=True)
    args=parser.parse_args()
    run(args.output_directory)
