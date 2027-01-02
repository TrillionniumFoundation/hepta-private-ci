"""Read-only independent arithmetic review of retained native NDU calls.

No native service is constructed. Fraction dots use every stored alpha word
and the original retained integer posterior, not a scorer helper.
"""
import argparse
from dataclasses import replace
from datetime import datetime, timezone
from fractions import Fraction as F
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import struct
import sys

import numpy as np

from tools.hcsn.ndu_alpha_20261231.model import NDUHead
from tools.hcsn.numeric_bank_native_20261231.binding import BoundNumericBank


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def load(path):
    return json.loads(path.read_text())


def archive_identity(raw):
    with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
        meta = json.loads(archive["metadata"].tobytes())
        arrays = {name: archive[name].copy() for name in archive.files if name != "metadata"}
    claimed = meta.pop("identity")
    digest = hashlib.sha256(canonical(meta))
    for name in sorted(arrays):
        array = arrays[name]
        digest.update(canonical([name, list(array.shape), array.dtype.str])+array.tobytes())
    assert claimed == digest.hexdigest()
    return claimed, arrays


def run(source, output, binding_snapshot):
    root = Path(__file__).resolve().parents[2]
    output.mkdir(parents=True, exist_ok=False)
    protocol, result, runtime = [load(source/name) for name in ("PROTOCOL.json", "RESULT.json", "RUNTIME.json")]
    assert sha((source/"PROTOCOL.json").read_bytes()) == result["protocol_sha256"]
    assert sha(canonical(runtime["record"])) == runtime["runtime_id"] == result["runtime_id"]
    belief = (source/"belief.npz").read_bytes()
    assert sha(belief) == protocol["belief_sha256"]
    bank = BoundNumericBank(belief, protocol["bank_runtime"])
    heads, arrays = {}, {}
    for label, filename in (("main", "head.npz"), ("cost", "costly_head.npz")):
        raw = (source/filename).read_bytes()
        key = "head" if label == "main" else "costly_head"
        assert sha(raw) == protocol[key+"_sha256"]
        identity, arrays[label] = archive_identity(raw)
        assert identity == protocol[key+"_id"]
        heads[label] = NDUHead(raw, bank.model)
        assert heads[label].identity == identity
    assert set(arrays["main"]) == set(arrays["cost"])
    for name in ("utility", "action_cost", "discount"):
        assert arrays["main"][name].tobytes() == arrays["cost"][name].tobytes()
    assert arrays["main"]["observation_cost"].tolist() == [1/64]
    assert arrays["cost"]["observation_cost"].tolist() == [1]
    changed, count, squared = 0, 0, F(0)
    for name, a in arrays["main"].items():
        if a.dtype == np.dtype("<f4"):
            for x, y in zip(a.ravel(), arrays["cost"][name].ravel()):
                delta = F.from_float(float(y))-F.from_float(float(x))
                changed += delta != 0
                count += 1
                squared += delta*delta
    old = root/"evidence/numeric-bank-native-run01"
    assert sha((old/"TRACES.json").read_bytes()) == protocol["source_trace_sha256"]
    assert sha((old/"NATIVE_CALLS.json").read_bytes()) == protocol["source_native_call_log_sha256"]
    old_runtime = load(old/"RUNTIME.json")
    assert sha(canonical(old_runtime["record"])) == bank.runtime_id
    traces = load(old/"TRACES.json")["dyadic_static_spike.npz"]
    old_calls = load(old/"NATIVE_CALLS.json")
    old_payloads = load(old/"MAIN_BUFFER_PAYLOADS.json")["payloads"]
    states = {}
    for cursor in protocol["retained_native_state_cursors"]:
        states[cursor] = bank.restore((source/("state_"+str(cursor)+".json")).read_bytes())
        raw = states[cursor].payload
        assert raw[:4] == b"RQ30" and struct.unpack_from("<II", raw, 4) == (bank.k, cursor)
        if cursor:
            assert traces[cursor-1]["state_hex"] == raw.hex()
            assert old_payloads[sha(raw)] == raw.hex()
            assert sha(raw) in {row["after"]["sha256"] for row in old_calls}
        else:
            values = [F.from_float(float(x)) for x in bank.model.prior.ravel()]
            expected = [int((1 << 30)*x/sum(values)) for x in values]
            assert list(struct.unpack_from("<"+"I"*(2*bank.k), raw, 12)) == expected
    calls, decisions = load(source/"CALLS.json"), load(source/"DECISIONS.json")
    cold = load(source/"COLD_RESULT.json")
    assert len(calls) == len(decisions) == 19 and len(cold["calls"]) == cold["owned_native_calls"] == 1
    assert cold["decision"] == decisions[17]["decision"]
    payloads = load(source/"PAYLOADS.json")
    for key, value in load(source/"COLD_PAYLOADS.json").items():
        assert key not in payloads or payloads[key] == value
        payloads[key] = value
    payloads = {key: bytes.fromhex(value) for key, value in payloads.items()}
    assert all(sha(value) == key for key, value in payloads.items())
    checks, refs = [], []
    rows = list(zip(calls, decisions))+[(cold["calls"][0], decisions[17])]
    for index, (call, item) in enumerate(rows):
        d = item["decision"]
        label = "cost" if item.get("cost_edit") else "main"
        head = heads[label]
        state = states[item["cursor"]]
        words = struct.unpack_from("<"+"I"*(2*bank.k), state.payload, 12)
        mass, horizon = sum(words), item["horizon"]
        table = ("ordinary" if item["cursor"] else "genesis")+"_"+str(horizon)
        alpha, policy = arrays[label][table], arrays[label][table+"_policy"]
        cfg, after = [payloads[call[key]["sha256"]] for key in ("config", "after")]
        nr, dim = len(alpha), 2*bank.k
        assert len(cfg) == call["config"]["bytes"] == 16+4*nr*dim
        assert cfg[:4] == b"NAC1"
        assert struct.unpack_from("<III", cfg, 4) == (dim, nr, int(item["cursor"] > 0))
        expected_coefficients = []
        for word in alpha.ravel():
            scaled = F.from_float(float(word))*(1 << 24)
            assert scaled.denominator == 1 and abs(word) <= 8
            expected_coefficients.append(int(scaled)+(8 << 24))
        assert list(struct.unpack_from("<"+"I"*(nr*dim), cfg, 16)) == expected_coefficients
        prefix = b"NAS1"+struct.pack("<III", dim, nr, item["cursor"])+struct.pack("<"+"I"*dim, *words)
        before = prefix+b"\xa5"*(nr*8+4)
        assert call["before"] == {"bytes": len(before), "sha256": sha(before)}
        assert len(after) == len(before) == call["after"]["bytes"] and after[:len(prefix)] == prefix
        scores = struct.unpack_from("<"+"Q"*nr, after, len(prefix))
        winner = struct.unpack_from("<I", after, len(after)-4)[0]
        values = [sum((F.from_float(float(a))*F(q, mass) for a, q in zip(row, words)), F(0)) for row in alpha]
        exact_scores = [value*mass*(1 << 24)+(8 << 24)*mass for value in values]
        assert all(value.denominator == 1 for value in exact_scores)
        assert list(scores) == [int(value) for value in exact_scores]
        expected_winner = max(range(nr), key=lambda i: values[i])
        assert winner == expected_winner == d["selected_row"]
        errors = [F.from_float(float(x)) for x in arrays[label][table+"_rounding"]]
        lower = [v-e for v, e in zip(values, errors)]
        upper = [v+e for v, e in zip(values, errors)]
        action = int(policy[winner, 0])
        stable = max(lower[i] for i in range(nr) if policy[i, 0] == action) > max(upper[i] for i in range(nr) if policy[i, 0] != action)
        assert d["value_fraction"] == str(values[winner])
        assert d["optimal_value_interval_fractions"] == [str(max(lower)), str(max(upper))]
        assert d["selected_policy_regret_bound_fraction"] == str(max(F(0), max(upper)-lower[winner]))
        expected = dict(head_id=head.identity, head_archive=protocol[("head" if label == "main" else "costly_head")+"_sha256"],
            model_id=bank.model_id, bank_archive=bank.weights_id, bank_config=bank.config_id,
            bank_runtime=bank.runtime_id, scorer_runtime=runtime["runtime_id"],
            state_payload_sha256=sha(state.payload), cursor=item["cursor"], remaining_horizon=horizon,
            table=table, action=action, kind="observe" if action == head.actions else "terminal",
            child_rows=policy[winner, 1:].tolist(), posterior_mass_units=mass,
            posterior_mass_deficit=(1 << 30)-mass, state_was_modified=False, external_action_executed=False,
            action_stable_to_weight_rounding_at_same_q30_belief=stable,
            largest_coefficient_abs=max(abs(float(x)) for x in alpha.ravel()))
        for key, value in expected.items():
            assert d[key] == value, (index, key, d[key], value)
        receipt = call["native_receipt"]
        assert call["status"] == 0 and receipt["status"] == "returned" and receipt["termination_confirmed"]
        assert receipt["values"] == [0] and receipt["artifact"]["sha256"] == runtime["record"]["native_image"]["sha256"]
        assert len(receipt["buffers"]) == 2
        for buffer in receipt["buffers"]:
            field = "config" if buffer["argument"] == 0 else "after"
            assert buffer["argument"] in (0, 1)
            assert buffer["kind"] == ("readbuf" if field == "config" else "mutbuf")
            assert buffer["sha256"] == buffer["artifact"]["sha256"] == call[field]["sha256"]
            assert buffer["byte_length"] == call[field]["bytes"]
            refs.append(buffer["sha256"])
        checks.append(dict(index=index, cursor=item["cursor"], horizon=horizon, costly=label == "cost",
            selected_row=winner, action=action, value=str(values[winner]), rows=nr, native_scores_exact=True,
            original_posterior_unchanged=True, receipt_bound=True))
    assert set(refs) == set(payloads)
    for phase in ("main", "cold"):
        directory = source/("native_"+phase)
        for name, kind in (("ndu_alpha_q30.so", "native_image"), ("ndu_alpha_q30.hepta", "source")):
            data = (directory/name).read_bytes()
            assert {"bytes": len(data), "sha256": sha(data)} == runtime["record"][kind]
        closed = load(directory/"closed.json")
        assert closed["closed"] and not closed["active"] and not closed["blocked"]
    # Exercise the qualified historic binding with a transport that cannot invoke.
    module_name = "tools.hcsn.ndu_alpha_native_20261231._review_snapshot"
    spec = importlib.util.spec_from_file_location(module_name, binding_snapshot)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    assert sha(binding_snapshot.read_bytes()) == runtime["record"]["binding_sha256"]

    class NeverInvoke:
        receipt = load(source/"native_main/build_receipt.json")
        attempts = 0

        def query(self, *args):
            self.attempts += 1
            raise AssertionError("independent review must not invoke native code")

    transport = NeverInvoke()
    assert module.runtime_identity(transport)[0] == runtime["runtime_id"]
    bound = module.BoundNDUHead((source/"head.npz").read_bytes(), bank, runtime["runtime_id"])
    rejections = []
    for field in ("model_id", "weights_id", "config_id", "runtime_id", "scorer_runtime"):
        candidate = bound if field != "scorer_runtime" else module.BoundNDUHead(bound.weights, bank, "0"*64)
        state = states[0] if field == "scorer_runtime" else replace(states[0], **{field: "0"*64})
        try:
            candidate.query(transport, state, 2)
        except ValueError as error:
            rejections.append(dict(field=field, error=str(error)))
        else:
            raise AssertionError("stale identity admitted")
    assert transport.attempts == 0
    required = ["tools.hcsn.numeric_belief_20261231.model", "tools.hcsn.numeric_belief_native_20261231.hia_loader",
        "tools.hcsn.numeric_belief_native_20261231.native_f32_patch_adapter", "tools.hcsn.regime_belief_native_20261231.native_regime"]
    missing = [name for name in required if name not in runtime["record"]["dependencies"]]
    report = dict(schema="hepta.ndu-native-independent-review.v1",
        status="numeric_records_passed_with_source_closure_gap" if missing else "passed",
        reviewed_utc=datetime.now(timezone.utc).isoformat(), review_source_sha256=sha(Path(__file__).read_bytes()),
        protocol_sha256=sha((source/"PROTOCOL.json").read_bytes()), result_sha256=sha((source/"RESULT.json").read_bytes()),
        qualified_binding_sha256=sha(binding_snapshot.read_bytes()), runtime_id=runtime["runtime_id"],
        retained_owned_native_calls=len(checks), new_native_calls=0, new_scientific_samples=0,
        returned_buffer_refs=len(refs), unique_returned_payloads=len(payloads), numeric_mismatches=0,
        five_independent_old_identity_rejections=rejections, transport_invoke_attempts=0,
        cold_decision_identical=True, runtime_dependency_omissions=missing,
        f32_weight_count=count, changed_f32_words=changed, edited_weight_l2_squared=str(squared),
        observations=checks,
        scope=("Exact retained bytes and decisions; known host-source closure gap retained; " if missing else
               "Exact retained bytes and decisions; declared host-source dependency manifest checked; ")+
              "not a filtering-error bound, authority or task-quality result.")
    (output/"REVIEW_RESULT.json").write_text(json.dumps(report, indent=2, ensure_ascii=False)+"\n")
    print(json.dumps({key: value for key, value in report.items() if key != "observations"}, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--binding-snapshot", type=Path, default=Path(__file__).with_name("qualified_binding_01.py"))
    args = parser.parse_args()
    run(args.input, args.output, args.binding_snapshot)
