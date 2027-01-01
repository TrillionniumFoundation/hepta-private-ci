"""Freeze then qualify the new HIA projection on bounded, fixed inputs."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

from . import build, cases, raw
from ..numeric_belief_native_20261231 import build_bayes_q30, hia_loader, native_f32_patch_adapter

PIN = "4959d90065628ef211531e7272e74d4f980d11b3"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write("\n")


def sources():
    root = Path(__file__).resolve().parents[3]
    paths = set(Path(__file__).parent.glob("*.py")) | set(Path(__file__).parent.glob("*.hepta"))
    for module in (build_bayes_q30, hia_loader, native_f32_patch_adapter):
        paths.add(Path(module.__file__))
    return {str(p.relative_to(root)): sha(p.read_bytes()) for p in sorted(paths)}


def check_pin(hepta):
    head = subprocess.check_output(["git", "-C", str(hepta), "rev-parse", "HEAD"], text=True).strip()
    if head != PIN:
        raise ValueError("projection compiler pin changed: "+head)


def retain(work, target):
    target.mkdir()
    for path in work.iterdir():
        if path.is_file() and path.suffix in (".json", ".jsonl", ".hepta", ".so"):
            shutil.copyfile(path, target/path.name)


def capture(native):
    result = {}
    for call in native.calls:
        for item in call["native_receipt"]["buffers"]:
            data = native.service.store.get(item["artifact"])[0]
            assert sha(data) == item["sha256"] and len(data) == item["byte_length"]
            result[sha(data)] = data.hex()
    return result


def fraction_hex(value):
    return dict(numerator_hex=hex(value.numerator), denominator_hex=hex(value.denominator))


def verify(item, code, after):
    payload, before = bytes.fromhex(item["input_hex"]), bytes.fromhex(item["before_hex"])
    expected_code, expected = raw.reference(payload, before)
    assert code == expected_code == item["expected_status"]
    assert after == expected and sha(after) == item["expected_sha256"]
    record = dict(name=item["name"], status=code, input_sha256=sha(payload), output_sha256=sha(after),
                  exact_oracle_bytes=True, unchanged_on_rejection=(after == before) if code else None)
    if code:
        return record
    k, limbs, cursor, masses = raw.parse_input(payload)
    ok, ol, ot, q = raw.parse_output(after)
    assert (ok, ol, ot) == (k, limbs, cursor)
    total, quantized = sum(masses), sum(q)
    assert all(qi*total <= raw.Q30*mi < (qi+1)*total for mi, qi in zip(masses, q))
    deficit = raw.Q30-quantized
    epsilon = sum(abs(Fraction(mi, total)-Fraction(qi, quantized)) for mi, qi in zip(masses, q))
    bound = Fraction(2*deficit, raw.Q30)
    assert epsilon <= bound and 0 <= deficit < 2*k
    record.update(k=k, limbs=limbs, cursor=cursor, q=list(q), q_sum=quantized, deficit=deficit,
                  normalized_projection_l1=fraction_hex(epsilon), l1_bound=fraction_hex(bound),
                  total_bits=total.bit_length(), canonical_zero_scratch=True)
    return record


def cold(hepta, output, work):
    check_pin(hepta)
    protocol = json.loads((output/"PROTOCOL.json").read_text())
    assert sources() == protocol["sources"] and raw.RUNTIME_ID == protocol["runtime_id"]
    item = protocol["cold"]
    payload, before = bytes.fromhex(item["input_hex"]), bytes.fromhex(item["before_hex"])
    with raw.NativeProjection(hepta, work) as native:
        try:
            code, after, _ = native.project(payload, before, "exact-projection/cold/dense64/32")
            check = verify(item, code, after)
            build_receipt = native.receipt
        finally:
            save(output/"COLD_CALLS.json", native.calls)
            save(output/"COLD_PAYLOADS.json", capture(native))
    retain(work, output/"cold_native")
    closure = json.loads((work/"closed.json").read_text())
    assert closure["closed"] and not closure["active"] and not closure["blocked"]
    save(output/"COLD_RESULT.json", dict(status="passed", owned_native_calls=1,
        check=check, runtime_id=raw.RUNTIME_ID, source=build_receipt["source"],
        image=build_receipt["native_image"], closure=closure))


def run(hepta, capture_path, output, work):
    started = time.monotonic()
    check_pin(hepta)
    root = Path(__file__).resolve().parents[3]
    output.mkdir(parents=True, exist_ok=False)
    assert build.source().encode() == Path(raw.__file__).with_name("exact_project_q30.hepta").read_bytes()
    plan = cases.boundaries()+cases.retained(capture_path)
    assert len({item["name"] for item in plan}) == len(plan)
    cold_case = next(item for item in plan if item["name"] == "dense64-cursor-32")
    pins = sources()
    protocol = dict(schema="hepta.exact-integer-projection-qualification.v1", run_id=output.name,
        frozen_utc=datetime.now(timezone.utc).isoformat(), hepta_head=PIN, runtime_id=raw.RUNTIME_ID,
        sources=pins, source_capture_sha256=cases.CAPTURE_SHA256, cases=plan, cold=cold_case,
        planned_owned_native_calls=len(plan)+1, planned_cold_calls=1,
        planned_rejections=sum(item["expected_status"] != 0 for item in plan),
        max_input_bytes=523792, max_output_bytes=8720, binary_division_rounds=30,
        oracle="direct Python integer D*m//sum(m), independent of HIA long division",
        new_scientific_samples=0, gradient_steps=0, optimizer_steps=0, production_adoption=False,
        scope="raw read-only EIS1 to Q30 query projection, no recurrence or model adoption",
        counts_exclude_service_admission_cases=True, inherited_native_calls=0)
    save(output/"PROTOCOL.json", protocol)
    for relative in pins:
        target = output/"source_snapshot"/relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root/relative, target)
    shutil.copyfile(capture_path, output/"SOURCE_INPUT_CAPTURE.private.zip")
    unit = subprocess.run([sys.executable, "-B", "-m", "unittest", __package__+".test_projection", "-v"],
        cwd=root, text=True, capture_output=True, timeout=60)
    (output/"unit.stdout").write_text(unit.stdout)
    (output/"unit.stderr").write_text(unit.stderr)
    assert unit.returncode == 0, unit.stderr
    checks = []
    with raw.NativeProjection(hepta, work) as native:
        try:
            for item in plan:
                payload, before = bytes.fromhex(item["input_hex"]), bytes.fromhex(item["before_hex"])
                code, after, _ = native.project(payload, before, "exact-projection/"+item["name"])
                checks.append(verify(item, code, after))
            build_receipt = native.receipt
        finally:
            save(output/"CALLS.json", native.calls)
            save(output/"PAYLOADS.json", capture(native))
            save(output/"CHECKS.json", checks)
    retain(work, output/"native")
    closure = json.loads((work/"closed.json").read_text())
    assert closure["closed"] and not closure["active"] and not closure["blocked"]
    child = subprocess.run([sys.executable, "-B", "-m", __package__+".qualify", "--cold",
        "--hepta", str(hepta), "--capture", str(capture_path), "--output", str(output), "--work", str(work)+"-cold"],
        cwd=root, text=True, capture_output=True, timeout=180)
    (output/"cold.stdout").write_text(child.stdout)
    (output/"cold.stderr").write_text(child.stderr)
    assert child.returncode == 0, child.stderr
    cold_result = json.loads((output/"COLD_RESULT.json").read_text())
    assert cold_result["image"] == build_receipt["native_image"]
    assert cold_result["source"] == build_receipt["source"]
    assert sources() == pins
    check_pin(hepta)
    result = dict(schema="hepta.exact-integer-projection-result.v1", status="passed", run_id=output.name,
        completed_utc=datetime.now(timezone.utc).isoformat(), protocol_sha256=sha((output/"PROTOCOL.json").read_bytes()),
        owned_native_calls=len(native.calls)+1, cold_owned_calls=1, boundary_cases=len(cases.boundaries()),
        retained_or_closed_form_cases=len(plan)-len(cases.boundaries()), raw_rejections=sum(c["status"] != 0 for c in checks),
        exact_payload_mismatches=0, floor_inequality_failures=0, normalized_projection_bound_failures=0,
        readonly_input_changes=0, runtime_id=raw.RUNTIME_ID, source=build_receipt["source"],
        image=build_receipt["native_image"], closure=closure, unit_tests=6,
        elapsed_seconds=time.monotonic()-started, new_scientific_samples=0,
        gradient_steps=0, optimizer_steps=0, production_adoption=False,
        scope="new HIA integer projection only; zero quantized recurrence feedback")
    save(output/"RESULT.json", result)
    save(output/"FROZEN.json", {str(p.relative_to(output)): dict(bytes=p.stat().st_size, sha256=sha(p.read_bytes()))
        for p in sorted(output.rglob("*")) if p.is_file()})
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("hepta", "capture", "output", "work"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--cold", action="store_true")
    args = parser.parse_args()
    try:
        cold(args.hepta, args.output, args.work) if args.cold else run(args.hepta, args.capture, args.output, args.work)
    except BaseException as error:
        if args.output.is_dir():
            save(args.output/("COLD_FAILURE.json" if args.cold else "FAILURE.json"),
                 dict(type=type(error).__name__, error=str(error)))
        raise
