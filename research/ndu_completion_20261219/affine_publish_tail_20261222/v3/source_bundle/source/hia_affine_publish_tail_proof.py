"""Nine conditional tail checks using the retained query writer and solver path."""
from hashlib import sha256
import importlib
from pathlib import Path
import sys
import time

from .hia_safe_core import CHECKER_SOURCE_FILES, SafeCoreRejected, require
from .hia_affine_leaf_binding import reference_only_environment
from .hia_affine_leaf_proof import QueryFiles, bounded_read, solver_identity
from .hia_affine_publish_binding import REFERENCE_SOURCES
from .hia_affine_publish_proof import query_once, RETAINED as LEAF_RETAINED
from .hia_affine_publish_tail_binding import PROFILE, bind_publication_tail
from .hia_affine_publish_tail_model import TailModel, MODEL_LIMITS
from .hia_affine_publish_tail_goals import QUERIES, obligations
from .hia_affine_publish_tail_projection import (METHOD as PROJECTION_METHOD,
    LIMITS as PROJECTION_LIMITS, RETURN_COMPONENTS)
from .hia_affine_publish_tail_evidence import consume_buffer_evidence

SCHEMA = "hepta.hia.affine-publish-tail-validation.v1"
STATUS = "smt_validated_conditional_publish_tail"
LEAF = Path("/home/qian-qi/.cache/ndu-affine-local-leaf-checker-source-282018167c22-v1/revision_02/source")
COPY = Path("/home/qian-qi/.cache/ndu-affine-publish-copy-checker-source-282018167c22-v1/source")
BUFFER = Path("/home/qian-qi/.cache/ndu-affine-buffer-word-checker-source-282018167c22-v1/revision_04/source")
EXTRA_RETAINED = {
    "hia_affine_publish_binding.py": (COPY, "9e24844b0e035d66a1bd24fd9a2159b2fdfbf312ed369d9030171fd5687c4cd5"),
    "hia_affine_publish_model.py": (COPY, "b3d254feccce331ce737dc483aa301005a04356b3b88c11e24ad59c08b0c029d"),
    "hia_affine_publish_proof.py": (COPY, "152b51a2898f7f3eb5201a06f0c5ceff87217055b335489585ff71a15214a69d"),
    "hia_affine_buffer_binding.py": (BUFFER, "44cedc3e12f08040e6574b73182598bcad09e0d273eea13d9e834298871884bf"),
}
NEW_NAMES = ("hia_affine_publish_tail_binding", "hia_affine_publish_tail_model",
    "hia_affine_publish_tail_projection", "hia_affine_publish_tail_goals", "hia_affine_publish_tail_evidence",
    "hia_affine_publish_tail_proof", "hia_affine_publish_tail_receipt")
LIMITS = {"queries":9, "query_bytes_each":1048576, "solver_query_ms":20000,
    "timeout_ms":60000, "proof_output_files":40, "proof_output_bytes":18874368,
    "retained_files_per_pass":39, "retained_bytes_per_pass":619419,
    "retained_passes":2, "source_bytes_per_pass":5242880, "word_ledger_events":100, **MODEL_LIMITS}
ASSUMPTIONS = (
    "The same complete image is immutable and physically separate from writable buffers and stack.",
    "The caller reached C+8160 with the 28 recorded live-value, nonwrap and separation conditions.",
    "The complete private stack and all external buffer/result mappings have the stated permissions.",
    "The retained f3 complete conditional theorem has been consumed and its same-call 20 conditions hold.",
    "Callee-private writes are projected out only after all five later reads are proved separate.",
    "Execution is sequential, normally returning, without faults, signals, concurrent writes or observers.",
    "The fixed source/template model and identified Z3 are trusted; hardware ISA correspondence is conditional.",
    "The current loader, original f0 entry/loops, atomic publication and production adoption remain unproved.",
)


def source_identity(compiler_pins, checkpoint):
    from . import hia_safe_core
    root = Path(hia_safe_core.__file__).resolve(strict=True).parents[1]
    paths = {"existing/hepta/"+n:root/"hepta"/n for n in CHECKER_SOURCE_FILES}
    paths.update({"existing/"+n:root/n for n in REFERENCE_SOURCES})
    retained = {n:(LEAF,h) for n,h in LEAF_RETAINED.items()}
    retained.update(EXTRA_RETAINED)
    allowed = {n[:-3]:base/n for n,(base,_digest) in retained.items()}
    allowed.update({n:Path(__file__).with_name(n+".py") for n in NEW_NAMES})
    for name,module in list(sys.modules.items()):
        if name != "hepta" and not name.startswith("hepta."):
            continue
        leaf, path = name.rsplit(".",1)[-1], Path(module.__file__).resolve(strict=True)
        if leaf in allowed:
            require(path == allowed[leaf].resolve(strict=True), "tail loaded module origin")
        else:
            relative = path.relative_to(root).as_posix()
            require(relative.startswith("hepta/") and path.suffix == ".py", "tail existing Core origin")
            paths["existing/"+relative] = path
    require(len(paths) <= 128, "tail existing source count")
    paths.update({"extension/"+n+".py":p for n,p in allowed.items()})
    rows, total = {}, 0
    for key,path in sorted(paths.items()):
        checkpoint()
        raw = bounded_read(path, min(1048576,LIMITS["source_bytes_per_pass"]-total))
        total += len(raw)
        digest = sha256(raw).hexdigest()
        if key.startswith("existing/"):
            require(compiler_pins.get(key[9:]) == digest, "tail actual d3 source bytes")
        elif key[10:] in retained:
            require(retained[key[10:]][1] == digest, "tail retained checker bytes")
        rows[key] = digest
    return rows


