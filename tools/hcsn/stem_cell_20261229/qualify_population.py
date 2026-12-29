"""Qualify all frozen HCSN features against the existing Rust population CLI.

python -m tools.hcsn.stem_cell_20261229.qualify_population \
  --binary /path/to/hepta-cell-population --input /path/to/gpu-input.json \
  --output /path/to/new-output

The existing binary receives precomputed features through its identity encoder.
This verifies readout interoperability; it does not install an Agentd HCSN owner.
"""

import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    __package__ = "tools.hcsn.stem_cell_20261229"

from .export_cell import Q24, SOURCE_COMMIT, export_population, quantize_features
from .model import Event, FEATURE_NAMES, ROLES, StemCell
from .protocol import EDITABLE_ROLES, protocol


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _sources():
    return {path.name: _sha(path.read_bytes()) for path in sorted(Path(__file__).parent.glob("*.py"))}


SOURCES_AT_IMPORT = _sources()


def _write(path, value):
    with Path(path).open("x", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, allow_nan=False)
        handle.write("\n")


def _matrix(model):
    """Independent exact-rational quantization of the prescribed six rows."""
    rows = list(model.weights[ROLES.index("Decision")])
    rows += [model.weights[ROLES.index("Value"), 0], np.eye(26)[4]]
    return [[round(Fraction.from_float(float(value)) * Q24) for value in row] for row in rows]


def _reference(matrix, features):
    # int(Fraction) is signed truncation toward zero, independently of the
    # adapter's abs/floor/sign implementation and the real Rust division.
    return [int(Fraction(sum(w * x for w, x in zip(row, features, strict=True)), Q24))
            for row in matrix]


def _head_digest(args):
    def u64(number):
        return number.to_bytes(8, "big", signed=False)
    def i64(number):
        return number.to_bytes(8, "big", signed=True)
    raw_id = args["cell_id"].encode("utf-8")
    parts = [b"hepta.neuron.cell-head.v1", u64(len(raw_id)), raw_id,
             u64(args["generation"]), bytes.fromhex(args["encoder_digest"]),
             u64(26), u64(4), i64(args["abstain_threshold_q24"])]
    for values in (args["weights_q24"], args["bias_q24"]):
        parts.append(u64(len(values)))
        parts.extend(i64(value) for value in values)
    return _sha(b"".join(parts))


def _prepare(data):
    if data.get("schema") != "hepta.hcsn.stem.gpu-input.v1":
        raise ValueError("unexpected frozen input schema")
    contract = protocol()
    if data.get("protocol_sha256") != contract["sha256"]:
        raise ValueError("frozen protocol identity mismatch")
    pinned = data.get("source_sha256")
    if not isinstance(pinned, dict) or not pinned:
        raise ValueError("source identity map is required")
    executed = {"__init__.py", "dynamics.py", "model.py", "native.py", "export_cell.py", "protocol.py"}
    if not executed.issubset(pinned):
        raise ValueError("input omits the source identity of an executed consumer module")
    producer_differences = {}
    for name, digest in pinned.items():
        if not isinstance(name, str) or Path(name).name != name or not name.endswith(".py"):
            raise ValueError("invalid input source filename")
        if name in executed and digest != SOURCES_AT_IMPORT.get(name):
            raise ValueError("source identity mismatch: " + str(name))
        if digest != SOURCES_AT_IMPORT.get(name):
            producer_differences[name] = dict(input_sha256=digest, current_sha256=SOURCES_AT_IMPORT.get(name))
    profiles = data.get("profiles")
    if not isinstance(profiles, list) or [p.get("name") for p in profiles] != ["before", "after"]:
        raise ValueError("exactly before/after profiles are required")
    prepared = []
    for profile in profiles:
        generation = 0 if profile["name"] == "before" else len(EDITABLE_ROLES)
        model = StemCell(profile["weights"], scope="population-qualification", generation=generation)
        if model.model_id != profile.get("model_id"):
            raise ValueError("source model identity does not bind supplied weights")
        cases = profile.get("cases")
        if not isinstance(cases, list) or len(cases) != 27:
            raise ValueError("27 frozen cases are required per profile")
        rows = []
        for case, prescribed in zip(cases, contract["cases"], strict=True):
            for key in ("name", "group", "events", "expected_before"):
                if case.get(key) != prescribed[key]:
                    raise ValueError("case differs from the frozen protocol: " + key)
            if case.get("expected_action") != prescribed["expected_after"]:
                raise ValueError("case outcome label differs from the frozen protocol")
            trace = case.get("reference")
            if not isinstance(trace, list) or len(trace) != 2:
                raise ValueError("exactly two observed events are required per case")
            replay, _ = model.run([Event(**event) for event in prescribed["events"]])
            for index, (saved, actual) in enumerate(zip(trace, replay, strict=True)):
                features = quantize_features(saved["features"])
                if not np.array_equal(np.asarray(saved["features"]), actual.features):
                    raise ValueError("saved feature row does not replay from the actual HCSN model")
                heads = np.asarray(saved["heads"])
                expected_heads = np.stack([actual.heads[role] for role in ROLES])
                if heads.shape != (11, 4) or not np.array_equal(heads, expected_heads):
                    raise ValueError("saved readout does not replay from the actual source weights")
                rows.append(dict(case=case["name"], event_index=index, features_q24=features,
                                 host_action=actual.action))
        prepared.append((profile["name"], model, rows))
    if sum(len(rows) for _, _, rows in prepared) != 108:
        raise ValueError("the frozen protocol requires 108 total feature rows")
    return prepared, dict(executed_modules_verified=sorted(executed),
                          producer_only_source_differences=producer_differences,
                          qualifier_source_sha256=SOURCES_AT_IMPORT[Path(__file__).name],
                          scope="producer-only files are not executed; actual input weights and traces are independently replayed")


