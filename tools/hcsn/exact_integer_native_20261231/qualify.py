"""Frozen native arithmetic qualification on retained exact CPU input streams."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import time

from . import raw
from ..exact_integer_belief_20261231 import codec, model, oracle
from ..numeric_belief_native_20261231 import hia_loader, native_f32_patch_adapter

PIN = "4959d90065628ef211531e7272e74d4f980d11b3"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write("\n")


def patch(data, offset, value):
    result = bytearray(data)
    struct.pack_into("<I", result, offset, value)
    return bytes(result)


def sources():
    root = Path(__file__).resolve().parents[3]
    paths = set(Path(__file__).parent.glob("*.py")) | set(Path(__file__).parent.glob("*.hepta"))
    for module in (codec, model, oracle, model.floating, hia_loader, native_f32_patch_adapter):
        paths.add(Path(module.__file__))
    return {str(path.relative_to(root)): sha(path.read_bytes()) for path in sorted(paths)}


def cases():
    c = raw.pack_config([49152], [8192], 4)
    s = raw.pack_state([17, 5], 4)
    result = []
    def add(name, config, state, observation, status):
        result.append(dict(name=name, config_hex=config.hex(), state_hex=state.hex(),
                           observation=observation, expected_status=status))
    add("genesis-asymmetric-emission-only", c, s, 0, 0)
    add("ordinary-transition-and-emission", c, patch(s, 12, 7), 1, 0)
    add("minimal-channel-max-hazard-carry", raw.pack_config([1], [32768], 4),
        raw.pack_state([(1 << 96)-1, (1 << 64)+9], 4, 2), 1, 0)
    add("maximum-channel-static-carry", raw.pack_config([65535], [0], 4),
        raw.pack_state([(1 << 96)-1, 1], 4, 1), 1, 0)
    add("mixed-bank-long-carry", raw.pack_config([1, 65535, 32769], [0, 32768, 12345], 8),
        raw.pack_state([(1 << 224)-i for i in range(1, 7)], 8, 4), 1, 0)
    add("maximum-layout-full-carry", raw.pack_config([65535]*64, [32768]*64, 1023),
        raw.pack_state([(1 << (32*1022))-1]*128, 1023, 1), 1, 0)
    add("last-admitted-clock", c, patch(s, 12, 0xfffffffe), 0, 0)
    c2 = raw.pack_config([49152, 32769], [0, 16384], 4)
    s2 = raw.pack_state([1, 2, 3, 4], 4, 1)
    for name, cc, ss, ob, status in (
        ("short-config", c[:11], s, 1, 10),
        ("short-state", c, s[:15], 1, 10),
        ("config-magic", b"XXXX"+c[4:], s, 1, 10),
        ("state-magic", c, b"XXXX"+s[4:], 1, 10),
        ("zero-k", patch(c, 4, 0), patch(s, 4, 0), 1, 10),
        ("excess-k", patch(c, 4, 65), patch(s, 4, 65), 1, 10),
        ("one-limb", patch(c, 8, 1), patch(s, 8, 1), 1, 10),
        ("excess-limbs", patch(c, 8, 1024), patch(s, 8, 1024), 1, 10),
        ("dimension-mismatch", patch(c, 4, 2), s, 1, 10),
        ("config-extra", c+b"x", s, 1, 10),
        ("state-short", c, s[:-1], 1, 10),
        ("invalid-observation", c, s, 2, 10),
        ("late-zero-channel", patch(c2, 20, 0), s2, 1, 11),
        ("late-excess-channel", patch(c2, 20, 65536), s2, 1, 11),
        ("late-excess-hazard", patch(c2, 24, 32769), s2, 1, 11),
        ("late-zero-component", c2, raw.pack_state([1, 2, 3, 0], 4, 1), 1, 12),
        ("late-capacity-boundary", c2, raw.pack_state([1, 2, 3, 1 << 96], 4, 1), 1, 13),
        ("exhausted-clock", c, patch(s, 12, 0xffffffff), 1, 14),
        ("clock-before-parameters", patch(c, 12, 0), patch(s, 12, 0xffffffff), 1, 14),
        ("parameters-before-mass", patch(c2, 20, 0), raw.pack_state([0, 2, 3, 4], 4), 1, 11),
        ("early-capacity-before-late-zero", c2, raw.pack_state([1 << 96, 2, 3, 0], 4), 1, 13),
        ("early-zero-before-late-capacity", c2, raw.pack_state([0, 2, 3, 1 << 96], 4), 1, 12),
    ):
        add(name, cc, ss, ob, status)
    return result


def capture(native):
    result = {}
    for call in native.calls:
        for item in call["native_receipt"]["buffers"]:
            data = native.service.store.get(item["artifact"])[0]
            assert sha(data) == item["sha256"] and len(data) == item["byte_length"]
            result[sha(data)] = data.hex()
    return result


def retain(work, target):
    target.mkdir()
    for path in work.iterdir():
        if path.is_file() and path.suffix in (".json", ".jsonl", ".hepta", ".so"):
            shutil.copyfile(path, target/path.name)


def cpu_envelope(payload):
    return codec.envelope(payload)


def verify_native_result(config, before, observation, code, after):
    """CPU codec is a separately authored ABI implementation, frozen beforehand."""
    expected = codec.reference_step(config, before, observation)
    assert (code, after) == expected
    if code:
        assert after == before


def cold(hepta, output, work):
    protocol = json.loads((output/"PROTOCOL.json").read_text())
    assert sources() == protocol["sources"]
    spec = protocol["cold"]
    config = bytes.fromhex(spec["config_hex"])
    before = bytes.fromhex(spec["before_hex"])
    expected = bytes.fromhex(spec["expected_hex"])
    with raw.NativeExactBank(hepta, work) as native:
        try:
            code, after, _ = native.step(config, before, spec["observation"], "exact/cold/dense64/33")
            verify_native_result(config, before, spec["observation"], code, after)
            assert code == 0 and after == expected
        finally:
            save(output/"COLD_CALLS.json", native.calls)
            save(output/"COLD_PAYLOADS.json", capture(native))
    retain(work, output/"cold_native")
    closure = json.loads((work/"closed.json").read_text())
    assert closure["closed"] and not closure["active"] and not closure["blocked"]
    save(output/"COLD_RESULT.json", dict(status="passed", owned_native_calls=1,
        before_sha256=sha(before), after_sha256=sha(after), cursor=33, closure=closure))


def run(hepta, cpu, output, work):
    started = time.monotonic()
    output.mkdir(parents=True, exist_ok=False)
    assert subprocess.check_output(["git", "-C", str(hepta), "rev-parse", "HEAD"], text=True).strip() == PIN
    assert not subprocess.check_output(["git", "-C", str(hepta), "status", "--porcelain"], text=True).strip()
    cpu_protocol = json.loads((cpu/"PROTOCOL.json").read_text())
    cpu_result = json.loads((cpu/"RESULT.json").read_text())
    assert cpu_result["status"] == "passed" and cpu_result["exact_prefixes"] == 113
    assert sha((cpu/"PROTOCOL.json").read_bytes()) == cpu_result["protocol_sha256"]
    root = Path(__file__).resolve().parents[3]
    for path, digest in cpu_protocol["sources"].items():
        assert sha((root/path).read_bytes()) == digest
    profiles, banks, traces = {}, {}, {}
    for name in ("dense64", "reversal"):
        spec = cpu_protocol["profiles"][name]
        weights = (cpu/(name+".npz")).read_bytes()
        bank = model.ExactBank(weights, spec["limbs"], spec["max_steps"])
        assert bank.weights_id == spec["weights_sha256"] and bank.config_id == spec["config_id"]
        trace_raw = (cpu/(name+".trace.json")).read_bytes()
        trace = json.loads(trace_raw)
        assert len(trace) == spec["max_steps"] and [r["observation"] for r in trace] == spec["observations"]
        for row in trace:
            assert sha(bytes.fromhex(row["payload_hex"])) == row["payload_sha256"]
        banks[name], traces[name] = bank, trace
        profiles[name] = dict(spec, trace_sha256=sha(trace_raw), initial_payload_hex=bank.genesis.hex())
        (output/(name+".npz")).write_bytes(weights)
        (output/(name+".cpu_trace.json")).write_bytes(trace_raw)
        (output/(name+".config.bin")).write_bytes(bank.config)
    (output/"CPU_PROTOCOL.json").write_bytes((cpu/"PROTOCOL.json").read_bytes())
    (output/"CPU_RESULT.json").write_bytes((cpu/"RESULT.json").read_bytes())
    plan, pins = cases(), sources()
    payload32 = bytes.fromhex(traces["dense64"][31]["payload_hex"])
    payload33 = bytes.fromhex(traces["dense64"][32]["payload_hex"])
    before = cpu_envelope(payload32)
    expected = payload33+payload33[16:]
    protocol = dict(schema="hepta.exact-integer-native-qualification.v1", run_id=output.name,
        frozen_utc=datetime.now(timezone.utc).isoformat(), hepta_head=PIN, sources=pins,
        cpu_protocol_sha256=sha((cpu/"PROTOCOL.json").read_bytes()),
        cpu_result_sha256=sha((cpu/"RESULT.json").read_bytes()), profiles=profiles, raw_cases=plan,
        cold=dict(config_hex=banks["dense64"].config.hex(), before_hex=before.hex(),
            expected_hex=expected.hex(), observation=(traces["dense64"][32]["observation"]+1)//2),
        planned_owned_native_calls=len(plan)+113+1, planned_prefixes=113, planned_cold_calls=1,
        independent_checks="previously frozen CPU payloads, independent CPU codec, full F32 Fraction oracle",
        rejected_bytes="entire mutable envelope unchanged", scientific_samples=0, gradient_steps=0,
        optimizer_steps=0, production_adoption=False,
        prior_pilot=dict(owned_calls_reported=1, status="returned passed before ephemeral filesystem reset",
            original_logs_available=False, included_in_this_run=False),
        counts_exclude_service_admission_cases=True)
    save(output/"PROTOCOL.json", protocol)
    checks, histories = [], {}
    with raw.NativeExactBank(hepta, work) as native:
        try:
            for item in plan:
                config = bytes.fromhex(item["config_hex"])
                state = bytes.fromhex(item["state_hex"])
                code, after, _ = native.step(config, state, item["observation"], "exact/raw/"+item["name"])
                assert code == item["expected_status"]
                verify_native_result(config, state, item["observation"], code, after)
                checks.append(dict(name=item["name"], status=code, exact_bytes=True,
                    unchanged_on_rejection=(after == state) if code else None,
                    input_sha256=sha(state), output_sha256=sha(after)))
            for name, bank in banks.items():
                state, joint = cpu_envelope(bank.genesis), oracle.initial(bank.model)
                history = []
                for index, row in enumerate(traces[name]):
                    sign = row["observation"]
                    code, after, _ = native.step(bank.config, state, (sign+1)//2,
                        "exact/"+name+"/"+str(index+1))
                    verify_native_result(bank.config, state, (sign+1)//2, code, after)
                    assert code == 0
                    payload = bytes.fromhex(row["payload_hex"])
                    assert after == payload+payload[16:]
                    joint, evidence = oracle.step(bank.model, joint, index, sign)
                    parsed = raw.unpack_state(after)
                    actual_joint = tuple(Fraction(value, sum(parsed["masses"])) for value in parsed["masses"])
                    assert actual_joint == joint and str(evidence) == row["conditional_evidence"]
                    assert parsed["cursor"] == index+1 and all(x > 0 for x in parsed["masses"])
                    history.append(dict(cursor=index+1, observation=sign, payload_sha256=sha(payload),
                        envelope_sha256=sha(after), joint_sha256=sha(model.canonical([str(x) for x in joint])),
                        conditional_evidence=str(evidence), exact_stored_cpu_bytes=True, exact_fraction_joint=True))
                    state = after
                histories[name] = history
            build = native.receipt
        finally:
            save(output/"CALLS.json", native.calls)
            save(output/"PAYLOADS.json", capture(native))
            save(output/"CHECKS.json", checks)
            save(output/"HISTORIES.json", histories)
    retain(work, output/"native")
    closure = json.loads((work/"closed.json").read_text())
    assert closure["closed"] and not closure["active"] and not closure["blocked"]
    process = subprocess.run([sys.executable, "-B", "-m", __package__+".qualify", "--cold",
        "--hepta", str(hepta), "--cpu", str(cpu), "--output", str(output), "--work", str(work)+"-cold"],
        cwd=root, text=True, capture_output=True, timeout=120)
    (output/"cold.stdout").write_text(process.stdout)
    (output/"cold.stderr").write_text(process.stderr)
    assert process.returncode == 0, process.stderr
    assert sources() == pins
    result = dict(schema="hepta.exact-integer-native-result.v1", status="passed", run_id=output.name,
        completed_utc=datetime.now(timezone.utc).isoformat(), protocol_sha256=sha((output/"PROTOCOL.json").read_bytes()),
        owned_native_calls=len(native.calls)+1, raw_boundary_calls=len(plan), raw_rejections=sum(c["status"]!=0 for c in checks),
        exact_prefixes=113, cold_owned_calls=1, exact_fraction_joint_mismatches=0, exact_payload_mismatches=0,
        source=build["source"], image=build["native_image"], closure=closure,
        elapsed_seconds=time.monotonic()-started, scientific_samples=0, gradient_steps=0,
        optimizer_steps=0, production_adoption=False,
        scope="bounded integer arithmetic; retained historical inputs; no new task quality claim")
    save(output/"RESULT.json", result)
    save(output/"FROZEN.json", {str(p.relative_to(output)):dict(bytes=p.stat().st_size,sha256=sha(p.read_bytes()))
        for p in sorted(output.rglob("*")) if p.is_file()})
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("hepta", "cpu", "output", "work"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--cold", action="store_true")
    args = parser.parse_args()
    try:
        cold(args.hepta, args.output, args.work) if args.cold else run(args.hepta, args.cpu, args.output, args.work)
    except BaseException as error:
        if args.output.is_dir():
            save(args.output/("COLD_FAILURE.json" if args.cold else "FAILURE.json"),
                 dict(type=type(error).__name__, error=str(error)))
        raise
