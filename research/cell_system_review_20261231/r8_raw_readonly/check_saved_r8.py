"""Read saved R8 bytes and algebraic witnesses. Never import or call the solver."""
from collections import Counter
from fractions import Fraction as F
import argparse
import gzip
import hashlib
import io
import json
import math
from pathlib import Path, PurePosixPath
import struct
import time
import zipfile

ZIP_SHA = "f57ae51bcf4e887640937ca42a256f5db497deefcbf37b8d1c2bb4cc9d8085c3"
ZIP_BLOB = "b1fc3c218f51e246e7c43032dec06b358df53cc9"
ZIP_BYTES = 6534664
FIELD_SHA = "46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6"
D, EPS, LENGTH, GRID = F(8, 25), F(1, 10), F(16), 1 << 192
KEYS = ("solves", "steps", "field_transform_terms", "coefficient_rounds",
        "recurrence_products", "residual_products", "queries")
ASSERTIONS = 0


def check(condition, label):
    global ASSERTIONS
    ASSERTIONS += 1
    if not condition:
        raise AssertionError(label)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def gitblob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def same_file(path, data):
    if path.exists():
        check(path.is_file() and not path.is_symlink(), "owned regular output")
        check(path.read_bytes() == data, "existing output differs: " + path.name)
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as handle:
            handle.write(data)


def rational_list(values):
    return [F(value) for value in values]


def rounded_grid(actual, exact, direction):
    n = actual * GRID
    check(n.denominator == 1, "stored coefficient is on its declared grid")
    if direction == "nearest":
        delta = abs(actual - exact)
        check(delta <= F(1, 2 * GRID), "nearest-grid distance")
        if delta == F(1, 2 * GRID):
            check(n.numerator % 2 == 0, "ties-to-even grid parity")
    else:
        check(0 <= actual - exact < F(1, GRID), "upward-grid distance")


def scalar(poly, x):
    # Powers and a dot product are independent of the source's Horner loop.
    return sum((coefficient * x**i for i, coefficient in enumerate(poly)), F(0))


def integrated(poly, left, right):
    return sum((coefficient * (right**(i+1) - left**(i+1)) / (i+1)
                for i, coefficient in enumerate(poly)), F(0))


def product_pair(h, r, z):
    # One full polynomial product checks both saved recurrence and residual.
    cr, cz = [F(0)] * 53, [F(0)] * 53
    for i, hi in enumerate(h):
        for j, (rj, zj) in enumerate(zip(r, z)):
            cr[i+j] += hi * rj
            cz[i+j] += hi * zj
    return cr, cz


def enclose(value, error, kappa):
    return [max(F(0), (value-error)*(1-kappa)), (value+error)/(1-kappa)]


