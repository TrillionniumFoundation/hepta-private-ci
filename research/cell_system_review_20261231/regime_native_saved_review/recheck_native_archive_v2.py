"""Read-only reconstruction of the original finite RQ16/RQ30 evidence.

Only the Python standard library is used. This does not import the model,
compiler, reference implementation, NumPy, native image, or provider client.
The exact-rational recurrence is a reference calculation on saved observations;
it creates no new scientific samples and is not a fresh native execution.
"""
import argparse
import ast
from fractions import Fraction as F
import hashlib
import io
import json
import math
from pathlib import Path, PurePosixPath
import struct
import sys
import time
import zipfile

ARCHIVE_SHA = "27840da4ffa4ad624433a55308ed9085e7aa2241fe647541d97a737a1bc21120"
ARCHIVE_BYTES = 1222262
COMMIT = "0dd9807fb9c952073545444ebdaa62d13532c4fd"
RUN = "evidence/regime-native-run01/"
SOURCE = "tools/hcsn/regime_belief_native_20261231/"
PUBLIC = "research/hcsn_rsi_continuation_20261231/regime_native/"
Q, D = 1 << 30, 1 << 16
CHECKS = []


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def check(name, condition):
    CHECKS.append({"check": name, "passed": bool(condition)})
    if not condition:
        raise AssertionError(name)


def unpack(raw):
    k, cursor = struct.unpack_from("<II", raw, 4)
    values = struct.unpack_from("<" + "I" * (2 * k), raw, 12)
    return k, cursor, list(zip(values[::2], values[1::2]))


def pack(pairs, cursor):
    return b"RQ30" + struct.pack("<II", len(pairs), cursor) + b"".join(
        struct.pack("<II", *pair) for pair in pairs)


