"""Read saved R1 endpoints only; never import actors, filters or generators."""
import sys
sys.dont_write_bytecode = True

import argparse
import ast
from decimal import Decimal, localcontext
from fractions import Fraction
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import resource
import signal
import struct
import time
import zipfile

R1_SHA = "119ec91fd7e8a3a50dc43cece1c38540b344933fc785f61ef9ca04eb5d7ffad5"
PANEL_SHA = "d3fae97045993bf4b274ae2d5de81f954fd51cc78360ac10668b1f41d8c340c2"
PANEL_PROTOCOL_SHA = "c1fbf7dbf8530662aac9c026da5eda2682c0b582459d7a5d072af32e61385c3e"
PANEL_RECORDS_SHA = "d1da4413cd00650c885afb776e0920cee9c7e8fc1f22b74fef1f0b62aaf76ac9"
PANEL_INPUT_SHA = "da8aa4b6c864b5260bcc7d288b78c890cc5504779913729e4fefbdf5aac10617"
WEIGHT_SHA = "e4ec15b17cbf6d7bcb3faf75b98c696e8ce8c916ed06bd8762e12d278f21c4fd"
MODEL_ID = "ee218ed3b6e446a3fbe01cb81e78d32b629785e012e0adfe596476fa07055630"
RUNTIME_ID = "f1b54ab0345706c54a24475c4f2d20455d913887754a55edbe886bb1fe174768"
PREFIX = "tools/hcsn/pred_old_panel_diagnostic_20261231/"
SOURCES = {
    "tools/hcsn/numeric_belief_20261231/model.py":
        "e13a6d1c8fb72e215a20316be9d20d89736a461086083794975e61a9c026b2ee",
    "tools/hcsn/regime_belief_20261231/model.py":
        "30bf7c70e9359cf3e80db14c010d9e7097d84204bd6f118ad3a468df4ca23565",
    PREFIX + "contract.py": "8a07802b33c3bd8296a7085b2c9f9a551fe23d7084dd614663afe474642bf7b4",
    PREFIX + "replay.py": "bafa286bad9456222d2040f85e27840fdee5ac2207d929b2d343d7829a2d9419",
    PREFIX + "verify_saved.py": "2c0b61f88594560deb30e4daf98e2d3b7e2ef1704095d9b440b4e732527ee7c1",
}
ARRAYS = {
    "log_joint": (512, 65, 12, 2), "joint": (512, 65, 12, 2),
    "forecast_plus": (512, 64), "outputs": (512, 64, 2),
    "decomposition": (512, 64, 10), "oracle_posterior_plus": (512, 65),
    "oracle_forecast_plus": (512, 64),
}
FAMILIES = ("markov_iid", "markov_high_hazard")
CALLS = {
    "actor_initial": 512, "actor_forecast": 32768, "actor_step": 32768,
    "actor_outputs": 32768, "oracle_forecast": 32768, "oracle_update": 32768,
    "actor_training": 0, "hcsn_core": 0, "new_seed_or_sample": 0, "provider": 0,
    "saved_probability_reference_steps": 32768,
    "saved_independent_exact_oracle_updates": 32768,
    "candidate_load": 1, "independent_weight_decode": 1,
}
BUDGET = {"process_cpu_seconds": 60, "main_wall_seconds": 90,
          "output_bytes": 4194304}
INPUT_KEYS = ("family", "label", "mirror", "observations", "pair", "seed")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path, limit):
    path = Path(path)
    require(path.is_file() and path.stat().st_size <= limit, "missing/oversized input")
    raw = path.read_bytes()
    require(len(raw) <= limit, "input grew during read")
    return raw


def line(value):
    return (json.dumps(value, sort_keys=True, allow_nan=False) + "\n").encode()


