"""Qualification-only readback. Extra observer CPU is recorded, never free online input."""
from pathlib import Path
import time
from shared_capture_three_setup_compute_v1.retained_bounds import prove
from .tq_io import write,deep,identity

class SetupObserver:
    def __init__(self,session,directory):
        self.session,self.directory=session,Path(directory)
        self.directory.mkdir(mode=0o700)
        self.original=session.planner.choose
        self.records=[];self.scope=None;self.table=None
        session.planner.choose=self.choose
    def choose(self,joint):
        started=time.perf_counter_ns()
        row=dict(phase="qualified-pre-choose-readback",completed=False,
            observer_is_not_production_planner=True,additional_host_cost_not_zero=True)
        self.records.append(row);primary=None
        try:
            phase=time.perf_counter_ns();value=prove(joint)
            row["extra_observer_proof_ns"]=time.perf_counter_ns()-phase
            self.scope=value["scope"];self.table=value["table"]
            row.update(scope=value["scope"].record(),table=value["table"],
                proof_bytes=len(value["storage_proof_json"].encode()))
            phase=time.perf_counter_ns();write(self.directory/"SETUP_SCOPE.json",row)
            row["extra_observer_prewrite_ns"]=time.perf_counter_ns()-phase
            phase=time.perf_counter_ns()
            try:result=self.original(joint)
            finally:row["production_choose_wall_ns"]=time.perf_counter_ns()-phase
            if result["storage_proof_json"]!=value["storage_proof_json"]:
                raise ValueError("observer and actual production setup used the same owner scope")
            row["completed"]=True
            return result
        except BaseException as error:
            primary=error;row.update(error_type=type(error).__name__,error=str(error)[:1024]);raise
        finally:
            row["inclusive_observer_plus_production_ns"]=time.perf_counter_ns()-started
            try:write(self.directory/"SETUP_OBSERVER_RESULT.json",deep(row))
            except BaseException as secondary:
                row["retention_error"]=type(secondary).__name__
                if primary is None:raise
    def close(self):
        self.session.planner.choose=self.original
