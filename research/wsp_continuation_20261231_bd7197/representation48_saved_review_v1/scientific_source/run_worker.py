"""One scientific child; complete prediction seal precedes terminal evaluation."""
import time
LOCAL_START = time.monotonic()
import argparse
import importlib
import os
from pathlib import Path
import resource
import signal
import sys
STARTUP_SYS_PATH = tuple(sys.path)
import traceback
sys.path.insert(0,str(Path(__file__).resolve().parent))
from once_common import (KEY, RESOURCE, MIB, need, wire, create, describe,
    read_config, read_bound, check_inventory, SourceOnly, RowWriter, read_rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config",required=True)
    parser.add_argument("--config-sha256",required=True)
    parser.add_argument("--spawn-monotonic",required=True,type=float)
    parser.add_argument("--owner-pid",required=True,type=int)
    args = parser.parse_args()
    begin = args.spawn_monotonic
    work_end, hard_end = begin+58, begin+60
    need(0 <= LOCAL_START-begin < 10 and os.getppid() == args.owner_pid,
         "fresh directly owned worker with parent absolute clock")
    def stop(*unused):
        raise TimeoutError("worker hard wall or CPU deadline")
    def guard():
        need(time.monotonic() < work_end,"worker cooperative work deadline")
        need(os.getppid() == args.owner_pid,"owner still holds worker")
    signal.signal(signal.SIGALRM,stop)
    signal.signal(signal.SIGXCPU,stop)
    resource.setrlimit(resource.RLIMIT_CPU,(55,57))
    resource.setrlimit(resource.RLIMIT_AS,(512*MIB,512*MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*MIB,4*MIB))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    signal.setitimer(signal.ITIMER_REAL,max(.001,hard_end-time.monotonic()))
    signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU})
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    need(sys.flags.optimize == 0 and sys.flags.isolated == 1 and sys.dont_write_bytecode,
         "isolated no-pyc assertions-enabled interpreter")
    for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        need(os.environ.get(key) == "1","thread limits before numerical imports")
    output = Path(args.config).resolve().parent/"actual_once/science"
    need(not output.exists(),"never reused worker namespace")
    output.mkdir(mode=0o700)
    ledger = dict(setup={},split={},loader={},prediction={},evaluation={})
    prediction_writer = evaluation_writer = None
    code, phase, identities = 1, "binding", {}
    try:
        guard()
        root,cfg,sf,inf,env,identities = read_config(args.config,args.config_sha256)
        need(output == root/"actual_once/science","canonical output")
        sys.meta_path.insert(0,SourceOnly(root,sf["files"]))
        RP = importlib.import_module("runtime_probe")
        observed_runtime = RP.verify_runtime(env,STARTUP_SYS_PATH)
        create(output/"ACTUAL_RUNTIME.json",wire(observed_runtime))
        guard()
        import numpy as np
        import scipy.special
        import scipy
        need(np.__version__ == "2.3.5" and scipy.__version__ == env["runtime"]["distribution_versions"]["scipy"],
             "actually imported qualified versions")
        guard()
        panel = importlib.import_module("prediction_panel")
        split = importlib.import_module("prepare_role_split")
        selected = importlib.import_module("load_selected_gaussian")
        evaluate = importlib.import_module("evaluate_terminal")
        gaussian = importlib.import_module("_repr48_original_gaussian")
        model = importlib.import_module("tools.hcsn.task_edit_20261230_r2.model")
        contract = importlib.import_module("tools.hcsn.posterior_nonnegative_validation_20261231_bd7197.contract")
        by_path = {d["path"]:d for d in inf["files"]}
        def data(path):
            guard()
            return read_bound(root,by_path[path])
        roles = inf["roles"]
        need(len(roles["mixed_inputs"]) == len(roles["rules"]) == 2
             and len(roles["gaussian_frames"]) == 64,"complete scientific input roles")
        phase = "mixed_input_role_split"
        raw_inputs = tuple(data(p) for p in roles["mixed_inputs"])
        guard()
        split_value = split.split_original_inputs(raw_inputs,
            tuple(by_path[p]["sha256"] for p in roles["mixed_inputs"]))
        ledger["split"] = split_value["counters"]
        # All 4096 exposed latent values are decoded here from the original mixed files.
        # The prediction function receives only observations and saved Gaussian states.
        create(output/"INPUT_ROLE_RECEIPT.json",wire(dict(schema="hepta.representation48.input-role-receipt.v1",
            source_input_sha256=[by_path[p]["sha256"] for p in roles["mixed_inputs"]],
            counters=ledger["split"],new_blind_holdout=False,
            actor_receives_only="observations and saved unlabeled terminal Gaussian state")))
        phase = "load_saved_states"
        states,pnodes,hnodes,_ = selected.load_selected(
            tuple(data(p) for p in roles["gaussian_frames"]),
            tuple(by_path[p]["sha256"] for p in roles["gaussian_frames"]),
            data(roles["rules"][0]),data(roles["rules"][1]),
            expected_model_id=inf["gaussian_model_id"],original_gaussian_module=gaussian,
            guard=guard,ledger=ledger["loader"])
        phase = "original_field_and_cell_load"
        ledger["setup"]["original_C_load_fields_entered"] = 1
        fields = contract.load_fields(root/"upstream_admission/ADMISSION.json")
        ledger["setup"]["original_C_load_fields_returned"] = 1
        guard()
        ledger["setup"]["original_CLOCK_load_cells_entered"] = 1
        cells = model.CLOCK.load_cells()
        ledger["setup"]["original_CLOCK_load_cells_returned"] = 1
        ledger["setup"]["successful_control_flow_inferred"] = dict(field_npz_loads=3,
            field_arrays_decoded=8,field_F32_words=768,Stem_loads=2,
            cell_tensor_scalar_decodes_not_exhaustively_instrumented=True,
            library_import_internal_rng_not_exhaustively_instrumented=True)
        cell_identity = {k:dict(identity=v.identity,core_id=v.core_id,runtime=v.runtime,
                               backend=v.backend,encoder=v.encoder) for k,v in cells.items()}
        phase = "prediction"
        prediction_writer = RowWriter(output/"PREDICTION_ROWS.jsonl","hepta.representation48.prediction-row.v1")
        panel.prediction_panel(split_value["observations"],states,pnodes,hnodes,fields,cells,
            np=np,task_model=model,contract=contract,guard=guard,
            write_row=prediction_writer.append,ledger=ledger["prediction"])
        prediction_descriptor = prediction_writer.complete()
        seal = dict(schema="hepta.representation48.prediction-seal.v1",execution_id=KEY,
            source_freeze_sha256=identities["source_freeze"]["sha256"],
            input_freeze_sha256=identities["input_freeze"]["sha256"],
            prediction_rows=prediction_descriptor,cell_identities=cell_identity,
            completed_prediction_calls=ledger["prediction"],evaluation_started=False,
            old_mixed_labels_were_read_by_role_split=True,new_blind_holdout=False)
        seal_descriptor = create(output/"PREDICTION_SEAL.json",wire(seal))
        need(describe(output/"PREDICTION_SEAL.json") == seal_descriptor,"durable prediction seal")
        rows = read_rows(output/"PREDICTION_ROWS.jsonl",prediction_descriptor)
        phase = "terminal_evaluation_after_seal"
        guard()
        evaluation_writer = RowWriter(output/"EVALUATION_ROWS.jsonl","hepta.representation48.evaluation-row.v1")
        evaluation = evaluate.evaluate_predictions(rows,split_value["terminal_targets"],
            split_value["evaluation_metadata"],ledger=ledger["evaluation"],guard=guard,
            write_row=evaluation_writer.append)
        evaluation_descriptor = evaluation_writer.complete()
        phase = "postcheck"
        guard()
        check_inventory(root,sf)
        check_inventory(root,inf)
        ledger["setup"]["runtime_file_postcheck"] = RP.verify_runtime(env,STARTUP_SYS_PATH)["runtime_file_check"]
        need(describe(output/"PREDICTION_ROWS.jsonl") ==
             {k:prediction_descriptor[k] for k in ("bytes","sha256")},"prediction bytes unchanged")
        need(describe(output/"PREDICTION_SEAL.json") == seal_descriptor,"seal unchanged")
        result = dict(schema="hepta.representation48.result.v1",execution_id=KEY,
            completed=True,status="completed_diagnostic",exploratory=True,new_blind_holdout=False,
            quality_adoption=False,financial_or_continuation_value_claim=False,
            bindings=identities,cell_identities=cell_identity,
            prediction_rows=prediction_descriptor,prediction_seal=seal_descriptor,
            evaluation_rows=evaluation_descriptor,explicit_terminal_labels=64,
            explicit_method_payoffs=2112,evaluation=evaluation,counters=ledger,
            new_parameter_words=0,new_samples=0,new_algorithm_rng_calls=0,
            original_saved_gaussian_cost_not_included_in_this_worker=True,
            scalar_operations_exhaustively_counted=False,
            elapsed_before_result_publication=time.monotonic()-begin)
        guard()
        create(output/"RESULT.json",wire(result))
        code = 0
    except BaseException as exc:
        try:
            create(output/"FAILURE.json",wire(dict(schema="hepta.representation48.worker-failure.v1",
                execution_id=KEY,status="failed",phase=phase,exception_type=type(exc).__name__,
                message=str(exc)[:4096],traceback=traceback.format_exc()[-16000:],counters=ledger,
                bindings=identities,elapsed=time.monotonic()-begin,automatic_retry=False,
                partial_counters_not_upper_bounds_for_uninstrumented_internal_work=True)))
        except BaseException:
            pass
    finally:
        for writer in (prediction_writer,evaluation_writer):
            if writer is not None:
                try:
                    writer.close()
                except BaseException:
                    code = 1
        try:
            need(time.monotonic() < hard_end,"worker finalization inside 60 seconds")
            create(output/"WORKER_TERMINAL.json",wire(dict(schema="hepta.representation48.worker-terminal.v1",
                execution_id=KEY,intended_exit_code=code,phase=phase,elapsed=time.monotonic()-begin,
                hard_deadline=hard_end,counts=ledger,complete_scientific_result=code == 0,
                external_process_exit_still_required=True)))
        except BaseException:
            code = 1
    return code


if __name__ == "__main__":
    raise SystemExit(main())
