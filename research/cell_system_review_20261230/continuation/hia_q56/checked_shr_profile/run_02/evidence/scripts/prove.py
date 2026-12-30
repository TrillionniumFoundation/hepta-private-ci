"""Independently prove supplied images with the isolated research profile."""

from __future__ import annotations

import argparse
from hashlib import sha256
import importlib.abc
import json
from pathlib import Path
import sys


OBLIGATIONS = (
    ("caller_contract_nonvacuous", "sat"),
    ("machine_memory_access_bounds", "unsat"),
    ("sysv_stack_alignment_and_preservation", "unsat"),
    ("all_inputs_reach_a_terminal_model_outcome", "unsat"),
    ("core_to_final_image_return_abort_and_caller_bytes", "unsat"),
)
UNSUPPORTED = {
    "legacy_v1_rejects_shr": "operation lies outside Safe Core: int.shr.checked",
    "legacy_v2_rejects_shr": "operation lies outside Safe Core: int.shr.checked",
    "research_rejects_u32_shr": "research checked SHR requires exact u64 operands",
    "research_rejects_div": "operation lies outside Safe Core: int.div.checked",
    "arithmetic_shift_opcode": "only 64-bit register logical SHR by CL is admitted",
}
PRODUCERS = {"hepta.hia_program_native", "hepta.hia_machine_x64", "hepta.hia_machine_elf"}