def reference(config, state, observation):
    """Compute the published integer operation order with unbounded integers."""
    if len(config) < 12 or len(state) < 12 or observation not in (0, 1):
        return 10, state
    k, rho = struct.unpack_from("<II", config, 4)
    sk, cursor = struct.unpack_from("<II", state, 4)
    if (config[:4] != b"RQ16" or state[:4] != b"RQ30" or k != sk
            or not 1 <= k <= 64 or len(config) != 12 + 8 * k
            or len(state) != 12 + 8 * k):
        return 10, state
    if cursor == 2**32 - 1:
        return 13, state
    parameters = unpack(config)[2]
    pairs = unpack(state)[2]
    if (rho >= D or any(not 0 < p < D or h > D // 2 for p, h in parameters)
            or any(a > Q or b > Q for a, b in pairs)
            or sum(a + b for a, b in pairs) > Q):
        return 11, state
    totals = [sum(pair[j] for pair in pairs) for j in range(2)]
    masses = []
    for pair, (p, hazard) in zip(pairs, parameters):
        reset = [((D - rho) * k * x + rho * totals[j]) // (D * k)
                 if cursor else x for j, x in enumerate(pair)]
        predicted = [((D - hazard) * reset[j] + hazard * reset[1 - j]) // D
                     if cursor else reset[j] for j in range(2)]
        likelihood = (p, D - p) if observation else (D - p, p)
        masses.append(tuple(predicted[j] * likelihood[j] // D for j in range(2)))
    evidence = sum(sum(pair) for pair in masses)
    if not evidence:
        return 12, state
    return 0, pack([tuple(x * Q // evidence for x in pair) for pair in masses], cursor + 1)


def read_arrays(raw, label):
    """Parse bounded non-object NPY members without evaluating archive code."""
    expected = {"prior": (12, 2), "transition": (12, 2, 2),
                "emission": (12, 2, 2), "readout": (2, 24),
                "regime_prior": (12,), "reset": (1,)}
    arrays = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        check(label + "/npz-members", len(z.namelist()) == 7
              and set(z.namelist()) == {n + ".npy" for n in expected} | {"metadata.npy"}
              and z.testzip() is None)
        for filename in z.namelist():
            blob = z.read(filename)
            check(label + "/" + filename + "/version", blob[:8] == b"\x93NUMPY\x01\x00")
            length = struct.unpack_from("<H", blob, 8)[0]
            header = ast.literal_eval(blob[10:10 + length].decode("ascii"))
            body = blob[10 + length:]
            name = filename[:-4]
            check(label + "/" + name + "/header", set(header) == {"descr", "shape", "fortran_order"}
                  and header["fortran_order"] is False)
            if name == "metadata":
                check(label + "/metadata/shape", header["descr"] == "|u1"
                      and header["shape"] == (len(body),))
                metadata = json.loads(body)
            else:
                check(label + "/" + name + "/shape", header["descr"] == "<f4"
                      and header["shape"] == expected[name]
                      and len(body) == 4 * math.prod(expected[name]))
                values = struct.unpack("<" + "f" * (len(body) // 4), body)
                check(label + "/" + name + "/finite", all(math.isfinite(x) for x in values))
                arrays[name] = (header, body, [F(x) for x in values])
    h = hashlib.sha256(b"hepta.regime-belief-weights.v1")
    flat = b""
    for name in expected:
        header, body, _ = arrays[name]
        h.update(name.encode() + str((header["shape"], header["descr"])).encode() + body)
        flat += body
    check(label + "/model-identity", set(metadata) == {"schema", "identity", "parent"}
          and metadata["schema"] == "hepta.regime-belief-weights.v1"
          and h.hexdigest() == metadata["identity"])
    check(label + "/complete-181-f32", len(flat) == 724)
    bank = b"".join(arrays[n][1] for n in ("prior", "transition", "emission", "readout"))
    check(label + "/original-bank", len(bank) == 672 and sha(bank)
          == "c323c8496a2c167d5f6cc291f3aa05520185323600b2a9c0608134d306a8c62a")
    check(label + "/unit-priors", arrays["prior"][2] == [F(1)] * 24
          and arrays["regime_prior"][2] == [F(1)] * 12)
    rho = arrays["reset"][2][0] * D
    params = [(arrays["emission"][2][4 * k + 2] * D,
               arrays["transition"][2][4 * k + 2] * D) for k in range(12)]
    check(label + "/exact-q16", rho.denominator == 1 and 0 <= rho < D
          and all(p.denominator == h.denominator == 1 and 0 < p < D and 0 <= h <= D // 2
                  for p, h in params))
    config = b"RQ16" + struct.pack("<II", 12, int(rho)) + b"".join(
        struct.pack("<II", int(p), int(h)) for p, h in params)
    return arrays, metadata, config


def ideal_step(old, arrays, observation, cursor):
    """Exact ideal reset/transition/emission using every stored F32 parameter."""
    k = len(old)
    prior = arrays["regime_prior"][2]
    rho = arrays["reset"][2][0]
    sums = [sum(pair[j] for pair in old) for j in range(2)]
    mass = []
    for i, pair in enumerate(old):
        reset = [(1 - rho) * pair[j] + rho * prior[i] / sum(prior) * sums[j]
                 if cursor else pair[j] for j in range(2)]
        prediction = [sum(arrays["transition"][2][4 * i + 2 * j + l] * reset[l]
                          for l in range(2)) if cursor else reset[j] for j in range(2)]
        mass.append(tuple(prediction[j] * arrays["emission"][2][4 * i + 2 * observation + j]
                          for j in range(2)))
    total = sum(sum(pair) for pair in mass)
    return [tuple(x / total for x in pair) for pair in mass]


def receipt_checks(receipt, config, after, status, image, label):
    check(label + "/return", receipt["status"] == "returned"
          and receipt["termination_confirmed"] is True and receipt["values"] == [status]
          and receipt["artifact"]["sha256"] == image)
    check(label + "/buffer-count", len(receipt["buffers"]) == 2)
    for i, (kind, raw) in enumerate((("readbuf", config), ("mutbuf", after))):
        b = receipt["buffers"][i]
        check(label + f"/buffer-{i}", b["argument"] == i and b["kind"] == kind
              and b["byte_length"] == len(raw) and b["sha256"] == sha(raw)
              and b["artifact"]["sha256"] == sha(raw))


def audit(args):
    original = args.archive.read_bytes()
    check("original-archive", len(original) == ARCHIVE_BYTES and sha(original) == ARCHIVE_SHA)
    with zipfile.ZipFile(io.BytesIO(original)) as z:
        names = z.namelist()
        check("unique-safe-members", len(names) == len(set(names)) == 330
              and all(not PurePosixPath(n).is_absolute() and ".." not in PurePosixPath(n).parts for n in names))
        check("archive-crc", z.testzip() is None)
        data = {n: z.read(n) for n in names}
    manifest = json.loads(data["MANIFEST.json"])
    check("manifest-complete", set(manifest) == set(data) - {"MANIFEST.json"} and len(manifest) == 329)
    for name, item in manifest.items():
        check("member/" + name, len(data[name]) == item["bytes"] and sha(data[name]) == item["sha256"])
        if "/artifacts/" in name:
            check("content-address/" + name, sha(data[name]) == PurePosixPath(name).name)
    saved = lambda name: json.loads(data[RUN + name])
    protocol, result, runtime = (saved(n) for n in ("PROTOCOL.json", "RESULT.json", "RUNTIME.json"))
    check("original-protocol-pin", sha(data[RUN + "PROTOCOL.json"])
          == "150aa76b2061e6268341e1047a5eb16c1c8d26d05da8e4f113d1c735d0859cb9")
    check("original-result-pin", sha(data[RUN + "RESULT.json"])
          == "9c47e94f209bb45188a8bebbcfe9c39b13b6d14e5637b017811a2456e96b6690")
    pins = json.loads(args.pins.read_bytes())
    check("public-source-commit", pins["commit"] == COMMIT and len(pins["files"]) == 12)
    public_before = {}
    for pin in pins["files"]:
        name = pin["path"]
        raw = (args.public_root / name).read_bytes()
        public_before[name] = sha(raw)
        check("git-blob/" + name, hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
              == pin["git_blob_sha"])
        if name.startswith(SOURCE):
            check("published-source/" + name, raw == data[name])
        elif not name.endswith(("PUBLIC_PROTOCOL.json", "PUBLIC_RESULT.json")):
            check("published-evidence/" + name, raw == data[RUN + PurePosixPath(name).name])
    pp = json.loads((args.public_root / PUBLIC / "PUBLIC_PROTOCOL.json").read_bytes())
    pr = json.loads((args.public_root / PUBLIC / "PUBLIC_RESULT.json").read_bytes())
    check("projection-protocol-hash", pp.pop("public_projection")["original_protocol_sha256"]
          == sha(data[RUN + "PROTOCOL.json"]))
    origp = dict(protocol)
    origp.pop("source_only_compiler_root")
    check("public-protocol-projection", pp == origp)
    check("projection-result-hash", pr.pop("public_projection")["original_result_sha256"]
          == sha(data[RUN + "RESULT.json"]))
    origr = json.loads(data[RUN + "RESULT.json"])
    origr["cold_native_continuation"].pop("native_receipt")
    check("public-result-projection", pr == origr)
    for name, digest in result["sources"].items():
        check("source-pin/" + name, sha(data[SOURCE + name]) == digest)
    check("runtime-id", sha(canonical(runtime["record"])) == runtime["runtime_id"] == result["runtime_id"])
    record = runtime["record"]
    for group, directory in (("adapters", SOURCE), ("transport", "tools/hcsn/numeric_belief_native_20261231/")):
        for name, digest in record[group].items():
            check("runtime-source/" + name, sha(data[directory + name]) == digest)
    check("floating-runtime", sha(data["tools/hcsn/regime_belief_20261231/model.py"]
          + data["tools/hcsn/numeric_belief_20261231/model.py"]) == record["floating_runtime"])
    image = result["native_image"]["sha256"]
    for location in (RUN + "native_main/", RUN + "native_cold/", "native_service_records/main/", "native_service_records/cold/"):
        check("image/" + location, len(data[location + "regime_q30_step.so"]) == 26296
              and sha(data[location + "regime_q30_step.so"]) == image)
        check("image-source/" + location, data[location + "regime_q30_step.hepta"] == data[SOURCE + "regime_q30.hepta"])
    payload_doc = saved("NATIVE_BUFFER_PAYLOADS.json")
    payloads = {key: bytes.fromhex(value) for key, value in payload_doc["payloads"].items()}
    for digest, raw in payloads.items():
        check("payload/" + digest, sha(raw) == digest)
    check("payload-ledger-count", payload_doc["owned_call_count"] == 106
          and payload_doc["unique_payloads"] == len(payloads)
          and payload_doc["verified_buffer_references"] == 212)
    for case in protocol["raw_cases"]:
        for name in ("config_hex", "state_hex"):
            raw = bytes.fromhex(case[name])
            payloads[sha(raw)] = raw
    genesis = pack([(Q // 24, Q // 24)] * 12, 0)
    payloads[sha(genesis)] = genesis
    traces = saved("TRACES.json")
    # The qualifier consumes control first. JSON sort_keys changes object order.
    model_order = ("zero_reset_control.npz", "regime_rho_1_128.npz")
    check("complete-model-set", set(traces) == set(model_order))
    models = {}
    exact_errors, exact_l1, deficits = [], [], []
    model_observations = []
    for name in model_order:
        rows = traces[name]
        raw = data[RUN + name]
        check("frozen-weights/" + name, sha(raw) == protocol["frozen_weights"][name]
              and raw == data["evidence/regime-frozen-recovered/" + name])
        arrays, metadata, config = read_arrays(raw, name)
        payloads[sha(config)] = config
        models[name] = (metadata, config)
        check(name + "/row-count", len(rows) == len(protocol["observations"]) == 32)
        ideal, before = [(F(1, 24), F(1, 24))] * 12, genesis
        for index, (row, obs) in enumerate(zip(rows, protocol["observations"])):
            label = name + f"/step-{index + 1}"
            after = bytes.fromhex(row["state_hex"])
            k, cursor, pairs = unpack(after)
            ideal = ideal_step(ideal, arrays, (obs + 1) // 2, index)
            errors = [abs(F(x, Q) - y) for pair, target in zip(pairs, ideal) for x, y in zip(pair, target)]
            maximum, l1 = max(errors), sum(errors)
            exact_errors.append(maximum)
            exact_l1.append(l1)
            deficit = Q - sum(sum(pair) for pair in pairs)
            deficits.append(deficit)
            outputs = [F(sum(pair[j] for pair in pairs), Q) for j in range(2)]
            ideal_outputs = [sum(pair[j] for pair in ideal) for j in range(2)]
            check(label + "/identity", k == 12 and cursor == row["cursor"] == index + 1 and row["observation"] == obs)
            check(label + "/integer-output", reference(config, before, (obs + 1) // 2) == (0, after))
            check(label + "/normalization", 0 <= deficit <= 23 and row["mass_deficit_units"] == deficit)
            check(label + "/exact-error-gate", maximum <= F(1, 500000))
            check(label + "/reported-output", [float(x) for x in outputs] == row["outputs"])
            check(label + "/reported-error", abs(float(maximum) - row["max_f64_abs_error"]) <= 1e-12
                  and abs(float(l1) - row["f64_l1_error"]) <= 1e-12)
            check(label + "/ideal-versus-saved-f64", all(abs(float(x) - y) <= 1e-12
                  for x, y in zip(ideal_outputs, row["f64_outputs"])))
            check(label + "/decision-sign", (outputs[0] > outputs[1]) == (ideal_outputs[0] > ideal_outputs[1])
                  and row["sign_equal"] is True)
            model_observations.append((config, before, (obs + 1) // 2, after))
            before = after
        checkpoint = saved(name + ".state.json")
        check(name + "/checkpoint", set(checkpoint) == {"schema", "model_id", "config_id", "runtime_id", "payload_hex", "payload_sha256"}
              and checkpoint["schema"] == "hepta.regime-belief-q30-bound-state.v1"
              and checkpoint["model_id"] == metadata["identity"] and checkpoint["config_id"] == sha(config)
              and checkpoint["runtime_id"] == runtime["runtime_id"]
              and checkpoint["payload_hex"] == before.hex() and checkpoint["payload_sha256"] == sha(before))
    calls = saved("NATIVE_CALLS.json")
    check("main-call-count", len(calls) == 105 == 41 + len(model_observations))
    expected_raw = []
    rejected = 0
    for index, call in enumerate(calls):
        label = f"main-call-{index + 1}"
        config, before, after = (payloads[call[key]["sha256"]] for key in ("config", "before", "after"))
        check(label + "/buffer-lengths", all(call[key]["bytes"] == len(raw)
              for key, raw in (("config", config), ("before", before), ("after", after))))
        status, expected = reference(config, before, call["observation"])
        check(label + "/exact-reference", call["status"] == status and after == expected)
        receipt_checks(call["native_receipt"], config, after, status, image, label)
        if index < 41:
            case = protocol["raw_cases"][index]
            check(label + "/frozen-case", (config.hex(), before.hex(), call["observation"], call["request_key"])
                  == (case["config_hex"], case["state_hex"], case["observed"], case["label"]))
            expected_raw.append(dict(label=case["label"], status=status, byte_equal=True,
                                     before_sha256=sha(before), after_sha256=sha(after)))
            if status:
                rejected += 1
                check(label + "/reject-unchanged", before == after)
        else:
            check(label + "/trace-link", (config, before, call["observation"], after) == model_observations[index - 41])
    check("raw-complete-summary", expected_raw == saved("RAW_RESULTS.json") and rejected == 17)
    cold = saved("COLD_RESULT.json")
    config = models["regime_rho_1_128.npz"][1]
    before, after = (payloads[cold[key]] for key in ("before_state_sha256", "after_state_sha256"))
    check("cold-checkpoint", sha(data[RUN + "cold.final.state.json"]) == cold["checkpoint_sha256"]
          and before.hex() == traces["regime_rho_1_128.npz"][-1]["state_hex"])
    check("cold-exact-reference", reference(config, before, 1) == (0, after)
          and cold == result["cold_native_continuation"] and cold["owned_native_calls"] == 1)
    receipt_checks(cold["native_receipt"], config, after, 0, image, "cold-call")
    check("cold-final-state", saved("cold.final.state.json")["payload_hex"] == after.hex())
    admission_observations = 0
    cost_scope = {}
    for owner in ("main", "cold"):
        prefix = "native_" + owner + "/"
        closed, ledger, measures, evaluation = (saved(prefix + n) for n in
            ("closed.json", "full_cost_ledger.json", "measurements.json", "evaluation_receipt.json"))
        check(owner + "/saved-owner-closed", closed["closed"] is True and closed["active"] == closed["blocked"] == [])
        total_wall = 0
        for arm in ("baseline", "candidate"):
            run = measures["native_runs"][arm]["normal"]
            report = run["report"]
            check(owner + "/" + arm + "/native-admission", run["returncode"] == 0 and run["termination_confirmed"]
                  and report["complete"] and report["completed_cases"] == report["planned_cases"] == report["measured_calls"] == 3
                  and report["artifact_sha256"] == image and len(report["observations"]) == 3)
            total_wall += int(run["wall_ns"])
            admission_observations += report["measured_calls"]
        check(owner + "/cost-scope", int(ledger["native_child_wall_ns"]) == total_wall
              and ledger["external_costs_complete"] is False and ledger["full_search_cost_complete"] is False
              and ledger["net_optimization_benefit_proved"] is False and evaluation["net_optimization_benefit_proved"] is False
              and evaluation["adopted"] is False)
        cost_scope[owner] = {"native_child_wall_ns": total_wall,
                             "evaluation_wall_ns_through_report": int(ledger["evaluation_wall_ns_through_report"]),
                             "external_costs_complete": False}
    check("original-result-claims", result["status"] == "passed" and result["owned_native_calls"] == 106
          and result["main_owned_native_calls"] == 105 and result["cold_owned_native_calls"] == 1
          and result["raw_kernel_cases"] == 41 and result["rejection_cases"] == 17
          and result["max_mass_deficit_units"] == max(deficits) == 15
          and result["production_adoption"] is False and result["scientific_task_samples"] == 0
          and result["previous_native_calls_inherited"] == 0)
    check("inputs-unchanged", args.archive.read_bytes() == original
          and all(sha((args.public_root / p).read_bytes()) == digest for p, digest in public_before.items()))
    return {"archive_sha256": ARCHIVE_SHA, "archive_bytes": ARCHIVE_BYTES, "source_commit": COMMIT,
            "archive_members": 330, "manifest_members_verified": 329,
            "saved_owned_native_calls_reviewed": 106, "saved_admission_workload_observations": admission_observations,
            "raw_cases": 41, "rejections_unchanged": rejected, "exact_reference_steps": 64,
            "exact_ideal_max_component_error": str(max(exact_errors)),
            "exact_ideal_max_component_error_float": float(max(exact_errors)),
            "exact_ideal_max_l1_error_float": float(max(exact_l1)), "max_mass_deficit_units": max(deficits),
            "cost_scope": cost_scope, "new_provider_calls": 0, "new_native_calls": 0,
            "new_scientific_samples": 0, "production_adoption": False,
            "scope": "finite saved-byte audit and independent exact-rational reference; no compiler refinement or all-history error proof"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--public-root", required=True, type=Path)
    parser.add_argument("--pins", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    start = time.monotonic()
    result = {"schema": "hepta.regime-native-saved-archive-review.v2", "checker_sha256": sha(Path(__file__).read_bytes())}
    exit_code = 0
    try:
        result.update(audit(args))
        result["status"] = "passed"
    except Exception as error:
        result.update(status="failed", failure_type=type(error).__name__, failure=str(error))
        exit_code = 1
    result.update(check_count=len(CHECKS), passed_checks=sum(c["passed"] for c in CHECKS),
                  elapsed_seconds_before_output=time.monotonic() - start, checks=CHECKS)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "checks"}, sort_keys=True))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