def validate_publication_tail(payload, *, expected_solver, evidence_plan,
                              read_original, query_directory, timeout_ms=60000):
    require(type(timeout_ms) is int and 100 <= timeout_ms <= LIMITS["timeout_ms"],
            "tail total proof time cap")
    require(type(expected_solver) is dict and set(expected_solver) ==
            {"name","version","binding_sha256","library_sha256"}, "tail solver identity")
    began = time.monotonic()
    deadline, files = began+timeout_ms/1000, QueryFiles(query_directory)
    model = subject = identity = actual_solver = retained = retained_after = None
    phase, status, first = "source_and_actual_image", "unknown", None
    reports, evidence_before, evidence_after = [], {}, {}
    model_initialized = False

    def checkpoint():
        require(time.monotonic() < deadline, "tail total proof deadline")

    def report():
        complete = status == STATUS
        return {
            "schema":SCHEMA, "profile":PROFILE, "status":status,
            "conditional_ok":complete, "complete":complete, "phase":phase, "first_error":first,
            "subject":None if subject is None else dict(subject,
                callee_summary_consumed=retained is not None,
                new_smt_executed=any(r.get("started") is True for r in reports)),
            "source_identity":identity, "solver":actual_solver,
            "retained_evidence":retained, "retained_evidence_after":retained_after,
            "retained_io_before":dict(evidence_before), "retained_io_after":dict(evidence_after),
            "obligations":list(reports), "limits":dict(LIMITS), "io":files.state(),
            "model_work":None if not hasattr(model,"work_counts") else dict(model.work_counts),
            "projection_method":PROJECTION_METHOD, "projection_limits":dict(PROJECTION_LIMITS),
            "projection_certificate":getattr(model,"projection_certificate",None),
            "memory_ledger_events":getattr(model,"memory_ledger_events",None),
            "original_external_byte_formula_direct_solver_result":None,
            "original_return_slot_formula_direct_solver_result":None,
            "model_initialization_complete":model_initialized,
            "complete_model_runs":getattr(model,"complete_runs",None),
            "caller_assumptions_count":None if not hasattr(model,"h") else len(model.h),
            "old_solver_checks_reexecuted":0, "new_native_calls":0,
            "identity_read_actual_bytes_measured":False,
            "elapsed_seconds":time.monotonic()-began, "assumptions":list(ASSUMPTIONS),
            "whole_f0_lowering_refinement":False, "whole_affine_lowering_refinement":False,
            "caller_reachability_proved":False, "machine_checked_hardware_ISA_refinement":False,
            "atomic_publication_proved":False, "production_adoption_authority":False,
            "serialized_receipt_authorizes_execution":False,
        }
    try:
        reference_only_environment()
        _checked, code, subject, compiler_pins = bind_publication_tail(payload,checkpoint)
        identity = source_identity(compiler_pins,checkpoint)
        phase = "retained_complete_buffer_evidence"
        retained = consume_buffer_evidence(evidence_plan,read_original,subject,
                                           evidence_before,checkpoint)
        phase = "solver_identity"
        z = importlib.import_module("z3")
        actual_solver = solver_identity(z)
        require(actual_solver == expected_solver == retained["retained_solver"],
                "tail same identified actual solver")
        checkpoint()
        phase = "exact_tail_models"
        model = TailModel.__new__(TailModel)
        model.__init__(z,checkpoint)
        model_initialized = True
        goals = obligations(model,code)
        require(len(goals) == len(QUERIES) == LIMITS["queries"], "tail full query inventory")
        for i,((name,expected),(goal,h)) in enumerate(zip(QUERIES,goals)):
            phase = name
            row = dict(index=i,name=name,expected=expected,
                query_file="tail-"+str(i).zfill(2)+"-"+name+".smt2",
                started=False,returned=False,result=None,negative_control=i>=6)
            if i in (4,5):
                row["formula_reduction"] = dict(method=PROJECTION_METHOD,
                    target=("external_byte" if i == 4 else "return_slot_and_epilogue"),
                    complete=model.projection_certificate["complete"],
                    same_28_assumptions=True,guards_added_to_assumptions=False,
                    original_formula_submitted=False,requires_complete_nine_obligations=True)
            reports.append(row)
            query_once(z,model,files,row,goal,h,deadline)
        phase = "final_source_solver_and_retained_identity"
        retained_after = consume_buffer_evidence(evidence_plan,read_original,subject,
                                                 evidence_after,checkpoint)
        require(retained == retained_after, "tail retained evidence changed")
        require(identity == source_identity(compiler_pins,checkpoint)
                and actual_solver == solver_identity(z), "tail source or solver changed")
        checkpoint()
        status, phase = STATUS, "complete"
    except BaseException as exc:
        first = dict(type=type(exc).__name__,message=str(exc),phase=phase,
                     notes=list(getattr(exc,"__notes__",[])))
        raise SafeCoreRejected("conditional tail validation incomplete:"+str(exc),
                               validation=report()) from exc
    return report()