def check_query(row, solution, field_error):
    x = F(row["x"])
    check(0 <= x <= 16 and F(row["c"]) == solution["c"], "query input identity")
    mean = sensitivity = mean_error = sensitivity_error = F(0)
    for step in solution["steps"]:
        left, right = step["left"], step["right"]
        lo, hi = max(F(0), left), min(x, right)
        if hi <= lo:
            continue
        width = right-left
        s0, s1 = (right-hi)/width, (right-lo)/width
        mean += width * integrated(step["r"], s0, s1)
        sensitivity += width * integrated(step["z"], s0, s1)
        mean_error += (hi-lo) * step["er"]
        sensitivity_error += (hi-lo) * step["ez"]
    selected = next(step for step in solution["steps"]
                    if step["left"] <= x <= step["right"])
    s = (selected["right"]-x)/(selected["right"]-selected["left"])
    dx, dxc = scalar(selected["r"], s), scalar(selected["z"], s)
    values = [mean, sensitivity, dx, dxc]
    errors = [mean_error, sensitivity_error, selected["er"], selected["ez"]]
    labels = ["mean", "derivative_c", "derivative_x", "derivative_xc"]
    kappa = 2*EPS*field_error*LENGTH/D
    intervals = []
    for label, value, error in zip(labels, values, errors):
        check(F(row[label]) == value, "saved query polynomial value " + label)
        check(F(row["numerical_" + label + "_error"]) == error,
              "saved query error integral " + label)
        box = enclose(value, error, kappa)
        check(rational_list(row["ideal_" + label + "_interval"]) == box,
              "saved query enclosure arithmetic " + label)
        intervals.append(box)
    rate = 1/(F(1, 5)+mean)
    rate_box = [1/(F(1, 5)+intervals[0][1]), 1/(F(1, 5)+intervals[0][0])]
    check(F(row["real_rate"]) == rate, "saved reciprocal rate")
    check(rational_list(row["ideal_rate_interval"]) == rate_box, "saved reciprocal interval")
    for name, value in [("float_mean", mean), ("float_derivative_c", sensitivity),
                        ("float_rate", rate)]:
        check(F(row[name]) == F(float(value)), "binary64 returned " + name)
    rounded = F(row["float_rate"])
    check(F(row["rate_return_rounding"]) == abs(rounded-rate), "return-rounding record")
    check(F(row["rate_total_return_error"]) ==
          max(abs(rounded-rate_box[0]), abs(rounded-rate_box[1])), "total returned error")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", required=True)
    parser.add_argument("--source-readback", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    began = time.monotonic()
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    archive_bytes = Path(args.archive).read_bytes()
    check(len(archive_bytes) == ZIP_BYTES, "complete ZIP byte length")
    check(sha(archive_bytes) == ZIP_SHA and gitblob(archive_bytes) == ZIP_BLOB,
          "complete ZIP SHA256 and Git blob")
    same_file(out/"STATIONARY_RATE_R8_V1.zip", archive_bytes)
    archive = zipfile.ZipFile(io.BytesIO(archive_bytes))
    infos = archive.infolist()
    check(len(infos) == 31 and len({row.filename for row in infos}) == 31,
          "31 distinct ZIP entries")
    check(sum(row.file_size for row in infos) <= 64*1024**2, "expanded ZIP budget")
    raw = {}
    member_rows = []
    for info in infos:
        relative = PurePosixPath(info.filename)
        check(not relative.is_absolute() and ".." not in relative.parts
              and "\\" not in info.filename and not info.is_dir(), "safe regular archive name")
        check((info.external_attr >> 16) & 0o170000 != 0o120000, "no archive symlink")
        data = archive.read(info)  # zipfile also verifies each CRC32.
        check(len(data) == info.file_size, "ZIP member length")
        raw[info.filename] = data
        member_rows.append(dict(path=info.filename, bytes=len(data), sha256=sha(data),
                                crc32=format(info.CRC, "08x")))
        same_file(out/"raw_members"/relative, data)
    manifest = json.loads(raw["RAW_ARTIFACT_MANIFEST.json"])
    check(len(manifest) == 30, "30 manifest members")
    check(set(manifest) == set(raw)-{"RAW_ARTIFACT_MANIFEST.json"}, "manifest exact coverage")
    for name, expected in manifest.items():
        check(expected == dict(bytes=len(raw[name]), sha256=sha(raw[name])),
              "manifest member identity: " + name)
    execution = json.loads(raw["EXECUTION_MANIFEST.json"])
    source_readback = json.loads(Path(args.source_readback).read_text())
    readback_by_path = {row["path"]: row for row in source_readback["files"]}
    check(len(readback_by_path) == len(execution["files"]) == 12, "12 source identities")
    sources = []
    for declared in execution["files"]:
        path = declared["path"]
        data = raw["SOURCE_SNAPSHOT/"+path]
        fetched = readback_by_path[path]
        check(data == fetched["content"].encode(), "source actual bytes: " + path)
        check(len(data) == declared["bytes"] == fetched["expected_bytes"], "source byte length")
        check(sha(data) == declared["sha256"] == fetched["expected_sha256"], "source SHA256")
        check(gitblob(data) == fetched["git_sha"], "source Git blob")
        sources.append(dict(path=path, bytes=len(data), sha256=sha(data),
                            git_blob=fetched["git_sha"], read_ref=fetched["source_commit"]))
    frozen_hashes = {row["path"]: row["sha256"] for row in execution["files"]}
    result = json.loads(raw["science/RESULTS.json"])
    summary = json.loads(raw["science/SUMMARY.json"])
    for key, value in summary.items():
        check(result.get(key) == value, "summary exact projection: "+key)
    check(result["accepted"] is True and result["status"] == "completed", "saved terminal result")
    check(len(result["checks"]) == 8 and all(value is True for value in result["checks"].values()),
          "eight saved qualification checks")
    check(result["source_sha256_before"] == result["source_sha256_after"] == frozen_hashes,
          "source before/after/snapshot consistency")
    check(result["manifest_sha256"] == sha(raw["EXECUTION_MANIFEST.json"]), "manifest hash")
    check(result["field_sha256"] == FIELD_SHA == sha(raw["INPUT_FIELD.json"]), "actual input FIELD")
    check(len(raw["INPUT_FIELD.json"]) == execution["field"]["bytes"] == 6858811, "FIELD bytes")
    input_field = json.loads(raw["INPUT_FIELD.json"])
    check(input_field["status"] == "accepted" and input_field["degree"] == 20, "saved FIELD shape")
    patches = input_field["patches"]
    check(len(patches) == 157, "saved FIELD patches")
    field_error = F(input_field["maximum_error"])
    check(field_error == max(F(p["error_terms"]["total"]) for p in patches), "saved FIELD maximum")
    expected_geometry = []
    previous = F(0)
    previous_node = None
    terminal = F(patches[-1]["right_node"]["value"])
    for patch in patches:
        left, right = F(patch["left"]), F(patch["right"])
        check(left == previous and 0 < right-left <= F(1, 4), "complete input FIELD coverage")
        check(patch["status"] == "accepted" and len(patch["q_coefficients"]) == 19, "patch shape")
        coefficients = [F(0)]*21
        coefficients[0] = F(patch["left_node"]["value"])
        coefficients[1] = F(patch["right_node"]["value"])-coefficients[0]
        if previous_node is not None:
            check(coefficients[0] == previous_node, "input FIELD node continuity")
        for i, q in enumerate(rational_list(patch["q_coefficients"])):
            coefficients[i+1] += q
            coefficients[i+2] -= q
        previous_node = F(patch["right_node"]["value"])
        check(sum(coefficients, F(0)) == previous_node, "input FIELD endpoint polynomial")
        expected_geometry.append((left, right, coefficients))
        previous = right
    check(previous == LENGTH, "input FIELD endpoint")
    counts = {key: 0 for key in KEYS}
    kinds = Counter()
    prepared = {"constant": [], "financial": []}
    errors = {}
    solutions = []
    active = None
    query_rows = []
    total_raw = 0
    expected_sequence = 0
    max_rerr = max_zerr = F(0)
    log = raw["science/STEP_EVENTS.jsonl.gz"]
    check(len(log) == result["journal"]["bytes"] and sha(log) == result["journal"]["sha256"],
          "actual full gzip journal identity")
    check(result["journal"]["closed"] is True, "saved journal closed")
    with gzip.GzipFile(fileobj=io.BytesIO(log), mode="rb") as stream:
        while True:
            line = stream.readline(8*1024**2+1)
            if not line:
                break
            total_raw += len(line)
            check(len(line) <= 8*1024**2 and total_raw <= 256*1024**2, "journal parse bounds")
            check(line.endswith(b"\n"), "complete JSONL record")
            event = json.loads(line)
            check(event["sequence"] == expected_sequence, "contiguous journal sequence")
            expected_sequence += 1
            kind, record = event["kind"], event["record"]
            kinds[kind] += 1
            if kind == "prepared_cell":
                label = record["label"]
                index = len(prepared[label])
                check(record["index"] == index and active is None, "prepared cell order")
                cell = record["record"]
                left, right = F(cell["left"]), F(cell["right"])
                h0 = rational_list(cell["centered_over_D"])
                check(len(h0) == 21, "prepared coefficient dimension")
                if label == "constant":
                    check(right == 16-F(index, 4) and left == right-F(1, 4)
                          and h0 == [F(0)]*21, "constant prepared field")
                else:
                    el, er, cp = expected_geometry[-1-index]
                    check((left, right) == (el, er), "prepared and original cell geometry")
                    # Exact saved polynomial basis identity; no ideal-field evaluation.
                    expected_h = [EPS/D * (-1)**k *
                        sum((cp[j]*math.comb(j,k) for j in range(k,21)), F(0))
                        for k in range(21)]
                    expected_h[0] -= EPS*terminal/D
                    check(h0 == expected_h, "saved prepared polynomial transform identity")
                prepared[label].append(dict(left=left, right=right, h=h0))
                counts["field_transform_terms"] += 231
            elif kind == "field_prepared":
                label = record["label"]
                check(record["cells"] == len(prepared[label]) == (64 if label == "constant" else 157),
                      "prepared total count")
                expected_error = F(0) if label == "constant" else field_error
                check(F(record["field_error"]) == expected_error, "prepared field error record")
                check(F(record["terminal"]) == (F(0) if label == "constant" else terminal),
                      "prepared centering terminal")
                errors[label] = expected_error
            elif kind == "solve_started":
                check(active is None and record["index"] == len(solutions), "solve sequence")
                c = F(record["c"])
                label = record["field"]
                check(F(-7,10) <= c <= F(-1,4), "saved c registered range")
                check(c+2*EPS*(1+errors[label]) < 0, "declared negative coefficient condition")
                check(F(record["exact_initial_r"]) == -1/c
                      and F(record["exact_initial_z"]) == 1/c**2, "exact tail initial values")
                counts["solves"] += 1
                check(record["start_counts"] == counts and record["status"] == "started",
                      "solve start counts")
                active = dict(index=len(solutions), c=c, label=label, steps=[],
                              start_counts=dict(counts), next_r=-1/c, next_z=1/c**2,
                              incoming_er=F(0), incoming_ez=F(0))
            elif kind == "step_completed":
                check(active is not None and record["run"] == active["index"], "step owner")
                index = len(active["steps"])
                check(record["step"] == index, "step sequence")
                saved = record["record"]
                field_cell = prepared[active["label"]][index]
                left, right = F(saved["left"]), F(saved["right"])
                check((left, right) == (field_cell["left"], field_cell["right"]), "step geometry")
                width = right-left
                r, z = rational_list(saved["r"]), rational_list(saved["z"])
                rr, rz = rational_list(saved["residual_r"]), rational_list(saved["residual_z"])
                check(len(r) == len(z) == 33 and len(rr) == len(rz) == 53, "step degree/full residual")
                check(r[0] == active["next_r"] and z[0] == active["next_z"], "step state continuity")
                er, ez = F(saved["incoming_r_error"]), F(saved["incoming_z_error"])
                check(er == active["incoming_er"] and ez == active["incoming_ez"], "error continuity")
                h = list(field_cell["h"])
                h[0] += active["c"]/D
                cr, cz = product_pair(h, r, z)
                for n in range(32):
                    rounded_grid(r[n+1], width*(cr[n]+(1/D if n == 0 else 0))/(n+1), "nearest")
                    rounded_grid(z[n+1], width*(cz[n]+r[n]/D)/(n+1), "nearest")
                for n in range(53):
                    dr = (n+1)*r[n+1] if n < 32 else F(0)
                    dz = (n+1)*z[n+1] if n < 32 else F(0)
                    check(rr[n] == dr-width*(cr[n]+(1/D if n == 0 else 0)), "saved R residual identity")
                    check(rz[n] == dz-width*(cz[n]+(r[n]/D if n <= 32 else 0)),
                          "saved Z residual identity")
                rho_r, rho_z = sum(map(abs,rr),F(0)), sum(map(abs,rz),F(0))
                check(F(saved["residual_r_l1"]) == rho_r and F(saved["residual_z_l1"]) == rho_z,
                      "saved residual L1 sums")
                er_next, ez_next = F(saved["r_error"]), F(saved["z_error"])
                rounded_grid(er_next, er+rho_r, "up")
                rounded_grid(ez_next, ez+width*er_next/D+rho_z, "up")
                max_rerr, max_zerr = max(max_rerr,er_next), max(max_zerr,ez_next)
                active["steps"].append(dict(left=left,right=right,r=r,z=z,er=er_next,ez=ez_next))
                active.update(next_r=sum(r,F(0)), next_z=sum(z,F(0)),
                              incoming_er=er_next, incoming_ez=ez_next)
                if active["label"] == "constant":
                    check(r == [F(2)]+[F(0)]*32 and z == [F(4)]+[F(0)]*32
                          and rr == rz == [F(0)]*53 and er_next == ez_next == 0,
                          "complete constant polynomial baseline")
                for key, amount in [("steps",1),("coefficient_rounds",64),
                                    ("recurrence_products",924),("residual_products",1386)]:
                    counts[key] += amount
                check(record["counts"] == counts, "per-step original operation counts")
            elif kind == "solve_completed":
                check(active is not None and record["index"] == active["index"], "completed solve identity")
                check(record["status"] == "constructed" and record["start_counts"] == active["start_counts"]
                      and record["end_counts"] == counts, "solve completion counts")
                check(F(record["c"]) == active["c"] and record["field"] == active["label"], "solve fields")
                check(record["completed_steps"] == len(active["steps"]) ==
                      len(prepared[active["label"]]), "complete saved solution steps")
                check(record == result["budget"]["runs"][active["index"]], "run summary exact log identity")
                solutions.append(active)
                active = None
            elif kind == "query":
                check(active is None and 0 <= record["run"] < len(solutions), "query completed solution")
                solution = solutions[record["run"]]
                check_query(record["result"], solution, errors[solution["label"]])
                counts["queries"] += 1
                check(record["counts"] == counts, "query counts")
                query_rows.append(record["result"])
            else:
                raise AssertionError("unexpected journal event: "+kind)
    check(active is None, "no incomplete solve")
    expected_kinds = dict(prepared_cell=221,field_prepared=2,solve_started=7,
                          step_completed=1006,solve_completed=7,query=10)
    check(dict(kinds) == expected_kinds and expected_sequence == result["journal"]["events"] == 1253,
          "complete journal event census")
    check(counts == result["budget"]["counts"], "all counts recomputed from saved event sequence")
    check(counts["solves"] == result["normal_solve_attempts"] == 7
          and counts["queries"] == result["normal_query_attempts"] == 10, "normal attempt totals")
    check(result["budget"]["limits"] == execution["core_operation_limits"], "frozen operation caps")
    check(all(counts[key] <= result["budget"]["limits"][key] for key in KEYS), "counts within caps")
    check(result["budget"]["rejections"] == [] and len(result["root_iterations"]) == 5,
          "no budget rejection and five recorded root queries")
    expected_queries = result["constant_queries"] + [
        row["query"] for row in result["root_iterations"]] + [result["f32_field"]["query"]]
    check(query_rows == expected_queries, "every query has its exact summary destination")
    check(len(result["invalid_inputs"]) == 12 and all(
        row["rejected"] is True and row["counts_unchanged"] is True
        and row["before_counts"] == row["after_counts"] for row in result["invalid_inputs"]),
        "12 saved invalid-admission records")
    binaries = []
    for label, fmt, expected_c, length in [
        ("f64_field","<d",F(-1944656781398585,4503599627370496),8),
        ("f32_field","<f",F(-7244411,16777216),4)]:
        row = result[label]
        data = raw["science/"+row["file"]]
        check(len(data) == length and data.hex() == row["bytes_hex"] and sha(data) == row["sha256"],
              "actual written binary identity "+label)
        c = F(struct.unpack(fmt,data)[0])
        check(c == F(row["c"]) == expected_c, "actual written binary rational "+label)
        carrier = struct.unpack(fmt,data)[0].hex()
        check(carrier == row.get("binary64_hex",row.get("binary64_carrier_hex")),
              "binary carrier exact hex")
        binaries.append(dict(field=label, bytes=len(data), bytes_hex=data.hex(),
                             sha256=sha(data), c=str(c)))
    check(F(result["f64_field"]["c"]) == F(query_rows[-2]["c"]), "F64 is final recorded root input")
    check(result["f64_field"]["repeated_solve"] is False, "F64 no repeated solve record")
    check(result["f32_field"]["qualified"] is True and F(result["f32_field"]["c"]) == F(query_rows[-1]["c"]),
          "F32 separate saved exact-input query")
    ready = json.loads(raw["WORKER_READY.json"])
    terminal_record = json.loads(raw["WORKER_TERMINAL.json"])
    started = json.loads(raw["SCIENCE_STARTED.json"])
    handshake = json.loads(raw["RESOURCE_HANDSHAKE.json"])
    wrapper = json.loads(raw["WRAPPER_STATUS.json"])
    owned = json.loads(raw["OWNED_REQUEST.json"])
    inspection = json.loads(raw["INSPECTION.json"])
    request = execution["request_id"]
    check(all(row["request_id"] == request for row in [
        ready,terminal_record,started,handshake,wrapper,owned,inspection]), "request identity chain")
    check(result["execution_id"] == request and result["source_commit"] == execution["science_commit"],
          "scientific execution source identity")
    check(handshake["worker"] == ready and ready["identity"] == terminal_record["identity"] == started["identity"],
          "same saved worker identity")
    check(handshake["parent"]["identity"] == owned["parent"]
          and ready["parent_pid"] == owned["parent"]["pid"], "same saved parent identity")
    check(ready["manifest_sha256"] == handshake["manifest_sha256"] ==
          wrapper["manifest_sha256"] == sha(raw["EXECUTION_MANIFEST.json"]), "resource manifest identity")
    check(result["resource_handshake_sha256"] == sha(raw["RESOURCE_HANDSHAKE.json"]), "resource handshake bytes")
    check(ready["verified_source_count"] == 12 and inspection["source_sha256"] == frozen_hashes,
          "preflight source snapshot identity")
    resource_contract = execution["resource"]
    worker_limit, parent_limit = resource_contract["worker_as_bytes"], resource_contract["parent_as_bytes"]
    check(worker_limit+parent_limit == handshake["total_address_limit_bytes"] == 1024**3,
          "combined address-space budget")
    for saved in [ready,terminal_record]:
        check(saved["rlimit_as"] == [worker_limit]*2, "worker fixed AS limit")
        check(saved["rlimit_cpu"] == resource_contract["worker_cpu_soft_hard_seconds"], "worker CPU limits")
        check(saved["rlimit_fsize"] == [resource_contract["single_file_bytes"]]*2, "worker file limit")
        check(saved["thread_affinities"] and all(
            mask == [handshake["logical_cpu"]] for mask in saved["thread_affinities"].values()),
            "worker threads pinned to recorded one CPU")
    parent = handshake["parent"]
    check(parent["rlimit_as"] == wrapper["parent_terminal_rlimit_as"] == [parent_limit]*2,
          "parent fixed AS limit")
    check(parent["thread_affinities"] and all(mask == [handshake["logical_cpu"]]
          for mask in parent["thread_affinities"].values()), "parent thread affinity")
    cpu_base = math.ceil(parent["memory"]["user_cpu_seconds"]+parent["memory"]["system_cpu_seconds"])
    check(parent["rlimit_cpu"] == [cpu_base+x for x in resource_contract["parent_additional_cpu_soft_hard_seconds"]],
          "parent additive CPU limit")
    check(terminal_record["exit_code"] == wrapper["worker_returncode"] == 0
          and terminal_record["failures"] == [] and terminal_record["source_identity_after"] is True,
          "saved clean worker terminal")
    check(wrapper["science_gate_writes"] == 1 and wrapper["science_accepted"] is True
          and wrapper["owned_worker_reaped"] is True and wrapper["scientific_resubmissions"] == 0
          and wrapper["timed_out"] is False, "wrapper terminal and one science gate")
    check(wrapper["allocation_release_claimed"] is False, "archive makes no provider release claim")
    check(result["budget"]["elapsed_seconds"] <= result["scientific_seconds_through_final_checks"]
          <= result["worker_observed_seconds"] <= wrapper["elapsed_before_archive_seconds"],
          "saved elapsed ordering")
    check(result["scientific_seconds_through_final_checks"] <= 180
          and wrapper["elapsed_before_archive_seconds"] <= 240, "saved elapsed budgets")
    check(terminal_record["memory"]["VmPeak_bytes"] < worker_limit
          and wrapper["parent_terminal_memory"]["VmPeak_bytes"] < parent_limit, "saved memory peaks within caps")
    check(raw["SCIENCE_STDERR.txt"] == b"", "empty saved scientific stderr")
    stdout = json.loads(raw["SCIENCE_STDOUT.txt"])
    check(stdout["accepted"] is True and stdout["checks"] == result["checks"]
          and stdout["normal_solve_attempts"] == 7 and stdout["normal_query_attempts"] == 10,
          "saved stdout exact terminal projection")
    check(all(result[key] == 0 for key in [
        "new_raw_HX_evaluations","new_field_jet_calls","new_stochastic_paths",
        "new_lp_solves","original_unknown_request_resubmissions"]), "saved no-new-HX/LP/path/resubmission counters")
    report = dict(
        schema="hepta.r8.raw-readonly-recheck.v1",
        status="passed_saved_byte_structure_and_algebra_checks",
        source_cutoff="93e72da7fca659448a74cb963feb500c9e3229e5",
        original_artifact_commit="197852604896e6f8cda258b6ba81b0c17035573b",
        archive=dict(bytes=len(archive_bytes),sha256=ZIP_SHA,git_blob=ZIP_BLOB,
                     zip_entries=31,manifest_members=30,all_crc32_valid=True,
                     uncompressed_member_bytes=sum(len(v) for v in raw.values())),
        members=member_rows,
        sources=sources,
        input_field=dict(bytes=len(raw["INPUT_FIELD.json"]),sha256=FIELD_SHA,
                         patches=157,saved_degree=20,saved_maximum_error=str(field_error),
                         ideal_FIELD_regenerated=False),
        journal=dict(bytes=len(log),sha256=sha(log),decompressed_bytes=total_raw,
                     events=expected_sequence,kinds=dict(kinds),counts=counts,
                     saved_step_records_checked=1006,saved_residual_coefficients_per_step=106,
                     exact_residual_coefficients_checked=1006*106,
                     saved_rounded_coefficients_checked=1006*64,
                     polynomial_products_checked_from_saved_coefficients=1006*1386,
                     all_prepared_transforms_match_saved_input=True,
                     all_state_and_error_continuities_match=True,
                     all_saved_query_arithmetic_matches=True,
                     maximum_saved_r_error=str(max_rerr),maximum_saved_z_error=str(max_zerr)),
        written_fields=binaries,
        saved_result=dict(accepted=result["accepted"],checks=result["checks"],
                          root_queries=5,normal_solves=7,normal_queries=10,
                          provider=result["provider"],
                          scientific_seconds=result["scientific_seconds_through_final_checks"],
                          worker_seconds=result["worker_observed_seconds"],
                          wrapper_seconds_before_archive=wrapper["elapsed_before_archive_seconds"]),
        resource_records=dict(parent_as_bytes=parent_limit,worker_as_bytes=worker_limit,
                              shared_logical_cpu_count=1,worker_exit_code=0,
                              worker_reaped=True,gate_writes=1,
                              allocation_release_claimed=False),
        reviewer=dict(standard_library_only=True,upstream_code_imported=False,
                      solve_calls=0,prepare_calls=0,qualify_calls=0,new_provider_jobs=0,
                      scientific_experiments=0,arithmetic_assertions=ASSERTIONS,
                      elapsed_seconds=time.monotonic()-began),
        limitations=[
            "Saved coefficients, finite algebraic identities and supplied source hashes are checked.",
            "This is not an independent ODE, ideal HX function, contraction or global analytic proof.",
            "No fresh solve, scientific qualification or provider execution was performed.",
            "Provider allocation release and the original unknown request's live state are not established by this ZIP.",
            "OS resource values and execution identity are consistency-checked saved records, not independently sampled telemetry."
        ])
    same_file(out/"R8_RAW_READONLY_RECHECK.json",
              (json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False)+"\n").encode())
    print(json.dumps({key:report[key] for key in [
        "status","archive","journal","written_fields","saved_result","resource_records","reviewer"]},
        indent=2,ensure_ascii=False,allow_nan=False))


if __name__ == "__main__":
    main()
