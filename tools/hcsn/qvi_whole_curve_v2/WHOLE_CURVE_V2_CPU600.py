#!/usr/bin/env python3
"""Normal CPU600 run of the four-arm whole-curve v2 menu."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import subprocess
import sys
import time
import traceback
import zipfile

INPUT_NAME = "whole_curve_v2_r369.private.zip"
INPUT_PIN = {'bytes': 611128, 'sha256': 'b7588d6ae0909364d9e5e87071767f369d96ba22afb43a4f820ac66bda012496'}
EXPECTED = {'bound/BOUND_FIXED_NATIVE_MENU.py': {'bytes': 7977, 'sha256': 'caa83f2024b7e06cd2c7f49ea6bcb078cbea9ff88ef2d42de39a00bb2c72303f'}, 'bound/MENU_V2.json': {'bytes': 1413, 'sha256': '815f8cc030aae3c709adf500aca9ed6b77e1d8167b4ad2c13651d3c6d63068c2'}, 'bound/METHODOLOGY_ZH.md': {'bytes': 5468, 'sha256': 'bb387c051c99bb2c35ef2f914db2dbcbcab1d5231f3676dd3f33f972cfa4f483'}, 'bound/QUALIFY_FIXED_MENU_V2.py': {'bytes': 9034, 'sha256': '73932970dc12b88b93756eeda966beda0054de7638cf2f57a7d888d4d0069a83'}, 'bound/README_ZH.md': {'bytes': 1426, 'sha256': '58682b9ef4fa1924f6dd7b5acced8d657138d87c2f220ff81d02765fc67f0cdb'}, 'bound/RECURRENCE_DIFF.txt': {'bytes': 3308, 'sha256': 'de64bbd6c75a4aca7a558845a5b09216818f6f8f25a2bc97dcadfd43bc78ae58'}, 'bound/V2_SOURCE_FREEZE.json': {'bytes': 1560, 'sha256': '00b921733929d19cc4dc2655148fbd4d611115da41dc0cdcd73bc2225080dbd7'}, 'bound/bound_io.py': {'bytes': 6654, 'sha256': 'cc9b1710dbd9564295b8f67c30cd1bc4657023788d580feaa8961f2cc85a2241'}, 'bound/curve_envelope.py': {'bytes': 8105, 'sha256': '02b3cd2ceac365b7615796d2ab411892aeb184148773c2a8889249d1576a319a'}, 'bound/curve_envelope_v2.py': {'bytes': 7665, 'sha256': '568a3f08ac91149c8a98da352ee281068faf16bb03c640ba5ab7b130f5788ea9'}, 'bound/dyadic_majorant.py': {'bytes': 2471, 'sha256': '7eccd91d67c1918cdd902effdb0b4b9f31ac00a3d679c1e3fe7ad18a222f0f68'}, 'bound/gain_envelopes.py': {'bytes': 1284, 'sha256': '6bf5c4acf1feef112e727d3bd4dbe0ce3a4af9c28fd01e2f99cee0c5258ea28d'}, 'bound/independent_checks.py': {'bytes': 3404, 'sha256': 'da5a89cc4689510cbc35e242b69596aa1a6dcc258347356c55e657f3d9e7ad4b'}, 'bound/kernel_certificate.py': {'bytes': 6979, 'sha256': 'c3e66a6bfd4b60f70208710ec58b08c8b66064cf2808fbd7932ac5979059390f'}, 'bound/retained_step_rule.py': {'bytes': 2498, 'sha256': 'a26992e49b2256ec5b03ac8d79967770d91a45fff99bdd646e5dfb68bac3006a'}, 'native/COMMIT_PLAN.json': {'bytes': 3544, 'sha256': '4cb5982cd4e93eeb210ccfee363d8bdcbdda302e9c41151a077b9d0b0209f49b'}, 'native/DERIVATION_AND_CONTRACT_ZH.md': {'bytes': 18800, 'sha256': 'ca2f795f3a39ff70321570dc40a9c44e319be1777a2fc213d53d7d5b71d3b858'}, 'native/ERRATUM_v1_2_1.md': {'bytes': 2070, 'sha256': 'd61a9220983d500cdd30d87bfcdedb585194f5a4329d4c245be736c1b0c84088'}, 'native/MENU.json': {'bytes': 6048, 'sha256': 'b59753aef4dbf38a43c6f6a441cc87c945c41b96ddb04545a7e08e0dc3fd6bc2'}, 'native/PACKAGE_MANIFEST.json': {'bytes': 8642, 'sha256': '31fbfd0edc0b14462ea7d91a2e46b254ea3b0b1f3b6ed6120d2fe775e0bb31bc'}, 'native/PROPOSED_GIT_LAYOUT.json': {'bytes': 1672, 'sha256': '12488cd6ee3b6b7478b165a7ad7c45531a669cb067c8bda8ec1c6e8ba5bb84e5'}, 'native/README.md': {'bytes': 3866, 'sha256': '820f20095227d6979ef606e850a75b904cc259eafd9041a1b9996ca09df4327d'}, 'native/RUN_REVIEWED.py': {'bytes': 10831, 'sha256': 'b437af560d2bc114f658740c549aff350e5499c79c20ec58d2ac12199ff2fa1c'}, 'native/STATIC_CHECK.py': {'bytes': 8892, 'sha256': 'b0220b5d0801ad011d7c94cce50768522c0984b4a7e4dc5d7b0f9f27396482dd'}, 'native/STATIC_SNAPSHOT_CHECKS.jsonl': {'bytes': 10143, 'sha256': 'd903448ea8824064562ce8f735ed6ba4264c4b8ce18a35ff9843646a1734f629'}, 'native/STATIC_SNAPSHOT_SUMMARY.json': {'bytes': 788, 'sha256': '1524b22934f5e740a8d790341c346ee3d052e00cd406d599a5bb7d94f69352af'}, 'native/TRANSPORT_ADDENDUM.md': {'bytes': 5445, 'sha256': 'd6b312d748288c8e1b54e58611e8fe6c9e9a4564639e00e47050f52ad5eaae6f'}, 'native/TRANSPORT_DELTA_REVIEW.json': {'bytes': 1509, 'sha256': '8ba61e7ac6c9c4a79800850e7f0994f6b999574e19b4026e4f40d87aeeecca26'}, 'native/TRANSPORT_MENU.json': {'bytes': 2991, 'sha256': '48a00cde8f8c59b06dacc3abece5cd895560c5cef644aadaaca932efef39d081'}, 'native/UPSTREAM_PINS.json': {'bytes': 3495, 'sha256': 'cee9925780fc8ed9d7330b70ead59cd504fa0ec617371c3a6148644e7d4be0ad'}, 'native/artifact_chunks.py': {'bytes': 4697, 'sha256': '52f5ecd3927351d25588a640a043f8ff42ab9a21477433b8b8bd5128571f0613'}, 'native/chunk_writer.rs': {'bytes': 2745, 'sha256': 'eb42a57e2fbe83d95fab00b0b748ce09c9cce8eb3d86a5e56777c3b45dad3208'}, 'native/fixtures/MANIFEST.json': {'bytes': 2692, 'sha256': '977febce240fbf5e6bf7916551f2508b3c4e4eba1cdfd9a3ff262ffa4d137c0f'}, 'native/fixtures/README.md': {'bytes': 1980, 'sha256': '0b6a9ec77cffd3852f869790501afe588393cb4f835d52fb4f11b0f659da4305'}, 'native/fixtures/TRAINED_EXPORT.json': {'bytes': 2307, 'sha256': 'f8369fed1093c149e395cb858389fba0f4016a9bd27b04dac9422e1f9e177a71'}, 'native/fixtures/development_inputs.bin': {'bytes': 240715, 'sha256': 'ea7433fb6da645255eabed3b2ef3540fdb44fcc0e01ddad47335bb6cbd8430d6'}, 'native/fixtures/holdout16.golden': {'bytes': 116400, 'sha256': 'e6d801736a500968ce56614589357055295d47011ea5cc9ec6c7beed1f13fb86'}, 'native/fixtures/teacher.hcsnq': {'bytes': 1526, 'sha256': '5b796d072b9b80a4e317132f229344f880b45e9982a4f96290caa2df3f2098de'}, 'native/fixtures/trained_anchored_folded.hcsnq': {'bytes': 1526, 'sha256': '0ceae27ca0dab28d059612fc88d395475e543f349c71c4122eafb3f1204e3f26'}, 'native/fixtures/trained_raw.hcsnq': {'bytes': 1526, 'sha256': '143327a76405958b17ccf3ea6f7c3db50b5f4f9efca4c7f339104562a7b39299'}, 'native/hcsn_qvi.rs': {'bytes': 18313, 'sha256': 'dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28'}, 'native/jet_algebra.rs': {'bytes': 1580, 'sha256': 'c0ebc609431a666a3604962513d639f037e591b74dfea4881caf18241e53d53e'}, 'native/jet_contract.rs': {'bytes': 4069, 'sha256': 'e56c1e4bb9e6fb5f09a745a5c339e17a05d6ee739a3df3b78b68572e1696d69b'}, 'native/jet_primitives.rs': {'bytes': 4042, 'sha256': '973a1e06afc975b4ea9e38e7faa6bdcdce1cd84dad1adb46a4983e29c2b22383'}, 'native/law_jet.rs': {'bytes': 3686, 'sha256': '406047f002217ecf77bb580a97616a8743bd65d809536b44b1ae963488b904b4'}, 'native/qualify.rs': {'bytes': 4628, 'sha256': 'df461687e3766ae940e2ed29c0dbca8f2600c2bac7e98fe97cdf4fcc97e0b906'}, 'native/qualify_curve.rs': {'bytes': 5982, 'sha256': '64364fe3246b11d9490215254777ce65b616601452ccc2eea9d3256d8cbf5df6'}, 'native/qualify_fixtures.rs': {'bytes': 3862, 'sha256': 'f38766a5a9fe447955c5460b2d3dd123738998aa7b65f34ea1e561e14b21e454'}, 'native/qualify_io.rs': {'bytes': 8289, 'sha256': 'cc8ad5bd49d49d6d7c503c5df4fdd0c14a2518d305374ff1632aa9287aaa5dd9'}, 'native/qualify_negative.rs': {'bytes': 4792, 'sha256': 'bac7145b0688591a535ff6489bb36d52ef90cff868ad9caacc3cda2e12f59158'}, 'native/second_jet.rs': {'bytes': 10640, 'sha256': '41f578127e8f344becf79522a0516f93c229c007cba792c5e5e47d8ef6f7b3f3'}, 'native/tangent.rs': {'bytes': 12199, 'sha256': 'daa342cf10e57e2763bef366355a8ea4dacefc046cdef2967c624c5e4a798896'}, 'saved/EXACT_V1_ROWS.jsonl': {'bytes': 1425099, 'sha256': '636981ea77e0f7d233c7e3011f82d5a93a1369b6549f81c88e1643289887a505'}, 'saved/NATIVE_FIELDS.json': {'bytes': 5784, 'sha256': '8b59b936dec9aa510584f9aa5d267ae8233c1c865345f8016cde83bbee6ac209'}}
PART, ROW_SLOTS, LOG_SLOTS = 2097152, 7, 2
SUMMARY, RECEIPT = "BOUND_SUMMARY.json", "BOUND_RUN_RECEIPT.json"
os.umask(0o077)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def write(path, raw, create=False):
    with path.open("xb" if create else "wb") as stream:
        if stream.write(raw) != len(raw):
            raise OSError("short write")
        stream.flush()
        os.fsync(stream.fileno())
    if path.read_bytes() != raw:
        raise OSError("readback mismatch: " + path.name)


def dump(path, value):
    write(path, (json.dumps(value, sort_keys=True, indent=2) + "\n").encode())


def stage_sources(stage):
    archive = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]) / INPUT_NAME
    if archive.is_symlink() or not stat.S_ISREG(archive.lstat().st_mode):
        raise ValueError("input type")
    if pin(archive.read_bytes()) != INPUT_PIN:
        raise ValueError("external input ZIP identity")
    stage.mkdir(mode=0o700)
    with zipfile.ZipFile(archive) as z:
        entries = z.infolist()
        if len(entries) != len(EXPECTED) or sorted(z.namelist()) != sorted(EXPECTED):
            raise ValueError("source member set")
        for item in entries:
            rel = PurePosixPath(item.filename)
            if (rel.is_absolute() or ".." in rel.parts or "\\" in item.filename
                    or not stat.S_ISREG(item.external_attr >> 16)
                    or item.file_size != EXPECTED[item.filename]["bytes"]):
                raise ValueError("source path/type/size")
            raw = z.read(item)
            if pin(raw) != EXPECTED[item.filename]:
                raise ValueError("source identity: " + item.filename)
            target = stage.joinpath(*rel.parts)
            target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            write(target, raw, create=True)


def collect(result, slots, work, receipt):
    names = sorted(p.name for p in result.iterdir()) if result.exists() else []
    parts = [name for name in names if name.startswith("BOUND_ROWS.")]
    if len(parts) > ROW_SLOTS or any(name != "BOUND_ROWS.part%03d.jsonl" % i for i, name in enumerate(parts)):
        raise ValueError("row sequence/slot limit")
    for i, name in enumerate(parts):
        path = result / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("row type")
        raw = path.read_bytes()
        if not 0 < len(raw) <= PART:
            raise ValueError("row physical cap")
        write(slots[i], raw)
        receipt["rows"].append({"path": name, **pin(raw), "final_newline": raw.endswith(b"\n")})
    if not (result / SUMMARY).is_file():
        raise ValueError("bound summary missing")
    raw = (result / SUMMARY).read_bytes()
    if len(raw) > PART:
        raise ValueError("summary cap")
    write(work / SUMMARY, raw)
    summary = json.loads(raw)
    receipt["original_summary"] = pin(raw)
    receipt["candidate_summary_status"] = summary["status"]
    receipt["actual_field_snapshot_used"] = any(
        item.get("completed_curves", 0) > 0 for arm, item in summary.get("arm_statistics", {}).items()
        if arm.startswith("frozen_"))
    expected_rows = [{k: r[k] for k in ("path", "bytes", "sha256")} for r in summary["bound_rows"]["parts"]]
    actual_rows = [{k: r[k] for k in ("path", "bytes", "sha256")} for r in receipt["rows"]]
    if expected_rows != actual_rows:
        raise ValueError("summary/physical row join")
    return (receipt["candidate_returncode"] == 0
            and summary["status"] == "CONDITIONAL_FOUR_ARM_ENVELOPES_COMPLETE"
            and summary["attempted_curves"] == summary["completed_curves"] == 784
            and all(summary["actual_rational_work"].get(arm, {}).get("tick_iterations_completed") == 15040
                    for arm in ("intended_round96", "intended_signed96", "frozen_round96", "frozen_signed96"))
            and summary["precision_bits"] == 96 and summary["max_rational_bits_limit"] == 16384
            and summary["arithmetic_checks"] is not None and not summary["arithmetic_checks"]["failures"]
            and not summary["failed"] and all(r["final_newline"] for r in receipt["rows"]))


def main():
    work = Path.cwd().resolve()
    slots = [work / ("BOUND_ROWS.part%03d.jsonl" % i) for i in range(ROW_SLOTS)]
    logs = {k: [work / ("BOUND.%s.part%03d" % (k, i)) for i in range(LOG_SLOTS)] for k in ("stdout", "stderr")}
    for path in slots + sum(logs.values(), []) + [work / SUMMARY, work / RECEIPT]:
        write(path, b"", create=True)
    dump(work / SUMMARY, {"status": "NOT_STARTED", "placeholder": True})
    stage, result = work / "whole_curve_inputs", work / "whole_curve_actual"
    receipt = {
        "schema": "hepta.qvi.whole-curve-v2.normal-cpu600.v1", "status": "STARTED",
        "input_pin": INPUT_PIN, "candidate_started": False, "candidate_returncode": None,
        "candidate_timeout_seconds": 540, "candidate_timed_out": False,
        "kernel_kind": "DECLARED_INTENDED_AND_PINNED_FIELD_ARMS", "source_members_checked": 0,
        "compiled_or_native_calls": 0, "training_steps": 0, "new_labels": 0,
        "transport_provider_calls": 0, "source_installers": 0, "point_jet_inputs": 0,
        "actual_field_snapshot_used": False, "floating_accuracy_certified": False,
        "global_NDU_improvement_certified": False, "source_before_after_equal": False,
        "errors": [], "rows": [], "runtime_release_status": "not_observed_by_candidate",
    }
    raw_logs, good = {"stdout": b"", "stderr": b""}, False
    try:
        stage_sources(stage)
        receipt["source_members_checked"] = len(EXPECTED)
        command = [sys.executable, "-E", "-s", "-B", str(stage / "bound/QUALIFY_FIXED_MENU_V2.py"),
                   "--execute-reviewed-bound-menu", "--source-root", str(stage / "native"),
                   "--source-manifest-bytes", "8642", "--source-manifest-sha256",
                   "31fbfd0edc0b14462ea7d91a2e46b254ea3b0b1f3b6ed6120d2fe775e0bb31bc",
                   "--exact-v1-rows", str(stage / "saved/EXACT_V1_ROWS.jsonl"),
                   "--frozen-fields", str(stage / "saved/NATIVE_FIELDS.json"), "--output", str(result)]
        receipt["argv"], receipt["candidate_started"] = command, True
        started = time.monotonic()
        stdout_path, stderr_path = work / "BOUND_CHILD.stdout", work / "BOUND_CHILD.stderr"
        try:
            with stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr:
                run = subprocess.run(command, cwd=work, stdout=stdout, stderr=stderr, check=False, timeout=540)
            receipt["candidate_returncode"] = run.returncode
        except subprocess.TimeoutExpired:
            receipt["candidate_timed_out"] = True
            raise
        finally:
            receipt["candidate_elapsed_seconds"] = time.monotonic() - started
            for name, path in (("stdout", stdout_path), ("stderr", stderr_path)):
                if path.is_file():
                    raw_logs[name] = path.read_bytes()
    except Exception as error:
        receipt["errors"].append({"stage": "entry_or_run", "type": type(error).__name__, "message": str(error)})
        raw_logs["stderr"] += traceback.format_exc().encode()
    try:
        after = {name: pin((stage / name).read_bytes()) for name in EXPECTED}
        receipt["source_before_after_equal"] = after == EXPECTED
        if not receipt["source_before_after_equal"]:
            raise ValueError("source before/after identity")
    except Exception as error:
        receipt["errors"].append({"stage": "source_after", "type": type(error).__name__, "message": str(error)})
    try:
        good = collect(result, slots, work, receipt)
    except Exception as error:
        receipt["errors"].append({"stage": "collect_outputs", "type": type(error).__name__, "message": str(error)})
    for name, raw in raw_logs.items():
        complete = len(raw) <= LOG_SLOTS * PART
        if not complete:
            receipt["errors"].append({"stage": "log_cap", "stream": name, **pin(raw)})
        for i, path in enumerate(logs[name]):
            write(path, raw[i * PART:(i + 1) * PART])
        receipt["log_" + name] = {**pin(raw), "complete": complete}
    receipt["declared_row_slots"] = [{"path": p.name, **pin(p.read_bytes())} for p in slots]
    good = good and not receipt["errors"] and receipt["source_before_after_equal"]
    receipt["status"] = "COMPLETE_DECLARED_REAL_GRAPH_BOUNDS" if good else "FAILED_OR_INCOMPLETE"
    dump(work / RECEIPT, receipt)
    print(json.dumps({"status": receipt["status"], "row_parts": len(receipt["rows"]),
                      "candidate_returncode": receipt["candidate_returncode"], "receipt": pin((work / RECEIPT).read_bytes())}))
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
