"""Read-only independent audit of retained exact-integer HIA calls.

No NativeProgram is constructed. The author-independent frozen CPU integer
codec and normalized Fraction matrix oracle check the actual returned bytes.
"""
import argparse
from datetime import datetime, timezone
from fractions import Fraction as F
import json
from pathlib import Path
import zipfile

from tools.hcsn.exact_integer_belief_20261231 import codec, oracle
from tools.hcsn.exact_integer_belief_20261231.model import ExactBank, canonical, sha
from tools.hcsn.exact_integer_native_20261231 import build


def save(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2)+"\n")


def run(source_archive, output):
    output.mkdir(parents=True, exist_ok=False)
    root = Path(__file__).resolve().parents[2]
    with zipfile.ZipFile(source_archive) as archive:
        assert archive.testzip() is None
        files = {name: archive.read(name) for name in archive.namelist()}
    def load(name):
        return json.loads(files[name])
    freeze, protocol, result = [load(name) for name in ("FROZEN.json", "PROTOCOL.json", "RESULT.json")]
    for name, record in freeze.items():
        assert len(files[name]) == record["bytes"] and sha(files[name]) == record["sha256"]
    assert sha(files["PROTOCOL.json"]) == result["protocol_sha256"]
    assert sha(files["CPU_PROTOCOL.json"]) == protocol["cpu_protocol_sha256"]
    assert sha(files["CPU_RESULT.json"]) == protocol["cpu_result_sha256"]
    for name, digest in protocol["sources"].items():
        assert sha((root/name).read_bytes()) == digest
    generated = build.source().encode()
    assert generated == files["native/exact_bank_step.hepta"] == files["cold_native/exact_bank_step.hepta"]
    assert sha(generated) == result["source"]["sha256"]
    for phase in ("native", "cold_native"):
        assert sha(files[phase+"/exact_bank_step.so"]) == result["image"]["sha256"]
        receipt = load(phase+"/build_receipt.json")
        assert receipt["native_image"] == result["image"] and receipt["source"] == result["source"]
        closure = load(phase+"/closed.json")
        assert closure["closed"] and not closure["active"] and not closure["blocked"]
    payloads = load("PAYLOADS.json")
    for digest, value in load("COLD_PAYLOADS.json").items():
        assert digest not in payloads or value == payloads[digest]
        payloads[digest] = value
    payloads = {digest: bytes.fromhex(value) for digest, value in payloads.items()}
    assert all(sha(value) == digest for digest, value in payloads.items())
    main_calls, cold_calls = load("CALLS.json"), load("COLD_CALLS.json")
    assert len(main_calls) == 142 and len(cold_calls) == 1
    refs, observations = [], []
    def check(call, config, before, expected_status, name):
        assert call["config"] == dict(bytes=len(config), sha256=sha(config))
        assert call["before"] == dict(bytes=len(before), sha256=sha(before))
        after = payloads[call["after"]["sha256"]]
        assert len(after) == call["after"]["bytes"]
        status, expected = codec.reference_step(config, before, call["observation"])
        assert call["status"] == status == expected_status and after == expected
        if status:
            assert after == before
        receipt = call["native_receipt"]
        assert receipt["status"] == "returned" and receipt["termination_confirmed"] and receipt["values"] == [status]
        assert receipt["artifact"]["sha256"] == result["image"]["sha256"]
        assert len(receipt["buffers"]) == 2 and {b["argument"] for b in receipt["buffers"]} == {0, 1}
        for buffer in receipt["buffers"]:
            key = "config" if buffer["argument"] == 0 else "after"
            assert buffer["kind"] == ("readbuf" if key == "config" else "mutbuf")
            assert buffer["sha256"] == buffer["artifact"]["sha256"] == call[key]["sha256"]
            assert buffer["byte_length"] == call[key]["bytes"]
            assert payloads[buffer["sha256"]] == (config if key == "config" else after)
            refs.append(buffer["sha256"])
        observations.append(dict(name=name, status=status, before_sha256=sha(before), after_sha256=sha(after),
            exact_bytes=True, full_rejected_envelope_unchanged=True if status else None))
        return after
    cases, checks = protocol["raw_cases"], load("CHECKS.json")
    assert len(cases) == len(checks) == 29
    for index, case in enumerate(cases):
        call = main_calls[index]
        assert call["observation"] == case["observation"]
        before, config = bytes.fromhex(case["state_hex"]), bytes.fromhex(case["config_hex"])
        after = check(call, config, before, case["expected_status"], case["name"])
        assert checks[index]["input_sha256"] == sha(before) and checks[index]["output_sha256"] == sha(after)
    histories, prefix_count, profile_results = load("HISTORIES.json"), 0, {}
    offset = len(cases)
    for name, profile in protocol["profiles"].items():
        bank = ExactBank(files[name+".npz"], profile["limbs"], profile["max_steps"])
        for key, value in dict(model_id=bank.model_id, weights_sha256=bank.weights_id,
                config_id=bank.config_id, budget_id=bank.budget_id).items():
            assert profile[key] == value
        assert bytes.fromhex(profile["initial_payload_hex"]) == bank.genesis
        assert sha(bank.genesis) == profile["initial_payload_sha256"]
        assert files[name+".config.bin"] == bank.config
        assert sha(files[name+".cpu_trace.json"]) == profile["trace_sha256"]
        traces = load(name+".cpu_trace.json")
        before = codec.envelope(bank.genesis)
        joint = oracle.initial(bank.model)
        old_mass = sum(bank.initial_masses)
        highest = 0
        for index, sign in enumerate(profile["observations"]):
            call = main_calls[offset+index]
            assert call["observation"] == (sign+1)//2
            after = check(call, bank.config, before, 0, name+"/"+str(index+1))
            payload = after[:len(bank.genesis)]
            k, limbs, cursor, masses = codec.decode_payload(payload)
            assert (k, limbs, cursor) == (bank.k, bank.limbs, index+1)
            assert after[len(payload):] == payload[16:]
            joint, evidence = oracle.step(bank.model, joint, index, sign)
            actual = tuple(F(value, sum(masses)) for value in masses)
            assert actual == joint and all(value > 0 for value in masses)
            assert F(sum(masses), old_mass*(codec.D if index == 0 else codec.D**2)) == evidence
            old_mass = sum(masses)
            joint_sha = sha(canonical([str(value) for value in joint]))
            trace, history = traces[index], histories[name][index]
            assert bytes.fromhex(trace["payload_hex"]) == payload
            assert trace["payload_sha256"] == history["payload_sha256"] == sha(payload)
            assert trace["fraction_joint_sha256"] == history["joint_sha256"] == joint_sha
            assert trace["conditional_evidence"] == history["conditional_evidence"] == str(evidence)
            assert history["envelope_sha256"] == sha(after)
            highest = max(highest, max(value.bit_length() for value in masses))
            before = after
        offset += len(traces)
        prefix_count += len(traces)
        profile_results[name] = dict(prefixes=len(traces), max_integer_bits=highest,
            final_plus=str(sum(joint[::2], F(0))), all_components_positive=True, exact_joint_and_evidence=True)
    assert offset == len(main_calls) and prefix_count == 113
    assert profile_results["reversal"]["final_plus"] == "1/4"
    cold = protocol["cold"]
    config, before = bytes.fromhex(cold["config_hex"]), bytes.fromhex(cold["before_hex"])
    assert cold_calls[0]["observation"] == cold["observation"]
    after = check(cold_calls[0], config, before, 0, "cold/dense64/33")
    assert after == bytes.fromhex(cold["expected_hex"])
    assert sha(after) == load("COLD_RESULT.json")["after_sha256"]
    assert sha(before) == load("COLD_RESULT.json")["before_sha256"]
    assert sha(after) in {call["after"]["sha256"] for call in main_calls[29:]}
    assert set(refs) == set(payloads)
    # Exact universal carry/address bounds, separate from the finite examples.
    limb_base, coefficient_sum = 1 << 32, codec.D*(codec.D-1)
    intermediate_max = coefficient_sum*limb_base-1
    assert intermediate_max < 1 << 64
    assert 16+16*64*1023 == 1047568 < 1048576
    assert sha(build.source().encode()) == result["source"]["sha256"]
    report = dict(schema="hepta.exact-native-independent-review.v1", status="passed",
        reviewed_utc=datetime.now(timezone.utc).isoformat(), review_source_sha256=sha(Path(__file__).read_bytes()),
        source_archive_sha256=sha(source_archive.read_bytes()), protocol_sha256=sha(files["PROTOCOL.json"]),
        original_result_sha256=sha(files["RESULT.json"]), source=result["source"], image=result["image"],
        retained_owned_native_calls=143, returned_buffer_refs=len(refs), unique_payloads=len(payloads),
        raw_boundary_calls=29, exact_rejections=sum(case["expected_status"] != 0 for case in cases),
        exact_prefixes=prefix_count, profile_results=profile_results, cold_bytes_match_existing_prefix=True,
        new_native_calls=0, new_scientific_samples=0, full_envelope_mismatches=0,
        max_u64_intermediate_bound=str(intermediate_max), u64_margin=str((1 << 64)-1-intermediate_max),
        max_envelope_bytes=1047568, generated_source_identical=True,
        scope="raw finite ABI and retained numerical results; no crash-atomicity, owner authority or typed-cell qualification",
        calls=observations)
    save(output/"REVIEW_RESULT.json", report)
    print(json.dumps({key: value for key, value in report.items() if key != "calls"}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    run(arguments.source_archive, arguments.output)