class NativePopulation:
    def __init__(self, binary, journal):
        self.binary, self.journal = str(binary), str(journal)
        self.calls = []

    def invoke(self, command):
        envelope = dict(schema="hepta.native-population.command.v1", command=command)
        result = subprocess.run([self.binary, "--journal", self.journal],
                                input=json.dumps(envelope, allow_nan=False), text=True,
                                capture_output=True, timeout=30)
        record = dict(command=envelope, returncode=result.returncode,
                      stdout=result.stdout, stderr=result.stderr)
        self.calls.append(record)
        reply = json.loads(result.stdout)
        record["response"] = reply
        if (result.returncode != 0 or reply.get("ok") is not True
                or reply.get("profile") != "native-q24-affine-reference.v1"
                or reply.get("grants_authority") is not False):
            raise RuntimeError("existing population CLI rejected command: " + str(reply))
        return reply["result"]


def qualify(binary, input_path, output, *, build_receipt=None):
    source_start = _sources()
    if source_start != SOURCES_AT_IMPORT:
        raise ValueError("source changed after import; restart qualification")
    binary, input_path, output = Path(binary).resolve(), Path(input_path).resolve(), Path(output).resolve()
    binary_hash = _sha(binary.read_bytes())
    receipt_path = (Path(build_receipt).resolve() if build_receipt is not None
                    else binary.parents[2] / "BUILD_RESULT.json")
    receipt_bytes = receipt_path.read_bytes()
    receipt = json.loads(receipt_bytes)
    if (receipt.get("binary_sha256") != binary_hash or receipt.get("source_commit") != SOURCE_COMMIT
            or receipt.get("returncode") != 0 or receipt.get("source_modified") is not False
            or receipt.get("fake_dependencies") is not False):
        raise ValueError("binary does not match the frozen real-source build receipt")
    input_bytes = input_path.read_bytes()
    data = json.loads(input_bytes)
    prepared, input_source_verification = _prepare(data)
    output.mkdir(parents=True, exist_ok=False)
    _write(output / "input.json", data)
    _write(output / "build-receipt.json", receipt)
    runtime = NativePopulation(binary, output / "population.journal")
    context = dict(principal_id="principal:local", scope_id="scope:hcsn")
    cell_id, selection = "cell:hcsn-decision", None
    records, models = [], []
    old_request, old_output = None, None
    try:
        for label, model, rows in prepared:
            bundle = export_population(model, output / (label + ".population.json"),
                                       cell_id=cell_id, **context, runtime_generation=1)
            description = bundle["description"]
            _write(output / (label + ".description.json"), description)
            args = description["constructor"]
            matrix = _matrix(model)
            if args["weights_q24"] != [x for row in matrix for x in row] or args["bias_q24"] != [0] * 6:
                raise ValueError("exported coefficients differ from independent source-row quantization")
            digest = _head_digest(args)
            if args["head_digest"] != digest:
                raise ValueError("exported digest differs from the independent canonical preimage")
            installed = runtime.invoke(dict(operation="install", operation_id="install:" + label,
                                            expected_selection=selection, population=bundle["population"]))
            selection = installed["selection"]["selection_digest"]
            if installed["versions"].get(cell_id) != digest:
                raise ValueError("actual Rust head digest differs from the expected canonical identity")
            models.append(dict(profile=label, model_id=model.model_id, source_generation=model.generation,
                               weights_raw_f64_sha256=_sha(model.weights.tobytes()),
                               runtime_encoder_generation=1, head_digest=digest,
                               feature_rows=len(rows), selection=installed["selection"]))
            for index, row in enumerate(rows):
                request_id = "request:" + label + "-" + str(index)
                runtime.invoke(dict(operation="open", request_id=request_id, context=context,
                                    input_q24=row["features_q24"]))
                native = runtime.invoke(dict(operation="evaluate", request_id=request_id,
                                             context=context, cell_id=cell_id))["output"]
                expected = _reference(matrix, row["features_q24"])
                actual = native["action_logits_q24"] + [native["value_q24"], native["uncertainty_q24"]]
                if (actual != expected or native["head_digest"] != digest
                        or native["abstain"] != (expected[5] > args["abstain_threshold_q24"])):
                    raise ValueError("native six-dimensional readout differs from the independent reference")
                records.append(dict(profile=label, **row, expected_scores_q24=expected,
                                    actual_scores_q24=actual, native_output=native))
                if old_request is None:
                    old_request, old_output = request_id, native
        retained = runtime.invoke(dict(operation="evaluate", request_id=old_request,
                                       context=context, cell_id=cell_id))["output"]
        if retained != old_output:
            raise ValueError("old request failed to retain the parent head after candidate installation")
        if len(records) != 108 or len(runtime.calls) != 219:
            raise ValueError("incomplete native qualification")
        if _sources() != source_start or _sha(binary.read_bytes()) != binary_hash:
            raise ValueError("source or binary changed during qualification")
    except Exception as error:
        _write(output / "failure.json", dict(passed=False, error=str(error),
                                             completed_feature_rows=len(records), process_calls=len(runtime.calls)))
        raise
    finally:
        _write(output / "commands.json", runtime.calls)
        _write(output / "readouts.json", records)
    result = dict(
        schema="hepta.hcsn.native-population-qualification.v1", passed=True,
        input_sha256=_sha(input_bytes), protocol_sha256=data["protocol_sha256"],
        input_source_verification=input_source_verification,
        source_sha256=source_start, source_unchanged=True,
        binary=str(binary), binary_sha256=binary_hash, source_commit=SOURCE_COMMIT,
        build_receipt_sha256=_sha(receipt_bytes), rust_execution_verified=True,
        profiles=2, cases_per_profile=27, events_per_case=2,
        actual_dynamic_feature_rows=108, readout_dimensions=6, scalar_readouts_compared=648,
        exact_integer_readouts_equal=True, canonical_head_digests_equal=True,
        host_features_and_readouts_replayed=True, old_request_retains_parent_head=True,
        process_calls=219, process_breakdown=dict(install=2, open=108, evaluate=108, retained_request_evaluate=1),
        models=models, runtime_encoder_generation=1,
        generation_scope="encoder unchanged across readout edits; source weight-edit generations retained separately",
        domain="bias=1; remaining 25 source features in [0,1]; nearest-even Q24",
        execution_scope="existing Rust native-population affine reference consumer; HCSN dynamics remain on the host",
        agentd_adopted=False, stateful_hcsn_runtime_encoder_installed=False,
        full_foundation_or_rsi_quality_claim=False)
    _write(output / "result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", required=True)
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--build-receipt")
    args = parser.parse_args()
    print(json.dumps(qualify(args.binary, args.input, args.output, build_receipt=args.build_receipt), indent=2))


if __name__ == "__main__":
    main()
