"""Independent exact recurrence/projection/alpha audit of retained cell calls."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction as F
import json
from pathlib import Path
import struct
import zipfile

from tools.hcsn.exact_integer_belief_20261231 import codec, oracle
from tools.hcsn.exact_integer_belief_20261231.model import ExactBank, canonical, sha
from tools.hcsn.ndu_alpha_20261231.model import NDUHead


def save(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2)+"\n")


def rational(text):
    """Independent digit-by-digit reader, with no process limit changes."""
    assert type(text) is str and 0 < len(text) <= 40000
    parts = text.split("/")
    assert len(parts) in (1,2)
    values = []
    for index, part in enumerate(parts):
        sign = -1 if index == 0 and part.startswith("-") else 1
        digits = part[1:] if sign < 0 else part
        assert digits and all("0" <= char <= "9" for char in digits)
        assert digits == "0" or not digits.startswith("0")
        value = 0
        for char in digits:
            value = 10*value+ord(char)-48
        assert value.bit_length() <= 65536
        assert sign > 0 or value > 0
        assert index == 0 or value > 1
        values.append(sign*value)
    result = F(values[0], values[1] if len(values) == 2 else 1)
    assert result.numerator == values[0] and result.denominator == (values[1] if len(values) == 2 else 1)
    return result


def display(value):
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= 4096:
        return str(value)
    return dict(numerator_bits=abs(value.numerator).bit_length(), denominator_bits=value.denominator.bit_length(),
        signed_hex_ratio_sha256=sha((format(value.numerator,"x")+"/"+format(value.denominator,"x")).encode()))


def run(source, output):
    output.mkdir(parents=True, exist_ok=False)
    with zipfile.ZipFile(source) as archive:
        assert archive.testzip() is None
        files = {name:archive.read(name) for name in archive.namelist()}
    def load(name):
        return json.loads(files[name])
    protocol, result, runtimes, freeze = [load(name) for name in
        ("PROTOCOL.json", "RESULT.json", "RUNTIMES.json", "FROZEN.json")]
    for name, record in freeze.items():
        assert len(files[name]) == record["bytes"] and sha(files[name]) == record["sha256"]
    assert sha(files["PROTOCOL.json"]) == result["protocol_sha256"]
    for role in ("integer", "alpha"):
        assert sha(canonical(runtimes[role]["record"])) == runtimes[role]["id"]
        assert runtimes[role]["id"] == result[role+"_runtime"]
        assert runtimes[role]["record"]["binding_sha256"] == protocol["sources"]["tools/hcsn/exact_integer_cell_20261231/binding.py"]
        for phase in ("native_", "cold_native_"):
            directory = phase+role
            stem = "exact_bank_step" if role == "integer" else "ndu_alpha_q30"
            assert sha(files[directory+"/"+stem+".hepta"]) == runtimes[role]["record"]["source"]["sha256"]
            assert sha(files[directory+"/"+stem+".so"]) == runtimes[role]["record"]["native_image"]["sha256"]
            receipt = load(directory+"/build_receipt.json")
            assert receipt["source"] == runtimes[role]["record"]["source"]
            assert receipt["native_image"] == runtimes[role]["record"]["native_image"]
            assert receipt["installation"] == runtimes[role]["record"]["installation"]
            closure = load(directory+"/closed.json")
            assert closure["closed"] and not closure["active"] and not closure["blocked"]
    payloads = {}
    for name in ("INTEGER_PAYLOADS.json", "ALPHA_PAYLOADS.json", "COLD_INTEGER_PAYLOADS.json", "COLD_ALPHA_PAYLOADS.json"):
        for digest, value in load(name).items():
            raw = bytes.fromhex(value)
            assert sha(raw) == digest and (digest not in payloads or payloads[digest] == raw)
            payloads[digest] = raw
    refs, records = [], []
    def receipt_check(call, config, before, after, role, status=0):
        assert call["config"] == dict(bytes=len(config), sha256=sha(config))
        assert call["before"] == dict(bytes=len(before), sha256=sha(before))
        assert call["after"] == dict(bytes=len(after), sha256=sha(after))
        receipt = call["native_receipt"]
        assert call["status"] == status and receipt["status"] == "returned" and receipt["termination_confirmed"]
        assert receipt["values"] == [status] and receipt["artifact"]["sha256"] == runtimes[role]["record"]["native_image"]["sha256"]
        assert len(receipt["buffers"]) == 2 and {item["argument"] for item in receipt["buffers"]} == {0,1}
        for item in receipt["buffers"]:
            key = "config" if item["argument"] == 0 else "after"
            assert item["kind"] == ("readbuf" if key == "config" else "mutbuf")
            assert item["sha256"] == item["artifact"]["sha256"] == call[key]["sha256"]
            assert item["byte_length"] == call[key]["bytes"]
            assert payloads[item["sha256"]] == (config if key == "config" else after)
            refs.append(item["sha256"])
    banks, states, heads = {}, {}, {}
    for name, profile in protocol["profiles"].items():
        bank = ExactBank(files[name+".npz"], profile["limbs"], profile["max_steps"])
        for key, value in dict(model_id=bank.model_id, weights_sha256=bank.weights_id,
                              config_id=bank.config_id, budget_id=bank.budget_id).items():
            assert profile[key] == value
        assert sha(bank.genesis) == profile["initial_payload_sha256"]
        assert sha(files[name+".head.npz"]) == profile["head_sha256"]
        banks[name] = bank
        states[name] = {0: bank.genesis}
        head = NDUHead(files[name+".head.npz"], bank.model)
        heads[head.artifact_sha256] = head
    cost_head = NDUHead(files["costly_head.npz"], banks["dense64"].model)
    heads[cost_head.artifact_sha256] = cost_head
    assert cost_head.artifact_sha256 == protocol["costly_head_sha256"]
    calls = load("INTEGER_CALLS.json")
    assert len(calls) == result["main_recurrence_calls"]
    offset = 0
    for name, bank in banks.items():
        trace = load(name+".cpu_trace.json")
        assert sha(files[name+".cpu_trace.json"]) == protocol["profiles"][name]["trace_sha256"]
        payload, joint = bank.genesis, oracle.initial(bank.model)
        old_mass = sum(bank.initial_masses)
        for index, sign in enumerate(protocol["profiles"][name]["observations"]):
            call = calls[offset+index]
            assert call["observation"] == (sign+1)//2
            before = codec.envelope(payload)
            status, expected = codec.reference_step(bank.config, before, call["observation"])
            after = payloads[call["after"]["sha256"]]
            assert status == 0 and after == expected
            receipt_check(call, bank.config, before, after, "integer")
            payload = after[:len(bank.genesis)]
            assert payload == bytes.fromhex(trace[index]["payload_hex"])
            k, limbs, cursor, masses = codec.decode_payload(payload)
            assert (k, limbs, cursor) == (bank.k, bank.limbs, index+1)
            joint, evidence = oracle.step(bank.model, joint, index, sign)
            assert tuple(F(value, sum(masses)) for value in masses) == joint
            assert F(sum(masses), old_mass*(codec.D if index == 0 else codec.D**2)) == evidence
            assert str(evidence) == trace[index]["conditional_evidence"]
            old_mass = sum(masses)
            states[name][index+1] = payload
        offset += len(trace)
    assert offset == 113
    if "additional_frozen_cases" in protocol:
        capacity = protocol["additional_frozen_cases"]["capacity"]
        bank = ExactBank(files["reversal.npz"], capacity["limbs"], capacity["max_steps"])
        banks["capacity"], states["capacity"] = bank, {0:bank.genesis}
        payload = bank.genesis
        for index, sign in enumerate(capacity["observations"]):
            call = calls[offset+index]
            assert call["observation"] == (sign+1)//2
            before = codec.envelope(payload)
            status, after = codec.reference_step(bank.config, before, call["observation"])
            assert status == 0 and after == payloads[call["after"]["sha256"]]
            receipt_check(call, bank.config, before, after, "integer")
            payload = after[:len(payload)]
            states["capacity"][index+1] = payload
        assert payload == bytes.fromhex(load("capacity.state.json")["payload_hex"])
        offset += len(capacity["observations"])
        call = calls[offset]
        before = codec.envelope(payload)
        status, after = codec.reference_step(bank.config, before, call["observation"])
        assert status == 13 and after == before == payloads[call["after"]["sha256"]]
        receipt_check(call, bank.config, before, after, "integer", 13)
        offset += 1
        long = protocol["additional_frozen_cases"]["long_readout"]
        assert long["origin"] == "closed-form synthetic exact state, not 1023 native updates"
        bank = ExactBank(files["long.npz"], long["limbs"], long["max_steps"])
        assert bank.weights_id == long["weights_sha256"]
        assert bank.probabilities == (65535,) and bank.hazards == (0,) and bank.initial_masses == (1,1)
        cursor = long["cursor"]
        masses = (65535**cursor*codec.D**(cursor-1), codec.D**(cursor-1))
        payload = codec.encode_payload(masses, bank.k, bank.limbs, cursor)
        assert payload == bytes.fromhex(load("long.state.json")["payload_hex"])
        name = "synthetic-closed-form-long-state"
        banks[name], states[name] = bank, {cursor:payload}
        head = NDUHead(files["long.head.npz"], bank.model)
        assert head.artifact_sha256 == long["head_sha256"]
        heads[head.artifact_sha256] = head
    assert offset == len(calls)
    cold_integer = load("COLD_INTEGER_CALLS.json")
    assert len(cold_integer) == 1
    cold_state = json.loads(files["dense64.state32.json"])
    before_payload = bytes.fromhex(cold_state["payload_hex"])
    assert before_payload == states["dense64"][32]
    before = codec.envelope(before_payload)
    cold_call = cold_integer[0]
    status, after = codec.reference_step(banks["dense64"].config, before, cold_call["observation"])
    assert status == 0 and after == payloads[cold_call["after"]["sha256"]]
    assert after[:len(before_payload)] == states["dense64"][33]
    receipt_check(cold_call, banks["dense64"].config, before, after, "integer")
    decisions = load("DECISIONS.json")
    alpha_calls = load("ALPHA_CALLS.json")
    assert len(decisions) == len(alpha_calls) == result["main_readout_calls"]
    cold_result = load("COLD_RESULT.json")
    cold_alpha = load("COLD_ALPHA_CALLS.json")
    assert len(cold_alpha) == 1
    cold_decision = cold_result["decision"]
    combined = list(zip(alpha_calls, decisions))+[(cold_alpha[0], dict(profile="dense64", decision=cold_decision))]
    budget_gaps, worst_epsilon = [], F(0)
    for index, (call, item) in enumerate(combined):
        d, name = item["decision"], item["profile"]
        bank = banks[name]
        head = heads[d["head_archive"]]
        payload = states[name][d["cursor"]]
        _, _, cursor, masses = codec.decode_payload(payload)
        assert sha(payload) == d["state_payload_sha256"]
        exact_joint = tuple(F(value, sum(masses)) for value in masses)
        projected = tuple((1 << 30)*value//sum(masses) for value in masses)
        mass = sum(projected)
        projected_joint = tuple(F(value, mass) for value in projected)
        epsilon = sum((abs(a-b) for a,b in zip(exact_joint, projected_joint)), F(0))
        epsilon_bound = F(2*((1 << 30)-mass), 1 << 30)
        assert epsilon <= epsilon_bound and epsilon == rational(d["projection_l1_error_fraction"])
        assert epsilon_bound == rational(d["projection_l1_bound_fraction"])
        worst_epsilon = max(worst_epsilon, epsilon)
        table = ("genesis" if cursor == 0 else "ordinary")+"_"+str(d["remaining_horizon"])
        assert d["table"] == table
        alpha, policies = head.weights[table], head.weights[table+"_policy"]
        rows, dim = len(alpha), 2*bank.k
        # All three qualified dyadic heads have zero coefficient-rounding error.
        assert all(value == 0 for value in head.weights[table+"_rounding"])
        matrix = [tuple(F.from_float(float(value)) for value in row) for row in alpha]
        coefficients = [int((value+8)*(1 << 24)) for row in matrix for value in row]
        assert all((value*(1 << 24)).denominator == 1 for row in matrix for value in row)
        config = b"NAC1"+struct.pack("<III", dim, rows, int(cursor > 0))+struct.pack("<"+"I"*len(coefficients), *coefficients)
        prefix = b"NAS1"+struct.pack("<III", dim, rows, cursor)+struct.pack("<"+"I"*dim, *projected)
        before = prefix+b"\xa5"*(rows*8+4)
        after = payloads[call["after"]["sha256"]]
        assert len(after) == len(before) and after[:len(prefix)] == prefix
        scores = struct.unpack_from("<"+"Q"*rows, after, len(prefix))
        expected_scores = [sum(a*b for a,b in zip(coefficients[row*dim:(row+1)*dim], projected)) for row in range(rows)]
        assert list(scores) == expected_scores
        selected = max(range(rows), key=lambda row:scores[row])
        assert struct.unpack_from("<I", after, len(after)-4)[0] == selected == d["selected_row"]
        receipt_check(call, config, before, after, "alpha")
        values = [sum((a*b for a,b in zip(row, projected_joint)), F(0)) for row in matrix]
        exact_values = [sum((a*b for a,b in zip(row, exact_joint)), F(0)) for row in matrix]
        radii = [(max(row)-min(row))*epsilon/2 for row in matrix]
        lower, upper = [v-r for v,r in zip(values,radii)], [v+r for v,r in zip(values,radii)]
        assert all(abs(a-b) <= r for a,b,r in zip(exact_values,values,radii))
        assert radii == [rational(value) for value in d["row_error_radius_fractions"]]
        assert rational(d["value_at_projected_belief_fraction"]) == values[selected]
        assert [rational(value) for value in d["optimal_value_interval_at_exact_belief"]] == [max(lower),max(upper)]
        assert max(lower) <= max(exact_values) <= max(upper)
        regret = max(F(0),max(upper)-lower[selected])
        assert rational(d["selected_policy_regret_bound_fraction"]) == regret
        assert max(exact_values)-exact_values[selected] <= regret
        action = int(policies[selected,0])
        stable = max(lower[i] for i in range(rows) if policies[i,0] == action) > max(upper[i] for i in range(rows) if policies[i,0] != action)
        assert d["action_stable_at_exact_belief"] == stable
        if stable:
            assert all(int(policies[i,0]) == action for i,v in enumerate(exact_values) if v == max(exact_values))
        expected = dict(model_id=bank.model_id, bank_archive=bank.weights_id, bank_config=bank.config_id,
            bank_budget=bank.budget_id, bank_runtime=runtimes["integer"]["id"], scorer_runtime=runtimes["alpha"]["id"],
            head_id=head.identity, projected_mass_units=mass, projected_mass_deficit=(1 << 30)-mass,
            projected_state_sha256=sha(prefix), action=action, child_rows=policies[selected,1:].tolist(),
            kind="observe" if action == head.actions else "terminal", state_was_modified=False,
            recurrent_projection_feedback=False, external_action_executed=False)
        for key,value in expected.items():
            assert d[key] == value, (index,key)
        bits = max(value.bit_length() for value in masses)
        spare = 32*(bank.limbs-1)
        capacity = 0 if bits > spare else (2+(spare-bits-16)//32 if cursor == 0 else 1+(spare-bits)//32)
        feasible = min(head.horizon, bank.max_steps-cursor, capacity)
        if "feasible_horizon" in d:
            assert d["feasible_horizon"] == feasible and d["remaining_horizon"] <= feasible
            if d["requested_horizon"] is None:
                assert d["remaining_horizon"] == feasible
            else:
                assert d["requested_horizon"] == d["remaining_horizon"]
        if d["remaining_horizon"] > feasible:
            budget_gaps.append(dict(index=index, profile=name, cursor=cursor,
                remaining_budget=bank.max_steps-cursor, capacity_horizon=capacity,
                requested_horizon=d["remaining_horizon"], kind=d["kind"]))
        records.append(dict(index=index, profile=name, cursor=cursor, horizon=d["remaining_horizon"],
            epsilon=display(epsilon), exact_selected_value=display(exact_values[selected]),
            exact_optimal_value=display(max(exact_values)), certified_regret=display(regret), stable=stable,
            independent_feasible_horizon=feasible, requested_horizon=d.get("requested_horizon")))
    assert set(refs) == set(payloads)
    assert len(calls)+len(cold_integer)+len(combined) == result["owned_native_calls"]
    report = dict(schema="hepta.exact-cell-independent-record-review.v1",
        status="numeric_records_passed_with_planning_budget_gaps" if budget_gaps else "passed",
        reviewed_utc=datetime.now(timezone.utc).isoformat(), review_source_sha256=sha(Path(__file__).read_bytes()),
        source_archive_sha256=sha(source.read_bytes()), protocol_sha256=sha(files["PROTOCOL.json"]),
        binding_sha256=protocol["sources"]["tools/hcsn/exact_integer_cell_20261231/binding.py"],
        retained_owned_native_calls=len(calls)+len(cold_integer)+len(combined),
        exact_recurrence_calls=len(calls)+len(cold_integer), alpha_calls=len(combined),
        returned_buffer_refs=len(refs), unique_payloads=len(payloads), numeric_mismatches=0,
        exact_fraction_interval_or_regret_failures=0, budget_gaps=budget_gaps,
        worst_projection_l1_error=display(worst_epsilon), new_native_calls=0, new_scientific_samples=0,
        readout_records=records,
        scope="Exact retained numerical records; finite planning capacity and long fraction outputs checked when present.")
    save(output/"REVIEW_RESULT.json", report)
    print(json.dumps({key:value for key,value in report.items() if key != "readout_records"}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    run(arguments.source_archive, arguments.output)
