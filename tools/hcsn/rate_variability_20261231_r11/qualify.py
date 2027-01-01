"""One fixed mean/variance local-identifiability panel; no implicit execution."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction as F
import gzip
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import resource
import signal
import struct
import sys
import time
import traceback
import uuid
import zlib

HERE = Path(__file__).resolve().parent
REQUEST_ID = "hcsn-rate-variability-r11-20261231-v1"
CORE_SHA = "cdf685c52bfc02a44bb315f861692807b25ec1ac0d7eff9dfe1dedd6eeb49623"
FIELD_SHA = "46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6"
R8_SHA = "e91ef9af57a940bf6dad078c09d6ec3729c198306b12b855fa16c480491d053d"
R8_SOURCE_COMMIT = "9927af0c2d28224a120741e2a7822b918aac02b0"
R8_CORE_SHA = "d5e8992422d0bdad726da7334942d332e6c18a6326fd8fd2a5fd2bc3b7e9bfcc"
R8_QUALIFIER_SHA = "9369efc83531202a68db9caaea82f535e28aa329846fd6f23066ef286d83cce9"
CLOCK_SHA = "e34380c43e4d5aa661223cd4f3dd7f210afe01196d7bdbd4ea7aad46b469b5e0"
CLOCK_HEX = "e448a9c29ea2dbbf1cc7711cc771f43f"
POINT_C = F(-1944656781398585, 4503599627370496)
POINT_S = F(1438649880965575, 1125899906842624)
D, A, H = F(8, 25), F(17, 20), F(1, 5)
CONSTANT_CS = (F(-1, 4), F(-1, 2), F(-7, 10))
CONSTANT_XS = (F(0), F(1, 2), A, F(16))
CONSTANT_CLOCK = F(5, 4)
NUMERIC_GATES = dict(r=F(1,10**12), z=F(1,10**10), w=F(1,10**10), t=F(1,10**8))
RETURN_GATES = dict(r=F(1,10**8), z=F(1,10**7), w=F(1,10**7), t=F(1,10**6))
WORKER_BYTES = 768*1024**2

def require(condition, message):
    if not condition:
        raise ValueError(message)


def wire(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {str(k): wire(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [wire(v) for v in value]
    return value


def digest(path):
    state = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(65536), b""):
            state.update(block)
    return state.hexdigest()


def save(path, value):
    path = Path(path)
    temporary = path.with_name(path.name+".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(wire(value), handle, indent=2, ensure_ascii=False, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def snapshot(root, manifest_path, expected_hash, source_commit):
    require(digest(manifest_path) == expected_hash, "Frozen manifest identity changed")
    manifest = json.loads(Path(manifest_path).read_text())
    require(manifest["request_id"] == REQUEST_ID
            and manifest["science_commit"] == source_commit, "Frozen execution identity mismatch")
    actual = {}
    for row in manifest["files"]:
        relative = Path(row["path"])
        require(not relative.is_absolute() and ".." not in relative.parts
                and row["path"] not in actual, "Unsafe or duplicate source path")
        path = root/relative
        require(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(root),
                "Missing or redirected frozen source")
        actual[row["path"]] = digest(path)
        require(actual[row["path"]] == row["sha256"] and path.stat().st_size == row["bytes"],
                "Frozen source bytes differ: "+row["path"])
    require(digest(HERE/"variance_core.py") == CORE_SHA, "Independent variance core pin mismatch")
    return actual


class Journal:
    def __init__(self, path):
        self.raw = Path(path).open("xb")
        self.stream = gzip.GzipFile(filename="", mode="wb", fileobj=self.raw,
                                    compresslevel=6, mtime=0)
        self.events = 0

    def append(self, kind, record):
        if kind == "solve_started":
            record = dict(record)
            c = F(record["c"])
            record.update(exact_initial_r=str(-1/c), exact_initial_z=str(1/c**2),
                          exact_initial_w=str(-2*D/c**3), exact_initial_t=str(6*D/c**4))
        item = dict(sequence=self.events, kind=kind, record=wire(record))
        self.stream.write((json.dumps(item, separators=(",", ":"), allow_nan=False)+"\n").encode())
        self.stream.flush(zlib.Z_SYNC_FLUSH)
        self.raw.flush()
        os.fsync(self.raw.fileno())
        self.events += 1

    def close(self):
        self.stream.close()
        self.raw.flush()
        os.fsync(self.raw.fileno())
        self.raw.close()


def read_bound_input(path, expected, size):
    path = Path(path)
    require(path.is_file() and not path.is_symlink() and path.stat().st_size == size,
            "Fixed input file/size admission failed")
    raw = path.read_bytes()
    require(len(raw) == size and hashlib.sha256(raw).hexdigest() == expected,
            "Fixed input byte identity failed")
    return raw


def bind_saved_point(raw, clock_bytes):
    old = json.loads(raw)
    require(old["schema"] == "hepta.hcsn.stationary-rate-edit.qualification.v1"
            and old["execution_id"] == "hcsn-stationary-rate-r8-20261230-v1"
            and old["source_commit"] == R8_SOURCE_COMMIT
            and old["accepted"] is True and old["status"] == "completed"
            and old["field_sha256"] == FIELD_SHA and old["journal"]["closed"] is True,
            "Not the fixed successful R8 record")
    required = ("source_and_resource_preflight", "constant_exact_baseline",
                "twelve_rejections_before_counts", "f64_written_target", "f32_written_target",
                "source_identity_before_after", "input_field_identity_after", "scientific_180_seconds")
    require(all(old["checks"].get(k) is True for k in required), "Original R8 gates differ")
    before, after = old["source_sha256_before"], old["source_sha256_after"]
    require(before == after, "Original R8 sources changed")
    for name, expected in (("rate_core.py", R8_CORE_SHA), ("qualify.py", R8_QUALIFIER_SHA)):
        require([v for k,v in before.items() if Path(k).name == name] == [expected],
                "Original R8 source identity differs")
    selected = [row for row in old["root_iterations"] if row.get("accepted_for_f64") is True]
    require(len(selected) == 1 and selected[0] is old["root_iterations"][-1],
            "F64 must be the unique last accepted saved query")
    query = selected[0]["query"]
    scalar = old["f64_field"]
    c_raw = bytes.fromhex(scalar["bytes_hex"])
    require(len(c_raw) == 8 and hashlib.sha256(c_raw).hexdigest() == scalar["sha256"]
            and scalar["repeated_solve"] is False, "Original scalar identity")
    require(clock_bytes.hex() == CLOCK_HEX and clock_bytes[:8] == c_raw, "Original drift bytes changed")
    c_float, s_float = struct.unpack("<2d", clock_bytes)
    require(math.isfinite(c_float) and math.isfinite(s_float)
            and F(c_float) == POINT_C and F(s_float) == POINT_S
            and F(query["c"]) == F(scalar["c"]) == POINT_C and F(query["x"]) == A,
            "Frozen actual c/s or saved query differ")
    require(F(1) < POINT_S < F(3,2), "Frozen clock is not interior")
    return old, query, c_float, s_float


def numerical_admission(row):
    for key, gate in NUMERIC_GATES.items():
        require(0 <= row["numerical_errors"][key] <= gate
                and 0 <= row["numerical_state_errors"][key] <= gate,
                "Fixed numerical moment/state gate: "+key)
        require(row["total_return_errors"][key] <= RETURN_GATES[key],
                "Fixed ideal returned moment gate: "+key)
        require(row["ideal_intervals"][key][0] > 0,
                "Positive ideal moment/derivative not separated: "+key)


def constant_expected(c, x):
    return dict(r=-x/c, z=x/c**2, w=-2*D*x/c**3, t=6*D*x/c**4)


def constant_observation_expected(c):
    s = CONSTANT_CLOCK
    cycle = H-s*A/c
    J = -2*D*A**2/c**5
    return dict(rate=1/cycle, fano=-2*D*s**2*A/(c**3*cycle**2),
        rate_c=-s*A/(c**2*cycle**2), rate_s=A/(c*cycle**2),
        fano_c=6*D*s**2*A/(c**4*cycle**2)+4*D*s**3*A**2/(c**5*cycle**3),
        fano_s=-4*D*s*A*H/(c**3*cycle**3),
        determinant=s**2*J/cycle**4, cv2=-2*D/(A*c))

def execute(args):
    output, root = Path(args.output).resolve(), Path(args.root).resolve()
    require(not output.exists(), "A new scientific output directory is required")
    output.mkdir(parents=True)
    began = time.perf_counter()
    result = dict(schema="hepta.hcsn.rate-variability.local-identification.v1",
        request_id=args.request_id, execution_id=str(uuid.uuid4()), source_commit=args.source_commit,
        utc=datetime.now(timezone.utc).isoformat(), accepted=False, status="preflight",
        provider=os.environ.get("HCSN_EXECUTION_PROVIDER", "unspecified CPU"),
        checks={}, constant_cases=[], invalid_inputs=[], financial=None,
        field_preparation_attempts={"constant":0, "financial":0},
        normal_solve_attempts=0, normal_solves_completed=0,
        normal_query_attempts=0, normal_queries_completed=0,
        observation_attempts=0, observations_completed=0,
        closed_moment_reference_attempts=0, closed_moment_references_completed=0,
        closed_observation_reference_attempts=0, closed_observation_references_completed=0,
        new_raw_HX_evaluations=0, new_field_jet_calls=0, new_stochastic_paths=0,
        joint_root_calls=0, optimizer_calls=0, finite_difference_calls=0,
        scope="One point local identifiability; no fixed-radius inverse or new target search")
    core, budget, journal, before = None, None, None, None
    raw_field, old_query, c_float, s_float = None, None, None, None
    def persist():
        save(output/"RESULTS.json", result)
    def terminated(signum, frame):
        raise TimeoutError("Owned worker termination signal "+str(signum))
    for name in ("SIGTERM", "SIGXCPU", "SIGXFSZ"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), terminated)
    try:
        require(args.request_id == REQUEST_ID and len(args.source_commit) == 40
                and all(c in "0123456789abcdef" for c in args.source_commit), "Execution identity")
        require(sys.platform == "linux" and sys.implementation.name == "cpython"
                and sys.version_info[:2] in ((3,12), (3,13), (3,14))
                and not sys.flags.optimize, "Frozen Python runtime contract")
        require(sys.float_info.radix == 2 and sys.float_info.mant_dig == 53
                and sys.float_info.max_exp == 1024, "Binary64 environment required")
        handshake = json.loads(Path(args.handshake).read_text())
        require(handshake["request_id"] == REQUEST_ID
                and handshake["manifest_sha256"] == args.manifest_sha256
                and handshake["worker"]["identity"]["pid"] == os.getpid()
                and handshake["worker"]["identity"]["pgid"] == os.getpgrp()
                and handshake["worker"]["parent_pid"] == os.getppid()
                and list(resource.getrlimit(resource.RLIMIT_AS)) == [WORKER_BYTES]*2
                and list(resource.getrlimit(resource.RLIMIT_CPU)) == [200,210]
                and sorted(os.sched_getaffinity(0)) == [handshake["logical_cpu"]]
                and handshake["worker"]["rounding_mode"] == 0,
                "Owned resource handshake absent or different")
        result["resource_handshake_sha256"] = digest(args.handshake)
        before = snapshot(root, Path(args.manifest), args.manifest_sha256, args.source_commit)
        result["source_sha256_before"], result["manifest_sha256"] = before, args.manifest_sha256
        raw_field = read_bound_input(args.field, FIELD_SHA, 6858811)
        raw_r8 = read_bound_input(args.r8_results, R8_SHA, 98314)
        clock_bytes = read_bound_input(args.clock_field, CLOCK_SHA, 16)
        old, old_query, c_float, s_float = bind_saved_point(raw_r8, clock_bytes)
        result["inputs"] = dict(field_sha256=FIELD_SHA, r8_results_sha256=R8_SHA,
            clock_sha256=CLOCK_SHA, clock_bytes_hex=clock_bytes.hex(),
            r8_source_commit=R8_SOURCE_COMMIT, r10_fields_commit="bd508d59c00633754f6769b31a386e9f9af834db",
            original_c=POINT_C, original_clock=POINT_S, no_parameter_write=True)
        result["environment"] = dict(python=sys.version, implementation=sys.implementation.name,
            platform=platform.platform(), byteorder=sys.byteorder, float_mant_dig=53)
        spec = importlib.util.spec_from_file_location("hcsn_r11_variance_core", HERE/"variance_core.py")
        core = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(core)
        journal = Journal(output/"STEP_EVENTS.jsonl.gz")
        budget = core.Budget(seconds=180, hook=journal.append)
        result["preflight_seconds"] = time.perf_counter()-began
        result["checks"]["source_resource_and_saved_point_preflight"] = True
        result["status"] = "constant_controls"
        persist()
        result["field_preparation_attempts"]["constant"] += 1
        persist()
        constant = core.constant_field(budget)
        constant_solution = None
        constant_reset_row = None
        for c in CONSTANT_CS:
            case = dict(c=c, status="started", queries=[], observation=None)
            result["constant_cases"].append(case)
            result["normal_solve_attempts"] += 1
            persist()
            solution = core.solve(constant, c, budget)
            result["normal_solves_completed"] += 1
            initials = (-1/c,1/c**2,-2*D/c**3,6*D/c**4)
            names = ("r","z","w","t")
            exact = (len(solution["steps"]) == 64 and all(
                step[name] == (initial,)+(F(0),)*32
                and len(step["residual_"+name]) == 65
                and all(value == 0 for value in step["residual_"+name])
                and step[name+"_error"] == 0
                for step in solution["steps"] for name,initial in zip(names,initials)))
            case["exact_constant_steps"] = exact
            require(exact, "Constant four-state exact residual baseline failed")
            for x in CONSTANT_XS:
                result["normal_query_attempts"] += 1
                persist()
                row = core.query(solution, x)
                result["normal_queries_completed"] += 1
                case["queries"].append(row)
                result["closed_moment_reference_attempts"] += 1
                journal.append("closed_moment_reference_started", dict(c=c,x=x))
                persist()
                expected = constant_expected(c,x)
                actual = dict(r=row["mean"],z=row["mean_c"],w=row["variance"],t=row["variance_c"])
                require(actual == expected and row["states"] == dict(zip(names,initials)),
                        "Constant closed-form moment or state differs")
                require(all(row["ideal_intervals"][name] == (value,value)
                            and row["numerical_errors"][name] == 0
                            for name,value in expected.items()), "Constant exact moment enclosure")
                require(all(row["ideal_state_intervals"][name] == (value,value)
                            and row["numerical_state_errors"][name] == 0
                            for name,value in zip(names,initials)), "Constant exact state enclosure")
                result["closed_moment_references_completed"] += 1
                journal.append("closed_moment_reference_completed", dict(c=c,x=x,expected=expected))
                persist()
                if x == A:
                    constant_reset_row = row
                    result["observation_attempts"] += 1
                    persist()
                    observed = core.observables(solution,row,CONSTANT_CLOCK)
                    result["observations_completed"] += 1
                    case["observation"] = observed
                    result["closed_observation_reference_attempts"] += 1
                    journal.append("closed_observation_reference_started",dict(c=c,clock=CONSTANT_CLOCK))
                    persist()
                    expected_obs = constant_observation_expected(c)
                    require(observed["numerical"] == expected_obs
                            and all(observed["ideal_intervals"][k] == (v,v)
                                    for k,v in expected_obs.items()),
                            "Constant physical rate/Fano/Jacobian closed form differs")
                    require(observed["local_inverse_nondegeneracy"] is True
                            and observed["J_interval"] == (-2*D*A**2/c**5,)*2
                            and observed["single_rate_null_product"] == 0,
                            "Constant identification identities failed")
                    result["closed_observation_references_completed"] += 1
                    journal.append("closed_observation_reference_completed",dict(c=c,expected=expected_obs))
                    persist()
            case["status"] = "accepted"
            constant_solution = solution
            persist()
        result["checks"]["three_constant_four_state_and_physical_closed_controls"] = True
        conversion_calls = [0]
        class Trap:
            def __float__(self):
                conversion_calls[0] += 1
                return .5
        invalid = [("c:"+label, lambda v=v: core.solve(constant,v,budget))
            for label,v in (("False",False),("complex",complex(-.5,0)),("nan",math.nan),
                            ("inf",math.inf),("-.9",-.9),("0",0),("-.2",-.2))]
        invalid += [("x:"+label,lambda v=v: core.query(constant_solution,v))
            for label,v in (("True",True),("complex",complex(.5,0)),("nan",math.nan),
                            ("-1",-1),("17",17),("custom_real",Trap()))]
        invalid += [("s:"+label,lambda v=v: core.observables(constant_solution,constant_reset_row,v))
            for label,v in (("False",False),("complex",complex(1.25,0)),("nan",math.nan),
                            ("0",0),("1.6",1.6))]
        invalid.append(("FIELD:bad_SHA",lambda: core.financial_field(b"invalid frozen FIELD",budget)))
        for label,call in invalid:
            counts,runs = dict(budget.counts),len(budget.runs)
            entry = dict(input=label,before_counts=counts,rejected=False,synthetic=True)
            result["invalid_inputs"].append(entry)
            journal.append("invalid_input_started",entry)
            persist()
            try:
                call()
            except (ValueError,TypeError,OverflowError) as error:
                entry.update(rejected=True,error_type=type(error).__name__,error=str(error))
            entry.update(after_counts=dict(budget.counts),
                         counts_unchanged=counts==budget.counts and runs==len(budget.runs))
            journal.append("invalid_input_completed",entry)
            persist()
            require(entry["rejected"] and entry["counts_unchanged"],
                    "Invalid input admitted or changed scientific counts: "+label)
        result["custom_real_conversion_calls"] = conversion_calls[0]
        result["checks"]["nineteen_input_rejections_without_science"] = (
            len(result["invalid_inputs"]) == 19 and conversion_calls[0] == 0)
        require(result["checks"]["nineteen_input_rejections_without_science"],
                "Fixed rejection panel or conversion trap failed")
        before_negative = dict(budget.counts)
        result["degenerate_control"] = dict(status="started",synthetic=True,not_an_oracle_query=True)
        journal.append("degenerate_control_started",result["degenerate_control"])
        persist()
        negative = core.separation((F(1),)*2,(F(1),)*2,(F(1),)*2,(F(2),)*2)
        result["degenerate_control"].update(result=negative,counts_unchanged=before_negative==budget.counts,
            status="accepted_rejection")
        journal.append("degenerate_control_completed",result["degenerate_control"])
        require(negative["J_interval"] == (F(0),F(0))
                and negative["isolated_from_zero"] is False
                and before_negative == budget.counts, "Nonseparated J must reject local inverse claim")
        result["checks"]["degenerate_J_control_rejects"] = True
        result["status"] = "one_financial_point"
        result["field_preparation_attempts"]["financial"] += 1
        result["financial"] = dict(status="started",c=POINT_C,clock=POINT_S)
        persist()
        financial = core.financial_field(raw_field,budget)
        result["normal_solve_attempts"] += 1
        persist()
        solution = core.solve(financial,c_float,budget)
        result["normal_solves_completed"] += 1
        result["normal_query_attempts"] += 1
        persist()
        row = core.query(solution,A)
        result["normal_queries_completed"] += 1
        result["financial"]["query"] = row
        persist()
        numerical_admission(row)
        result["checks"]["financial_numeric_and_ideal_moment_gates"] = True
        require(row["mean"] == F(old_query["mean"])
                and row["mean_c"] == F(old_query["derivative_c"])
                and row["states"]["r"] == F(old_query["derivative_x"])
                and row["states"]["z"] == F(old_query["derivative_xc"])
                and row["ideal_intervals"]["r"] == tuple(map(F,old_query["ideal_mean_interval"]))
                and row["ideal_intervals"]["z"] == tuple(map(F,old_query["ideal_derivative_c_interval"])),
                "Same-input R8 R/Z saved regression differs")
        result["checks"]["same_input_R8_mean_sensitivity_reused_identity"] = True
        result["observation_attempts"] += 1
        persist()
        observed = core.observables(solution,row,s_float)
        result["observations_completed"] += 1
        result["financial"]["observation"] = observed
        persist()
        require(observed["local_inverse_nondegeneracy"] is True
                and observed["J_interval"][1]-observed["J_interval"][0] <= F(1,10**4),
                "Point J not isolated or fixed J width gate failed")
        result["checks"]["point_J_isolated_no_finite_radius_claim"] = True
        require(max(abs(x-F(2,5)) for x in observed["ideal_intervals"]["rate"]) <= F(1,10**9),
                "Frozen R10 rate target regression failed")
        require(all(observed["total_return_errors"][name] <= F(1,10**7) for name in ("rate","fano","cv2"))
                and all(observed["total_return_errors"][name] <= F(1,10**5)
                        for name in ("rate_c","rate_s","fano_c","fano_s","determinant")),
                "Fixed returned physical observation/Jacobian gate failed")
        require(observed["single_rate_null_product"] == 0
                and observed["numerical"]["fano"]/(1-H*observed["numerical"]["rate"])**2
                    == observed["numerical"]["cv2"],
                "Clock elimination or single-rate null identity failed")
        result["checks"]["physical_rate_Fano_Jacobian_and_clock_elimination"] = True
        result["checks"]["fixed_all_counts"] = (
            budget.counts == core.LIMITS
            and result["normal_solve_attempts"] == result["normal_solves_completed"] == 4
            and result["normal_query_attempts"] == result["normal_queries_completed"] == 13
            and result["observation_attempts"] == result["observations_completed"] == 4
            and result["closed_moment_reference_attempts"] == result["closed_moment_references_completed"] == 12
            and result["closed_observation_reference_attempts"] == result["closed_observation_references_completed"] == 3)
        require(result["checks"]["fixed_all_counts"], "Fixed complete count panel differs")
        result["financial"]["status"] = "accepted_local_point"
        result["status"] = "scientific_checks_completed"
        persist()
    except BaseException as error:
        result.update(status="failed",failure=dict(type=type(error).__name__,message=str(error),
                                                  traceback=traceback.format_exc()))
    finally:
        result["accepted"] = False
        if budget is not None:
            result["budget"] = dict(limits=core.LIMITS,counts=dict(budget.counts),runs=budget.runs,
                rejections=budget.rejections,seconds_limit=budget.seconds,
                elapsed_seconds=time.perf_counter()-budget.started)
            try:
                save(output/"LAST_PROGRESS.json",core.wire(budget.progress))
            except BaseException as error:
                result["progress_save_error"] = type(error).__name__+": "+str(error)
                result["status"] = "failed"
        if journal is not None:
            try:
                journal.close()
                result["journal"] = dict(events=journal.events,closed=True,
                    bytes=(output/"STEP_EVENTS.jsonl.gz").stat().st_size,
                    sha256=digest(output/"STEP_EVENTS.jsonl.gz"))
            except BaseException as error:
                result["journal"] = dict(events=journal.events,closed=False,
                    error=type(error).__name__+": "+str(error))
                result["status"] = "failed"
        try:
            after = snapshot(root,Path(args.manifest),args.manifest_sha256,args.source_commit)
            result["source_sha256_after"] = after
            result["checks"]["source_identity_before_after"] = before is not None and before == after
            result["checks"]["inputs_identity_after"] = (
                digest(args.field) == FIELD_SHA and digest(args.r8_results) == R8_SHA
                and digest(args.clock_field) == CLOCK_SHA)
        except BaseException as error:
            result["checks"]["source_identity_before_after"] = False
            result["final_source_error"] = type(error).__name__+": "+str(error)
        if budget is not None:
            result["scientific_seconds_through_final_checks"] = time.perf_counter()-budget.started
            result["checks"]["scientific_180_seconds"] = result["scientific_seconds_through_final_checks"] <= 180
        expected = ("source_resource_and_saved_point_preflight",
            "three_constant_four_state_and_physical_closed_controls",
            "nineteen_input_rejections_without_science","degenerate_J_control_rejects",
            "financial_numeric_and_ideal_moment_gates","same_input_R8_mean_sensitivity_reused_identity",
            "point_J_isolated_no_finite_radius_claim","physical_rate_Fano_Jacobian_and_clock_elimination",
            "fixed_all_counts","source_identity_before_after","inputs_identity_after","scientific_180_seconds")
        result["accepted"] = (result["status"] == "scientific_checks_completed"
            and all(result["checks"].get(k) is True for k in expected)
            and result.get("journal",{}).get("closed") is True)
        result["status"] = "completed" if result["accepted"] else "failed"
        result["worker_observed_seconds"] = time.perf_counter()-began
        use = resource.getrusage(resource.RUSAGE_SELF)
        result["worker_rusage"] = dict(user_cpu_seconds=use.ru_utime,system_cpu_seconds=use.ru_stime,
                                      maximum_rss_bytes=use.ru_maxrss*1024)
        persist()
        save(output/"SUMMARY.json",{k:result.get(k) for k in ("schema","request_id","execution_id",
            "source_commit","accepted","status","checks","failure","budget","financial",
            "normal_solve_attempts","normal_query_attempts","observation_attempts",
            "scientific_seconds_through_final_checks")})
        print(json.dumps(wire({k:result.get(k) for k in ("request_id","execution_id","accepted",
            "status","checks","failure","normal_solve_attempts","normal_query_attempts")}),allow_nan=False))
    return 0 if result["accepted"] else 1


def main():
    parser = argparse.ArgumentParser()
    for name in ("root","field","r8-results","clock-field","manifest","manifest-sha256",
                 "handshake","output","source-commit","request-id"):
        parser.add_argument("--"+name,required=True)
    return execute(parser.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
