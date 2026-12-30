"""One fixed real trajectory; future targets never enter this module."""
from dataclasses import asdict
from pathlib import Path
import time

from joint_state_v1.joint_owner import JointOwner
from . import bank_contract as contract
from .bank_io import digest,write_json
from .capture_registry import CaptureRegistry
from .capture_trajectory import CaptureTrajectory,objective
from .trace_meter import TraceMeter,prefix_view
from .trace_files import Journal,Emissions,failure_context

def collect_one(pool,bank,request_id,directory,deadline,live):
    directory=Path(directory);directory.mkdir(mode=0o700)
    journal=emissions=meter=None
    registry=controller=None
    stage="register";started=time.perf_counter();primary=None
    live.update(stage=stage,request_id=request_id,directory=str(directory))
    try:
        registry=CaptureRegistry(pool,bank,request_id);live["registry"]=registry
        owner=JointOwner.create(directory/"owner.sqlite3")
        controller=CaptureTrajectory.create(owner,"collection",registry);live["controller"]=controller
        meter=TraceMeter(registry,controller,deadline);live["meter"]=meter
        journal=Journal(directory/"TRACE.jsonl")
        emissions=Emissions(directory/"EMISSIONS.f32")
        actual_bindings=dict(controller=asdict(controller.joint.binding),
            members={k:asdict(v.binding) for k,v in controller.joint.members.items()})
        execution_bindings_sha256=digest(actual_bindings)
        journal.emit("registered",dict(request=registry.request,bindings=actual_bindings,
            objective=objective(registry),prefix=prefix_view(controller),meter=meter.totals()))
        stage="setup";live["stage"]=stage
        controller.setup()
        journal.emit("setup_committed",dict(prefix=prefix_view(controller),history=controller.joint.history[-1],
            meter=meter.totals()))
        for index in range(8):
            if time.monotonic()>deadline:raise TimeoutError("full bank collection deadline")
            stage="round_"+str(index);live["stage"]=stage
            before=prefix_view(controller);count=len(meter.observations)
            result=controller.dispatch_round()
            saved=[]
            for kind,emission in result.emissions.items():
                if emission is not None:
                    frame=3 if kind=="image" else 3+len(controller.joint.members["video"].payload["history"])
                    saved.append(emissions.append(kind,frame,emission))
            journal.emit("round_committed",dict(round=index,batch_id=result.batch_id,before=before,
                after=prefix_view(controller),records=result.records,emissions=saved,
                admission_observations=meter.observations[count:],meter=meter.totals(),
                raw_attempts=dict(registry.raw_attempts),raw_returns=dict(registry.raw_returns),
                physical_history=controller.joint.history[-1]))
            expected=contract.used_cost(contract.progress(index+1))
            if (meter.totals()!={k:expected[k] for k in contract.AXES[:3]}
                    or emissions.bytes!=expected["output_bytes"]):
                raise ValueError("actual neural hooks or committed output bytes differ at a prefix")
        stage="close";live["stage"]=stage
        controller.close()
        final=prefix_view(controller)
        journal.emit("closed",dict(prefix=final,history=controller.joint.history[-1],meter=meter.totals()))
        output_pin=emissions.close();trace_pin=journal.close()
        expected_order=[("image",3),("video",4),("video",5),("video",6),("video",7)]
        if ([(r["kind"],r["frame"]) for r in output_pin["entries"]]!=expected_order
                or meter.totals()!=dict(zip(contract.AXES[:3],contract.FULL_COST[:3]))
                or len(meter.observations)!=10 or output_pin["bytes"]!=contract.FULL_COST[3]
                or registry.raw_attempts!={"image":1,"video":1} or registry.raw_returns!={"image":1,"video":1}
                or final["used_operations"]!=20 or final["controller_phase"]!="TERMINAL"
                or final["progress"]!=[2,8] or any(final["remaining"].values())):
            raise ValueError("complete fixed path count and emission order")
        pool.verify_unchanged()
        report=dict(schema="hepta.shared-conditional-capture-trace.v1",passed=True,complete=True,
            request=registry.request,model_family_generation=registry.generation,
            execution_bindings_sha256=execution_bindings_sha256,execution_bindings=actual_bindings,
            output=output_pin,trace=trace_pin,final=final,physical=meter.totals(),
            actual_model_actions=10,owner_operations=20,rounds=8,raw_attempts=registry.raw_attempts,
            raw_returns=registry.raw_returns,actual_prefixes_observed=9,alternate_interleavings_observed=False,
            future_target_values_read=False,training_updates=0,native_calls=0,
            learned_quality_claim=False,elapsed_seconds=time.perf_counter()-started)
        write_json(directory/"CAPTURE_RESULT.json",report)
        return report
    except BaseException as error:
        primary=error
        try:write_json(directory/"FAILED.json",failure_context(stage,error,registry,controller,meter,
            dict(request_id=request_id,logical_output_bytes=getattr(emissions,"bytes",0),
                committed_trace_rows=getattr(journal,"rows",0))))
        except BaseException as save_error:
            live["failure_evidence_error"]=type(save_error).__name__+":"+str(save_error)[:512]
        raise
    finally:
        cleanup_error=None
        for item in (meter,emissions,journal):
            if item is not None:
                try:item.close()
                except BaseException as close_error:
                    live.setdefault("cleanup_errors",[]).append(type(close_error).__name__+":"+str(close_error)[:512])
                    if cleanup_error is None:cleanup_error=close_error
        if primary is None and cleanup_error is not None:raise cleanup_error