class RejectProducer(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname in PRODUCERS:
            raise RuntimeError("producer import forbidden during independent proof: " + fullname)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    freeze = json.loads((args.checkout / "FREEZE.json").read_text())
    for name, expected in freeze["candidate_sources"].items():
        if sha256((args.checkout / name).read_bytes()).hexdigest() != expected:
            raise ValueError("isolated source drift before proof: " + name)
    sys.path.insert(0, str(args.checkout.resolve()))
    sys.meta_path.insert(0, RejectProducer())
    from hepta.hia_safe_core import validate_safe_core_artifact, SafeCoreRejected, ARTIFACT_OBLIGATIONS
    from hepta.hia_safe_core_x64 import decode, SafeCoreMachineRejected
    if ARTIFACT_OBLIGATIONS != OBLIGATIONS:
        raise ValueError("original five obligations changed")
    decoder_checks = []
    for register in range(16):
        encoded = bytes([0x48 | (register >> 3), 0xd3, 0xe8 | (register & 7)])
        op = decode(encoded, u64_checked_shr_forms=True)[0]
        if (op.op, op.args, op.size) != ("shr_cl", (register,), 3):
            raise AssertionError("wrong D3 register decoding")
        try:
            decode(encoded)
        except SafeCoreMachineRejected:
            pass
        else:
            raise AssertionError("old decoder profile widened")
        decoder_checks.append({"bytes": encoded.hex(), "register": register,
                               "research": "accepted", "default": "rejected"})
    for encoded in ("d3e8", "40d3e8", "66d3e8", "4cd3e8", "4ad3e8", "48d3f8",
                    "48d3e0", "48d3a800000000", "f048d3e8", "4848d3e8", "48d3"):
        try:
            decode(bytes.fromhex(encoded), u64_checked_shr_forms=True)
        except SafeCoreMachineRejected as error:
            decoder_checks.append({"bytes": encoded, "research": "rejected", "reason": str(error)})
        else:
            raise AssertionError("out-of-profile encoding accepted: " + encoded)
    (args.output / "DECODER.json").write_text(json.dumps(decoder_checks, indent=2) + "\n")
    observations = []
    for case in json.loads((args.cases / "CASES.json").read_text()):
        origin, target = args.cases / case["name"], args.output / case["name"]
        target.mkdir()
        for filename, key in (("core.json", "core_input_sha256"),
                              ("native.o", "object_sha256"), ("native.so", "final_sha256")):
            if sha256((origin / filename).read_bytes()).hexdigest() != case[key]:
                raise ValueError("exact proof subject changed: " + case["name"] + "/" + filename)
        row = dict(case)
        try:
            report = validate_safe_core_artifact(json.loads((origin / "core.json").read_text()),
                (origin / "native.o").read_bytes(), (origin / "native.so").read_bytes(),
                profile_version=case["profile_version"], timeout_ms=case["timeout_ms"],
                query_directory=target / "queries")
            if not report["ok"] or not report["complete"]:
                raise AssertionError("incomplete positive validation")
            if [(o["name"], o["result"]) for o in report["obligations"]] != list(OBLIGATIONS):
                raise AssertionError("proof obligation inventory or result changed")
            row.update(status="proved", validation=report)
        except (SafeCoreRejected, SafeCoreMachineRejected) as error:
            report = getattr(error, "validation", None)
            status = report["status"] if report else "unsupported"
            row.update(status=status, reason=str(error), validation=report,
                       counterexample=getattr(error, "counterexample", None))
        if row["validation"] is not None:
            subject = row["validation"]["subject"]
            expected = {"core_sha256": case["canonical_core_sha256"],
                        "object_sha256": case["object_sha256"], "final_image_sha256": case["final_sha256"]}
            if any(subject[name] != value for name, value in expected.items()):
                raise AssertionError("validation subject binding changed")
        row["matches_expected"] = row["status"] == case["expected"]
        if case["expected"] == "unsupported":
            row["matches_expected"] &= UNSUPPORTED[case["name"]] in row.get("reason", "")
        if case["expected"] == "refuted":
            witness = row.get("counterexample") or {}
            row["matches_expected"] &= witness.get("obligation") == OBLIGATIONS[-1][0]
            if row["matches_expected"]:
                words = witness["abi_words"]
                if case["name"] == "deleted_count_guard":
                    row["matches_expected"] &= words[1] >= 64
                    row["witness_math"] = {"core": "abort", "unguarded_machine": words[0] >> (words[1] & 63)}
                elif case["name"] == "zero_count_zf_clobbered":
                    row["matches_expected"] &= words[0] != 0
                    row["witness_math"] = {"core": int(words[0] != 0), "clobbered_machine": 0}
                elif case["name"] == "zero_count_cf_clobbered":
                    row["matches_expected"] &= words[0] < 1
                    row["witness_math"] = {"core": int(words[0] < 1), "clobbered_machine": 0}
                elif case["name"] == "rcx_alias_late_count":
                    old = words[0]
                    correct = old >> (old & 63)
                    wrong = old >> (correct & 63)
                    row["matches_expected"] &= correct != wrong
                    row["witness_math"] = {"core": correct, "late_count_machine": wrong}
                elif case["name"] == "carry_wrong_last_bit":
                    correct, wrong = words[0] & 1, (words[0] >> 1) & 1
                    row["matches_expected"] &= correct != wrong
                    row["witness_math"] = {"core": correct, "wrong_carry_machine": wrong}
        (target / "RESULT.json").write_text(json.dumps(row, indent=2) + "\n")
        summary = {key: row[key] for key in ("name", "status", "expected", "matches_expected")}
        if row.get("counterexample"):
            summary["counterexample"] = row["counterexample"]
        if row.get("reason"):
            summary["reason"] = row["reason"]
        observations.append(summary)
        print(json.dumps(summary), flush=True)
    for name, expected in freeze["candidate_sources"].items():
        if sha256((args.checkout / name).read_bytes()).hexdigest() != expected:
            raise ValueError("isolated source drift after proof: " + name)
    if PRODUCERS & sys.modules.keys():
        raise AssertionError("producer modules were imported")
    installed = Path(freeze["source"])
    for name, expected in freeze["baseline_sources"].items():
        if sha256((installed / name).read_bytes()).hexdigest() != expected:
            raise ValueError("installed source drift: " + name)
    result = {"schema": "hepta.hia.u64-shr-isolated-proof-observations.v1",
              "cases": observations, "all_expected": all(r["matches_expected"] for r in observations),
              "decoder_checks": len(decoder_checks), "producer_imports": [],
              "native_candidate_calls": 0, "installed_baseline_unchanged": True,
              "service_receipts_replaced": False, "production_qualified": False, "adopted": False}
    (args.output / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
    raise SystemExit(0 if result["all_expected"] else 1)


if __name__ == "__main__":
    main()
