"""One bounded qualification entry. No candidate import before source binding."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import sys
from . import config as C
from .evidence import Evidence, clean


def pin(path):
    raw = path.read_bytes()
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def verify_source(root, expected):
    freeze_path = root/"SOURCE_FREEZE.json"
    if pin(freeze_path)["sha256"] != expected:
        raise RuntimeError("source-freeze identity mismatch")
    freeze = json.loads(freeze_path.read_text())
    if freeze.get("schema") != "ndu.scalar-envelope.source-freeze.v1":
        raise RuntimeError("wrong source-freeze schema")
    seen, actual = set(), []
    for row in freeze["files"]:
        relative = Path(row["path"])
        if relative.is_absolute() or ".." in relative.parts or row["path"] in seen:
            raise RuntimeError("unsafe or duplicated source path")
        seen.add(row["path"])
        path = root/relative
        if path.is_symlink() or not path.is_file():
            raise RuntimeError("ordinary frozen file required")
        observed = pin(path)
        if observed != {"bytes":row["bytes"],"sha256":row["sha256"]}:
            raise RuntimeError("frozen source mismatch: "+row["path"])
        if relative.suffix == ".py":
            ast.parse(path.read_text(),filename=str(path))
        actual.append({"path":row["path"],**observed})
    if not {"source/scalar_envelope/scalar_control.py",
            "source/scalar_envelope/envelope.py",
            "source/scalar_envelope/torch_value.py",
            "source/scalar_envelope/cases.py"}.issubset(seen):
        raise RuntimeError("incomplete source inventory")
    return actual


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-freeze-sha256",required=True)
    parser.add_argument("--output-dir",required=True)
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parents[2]
    e = Evidence(args.output_dir)
    before = None
    try:
        if not sys.dont_write_bytecode:
            raise RuntimeError("launcher must disable bytecode from interpreter start")
        before = verify_source(root,args.source_freeze_sha256)
        e.state["source_before"] = before
        e.take("torch_import_requests")
        import torch
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        from . import envelope, torch_value, cases, scalar_control
        for module,name in ((envelope,"envelope.py"),(torch_value,"torch_value.py"),
                            (scalar_control,"scalar_control.py"),(cases,"cases.py")):
            if Path(module.__file__).resolve() != root/"source/scalar_envelope"/name:
                raise RuntimeError("candidate module origin mismatch")
        e.state["runtime"] = {
            "python":sys.version,"executable":sys.executable,
            "torch_version":str(torch.__version__),"torch_file":str(Path(torch.__file__).resolve()),
            "torch_file_identity":pin(Path(torch.__file__).resolve()),
            "torch_threads":torch.get_num_threads(),
            "torch_interop_threads":torch.get_num_interop_threads(),
            "cpu_float64_only":True,"installations":0,
        }
        e.take("scientific_entry_attempts")
        rows = cases.build_profiles(e)
        e.write_json("PLAN.json",{
            "rows":rows,"rows_float_hex":[[float(x).hex() for x in row] for _,row in rows],
            "fields":C.FIELDS,"profile_fd_step":C.FD_STEP,
            "theta_fd_step":C.THETA_FD_STEP,
            "fd_atol":C.FD_ATOL,"fd_rtol":C.FD_RTOL,
            "chain_atol":C.CHAIN_ATOL,"chain_rtol":C.CHAIN_RTOL,
            "expected_counts":C.EXPECTED,"core_upper":C.CORE_UPPER,
            "encoder_theta":C.ENCODER_THETA,"encoder_public_inputs":C.ENCODER_X,
            "encoder_fixed_labels":C.ENCODER_BASE,
            "training_updates":0,"value_probe_is_training_objective":False,
        },65536)
        baseline = cases.profile_tests(e,envelope,rows)
        cases.value_layer_tests(e,torch,torch_value,rows,baseline)
        cases.encoder_test(e,torch,torch_value,envelope)
        e.case("fixed_count_join")
        for key,expected in C.EXPECTED.items():
            e.check("count:"+key,e.state["counts"][key]==expected,
                    {"actual":e.state["counts"][key],"expected":expected})
        core = e.state["core_counts_from_completed_solves"]
        for key,bound in C.CORE_UPPER.items():
            e.check("core_upper:"+key,core.get(key,0)<=bound,
                    {"actual":core.get(key,0),"upper":bound})
        e.check("core:all_roots_completed",core.get("implicit_root_calls")==core.get("implicit_root_completions"),
                {k:core.get(k) for k in ("implicit_root_calls","implicit_root_completions")})
        e.check("core:residual_accounting",
                core.get("implicit_residual_evaluations")==core.get("implicit_iterations",0)+core.get("implicit_root_calls",0),
                {k:core.get(k) for k in ("implicit_residual_evaluations","implicit_iterations","implicit_root_calls")})
        e.check("check_count",len(e.state["checks"])==101,len(e.state["checks"]))
        e.state["core_count_scope"] = "The core reports zero neural calls; outer Torch/encoder events above are separate."
        e.state["complete"] = True
    except BaseException as error:
        e.error(error,"qualification")
    finally:
        try:
            after = verify_source(root,args.source_freeze_sha256)
            e.state["source_after"] = after
            if before is None or before != after:
                raise RuntimeError("source identity not joined before/after")
        except BaseException as error:
            e.error(error,"source_after")
    try:
        report = e.finish()
    except BaseException as error:
        e.error(error,"finish_result")
        print(json.dumps(clean({"complete":False,"failure_prefix":e.state}),allow_nan=False),flush=True)
        return 1
    print(json.dumps({"complete":e.state["complete"],"all_passed":e.state["all_passed"],
                      "counts":e.state["counts"],"first_error":e.state["first_error"],
                      "result":report},allow_nan=False),flush=True)
    return 0 if e.state["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
