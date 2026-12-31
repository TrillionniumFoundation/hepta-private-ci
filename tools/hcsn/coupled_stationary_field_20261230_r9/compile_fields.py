"""Compile two stationary-rate cells from qualified R8 data; no new solver."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import time
import traceback
import uuid

CORE_SHA = "d5e8992422d0bdad726da7334942d332e6c18a6326fd8fd2a5fd2bc3b7e9bfcc"
QUALIFIER_SHA = "9369efc83531202a68db9caaea82f535e28aa329846fd6f23066ef286d83cce9"
FIELD_SHA = "46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6"
A, H, W_BOUND = F(17, 20), F(1, 5), F(201, 1000)
U_LO, U_HI, TARGET = F(1, 4), F(7, 10), F(1, 2)
W_INTENDED = ((F(0), F(1, 500)), (F(-3, 2000), F(0)))
R_LO = (U_LO-W_BOUND)/(A+H*(U_LO-W_BOUND))
R_HI = (U_HI+W_BOUND)/(A+H*(U_HI+W_BOUND))
LIPSCHITZ = A*(U_LO+W_BOUND)**2/((U_LO-W_BOUND)**2*(A+H*(U_LO+W_BOUND))**2)
FORMATS = (("F64", "d", F(1, 10**8), F(1, 10**10)),
           ("F32", "f", F(1, 10**5), F(1, 10**7)))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def wire(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {str(k): wire(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [wire(v) for v in value]
    return value


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_json(path, value):
    raw = (json.dumps(wire(value), ensure_ascii=False, indent=2, allow_nan=False)+"\n").encode()
    path.write_bytes(raw)
    return dict(file=path.name, bytes=len(raw), sha256=sha(raw))


def source_identity(record):
    before, after = record["source_sha256_before"], record["source_sha256_after"]
    require(before == after and isinstance(before, dict), "R8 sources changed")
    for name, expected in (("rate_core.py", CORE_SHA), ("qualify.py", QUALIFIER_SHA)):
        selected = [value for key, value in before.items() if Path(key).name == name]
        require(selected == [expected], "Missing or different R8 source: "+name)


def scalar_input(record, kind, fmt, target_gate):
    item = record["f64_field" if kind == "F64" else "f32_field"]
    raw = bytes.fromhex(item["bytes_hex"])
    require(len(raw) == struct.calcsize("<"+fmt) and sha(raw) == item["sha256"],
            "R8 scalar byte identity")
    value = struct.unpack("<"+fmt, raw)[0]
    require(math.isfinite(value) and F(value) == F(item["c"]), "R8 scalar value identity")
    if kind == "F64":
        require(item["repeated_solve"] is False, "Unexpected additional F64 solve")
        interval = tuple(F(x) for x in item["ideal_rate_interval"])
    else:
        require(item["qualified"] is True and F(item["query"]["c"]) == F(value),
                "Unqualified F32 input")
        interval = tuple(F(x) for x in item["query"]["ideal_rate_interval"])
    require(len(interval) == 2 and interval[0] <= interval[1], "Ordered rate enclosure")
    error = max(abs(x-TARGET) for x in interval)
    require(error == F(item["ideal_target_error"]) and error <= target_gate,
            "R8 target enclosure failed")
    drive = -F(value)
    require(U_LO <= drive <= U_HI, "R8 drift outside the shared box")
    return drive, interval, error, item["sha256"]


def compile_one(record, output, kind, fmt, gate, input_gate, result):
    item = dict(format=kind, status="input_binding", accepted=False, rows=[],
                gate=gate, new_rate_evaluations=0, new_network_forward_iterations=0)
    result["formats"].append(item)
    def persist():
        write_json(output/"RESULTS.json", result)
    persist()
    try:
        drive, interval, local_error, input_sha = scalar_input(record, kind, fmt, input_gate)
        item.update(input_scalar_sha256=input_sha, reference_drive=drive,
                    reference_ideal_rate_interval=interval, reference_local_target_error=local_error,
                    layout="theta0 theta1 W00 W01 W10 W11; little endian", status="constructing")
        persist()
        ideal_bias = tuple(drive-sum(row)*TARGET for row in W_INTENDED)
        ideal = ideal_bias + tuple(v for row in W_INTENDED for v in row)
        data = struct.pack("<6"+fmt, *(float(v) for v in ideal))
        path = output/("TWO_CELL_FIELDS_"+kind+".bin")
        item.update(file=path.name, bytes=len(data), bytes_hex=data.hex(), sha256=sha(data),
                    status="write_intent")
        persist()
        path.write_bytes(data)
        item["status"] = "written"
        persist()
        readback = path.read_bytes()
        item["readback_sha256"] = sha(readback)
        item["readback_bytes"] = len(readback)
        persist()
        require(readback == data, "Written network bytes differ")
        decoded = struct.unpack("<6"+fmt, readback)
        require(all(math.isfinite(x) for x in decoded), "Non-finite stored field")
        exact = tuple(F(x) for x in decoded)
        bias, weights = exact[:2], (exact[2:4], exact[4:6])
        item.update(exact_decoded_fields=exact, status="row_checks")
        persist()
        rows = item["rows"]
        for i in range(2):
            w = weights[i]
            lower = bias[i]+sum(min(v*R_LO, v*R_HI) for v in w)
            upper = bias[i]+sum(max(v*R_LO, v*R_HI) for v in w)
            target_drive = bias[i]+sum(w)*TARGET
            drive_error = abs(target_drive-drive)
            rows.append(dict(index=i, bias=bias[i], weights=w,
                             all_rate_box_drive_interval=(lower, upper),
                             rate_box_preserved=U_LO <= lower <= upper <= U_HI,
                             target_drive=target_drive,
                             target_drive_in_box=U_LO <= target_drive <= U_HI,
                             target_drive_error=drive_error,
                             lipschitz_row_sum=LIPSCHITZ*sum(abs(v) for v in w),
                             target_residual_upper=local_error+LIPSCHITZ*drive_error))
            persist()
        q = max(row["lipschitz_row_sum"] for row in rows)
        item["contraction_q"] = q
        persist()
        require(q < 1, "Stored coupling is not contractive")
        require(all(row["rate_box_preserved"] and row["target_drive_in_box"] for row in rows),
                "Stored network does not preserve the declared drive box")
        residual = max(row["target_residual_upper"] for row in rows)
        joint_error = residual/(1-q)
        item.update(target_residual_upper=residual,
                    true_unique_fixed_point_component_error_upper=joint_error,
                    true_unique_fixed_point_rate_intervals=[
                        (max(R_LO, TARGET-joint_error), min(R_HI, TARGET+joint_error))]*2,
                    accepted=joint_error <= gate,
                    status="accepted" if joint_error <= gate else "fixed_gate_failed")
        persist()
        return item
    except Exception as error:
        item.update(status="failed", accepted=False,
                    failure=dict(type=type(error).__name__, message=str(error),
                                 traceback=traceback.format_exc()))
        persist()
        raise


def check_contract():
    root_interval = (F(2441, 9000), F(6059, 9000))
    radius = max(abs(R_LO-TARGET), abs(R_HI-TARGET))
    norm_w = max(sum(abs(x) for x in row) for row in W_INTENDED)
    margin = norm_w*radius
    protected_delta = ((F(0), F(1, 200), F(1, 200)),
                       (F(0), F(-1, 400), F(-1, 400)))
    checks = dict(
        positive_drift_margin=0 < W_BOUND < U_LO < U_HI,
        positive_rate_box=0 < R_LO < TARGET < R_HI < 1/H,
        ideal_coupling_contraction=LIPSCHITZ*norm_w < 1,
        root_bracket_inside_box=U_LO < root_interval[0] < root_interval[1] < U_HI,
        all_bracket_targets_preserve_box=U_LO < root_interval[0]-margin
            and root_interval[1]+margin < U_HI,
        protected_linear_example=all(row[0] == 0 for row in protected_delta)
            and tuple(row[1]+row[2] for row in protected_delta) == (F(1, 100), F(-1, 200)),
        protected_example_norm=sum(v*v for row in protected_delta for v in row) == F(1, 16000),
    )
    require(all(checks.values()), "A frozen exact contract check failed")
    return dict(checks=checks, drift_box=(U_LO, U_HI), field_bound=W_BOUND,
                rate_box=(R_LO, R_HI), lipschitz=LIPSCHITZ,
                ideal_q=LIPSCHITZ*norm_w, root_drive_interval=root_interval,
                coupling_drive_margin=margin, intended_W=W_INTENDED,
                protected_example_is_algebra_only=True)


def execute(args):
    began = time.perf_counter()
    output = Path(args.output).resolve()
    require(not output.exists(), "A new output directory is required")
    output.mkdir(parents=True)
    script_path = Path(__file__).resolve()
    source_before = sha(script_path.read_bytes())
    result = dict(schema="hepta.hcsn.coupled-stationary-field.r9.v1",
                  execution_id=str(uuid.uuid4()), utc=datetime.now(timezone.utc).isoformat(),
                  status="started", accepted=False, source_sha256_before=source_before,
                  formats=[], new_financial_evaluations=0, new_ode_solves=0,
                  new_stochastic_paths=0, new_optimizations=0,
                  new_network_forward_iterations=0, adopted_by_runtime=False)
    try:
        require(sys.float_info.radix == 2 and sys.float_info.mant_dig == 53,
                "IEEE binary64 conversion required")
        raw = Path(args.r8_results).read_bytes()
        require(sha(raw) == args.r8_sha256, "R8 RESULTS input SHA differs")
        result["r8_results_sha256"] = sha(raw)
        record = json.loads(raw)
        require(record["schema"] == "hepta.hcsn.stationary-rate-edit.qualification.v1"
                and record["execution_id"] == "hcsn-stationary-rate-r8-20261230-v1"
                and record["source_commit"] == args.r8_source_commit
                and record["field_sha256"] == FIELD_SHA
                and record["status"] == "completed" and record["accepted"] is True,
                "Not the bound successful R8 qualification")
        checks = ("source_and_resource_preflight", "constant_exact_baseline",
                  "twelve_rejections_before_counts", "f64_written_target",
                  "f32_written_target", "source_identity_before_after",
                  "input_field_identity_after", "scientific_180_seconds")
        require(all(record["checks"].get(k) is True for k in checks)
                and record["journal"]["closed"] is True, "R8 acceptance record incomplete")
        source_identity(record)
        result["r8_source_commit"] = record["source_commit"]
        result["r8_core_sha256"], result["r8_qualifier_sha256"] = CORE_SHA, QUALIFIER_SHA
        result["field_sha256"] = FIELD_SHA
        result["contract"] = check_contract()
        for row in FORMATS:
            compile_one(record, output, *row, result)
            write_json(output/"RESULTS.json", result)
        result["source_sha256_after"] = sha(script_path.read_bytes())
        require(result["source_sha256_after"] == source_before, "Compiler source changed")
        result["r8_results_sha256_after"] = sha(Path(args.r8_results).read_bytes())
        require(result["r8_results_sha256_after"] == args.r8_sha256, "Input changed")
        result["accepted"] = all(x["accepted"] for x in result["formats"])
        result["status"] = "completed" if result["accepted"] else "fixed_gate_failed"
    except Exception as error:
        result["status"] = "failed"
        result["failure"] = dict(type=type(error).__name__, message=str(error),
                                 traceback=traceback.format_exc())
    result["elapsed_seconds_before_final_serialization"] = time.perf_counter()-began
    result["python"] = sys.version
    result["source"] = script_path.name
    write_json(output/"RESULTS.json", result)
    summary = dict(execution_id=result["execution_id"], accepted=result["accepted"],
                   status=result["status"], elapsed_seconds=result[
                       "elapsed_seconds_before_final_serialization"],
                   fields=[{k: v.get(k) for k in ("format", "accepted", "bytes", "sha256",
                       "true_unique_fixed_point_component_error_upper")} for v in result["formats"]],
                   failure=result.get("failure"), new_ode_solves=0,
                   new_network_forward_iterations=0, adopted_by_runtime=False)
    write_json(output/"SUMMARY.json", summary)
    print(json.dumps(wire(summary), ensure_ascii=False, allow_nan=False))
    return 0 if result["accepted"] else 1


def main():
    parser = argparse.ArgumentParser()
    for name in ("r8-results", "r8-sha256", "r8-source-commit", "output"):
        parser.add_argument("--"+name, required=True)
    return execute(parser.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