def write_new(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as handle:
        handle.write(raw)


def exact(value):
    require(max(abs(value.numerator).bit_length(), value.denominator.bit_length())
            <= 4096, "exact per-row/pair arithmetic bound")
    return str(value.numerator) + "/" + str(value.denominator)


def to_decimal(value):
    return Decimal(value.numerator) / Decimal(value.denominator)


def zip_parts(raw, expected, expanded_limit):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        info = archive.infolist()
        require(len(info) == len(expected) and
                {entry.filename for entry in info} == expected,
                "exact ZIP inventory, no duplicates")
        require(sum(entry.file_size for entry in info) <= expanded_limit,
                "expanded ZIP size")
        return {entry.filename: archive.read(entry) for entry in info}


def npy_payload(raw, shape):
    require(raw[:6] == b"\x93NUMPY" and raw[6:8] in (b"\x01\x00", b"\x02\x00"),
            "bounded NPY version")
    width = 2 if raw[6] == 1 else 4
    start = 8 + width
    size = int.from_bytes(raw[8:start], "little")
    end = start + size
    require(end <= 256 and len(raw) == end + 8*math.prod(shape), "NPY bounds")
    header = ast.literal_eval(raw[start:end].decode("latin1").strip())
    require(header == {"descr": "<f8", "fortran_order": False, "shape": shape}
            and type(header["fortran_order"]) is bool, "NPY shape/dtype/order")
    payload = memoryview(raw)[end:]
    require(all(math.isfinite(value) for (value,) in struct.iter_unpack("<d", payload)),
            "complete finite saved array")
    return payload


def float_at(payload, index):
    return struct.unpack_from("<d", payload, index*8)[0]


def original_rows(path):
    raw = read(path, 670011)
    require(len(raw) == 670011 and sha(raw) == PANEL_SHA, "original panel bytes")
    names = {"PROTOCOL.json", "RECORDS.jsonl.gz", "RECOVERY_RECEIPT.json",
             "RESULT.json", "controller.py", "BUNDLE_MANIFEST.json"}
    parts = zip_parts(raw, names, 1048576)
    inventory = json.loads(parts["BUNDLE_MANIFEST.json"])["files"]
    require(set(inventory) == names-{"BUNDLE_MANIFEST.json"} and
            all(sha(parts[name]) == digest for name, digest in inventory.items()),
            "original panel manifest")
    require(sha(parts["PROTOCOL.json"]) == PANEL_PROTOCOL_SHA and
            sha(parts["RECORDS.jsonl.gz"]) == PANEL_RECORDS_SHA, "original panel hashes")
    with gzip.GzipFile(fileobj=io.BytesIO(parts["RECORDS.jsonl.gz"])) as handle:
        expanded = handle.read(16*1024*1024+1)
    require(len(expanded) <= 16*1024*1024 and expanded.endswith(b"\n"),
            "bounded original records")
    rows = [json.loads(item) for item in expanded.splitlines()]
    require(len(rows) == 2560 and
            sha(b"".join(line({key: row[key] for key in INPUT_KEYS}) for row in rows))
            == PANEL_INPUT_SHA, "complete original input projection")
    return rows[256:512] + rows[1024:1280]


def admit_original_success(args, pins):
    require(set(pins) == {"schema", "original_r1_protocol_sha256", "outer_sha256",
                         "stdout_sha256", "stderr_sha256", "raw_zip_sha256"},
            "exact input-pin schema")
    require(pins["schema"] == "hepta.pred-terminal-risk.input-pins.v1" and
            pins["original_r1_protocol_sha256"] == R1_SHA, "original R1 pins")
    for key in ("outer_sha256", "stdout_sha256", "stderr_sha256", "raw_zip_sha256"):
        value = pins[key]
        require(isinstance(value, str) and len(value) == 64 and
                all(char in "0123456789abcdef" for char in value),
                "unresolved input pins: original successful evidence required")
    outer_raw, stdout, stderr = (read(args.outer, 1048576),
                                read(args.stdout, 1048576), read(args.stderr, 1048576))
    require(all(sha(raw) == pins[name+"_sha256"] for name, raw in
                (("outer", outer_raw), ("stdout", stdout), ("stderr", stderr))),
            "exact original outer/log pins")
    outer = json.loads(outer_raw)
    require(outer["schema"] == "hepta.pred-diagnostic.actual-outer-terminal.v1" and
            outer["protocol_sha256"] == R1_SHA and
            type(outer["returncode"]) is int and outer["returncode"] == 0 and
            outer["unique_invocation"] == 1 and outer["timeout_exit_124"] is False and
            outer["output_directory_exists"] is True and
            outer["failure_json_exists"] is False and
            outer["inner_execution_receipt_exists"] is True and
            outer["source_protocol_unchanged"] is True, "actual original successful exit")
    for name, raw in (("stdout", stdout), ("stderr", stderr)):
        require(outer[name] == {"bytes": len(raw), "sha256": sha(raw)}, "original log receipt")
    terminal = outer["inner_execution_receipt"]
    require(json.loads(stdout) == terminal and
            terminal["schema"] == "hepta.pred-old-panel-diagnostic.execution.v1" and
            type(terminal["exit_code"]) is int and terminal["exit_code"] == 0 and
            terminal["accepted"] is True and terminal["completed_rows"] == 512 and
            terminal["new_provider_jobs"] == 0, "complete original inner/outer agreement")
    archive = read(args.archive, 64*1024*1024)
    require(len(archive) == terminal["raw_zip_bytes"] and
            sha(archive) == terminal["raw_zip_sha256"] == pins["raw_zip_sha256"],
            "original successful raw archive")
    runtime_root = "runtime/_hepta_frozen_pred/"
    runtime = {
        runtime_root+"numeric_belief_20261231/model.py":
            SOURCES["tools/hcsn/numeric_belief_20261231/model.py"],
        runtime_root+"regime_belief_20261231/model.py":
            SOURCES["tools/hcsn/regime_belief_20261231/model.py"],
    }
    empty = {runtime_root+"__init__.py",
             runtime_root+"numeric_belief_20261231/__init__.py",
             runtime_root+"regime_belief_20261231/__init__.py"}
    top = {"PROTOCOL.json", "ORIGINAL_REGIME.npz", "SELECTED_ORIGINAL_RECORDS.jsonl",
           "contract.py", "replay.py", "verify_saved.py", "START.json",
           "EPISODES.jsonl", "SAVED_TRACE_CHECK.json", "RESULT.json", "ARTIFACT_MANIFEST.json"}
    names = top | set(runtime) | empty | {name+".npy" for name in ARRAYS}
    require(len(names) == 23, "fixed archive inventory")
    parts = zip_parts(archive, names, 25106176)
    manifest = json.loads(parts["ARTIFACT_MANIFEST.json"])
    require(manifest["schema"] == "hepta.pred-diagnostic.manifest.v1" and
            set(manifest["files"]) == names-{"ARTIFACT_MANIFEST.json"}, "all 22 manifest members")
    for name, identity in manifest["files"].items():
        require(identity == {"bytes": len(parts[name]), "sha256": sha(parts[name])},
                "saved member bytes: "+name)
    require(sha(parts["PROTOCOL.json"]) == R1_SHA and
            len(parts["ORIGINAL_REGIME.npz"]) == 2682 and
            sha(parts["ORIGINAL_REGIME.npz"]) == WEIGHT_SHA, "original protocol and weight bytes")
    protocol = json.loads(parts["PROTOCOL.json"])
    require(protocol["sources"] == SOURCES and protocol["maximum_calls"] == CALLS,
            "original frozen source/call contract")
    for name in ("contract.py", "replay.py", "verify_saved.py"):
        require(sha(parts[name]) == SOURCES[PREFIX+name], "original diagnostic source bytes")
    require(all(sha(parts[name]) == digest for name, digest in runtime.items()) and
            all(parts[name] == b"" for name in empty), "original isolated runtime bytes")
    start, result, check = (json.loads(parts[name]) for name in
                           ("START.json", "RESULT.json", "SAVED_TRACE_CHECK.json"))
    require(start["protocol_sha256"] == R1_SHA and start["attempt"] == 1 and
            start["source_hashes"] == SOURCES and start["model_id"] == MODEL_ID and
            start["runtime_id"] == RUNTIME_ID, "original runtime start")
    require(result["schema"] == "hepta.pred-old-panel-diagnostic.result.v1" and
            result["accepted"] is True and result["records"] == 512 and
            result["paired_units"] == 256 and result["protocol_sha256"] == R1_SHA and
            result["source_before"] == result["source_after"] == SOURCES and
            result["actual_entry_calls"] == CALLS and result["model_id"] == MODEL_ID and
            result["original_ten_family_gate_changed"] is False and
            result["production_adoption"] is False and result["per_step_latent_scores"] is None,
            "complete original R1 result, without replacing gates")
    require(check["accepted"] is True and check["records"] == 512 and
            check["paired_units"] == 256 and
            check["probability_domain_reference_steps"] == 32768 and
            check["independent_exact_oracle_updates"] == 32768 and
            check["actor_imports"] == check["actor_calls"] == check["latent_path_generation"] == 0,
            "original independent trace-check receipt")
    rows = original_rows(args.panel)
    require(parts["SELECTED_ORIGINAL_RECORDS.jsonl"] == b"".join(line(row) for row in rows),
            "all original selected records, unchanged")
    require(parts["EPISODES.jsonl"].endswith(b"\n"), "complete episode JSONL")
    episodes = [json.loads(item) for item in parts["EPISODES.jsonl"].splitlines()]
    require(len(episodes) == 512, "complete original 512 episodes")
    arrays = {name: npy_payload(parts[name+".npy"], shape) for name, shape in ARRAYS.items()}
    require(sum(len(value) for value in arrays.values()) == 16715776, "complete saved arrays")
    provenance = {
        "input_pins": pins, "raw_archive_bytes": len(archive), "raw_members": 23,
        "raw_manifest_members": 22, "array_payload_bytes": 16715776,
        "array_finite_values_checked": 2089472, "original_records": 512,
        "original_call_receipt": result["actual_entry_calls"],
        "original_outer_exit": outer["returncode"],
        "outer_pins_are_byte_custody_not_an_authenticated_issuer": True,
    }
    return rows, episodes, arrays, provenance


def log_fraction(value, counts):
    counts["decimal_log_evaluations"] += 2
    return Decimal(value.numerator).ln() - Decimal(value.denominator).ln()


def conditional_kl(q, p, counts):
    if p in (0, 1):
        return None, None
    if p == q:
        return Decimal(0), Decimal(0)
    with localcontext() as context:
        context.prec = 400
        qd, q0 = to_decimal(q), to_decimal(1-q)
        ratio = qd*log_fraction(q/p, counts) + q0*log_fraction((1-q)/(1-p), counts)
    with localcontext() as context:
        context.prec = 440
        qd, q0 = to_decimal(q), to_decimal(1-q)
        entropy = (qd*log_fraction(q, counts) + q0*log_fraction(1-q, counts)
                   - qd*log_fraction(p, counts) - q0*log_fraction(1-p, counts))
        discrepancy = abs(ratio-entropy)
        require(ratio >= 0 and entropy >= 0 and discrepancy <= Decimal("1e-300"),
                "two-form Decimal KL agreement")
    return ratio, discrepancy


def endpoint(index, row, episode, arrays, counts):
    family = FAMILIES[index//256]
    require(episode["index"] == index and
            episode["family"] == row["family"] == family and
            episode["pair"] == row["pair"] == (index % 256)//2 and
            episode["mirror"] == row["mirror"] == (1, -1)[index % 2] and
            episode["input_sha256"] == row["input_sha256"] and
            type(episode["cursor"]) is int and episode["cursor"] == 64 and
            type(episode["terminal_label"]) is int and
            episode["terminal_label"] == row["label"] and
            episode["per_step_latent_truth_available"] is False, "terminal identity")
    require(set(episode["saved_baselines"]) == {"base", "hcsn_fast"}, "saved baseline inventory")
    for name in ("base", "hcsn_fast"):
        expected = {"score": row["scores"][name],
                    "observation_nll": row["prequential_log_loss"][name],
                    "correct": int((1 if row["scores"][name] > 0 else -1) == row["label"])}
        actual = episode["saved_baselines"][name]
        require(actual == expected and
                all(type(actual[key]) is type(value) for key, value in expected.items()),
                "unchanged old baseline fields; no baseline probability inference")
    plus = float_at(arrays["outputs"], (index*64+63)*2)
    minus = float_at(arrays["outputs"], (index*64+63)*2+1)
    require(0 <= plus <= 1 and 0 <= minus <= 1 and abs(plus+minus-1) <= 1e-12,
            "saved probability domain; no clipping or renormalization")
    score = plus-minus
    require(score == episode["regime"]["score"] and
            abs(score-row["scores"]["regime"]) <= 1e-12 and
            (score > 0) == (row["scores"]["regime"] > 0), "actual original decision")
    pair = episode["oracle_terminal_exact"]
    require(isinstance(pair, list) and len(pair) == 2 and
            all(isinstance(text, str) and 1 <= len(text) <= 104 and text.isascii()
                and text.isdigit() for text in pair), "bounded exact saved oracle")
    numerator, denominator = map(int, pair)
    require(0 < numerator < denominator, "interior terminal oracle")
    q = Fraction(numerator, denominator)
    require(pair == [str(q.numerator), str(q.denominator)] and
            q.denominator.bit_length() <= 342 and Fraction(1, 29) <= q <= Fraction(28, 29) and
            float(q) == float_at(arrays["oracle_posterior_plus"], index*65+64),
            "canonical saved reference posterior and its float projection")
    p = Fraction.from_float(plus)
    decision, optimal = int(score > 0), int(q > Fraction(1, 2))
    require(episode["regime"]["correct"] == int((1 if decision else -1) == row["label"])
            and episode["oracle"]["correct"] == int((1 if optimal else -1) == row["label"]),
            "original terminal correctness metadata")
    excess01 = abs(2*q-1)*int(decision != optimal)
    excess_brier = (p-q)**2
    require(0 <= excess01 <= 1 and 0 <= excess_brier <= 1, "exact excess-risk range")
    kl, discrepancy = conditional_kl(q, p, counts)
    counts["terminal_risk_rows"] += 1
    result = {
        "index": index, "family": family, "pair": row["pair"], "mirror": row["mirror"],
        "original_input_sha256": row["input_sha256"],
        "saved_plus_binary64_hex": plus.hex(),
        "oracle_terminal_exact": pair, "actual_decision_plus": decision,
        "reference_optimal_decision_plus": optimal,
        "conditional_zero_one_excess_exact": exact(excess01),
        "conditional_brier_excess_exact": exact(excess_brier),
        "conditional_kl": {"infinite": kl is None, "decimal_400": None if kl is None else str(kl)},
        "kl_two_form_absolute_discrepancy": None if discrepancy is None else str(discrepancy),
        "risk_interpretation": "expected_terminal_risk_under_frozen_reference_law",
    }
    return result, (q, excess01, excess_brier, kl, discrepancy)


def aggregate(endpoints, values):
    families = {}
    for family_index, family in enumerate(FAMILIES):
        offset = family_index*256
        pairs = []
        pair_values = []
        for pair in range(128):
            a, b = values[offset+2*pair], values[offset+2*pair+1]
            require(a[0]+b[0] == 1, "exact original oracle mirror symmetry")
            first, second = (a[1]+b[1])/2, (a[2]+b[2])/2
            with localcontext() as context:
                context.prec = 440
                third = None if a[3] is None or b[3] is None else (a[3]+b[3])/2
            pairs.append({
                "pair": pair, "conditional_zero_one_excess_exact": exact(first),
                "conditional_brier_excess_exact": exact(second),
                "conditional_kl": {"infinite": third is None,
                                   "decimal_pair_mean": None if third is None else str(third)},
            })
            pair_values.append((first, second, third))
        with localcontext() as context:
            context.prec = 440
            means = {
                "conditional_zero_one_excess":
                    str(sum((to_decimal(v[0]) for v in pair_values), Decimal(0))/128),
                "conditional_brier_excess":
                    str(sum((to_decimal(v[1]) for v in pair_values), Decimal(0))/128),
                "conditional_kl": None if any(v[2] is None for v in pair_values)
                    else str(sum((v[2] for v in pair_values), Decimal(0))/128),
                "conditional_kl_infinite": any(v[2] is None for v in pair_values),
            }
        selected = endpoints[offset:offset+256]
        families[family] = {
            "records": 256, "complete_mirror_pairs": 128,
            "actual_reference_decision_disagreements": sum(
                row["actual_decision_plus"] != row["reference_optimal_decision_plus"]
                for row in selected),
            "infinite_kl_records": sum(row["conditional_kl"]["infinite"] for row in selected),
            "descriptive_decimal_means": means, "complete_pair_risks": pairs,
            "confidence_interval_or_population_claim": False,
        }
    return families


def interrupted(_signum, _frame):
    raise TimeoutError("bounded read-only analysis")


def main():
    started = time.perf_counter()
    usage_before = resource.getrusage(resource.RUSAGE_SELF)
    parser = argparse.ArgumentParser()
    for name in ("protocol", "input-pins", "outer", "stdout", "stderr", "archive", "panel", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--protocol-sha256", required=True)
    args = parser.parse_args()
    output_created = False
    phase = "source-and-original-evidence-admission"
    counts = {
        "terminal_risk_rows": 0, "decimal_log_evaluations": 0,
        "actor_imports": 0, "actor_or_filter_steps": 0,
        "oracle_filter_updates": 0, "latent_path_generation": 0,
        "new_seed_or_sample": 0, "provider_jobs": 0,
    }
    try:
        protocol_raw = read(args.protocol, 65536)
        require(sha(protocol_raw) == args.protocol_sha256, "analysis protocol pin")
        protocol = json.loads(protocol_raw)
        require(protocol["schema"] == "hepta.pred-terminal-risk.protocol.v1" and
                protocol["source_sha256"] == sha(read(Path(__file__), 65536)) and
                protocol["original_r1_protocol_sha256"] == R1_SHA and
                protocol["budgets"] == BUDGET, "frozen read-only consumer contract")
        resource.setrlimit(resource.RLIMIT_CPU, (60, 61))
        signal.signal(signal.SIGXCPU, interrupted)
        signal.signal(signal.SIGALRM, interrupted)
        signal.signal(signal.SIGTERM, interrupted)
        signal.alarm(max(1, math.ceil(90-(time.perf_counter()-started))))

        def guard():
            require(time.perf_counter()-started <= 90, "analysis main deadline")
            if output_created:
                require(sum(path.stat().st_size for path in args.output.rglob("*")
                            if path.is_file()) <= 4194304, "analysis output quota")

        pins_raw = read(args.input_pins, 4096)
        pins = json.loads(pins_raw)
        rows, episodes, arrays, provenance = admit_original_success(args, pins)
        guard()
        output = args.output.resolve()
        require(all(output != parent and parent not in output.parents for parent in
                    (args.archive.resolve().parent, args.outer.resolve().parent)),
                "analysis output must be outside original artifact/log directories")
        output.mkdir(parents=True, exist_ok=False)
        output_created = True
        (output/"PROTOCOL.json").write_bytes(protocol_raw)
        (output/"INPUT_PINS.json").write_bytes(pins_raw)
        phase = "saved-terminal-conditional-risk"
        endpoints, values = [], []
        with (output/"ROWS.jsonl").open("xb") as handle:
            for index, (row, episode) in enumerate(zip(rows, episodes)):
                guard()
                record, value = endpoint(index, row, episode, arrays, counts)
                handle.write(line(record))
                endpoints.append(record)
                values.append(value)
                if index % 16 == 15:
                    handle.flush()
        require(counts["terminal_risk_rows"] == 512 and
                counts["decimal_log_evaluations"] <= 6144, "complete bounded arithmetic")
        phase = "paired-summary"
        families = aggregate(endpoints, values)
        discrepancies = [value[4] for value in values if value[4] is not None]
        usage_after = resource.getrusage(resource.RUSAGE_SELF)
        result = {
            "schema": "hepta.pred-terminal-risk.result.v1", "accepted": True,
            "scope": "Posthoc expected terminal risks on old observations under the frozen reference law.",
            "original_r1_protocol_sha256": R1_SHA,
            "protocol_sha256": args.protocol_sha256, "source_sha256": protocol["source_sha256"],
            "records": 512, "paired_units": 256, "actual_program_calls": counts,
            "input_custody": provenance, "families": families,
            "maximum_kl_two_form_absolute_discrepancy":
                str(max(discrepancies, default=Decimal(0))),
            "exact_arithmetic": "Per-row and per-pair 0-1 and scalar Brier excesses only.",
            "numerical_arithmetic": "KL uses 400/440 decimal digits; means use 440. Agreement is not an interval certificate or precision of the model law.",
            "baseline_probabilities_reconstructed": False,
            "per_step_latent_labels_or_scores": None, "original_gate_changed": False,
            "candidate_changed": False, "new_holdout_or_causal_claim": False,
            "production_adoption": False,
            "main_wall_through_summary_seconds": time.perf_counter()-started,
            "cpu_window_user_seconds": usage_after.ru_utime-usage_before.ru_utime,
            "cpu_window_system_seconds": usage_after.ru_stime-usage_before.ru_stime,
            "timing_excludes": "Parsing and stdlib imports before main, final result write and stdout. Deadline is checked after result write; a real outer process exit is still required.",
        }
        write_new(output/"RESULT.json", result)
        guard()
        signal.alarm(0)
        print(json.dumps({
            "accepted": True, "records": 512, "paired_units": 256,
            "actual_program_calls": counts, "result_sha256": sha(read(output/"RESULT.json", 4194304)),
            "scope": "saved-reference-law-conditional-risk-only",
        }, sort_keys=True, allow_nan=False), flush=True)
        return 0
    except BaseException as error:
        signal.alarm(0)
        failure = {
            "schema": "hepta.pred-terminal-risk.failure.v1", "accepted": False,
            "phase": phase, "error_type": type(error).__name__,
            "actual_program_calls": counts, "partial_artifacts_retained": True,
            "original_inputs_unmodified": True,
        }
        if output_created:
            write_new(args.output/"FAILURE.json", failure)
        print(json.dumps(failure, sort_keys=True, allow_nan=False), flush=True)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
