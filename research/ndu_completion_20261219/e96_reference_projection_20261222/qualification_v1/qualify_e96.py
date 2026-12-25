"""One fixed 60-case synthetic qualification; no original input reads or model imports."""
import hashlib
from pathlib import Path
import sys
import time
import traceback
import numpy as np
from e96_arithmetic import need
from e96_input_io import strict_json
from e96_io import Output
from e96_qualification_harness import Harness
import e96_qualification_core
import e96_qualification_replay
import e96_qualification_io

PLAN_SHA = "b20c9265c750a21bb07b8aab6c7d8aeade9b1c4028c09fd58206fc0ea805a778"


def execute(output,checkpoint):
    wall,cpu = time.perf_counter_ns(),time.process_time_ns()
    h,first,complete = None,None,False
    try:
        need(__debug__ and sys.flags.optimize == 0 and sys.flags.isolated == sys.flags.no_site == 1
             and sys.flags.dont_write_bytecode == 1 and sys.byteorder == "little"
             and np.__version__ == "2.3.5" and type(output) is Output
             and output.report()["caps"]["total_bytes"] == 4 << 20,"fixed_qualification_entry")
        need("torch" not in sys.modules and "model" not in sys.modules
             and "reference_graph" not in sys.modules,"no_scientific_model_import")
        path = Path(__file__).resolve().parent/"E96_QUALIFICATION_PLAN.json"
        need(path.resolve(strict=True) == path and path.is_file(),"ordinary_qualification_plan")
        with path.open("rb") as stream:
            raw = stream.read(6453)
            need(not stream.read(1),"qualification_plan_EOF")
        need(len(raw) == 6452 and hashlib.sha256(raw).hexdigest() == PLAN_SHA,"fixed_60_case_plan")
        plan = strict_json(raw)
        output.json("QUALIFICATION_PLAN.json",plan)
        h = Harness(output,checkpoint,plan)
        for module in (e96_qualification_core,e96_qualification_replay,e96_qualification_io):
            module.run(h)
        h.checkpoint()
        need(len(h.rows) == 60 and all(v["passed"] is True for v in h.rows)
             and h.synthetic_npz_admissions == 6 and len(h.fixture_paths) == 17
             and h.fixture_mutations == 1,"all_predeclared_finite_qualifications")
        need("torch" not in sys.modules and "model" not in sys.modules
             and "reference_graph" not in sys.modules,"still_no_scientific_model_import")
        complete = True
    except BaseException as error:
        first = dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
    finally:
        output.close()
    result = dict(schema="hepta.e96.finite-qualification-result.v1",
        passed=complete and first is None and not output.errors,failure=first,
        qualifications=None if h is None else h.report(),
        cases_not_run=list(range(60)) if h is None else list(range(len(h.rows),60)),
        model_calls=0,reverse_API_calls=0,new_LP_solves=0,real_original_inputs_read=0,
        real_NPZ_decodes=0,real_gzip_decodes=0,synthetic_fixture_scope=True,
        model_derivative_correctness_proved=False,real_E96_science_passed=False,
        io_before_final_result=output.report(),wall_before_result_ns=time.perf_counter_ns()-wall,
        cpu_before_result_ns=time.process_time_ns()-cpu)
    try:
        checkpoint()
        if h is not None:
            h.checkpoint()
    except BaseException as error:
        result["passed"] = False
        result["return_deadline_failure"] = dict(type=type(error).__name__,message=str(error))
    return result
