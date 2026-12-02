"""Read-only full-support Farkas migration; no optimizer or neural evaluator."""
import time
_STARTED_CPU = time.process_time()
_STARTED_WALL = time.monotonic()
from fractions import Fraction as F
from io import BytesIO
from pathlib import Path
import hashlib
import json
import math
import os
import sys
import traceback
import types
import numpy as np
_IMPORT_CPU = time.process_time() - _STARTED_CPU
_IMPORT_WALL = time.monotonic() - _STARTED_WALL


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, obj):
    raw = (json.dumps(obj, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def read_npz(raw):
    with np.load(BytesIO(raw), allow_pickle=False) as arrays:
        return {name: arrays[name].copy() for name in arrays.files}


def canonical_real_words(row):
    # Signed zero has the same exact real coefficient. No tolerance or hash-only equality.
    result = np.asarray(row, dtype="<f8").copy()
    result[result == 0] = 0.
    return result.tobytes()


def main(root):
    protocol_raw = (root / "PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_raw)
    seal = json.loads((root / "SOURCE_SEAL.json").read_bytes())
    for name, pin in seal["files"].items():
        raw = (root / name).read_bytes()
        assert sha(raw) == pin["sha256"] and len(raw) == pin["bytes"], name
    assert sha(protocol_raw) == seal["files"]["PROTOCOL.json"]["sha256"]
    out = root / "result"
    out.mkdir(exist_ok=False)
    result = None
    phase = "authenticate_inputs"
    reads = []

    def budget():
        if time.process_time() - _STARTED_CPU > protocol["resources"]["cpu_seconds"]:
            raise TimeoutError("Frozen certificate-audit CPU bound")
        if time.monotonic() - _STARTED_WALL > protocol["resources"]["wall_seconds"]:
            raise TimeoutError("Frozen certificate-audit wall bound")

    def checked(relative, expected):
        path = root.parent / relative
        raw = path.read_bytes()
        assert sha(raw) == expected["sha256"] and len(raw) == expected["bytes"], relative
        reads.append({"path": str(path), "bytes": len(raw), "sha256": sha(raw)})
        return raw

    try:
        assert np.__version__ == protocol["numpy_version"]
        blobs = {name: checked(name, pin) for name, pin in protocol["artifact_pins"].items()}
        cert = json.loads(blobs["q_stage_v1/result/FARKAS_CERTIFICATE.private.json"])
        old_meta = read_npz(blobs["q_stage_v1/result/CONSTRAINT_META.private.npz"])
        old_sparse = read_npz(blobs["q_stage_v1/result/CONSTRAINT_MATRIX.private.npz"])
        fixed = read_npz(blobs["q_stage_v1/result/FIXED_POLICY.private.npz"])
        new_meta = read_npz(blobs["common_q49_shift_v1/result/LP_METADATA.private.npz"])
        new_sparse = read_npz(blobs["common_q49_shift_v1/result/LP_CSC.private.npz"])
        classification = read_npz(blobs["common_q49_shift_v1/result/STATE_CLASSIFICATION.private.npz"])
        domain = json.loads(blobs["common_q49_shift_v1/result/ROUNDING_DOMAIN.json"])
        new_domain = read_npz(blobs["common_q49_shift_v1/result/COMMON_SHIFT_DOMAIN.private.npz"])
        old_manifest = json.loads(blobs["q_stage_v1/result/MANIFEST.json"])
        new_manifest = json.loads(blobs["common_q49_shift_v1/result/MANIFEST.json"])
        for relative, pin in protocol["artifact_pins"].items():
            for prefix, manifest in (("q_stage_v1/result/", old_manifest),
                                     ("common_q49_shift_v1/result/", new_manifest)):
                if relative.startswith(prefix) and not relative.endswith("/MANIFEST.json"):
                    key = relative.removeprefix(prefix)
                    if key in manifest:
                        assert pin == manifest[key]
        dependency = blobs["common_q49_shift_v1/inputs.py"]
        mod = types.ModuleType("frozen_common_q49_archive_inputs")
        exec(compile(dependency, "frozen_common_q49_archive_inputs", "exec"), mod.__dict__)
        phase = "load_existing_captures_without_model_calls"
        problem = mod.prepare_inputs(root, out, protocol, budget)
        H = problem["H"]
        assert len(H) == 59256 and H.shape == (59256, 49)
        assert np.all(np.isfinite(H)) and np.all(H[:, -1] == 1.)
        q0 = old_meta["original_Q147"]
        assert q0.shape == (147,)
        assert q0.tobytes() == problem["q0"].tobytes() == new_meta["original_Q"].reshape(-1).tobytes()
        assert q0.tobytes() == new_domain["original_Q"].reshape(-1).tobytes()
        assert old_sparse["format"].item() == b"csr"
        assert tuple(old_sparse["shape"]) == (44841, 147)
        assert new_sparse["format"].item() == b"csc"
        assert tuple(new_sparse["shape"]) == (18886, 98)
        assert np.isfinite(old_sparse["data"]).all() and np.isfinite(new_sparse["data"]).all()
        support = cert["support"]
        assert len(support) == 50
        assert len({row["row"] for row in support}) == 50
        weights = [F(row["lambda"]) for row in support]
        assert all(w > 0 for w in weights) and sum(weights, F(0)) == F(cert["lambda_sum"]) == 1
        selected = np.zeros((50, 147), dtype=np.float64)
        for k, row in enumerate(support):
            i = row["row"]
            start, end = old_sparse["indptr"][i:i+2]
            jj = old_sparse["indices"][start:end]
            vv = old_sparse["data"][start:end]
            assert len(set(map(int, jj))) == len(jj)
            selected[k, jj] = vv
            assert list(map(int, old_meta["descriptors"][i])) == row["descriptor"]
            state, kind, desired, competitor = row["descriptor"]
            assert kind in (0, 1)
            assert (kind == 0 and desired == -1 and competitor == 1) or (kind == 1 and desired == 1 and competitor == -1)
            sign = 1. if kind == 0 else -1.
            expected = np.r_[sign * H[state], np.zeros(98)]
            assert np.array_equal(selected[k], expected)
            assert float(old_meta["bounds"][i]).hex() == row["bound_hex"]
            assert float(old_meta["margin_free_bounds"][i]).hex() == row["raw_bound_hex"]
            assert int(old_meta["roundoff_units"][i]) == row["roundoff_units"] == 1
            terminal = max(map(float, fixed["terminal_scores"][state]))
            assert F(float.fromhex(row["raw_bound_hex"])) == F(sign) * F(terminal)
            assert np.array_equal(fixed["terminal_scores"][state], np.r_[0., problem["new_terminal"][state]])
        phase = "verify_original_exact_certificate"
        normal = [sum((w * F(float(selected[k, j])) for k, w in enumerate(weights)), F(0)) for j in range(147)]
        assert all(v == 0 for v in normal)
        assert list(map(F, cert["weighted_normal_exact"])) == normal
        epsilon = F(1, 2**30)
        residuals = {
            "construction": sum((w * F(float.fromhex(row["bound_hex"])) for w, row in zip(weights, support)), F(0)),
            "margin_free_fixed_terminal": sum((w * F(float.fromhex(row["raw_bound_hex"])) for w, row in zip(weights, support)), F(0)),
            "actual_argmax_roundoff_relaxed": sum((w * (F(float.fromhex(row["raw_bound_hex"])) + epsilon) for w, row in zip(weights, support)), F(0)),
        }
        assert residuals == {k: F(v) for k, v in cert["residuals"].items()}
        assert all(v < 0 for v in residuals.values())
        projected = selected[:, :49].copy()
        assert np.all(selected[:, 49:] == 0)
        projected_normal = [sum((w * F(float(projected[k, j])) for k, w in enumerate(weights)), F(0)) for j in range(49)]
        assert all(v == 0 for v in projected_normal)
        q0_dot = [sum((F(float(a)) * F(float(q)) for a, q in zip(row, q0)), F(0)) for row in selected]
        assert sum((w * d for w, d in zip(weights, q0_dot)), F(0)) == 0
        phase = "index_all_preexisting_necessary_rows"
        dense = np.zeros((18886, 49), dtype=np.float64)
        for j in range(98):
            start, end = new_sparse["indptr"][j:j+2]
            ii = new_sparse["indices"][start:end]
            vv = new_sparse["data"][start:end]
            assert len(set(map(int, ii))) == len(ii)
            if j < 49:
                dense[ii, j] = vv
            else:
                assert np.all(ii < 98), "State necessary rows cannot depend on objective auxiliaries"
        row_state = new_meta["row_state"]
        assert np.all(row_state[:98] == -1)
        active = np.flatnonzero(np.isin(classification["row_kind"], [1, 2]))
        assert np.array_equal(row_state[98:], active)
        assert len(active) == 18788
        assert np.isfinite(new_meta["rhs"]).all()
        index = {}
        for row, state in enumerate(active, start=98):
            if row % 256 == 0:
                budget()
            kind = int(classification["row_kind"][state])
            sign = 1. if kind == 1 else -1.
            assert np.array_equal(dense[row], sign * H[state])
            assert dense[row, -1] == sign
            assert new_meta["rhs"][row] == classification["upper_rhs"][state]
            index.setdefault(canonical_real_words(dense[row]), []).append(row)
        eta = [F(v) for v in domain["eta_enclosing_words_exact"]]
        rho = [[F(v) for v in rr] for rr in domain["serialization_rho_exact"]]
        assert len(eta) == 3 and np.array_equal(new_domain["eta"], [float(x) for x in eta])
        assert len(rho) == 3 and all(len(rr) == 49 for rr in rho)

        def audit_new_row(row):
            state = int(row_state[row])
            kind = int(classification["row_kind"][state])
            legal, safe = int(problem["legal"][state]), int(problem["safe"][state])
            assert legal & 49 == 49
            ts = {0: 0., 4: float(problem["new_terminal"][state, 0]), 5: float(problem["new_terminal"][state, 1])}
            f = max((0, 4, 5), key=lambda a: (ts[a], -a))
            q = [a for a in (1, 2, 3) if legal & (1 << a)]
            low = {a: F(float(problem["old_scores"][state, a])) - eta[a-1] for a in q}
            high = {a: F(float(problem["old_scores"][state, a])) + eta[a-1] for a in q}
            tops = [a for a in q if high[a] >= max(low.values())]
            safe_top = [a for a in tops if safe & (1 << a)]
            assert sum(1 << a for a in tops) == int(classification["possible_Q_mask"][state])
            assert sum(1 << a for a in safe_top) == int(classification["safe_possible_Q_mask"][state])
            assert f == int(classification["fixed_winner"][state])
            if kind == 1:
                assert safe & (1 << f) and not safe_top
                exact = F(ts[f]) - max(low.values())
            else:
                assert kind == 2 and not safe & (1 << f) and safe_top
                exact = max(high[a] for a in safe_top) - F(ts[f])
            given = F(float(new_meta["rhs"][row]))
            assert given >= exact
            previous = F(math.nextafter(float(given), -math.inf))
            assert previous < exact, "RHS must be the original least enclosing F64 word"
            return {"row": row, "global_state": state, "kind": kind, "legal_mask": legal,
                    "safe_mask": safe, "fixed_action": f, "possible_Q": tops, "safe_possible_Q": safe_top,
                    "exact_preoutward_rhs": str(exact), "actual_new_rhs": str(given),
                    "actual_new_rhs_hex": float(given).hex()}

        phase = "full_support_exact_mapping"
        entries, chosen, alpha, rows_checked = [], [], [], {}
        for k, old_row in enumerate(support):
            budget()
            state = old_row["descriptor"][0]
            matches = index.get(canonical_real_words(projected[k]), [])
            # With both bias coefficients in {-1,+1}, every positive-proportional match has factor one.
            assert abs(projected[k, -1]) == 1
            entry = {"support_ordinal": k, "original_row": old_row["row"],
                     "original_descriptor": old_row["descriptor"], "original_lambda": str(weights[k]),
                     "original_q0_translation_exact": str(q0_dot[k]),
                     "current_same_state_row_kind": int(classification["row_kind"][state]),
                     "current_same_state_possible_Q_mask": int(classification["possible_Q_mask"][state]),
                     "current_same_state_safe_possible_Q_mask": int(classification["safe_possible_Q_mask"][state]),
                     "matching_new_row_indices": list(map(int, matches)),
                     "same_state_new_row_indices": [int(r) for r in matches if int(row_state[r]) == state]}
            if not matches:
                entry.update(mapped=False, reason="No same-direction or positive-proportional state necessary row among all 18788 current rows; no term dropped or alternative inequality synthesized.")
                entries.append(entry)
                continue
            row = min(matches, key=lambda r: (F(float(new_meta["rhs"][r])), int(row_state[r]), r))
            assert np.array_equal(projected[k], dense[row])
            if row not in rows_checked:
                rows_checked[row] = audit_new_row(row)
            current = F(float(new_meta["rhs"][row]))
            raw_relaxed = F(float.fromhex(old_row["raw_bound_hex"])) + epsilon
            serial = sum((abs(F(float(a))) * rho[j//49][j%49] for j, a in enumerate(selected[k])), F(0))
            translated = raw_relaxed - q0_dot[k]
            serial_sufficient = translated - serial
            entry.update(mapped=True, selected_new_row=row, positive_proportional_factor="1",
                         chosen_new_row=rows_checked[row], new_bound_exact=str(current),
                         old_relaxed_ideal_translation_rhs=str(translated),
                         serialization_abs_bound_exact=str(serial),
                         old_serialized_constraint_sufficient_u_rhs=str(serial_sufficient),
                         new_row_implies_old_ideal_translated_constraint=current <= translated,
                         new_row_implies_old_serialized_relaxed_constraint_via_rho=current <= serial_sufficient)
            entries.append(entry)
            chosen.append(row)
            alpha.append(F(1))
        all_mapped = all(row["mapped"] for row in entries)
        assert len(entries) == len(support) == 50
        new_certificate = None
        if all_mapped:
            assert len(chosen) == len(weights)
            mu = [w * a for w, a in zip(weights, alpha)]
            new_normal = [sum((w * F(float(dense[r, j])) for w, r in zip(mu, chosen)), F(0)) for j in range(49)]
            assert all(v == 0 for v in new_normal) and all(w > 0 for w in mu)
            new_rhs = sum((w * F(float(new_meta["rhs"][r])) for w, r in zip(mu, chosen)), F(0))
            aggregate = {}
            for w, r in zip(mu, chosen):
                aggregate[r] = aggregate.get(r, F(0)) + w
            new_certificate = {"complete_original_support_preserved": True, "old_support_terms": 50,
                               "new_unique_rows": len(aggregate), "nonnegative_multipliers": True,
                               "weighted_normal_u49_exact": list(map(str, new_normal)),
                               "weighted_normal_z49_exact": ["0"] * 49,
                               "weighted_rhs_exact": str(new_rhs), "weighted_rhs": float(new_rhs),
                               "strictly_negative": new_rhs < 0,
                               "support": [{"row": int(r), "lambda": str(w)} for r, w in sorted(aggregate.items())],
                               "no_old_RHS_assumed": True}
            write(out / "NEW_CERTIFICATE_OR_NONNEGATIVE_RESIDUAL.private.json", new_certificate)
        write(out / "FULL_SUPPORT_MAPPING.private.json", entries)
        write(out / "ORIGINAL_CERTIFICATE_RECHECK.private.json", {
            "support": 50, "lambda_sum_exact": "1", "all_lambda_positive": True,
            "normal147_exact": list(map(str, normal)), "projected_normal49_exact": list(map(str, projected_normal)),
            "q0_translation_weighted_exact": "0", "residuals_exact": {k: str(v) for k, v in residuals.items()},
            "complete_original_rows_reconstructed_from_old_captured_H": True})
        status = ("EXACT_CURRENT_OUTER_INFEASIBILITY_CERTIFIED" if new_certificate and new_certificate["strictly_negative"]
                  else "FULL_SUPPORT_MIGRATION_NOT_ESTABLISHED_UNPROVEN")
        result = {"schema": protocol["schema"], "status": status, "original_certificate_valid": True,
                  "original_support": 50, "mapped_support": sum(row["mapped"] for row in entries),
                  "unmapped_support": sum(not row["mapped"] for row in entries),
                  "new_unique_rows_checked": len(rows_checked),
                  "old_ideal_RHS_implied_count": sum(row.get("new_row_implies_old_ideal_translated_constraint", False) for row in entries),
                  "old_serialized_RHS_implied_by_rho_count": sum(row.get("new_row_implies_old_serialized_relaxed_constraint_via_rho", False) for row in entries),
                  "all_support_mapped": all_mapped,
                  "new_exact_certificate": new_certificate is not None and new_certificate["strictly_negative"],
                  "new_weighted_rhs_exact": None if new_certificate is None else new_certificate["weighted_rhs_exact"],
                  "scope": protocol["scope"], "unmapped_does_not_prove_nonimplication_under_arbitrary_row_combinations": True,
                  "no_universal_Q147_or_full_Delta_exclusion": True,
                  "counts": {"optimizer_calls": 0, "neural_backend_forward_calls": 0, "new_value_DPs": 0,
                             "new_worlds": 0, "fresh512_accessed": False, "final1024_accessed": False,
                             "checkpoint_candidates": 0, "captured_state_rows_loaded": 59256,
                             "existing_new_necessary_rows_indexed": 18788, "exact_old_q0_dot_rows": 50,
                             "original_certificate_normal_coordinates": 147, "projected_normal_coordinates": 49},
                  "old_certificate_sha256": sha(blobs["q_stage_v1/result/FARKAS_CERTIFICATE.private.json"]),
                  "new_LP_sha256": sha(blobs["common_q49_shift_v1/result/LP_CSC.private.npz"])}
    except BaseException:
        result = {"status": "FAILED_PREFIX_PRESERVED", "phase": phase, "error": traceback.format_exc(),
                  "optimizer_calls": 0, "neural_backend_forward_calls": 0, "new_worlds": 0}
    finally:
        assert result is not None
        result["cost"] = {"imports_cpu_seconds": _IMPORT_CPU, "imports_wall_seconds": _IMPORT_WALL,
                          "whole_cpu_seconds_through_audit": time.process_time() - _STARTED_CPU,
                          "whole_wall_seconds_through_audit": time.monotonic() - _STARTED_WALL}
        result["source_protocol_sha256"] = sha(protocol_raw)
        result["production_adoption"] = False
        write(out / "INPUT_ATTESTATION.private.json", reads)
        write(out / "RESULT.json", result)
        manifest = {p.name: {"bytes": p.stat().st_size, "sha256": sha(p.read_bytes())} for p in sorted(out.iterdir()) if p.is_file()}
        write(out / "MANIFEST.json", manifest)
        print(json.dumps(result, allow_nan=False), flush=True)
    return int(result["status"] == "FAILED_PREFIX_PRESERVED")


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1])))
