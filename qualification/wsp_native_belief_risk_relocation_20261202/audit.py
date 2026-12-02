"""One exact soft-Belief risk certificate and complete native terminal relocation; no solve."""
import time
C0, W0 = time.process_time(), time.monotonic()
from pathlib import Path
from fractions import Fraction as F
from io import BytesIO
import ast
import gzip
import hashlib
import json
import math
import os
import resource
import shutil
import stat
import struct
import sys
import traceback
import zipfile
IC, IW = time.process_time() - C0, time.monotonic() - W0


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def file_sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"bytes": len(raw), "sha256": sha(raw)}


def state_key(value):
    if value is None or isinstance(value, (str, bool)):
        return (type(value).__name__, value)
    if isinstance(value, (int, float)):
        if isinstance(value, int):
            assert abs(value) <= 2**53
        assert math.isfinite(value)
        return ("f64", struct.pack("<d", float(value)))
    if isinstance(value, list):
        return ("list", tuple(state_key(x) for x in value))
    assert isinstance(value, dict)
    return ("object", tuple((key, state_key(value[key])) for key in sorted(value)))


def xf(value):
    return F(*float(value).as_integer_ratio())


def main(root):
    out = root / "result"
    out.mkdir(mode=0o700, exist_ok=False)
    phase = "source_and_input_authentication"
    counts = {"optimizer_calls": 0, "exact_linear_solves": 0, "neural_backend_forwards": 0,
              "new_readout_evaluations": 0, "new_Bellman_DPs": 0, "new_checkpoints": 0,
              "capsule_members_authenticated": 0, "state_rows": 0, "native_trace_worlds_read": 0,
              "native_trace_state_rows_bijected": 0, "fixed_support_rows_rejoined": 0,
              "lambda_coordinate_checks": 0, "beta_target_balance_checks": 0,
              "terminal_only_non_tied_rows": 0, "all_posterior_tied_rows": 0}
    attestation = {"files": {}, "capsule_members": {}, "native_worlds": []}
    protocol = None

    def budget():
        assert time.process_time() - C0 <= protocol["resources"]["cpu_seconds"], "CPU budget"
        assert time.monotonic() - W0 <= protocol["resources"]["wall_seconds"], "wall budget"
        assert shutil.disk_usage(root).free >= protocol["resources"]["minimum_free_bytes"], "disk reserve"

    def read_path(path, pin):
        path = Path(path)
        assert stat.S_ISREG(path.lstat().st_mode), str(path)
        raw = path.read_bytes()
        actual = {"bytes": len(raw), "sha256": sha(raw)}
        assert actual == pin, (str(path), actual, pin)
        attestation["files"][str(path)] = actual
        return raw

    def input_raw(name):
        item = protocol["inputs"][name]
        return read_path(item["path"], {"bytes": item["bytes"], "sha256": item["sha256"]})

    def approximate(q):
        value = float(q)
        assert math.isfinite(value)
        return value

    try:
        seal_raw = (root / "SOURCE_SEAL.json").read_bytes()
        seal = json.loads(seal_raw)
        assert seal["all_git_content_equals_H"] is True
        for name, pin in seal["files"].items():
            read_path(root / name, pin)
        protocol = json.loads((root / "PROTOCOL.json").read_bytes())
        assert sys.flags.optimize == 0 and sys.byteorder == "little"
        assert sys.version_info[:3] == tuple(protocol["python_version"])
        sys.set_int_max_str_digits(protocol["resources"]["maximum_integer_decimal_digits"])
        source_tree = ast.parse((root / "audit.py").read_text())
        prior_tree = ast.parse(input_raw("native_prior_audit_source"))
        prior_fn = next(n for n in prior_tree.body if isinstance(n, ast.FunctionDef) and n.name == "state_key")
        own_fn = next(n for n in source_tree.body if isinstance(n, ast.FunctionDef) and n.name == "state_key")
        assert ast.dump(prior_fn, include_attributes=False) == ast.dump(own_fn, include_attributes=False)
        blobs = {name: input_raw(name) for name in protocol["inputs"] if name != "native_prior_audit_source"}
        old_cert = json.loads(blobs["old_certificate"])
        recovered = json.loads(blobs["recovered_certificate"])
        independent = json.loads(blobs["independent_witness"])
        independent_result = json.loads(blobs["independent_result"])
        independent_seal = json.loads(blobs["independent_seal"])
        native_manifest = json.loads(blobs["native_manifest"])
        native_lineage = json.loads(blobs["native_lineage"])
        native_result = json.loads(blobs["native_result"])
        native_seal = json.loads(blobs["native_seal"])
        recovery_result = json.loads(blobs["recovery_result"])
        recovery_manifest = json.loads(blobs["recovery_manifest"])
        recovery_seal = json.loads(blobs["recovery_seal"])
        assert independent_result["status"] == "DIRECT_NATIVE_TRACE_FIXED50_CERTIFICATE_INDEPENDENTLY_VERIFIED"
        assert independent_result["source_seal_sha256"] == protocol["inputs"]["independent_seal"]["sha256"]
        assert old_cert["exact_certificate_valid"] is True and recovered["valid_nonnegative_certificate"] is True
        assert independent_seal["git_commit"] == protocol["independent_commit"] == independent_result["source_commit"]
        assert recovery_seal["commit"] == recovery_result["source_commit"] == protocol["recovery_commit"]
        assert recovery_result["status"] == "NATIVE_CAPTURE_REAL_AFFINE_NONSEPARABILITY_CERTIFIED"
        assert native_seal["commit"] == protocol["native_qualification_commit"]
        assert native_seal["runtime_baseline"] == protocol["native_source_commit"]
        assert native_result["status"] == protocol["native_result_status"]
        assert len(native_lineage["worlds"]) == 128
        for alias, name in (("recovered_certificate", "FIXED_SUPPORT_RECOVERY.private.json"),
                            ("recovery_result", "RESULT.json"),
                            ("recovery_group_summary", "NATIVE_ORIGINAL_LABEL_GROUPS.private.json")):
            pin = protocol["inputs"][alias]
            assert recovery_manifest[name] == {"bytes": pin["bytes"], "sha256": pin["sha256"]}
        support = independent["complete_support"]
        assert len(support) == len(old_cert["support"]) == 50
        assert len({r["global_old_row"] for r in support}) == 50
        lam = [F(row["lambda_exact"]) for row in support]
        assert list(map(str, lam)) == recovered["recovered_lambda_exact"]
        assert all(a > 0 for a in lam) and sum(lam, F(0)) == 1
        H, target, labels, expected_words = [], [], [], []
        original_by_row, wanted, destinations, match_counts = {}, {}, [None] * 50, [0] * 50
        for i, row in enumerate(support):
            assert row["support_ordinal"] == i
            ident = row["identity"]
            assert old_cert["support"][i]["identity"] == ident
            assert old_cert["support"][i]["row"] == row["global_old_row"]
            p = float.fromhex(ident["posterior_hex"])
            assert math.isfinite(p) and 0 <= p <= 1 and p != 0.5
            y = 1 if p > 0.5 else -1
            assert ident["y"] == y
            raw_h = bytes.fromhex(row["native_hidden49_le_hex"])
            assert len(raw_h) == 392 and raw_h[-8:] == struct.pack("<d", 1.)
            h = struct.unpack("<49d", raw_h)
            assert all(math.isfinite(v) and abs(v) <= 1 for v in h)
            H.append(h)
            target.append(xf(p))
            labels.append(y)
            expected_words.append(raw_h)
            original_by_row[row["global_old_row"]] = i
            wanted.setdefault((raw_h, y), []).append(i)
        capsule_manifest = json.loads(blobs["capsule_manifest"])
        assert capsule_manifest["capsule_sha256"] == protocol["inputs"]["capsule"]["sha256"]
        assert capsule_manifest["capsule_bytes"] == len(blobs["capsule"])
        phase = "complete_native_terminal_relocation"
        offset = 0
        with zipfile.ZipFile(BytesIO(blobs["capsule"])) as capsule:
            assert len(capsule.namelist()) == len(set(capsule.namelist())) == 257
            assert set(capsule.namelist()) == set(capsule_manifest["members"])

            def member(name):
                raw = capsule.read(name)
                pin = capsule_manifest["members"][name]
                actual = {"bytes": len(raw), "sha256": sha(raw)}
                assert actual == pin, name
                assert name not in attestation["capsule_members"]
                attestation["capsule_members"][name] = actual
                counts["capsule_members_authenticated"] += 1
                return raw

            observations = [json.loads(line) for line in member("repair/confirmation/OBSERVATIONS.jsonl").decode().splitlines()]
            assert len(observations) == 128
            for world in range(128):
                budget()
                prefix = f"repair/confirmation/world_{world:03}/"
                graph_raw = gzip.decompress(member(prefix + "graph.private.json.gz"))
                member(prefix + "arrays.private.npz")
                assert len(graph_raw) <= protocol["resources"]["maximum_graph_bytes"]
                graph = json.loads(graph_raw)
                n = len(graph["states"])
                assert len(graph["masks"]) == len(graph["posterior"]) == len(graph["terminal"]) == n
                lineage = native_lineage["worlds"][world]
                assert lineage["ordinal"] == world and lineage["states"] == n
                assert lineage["graph_sha256"] == sha(graph_raw) == observations[world]["graph_sha256"]
                native_name = f"native/world_{world:03}.json"
                pin = native_manifest[native_name]
                assert pin["bytes"] <= protocol["resources"]["maximum_native_bytes_per_world"]
                native_raw = read_path(Path(protocol["native_execution_root"]) / native_name, pin)
                native = json.loads(native_raw)
                assert native["implementation_sha256"] == protocol["native_implementation_sha256"]
                assert native["checkpoint_sha256"] == native_lineage["original_checkpoint_sha256"]
                assert native["candidate_checkpoint_sha256"] == native_lineage["B_candidate_checkpoint_sha256"]
                assert native["public_sha256"] == [lineage["public_sha256"]]
                assert native["base_sha256"] == native_lineage["base_sha256"]
                assert native["neutral_sha256"] == native_lineage["neutral_sha256"]
                assert native["external_hidden_or_scores_accepted"] is False
                assert native["external_state_graph_accepted"] is False
                mapping = {state_key(s): i for i, s in enumerate(graph["states"])}
                assert len(mapping) == n and len(native["rows"]) == n
                native_for_old = {}
                for native_index, row in enumerate(native["rows"]):
                    state_raw = bytes.fromhex(row["state_key_hex"])
                    assert sha(state_raw) == row["state_sha256"]
                    key = state_key(row["state"])
                    assert state_key(json.loads(state_raw)) == key and key in mapping
                    old_index = mapping[key]
                    assert old_index not in native_for_old
                    assert row["legal"] == graph["masks"][old_index]
                    assert len(row["legal"]) == 6 and all(type(v) is bool for v in row["legal"])
                    raw_h = bytes.fromhex(row["hidden_f64_le_hex"])
                    assert len(raw_h) == 392 and raw_h[-8:] == struct.pack("<d", 1.)
                    assert all(math.isfinite(v) and abs(v) <= 1 for v in struct.unpack("<49d", raw_h))
                    native_for_old[old_index] = (native_index, row, raw_h)
                assert set(native_for_old) == set(range(n))
                for state in range(n):
                    ni, row, raw_h = native_for_old[state]
                    p = graph["posterior"][state]
                    assert math.isfinite(p) and 0 <= p <= 1
                    y = 0 if p == 0.5 else (1 if p > 0.5 else -1)
                    counts["all_posterior_tied_rows"] += int(y == 0)
                    global_row = offset + state
                    if global_row in original_by_row:
                        i = original_by_row[global_row]
                        expected = support[i]
                        identity = {"world": world, "state": state, "y": y, "posterior_hex": float(p).hex()}
                        assert identity == expected["identity"]
                        assert raw_h == expected_words[i]
                        assert row["state_sha256"] == expected["native_state_sha256"]
                        assert ni == expected["native_row"]
                        counts["fixed_support_rows_rejoined"] += 1
                    legal = row["legal"]
                    if any(legal[1:4]) or not (legal[0] and legal[4] and legal[5]) or y == 0:
                        continue
                    payoff = graph["terminal"][state]
                    assert len(payoff) == 6 and all(math.isfinite(v) for v in payoff)
                    t0, t4, t5 = map(xf, (payoff[0], payoff[4], payoff[5]))
                    assert t0 == 0 and t4 == -t5 and t5 != 0
                    assert (1 if t5 > 0 else -1) == y
                    counts["terminal_only_non_tied_rows"] += 1
                    if (raw_h, y) not in wanted:
                        continue
                    for i in wanted[(raw_h, y)]:
                        match_counts[i] += 1
                        if destinations[i] is None:
                            destinations[i] = {"world": world, "state": state, "global_old_row": global_row,
                                               "native_row": ni, "state_sha256": row["state_sha256"],
                                               "native_hidden49_le_hex": raw_h.hex(),
                                               "posterior_hex": float(p).hex(), "y": y,
                                               "legal": legal, "terminal_payoff_exact": [str(t0), str(t4), str(t5)],
                                               "absolute_positive_payoff_exact": str(abs(t5))}
                counts["native_trace_worlds_read"] += 1
                counts["native_trace_state_rows_bijected"] += n
                counts["state_rows"] += n
                attestation["native_worlds"].append({"world": world, "states": n, "trace_sha256": pin["sha256"],
                                                     "graph_sha256": sha(graph_raw), "public_sha256": lineage["public_sha256"]})
                offset += n
        assert offset == 59256 and counts["fixed_support_rows_rejoined"] == 50
        assert counts["native_trace_worlds_read"] == 128 and counts["capsule_members_authenticated"] == 257
        phase = "exact_risk_reweighting_and_uniform_bound"
        signed = [sum((a * y * xf(h[k]) for a, y, h in zip(lam, labels, H)), F(0)) for k in range(49)]
        assert all(v == 0 for v in signed)
        counts["lambda_coordinate_checks"] = 49
        margins = [2 * p - 1 for p in target]
        assert all(m != 0 and (1 if m > 0 else -1) == y for m, y in zip(margins, labels))
        unnormalized = [a / abs(m) for a, m in zip(lam, margins)]
        Z = sum(unnormalized, F(0))
        assert Z > 0
        beta = [v / Z for v in unnormalized]
        assert all(v > 0 for v in beta) and sum(beta, F(0)) == 1
        balance = [sum((b * (p - F(1, 2)) * xf(h[k]) for b, p, h in zip(beta, target, H)), F(0)) for k in range(49)]
        assert all(v == 0 for v in balance)
        assert sum((b * p for b, p in zip(beta, target)), F(0)) == F(1, 2)
        counts["beta_target_balance_checks"] = 49
        r = 2 * sum((b * (p - F(1, 2)) ** 2 for b, p in zip(beta, target)), F(0))
        r_alt = sum((a * abs(m) for a, m in zip(lam, margins)), F(0)) / (2 * Z)
        assert r == r_alt and r > 0
        beta_max = max(beta)
        assert 0 < beta_max <= 1
        uniform_floor = r / (F(59256) * beta_max)
        assert 0 < uniform_floor <= r
        all_mapped = all(d is not None for d in destinations)
        missing = [i for i, d in enumerate(destinations) if d is None]
        relocated_floor = None
        if all_mapped:
            for i, destination in enumerate(destinations):
                assert bytes.fromhex(destination["native_hidden49_le_hex"]) == expected_words[i]
            moved_H = [struct.unpack("<49d", bytes.fromhex(d["native_hidden49_le_hex"])) for d in destinations]
            assert all(h == old for h, old in zip(moved_H, H))
            moved_sums = [sum((a * d["y"] * xf(h[k]) for a, d, h in zip(lam, destinations, moved_H)), F(0)) for k in range(49)]
            assert all(v == 0 for v in moved_sums)
            relocated_floor = min(F(d["absolute_positive_payoff_exact"]) for d in destinations)
            assert relocated_floor > 0
        risk = {"kind": "EXACT_RATIONAL_EXCESS_KL_LOWER_BOUND_NOT_EXACT_ENTROPY_GAP",
                "ideal_minimum_beta_weighted_CE": "ln(2)",
                "Z_exact": str(Z), "beta_sum_exact": "1", "beta_weighted_target_mean_exact": "1/2",
                "lambda_signed_coordinate_sums_exact": list(map(str, signed)),
                "beta_target_balance_exact": list(map(str, balance)),
                "r_exact": str(r), "r_alternative_exact": str(r_alt), "beta_max_exact": str(beta_max),
                "N": 59256, "uniform_KL_regret_floor_exact": str(uniform_floor),
                "other_fixed_mu": "(min_support mu_i/beta_i)*r; no numeric mu evaluated",
                "complete_support": [{"ordinal": i, "identity": support[i]["identity"],
                                      "native_hidden49_le_hex": expected_words[i].hex(), "lambda_exact": str(lam[i]),
                                      "p_exact": str(target[i]), "margin_exact": str(margins[i]),
                                      "beta_exact": str(beta[i])} for i in range(50)]}
        relocation = {"status": "COMPLETE50_IDEAL_RAW_TERMINAL_REGRET_CERTIFIED" if all_mapped else "COMPLETE50_TERMINAL_TRANSFER_NOT_ESTABLISHED",
                      "all_original_support_retained": True, "all50_mapped": all_mapped,
                      "mapped_support": 50 - len(missing), "missing_support_ordinals": missing,
                      "maximum_terminal_state_regret_floor_exact": None if relocated_floor is None else str(relocated_floor),
                      "numeric_F64_head_or_normalized_law_exclusion": False,
                      "complete_support": [{"ordinal": i, "source": support[i], "eligible_match_count": match_counts[i],
                                            "destination": destinations[i]} for i in range(50)]}
        write(out / "RISK_CERTIFICATE.private.json", risk)
        write(out / "TERMINAL_RELOCATION.private.json", relocation)
        write(out / "INPUT_ATTESTATION.private.json", attestation)
        budget()
        assert sum(p.stat().st_size for p in out.iterdir() if p.is_file()) <= protocol["resources"]["maximum_output_bytes"]
        result = {"schema": protocol["schema"],
                  "status": "RISK_FLOOR_CERTIFIED_AND_COMPLETE_TERMINAL_TRANSFER_CERTIFIED" if all_mapped else "RISK_FLOOR_CERTIFIED_TERMINAL_TRANSFER_NOT_ESTABLISHED",
                  "source_commit": seal["git_commit"], "source_seal_sha256": sha(seal_raw),
                  "real_affine_logit_risk_floor_certified": True,
                  "ideal_minimum_beta_weighted_CE": "ln(2)",
                  "r_approximate": approximate(r), "beta_max_approximate": approximate(beta_max),
                  "uniform_KL_regret_floor_approximate": approximate(uniform_floor),
                  "numeric_summaries_are_not_used_for_certification": True,
                  "exact_rational_witness": "RISK_CERTIFICATE.private.json",
                  "fixed_uniform_cohort_states": 59256, "fixed_support": 50,
                  "terminal_support_mapped": 50 - len(missing), "terminal_support_missing": len(missing),
                  "terminal_unique_selected_destinations": len({(d["world"], d["state"]) for d in destinations if d is not None}),
                  "terminal_full_support_certificate": all_mapped,
                  "terminal_raw_ideal_regret_floor_approximate": None if relocated_floor is None else approximate(relocated_floor),
                  "other_mu_conversion_only_symbolic": True, "root_value_lower_bound_claimed": False,
                  "native_normalized_label_or_F64_program_impossibility_claimed": False,
                  "scope": protocol["scope"], "counts": counts,
                  "cost": {"imports_cpu_seconds": IC, "imports_wall_seconds": IW,
                           "whole_cpu_seconds_through_audit": time.process_time() - C0,
                           "whole_wall_seconds_through_audit": time.monotonic() - W0,
                           "timing_scope": protocol["timing"]},
                  "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  "new_worlds": 0, "fresh512_accessed": False, "final1024_accessed": False,
                  "production_adoption": False}
        write(out / "RESULT.json", result)
    except BaseException:
        result = {"status": "FAILED_PREFIX_PRESERVED", "phase": phase, "error": traceback.format_exc(),
                  "counts": counts, "CPU_seconds": time.process_time() - C0, "wall_seconds": time.monotonic() - W0}
        write(out / "FAILURE.json", result)
        if not (out / "INPUT_ATTESTATION.private.json").exists():
            write(out / "INPUT_ATTESTATION.private.json", attestation)
    manifest = {p.name: {"bytes": p.stat().st_size, "sha256": file_sha(p)} for p in sorted(out.iterdir()) if p.is_file()}
    write(out / "MANIFEST.json", manifest)
    print(json.dumps(result, sort_keys=True, allow_nan=False), flush=True)
    return 1 if result["status"] == "FAILED_PREFIX_PRESERVED" else 0


if __name__ == "__main__":
    os.umask(0o077)
    raise SystemExit(main(Path(sys.argv[1]).resolve()))
