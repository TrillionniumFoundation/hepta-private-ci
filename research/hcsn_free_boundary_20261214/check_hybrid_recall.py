"""Bounded cross-language acceptance/rejection checks on the retained fixture."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
CANDIDATE = b"hepta.hcsn.hybrid-candidate.v2\0"
WITNESS = b"hepta.hcsn.hybrid-witness.v2\0"
HANDOFF = b"hepta.hcsn.hybrid-handoff.v2\0"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def blob(root, name):
    return bytes.fromhex((root / "worker" / f"{name}.hex").read_text())


def put(root, name, data):
    (root / "worker" / f"{name}.hex").write_text(data.hex() + "\n")


def reseal(root):
    prefix = blob(root, "handoff")[:len(HANDOFF) + 32]
    put(root, "handoff", prefix + b"".join(hashlib.sha256(blob(root, name)).digest()
                                           for name in ("candidate", "witness", "receipt")))


def mutate(root, case, independent):
    if case == "training_source":
        put(root, case, blob(root, case) + b"\n# changed source\n")
    elif case == "receipt":
        put(root, case, blob(root, case) + b"\n")
    elif case == "candidate":
        data = bytearray(blob(root, case)); data[-1] ^= 1
        put(root, case, data)
    elif case == "tail_rehashed":
        put(root, "witness", blob(root, "witness") + b"\0")
        reseal(root)
    elif case == "head_rehashed":
        data = bytearray(blob(root, "candidate"))
        offset = len(CANDIDATE) + 32 + independent * 8
        value = struct.unpack(">d", data[offset:offset + 8])[0]
        data[offset:offset + 8] = struct.pack(">d", value + .01)
        put(root, "candidate", data)
        witness = bytearray(blob(root, "witness"))
        witness[len(WITNESS) + 32:len(WITNESS) + 64] = hashlib.sha256(data).digest()
        put(root, "witness", witness)
        reseal(root)
    elif case == "cells_rehashed":
        data = bytearray(blob(root, "witness")); offset = len(WITNESS) + 64 + 8
        data[offset:offset + 8] = struct.pack(">Q", 1)
        put(root, "witness", data); reseal(root)
    elif case == "hex_newline":
        path = root / "worker/candidate.hex"; path.write_bytes(path.read_bytes() + b"\n")
    elif case == "host_duplicate":
        path = root / "host/admitted.txt"; path.write_bytes(path.read_bytes() + b"0\n")
    elif case == "host_lambda":
        path = root / "host/admitted.txt"; lines = path.read_text().splitlines()
        lines[18] = struct.pack(">d", .3).hex(); path.write_text("\n".join(lines) + "\n")
    else:
        raise ValueError("unknown corruption probe")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("check receipt must be fresh")
    fixture = args.fixture.resolve()
    manifest = json.loads((fixture / "fixture_manifest.json").read_text())
    baseline_files = {str(p.relative_to(fixture)): sha(p.read_bytes())
                      for p in fixture.rglob("*") if p.is_file()}
    identities = {}
    for name, identity in manifest["blobs"].items():
        transport = (fixture / "worker" / f"{name}.hex").read_bytes()
        raw = blob(fixture, name)
        identities[name] = (sha(raw) == identity["wire_sha256"]
                            and len(raw) == identity["wire_bytes"]
                            and sha(transport) == identity["transport_sha256"])
    identities["producer_matches_fixture_source"] = sha((HERE / "produce_hybrid_recall.py").read_bytes()) == sha(blob(fixture, "training_source"))
    if not all(identities.values()):
        raise ValueError("transport or producer identity mismatch before validation")
    command = [str(args.binary.resolve())]
    run = subprocess.run(command + [str(fixture)], capture_output=True, text=True, timeout=30)
    checks = [{"case": "actual_two_cell_fixture", "exit_code": run.returncode,
               "stdout": run.stdout, "stderr": run.stderr}]
    try:
        result = json.loads(run.stdout)
        checks[0]["passed"] = (run.returncode == 0 and result["status"] == "pass"
            and result["binding_sha256"] == manifest["binding_sha256"]
            and result["grants_authority"] is False
            and all(result[k] == manifest["counts"][k] for k in ("independent", "derived", "total")))
    except (ValueError, KeyError):
        checks[0]["passed"] = False
    cases = {"training_source": "SourceMismatch", "receipt": "IdentityMismatch",
             "candidate": "IdentityMismatch", "tail_rehashed": "InvalidWire",
             "head_rehashed": "StationarityMismatch", "cells_rehashed": "InvalidWire",
             "hex_newline": "noncanonical lowercase hex", "host_duplicate": "host schema",
             "host_lambda": "admitted binding golden mismatch"}
    with tempfile.TemporaryDirectory(prefix="hcsn-hybrid-wire-") as scratch:
        for case, expected in cases.items():
            trial = Path(scratch) / case
            shutil.copytree(fixture, trial)
            mutate(trial, case, manifest["counts"]["independent"])
            run = subprocess.run(command + [str(trial)], capture_output=True, text=True, timeout=30)
            checks.append({"case": case, "expected_error": expected, "exit_code": run.returncode,
                           "stdout": run.stdout, "stderr": run.stderr,
                           "passed": run.returncode != 0 and expected in run.stderr})
    unchanged = baseline_files == {str(p.relative_to(fixture)): sha(p.read_bytes())
                                  for p in fixture.rglob("*") if p.is_file()}
    sources = [Path(__file__), HERE / "produce_hybrid_recall.py", HERE / "recall_benchmark.py",
               HERE / "recall_protocol.json", ROOT / "tools/hcsn/native_contact_20261213/tensor_kernel.py",
               ROOT / "codex-rs/hepta-learning-artifacts/examples/hcsn_hybrid_check.rs",
               ROOT / "codex-rs/hepta-learning-artifacts/src/hcsn_hybrid.rs", ROOT / "codex-rs/Cargo.lock"]
    receipt = {"schema": "hcsn-hybrid-cross-language-check-v1",
               "status": "pass" if unchanged and all(c["passed"] for c in checks) else "fail",
               "scope": "one actual two-cell research training fixture; no production worker/publishing or quality claim",
               "binary_sha256": sha(args.binary.read_bytes()), "source_sha256": {
                   str(path.resolve().relative_to(ROOT)): sha(path.read_bytes()) for path in sources},
               "transport_identities": identities, "fixture_unchanged_after_negative_probes": unchanged,
               "fixture_file_sha256": baseline_files, "checks": checks,
               "limits": ["corruption probes use isolated temporary copies",
                          "host and worker generation occurred in one local process",
                          "Rust recomputes stationarity on supplied H/Y; no graph or derivative replay"]}
    args.output.write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"status": receipt["status"], "checks": len(checks),
                      "passed": sum(c["passed"] for c in checks), "fixture_unchanged": unchanged}))
    if receipt["status"] != "pass":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
