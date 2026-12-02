"""Exact retrospective oracle/representation audit; fixed original input bytes.

This is a new recovery implementation, not the lost original source or run.
It does not evaluate a neural model, optimize parameters, or sample worlds.
"""
import argparse
from fractions import Fraction as F
import hashlib
import itertools
import json
import math
from pathlib import Path
import resource
import struct
import time
import zipfile


def pin(b):
    return {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}


def exact(x):
    assert type(x) in (float, int) and math.isfinite(x)
    return F(x)


def packed(x):
    return {"numerator": str(x.numerator), "denominator": str(x.denominator), "display": float(x)}


def stored(x):
    return F(int(x["numerator_hex"], 16), int(x["denominator_hex"], 16))


def write(path, x):
    b = (json.dumps(x, sort_keys=True, separators=(",", ":")) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(b)
    assert path.read_bytes() == b
    return pin(b)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    started, cpu = time.monotonic(), time.process_time()
    protocol_raw = Path(args.protocol).read_bytes()
    p = json.loads(protocol_raw)
    assert pin(Path(__file__).read_bytes()) == p["source"]
    root, output = Path(p["input_root"]), Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    manifest_raw = (root / "EXPORT_PROTOCOL.json").read_bytes()
    assert pin(manifest_raw) == p["input_manifest"]
    manifest = json.loads(manifest_raw)
    specs = {s["member"]: s for s in manifest["files"]}
    prior_raw = (root / "prior/SELECTED_POLICY.json").read_bytes()
    assert pin(prior_raw) == p["exact_KEEP"]
    prior = json.loads(prior_raw)
    counts = {"archive_members_verified": 0, "exact_oracle_state_equations": 0,
              "exact_KEEP_equations": 0, "action_edge_terms": 0, "order_state_checks": 0}
    worlds, rows, oracle = [], [], []
    position = 0
    for wi in range(16):
        label = ("IID_" if wi < 8 else "OOD_") + f"{wi % 8:03}"
        member = f"original/{wi + 9:02}_{label}.zip"
        raw = (root / member).read_bytes()
        assert pin(raw) == {k: specs[member][k] for k in ("bytes", "sha256")}
        with zipfile.ZipFile(root / member) as archive:
            assert len(set(archive.namelist())) == len(archive.namelist())
            data = {n: archive.read(n) for n in archive.namelist()}
        mm = json.loads(data["MEMBER_SHA256.json"])
        assert set(data) == set(mm) | {"MEMBER_SHA256.json"}
        for n, expected in mm.items():
            assert pin(data[n]) == expected
            counts["archive_members_verified"] += 1
        bindings = json.loads(data["BINDINGS.json"])
        assert bindings["metadata"]["ORIGINAL/KEEP"]["model_file"]["sha256"] == p["checkpoint_sha256"]
        graph = json.loads(data["GRAPH.json"])
        n = len(graph["states"])
        assert n == prior["world_state_counts"][wi]
        assert sorted(graph["order"]) == list(range(n))
        order = {s: i for i, s in enumerate(graph["order"])}
        assert len(data["X.f64le"]) == n * 680
        assert len(data["ORIGINAL_H.f64le"]) == n * 392
        assert len(data["ORIGINAL_KEEP_scores.f64le"]) == n * 48
        keep = struct.unpack("<" + "q" * n, data["ORIGINAL_KEEP_actions.i64le"])
        assert list(keep) == prior["keep_actions"][position:position + n]
        kv = [stored(x) for x in prior["keep_values"][position:position + n]]
        position += n
        local = []
        for s in range(n):
            h = data["ORIGINAL_H.f64le"][s * 392:(s + 1) * 392]
            x = data["X.f64le"][s * 680:(s + 1) * 680]
            sw = data["ORIGINAL_KEEP_scores.f64le"][s * 48:(s + 1) * 48]
            scores = struct.unpack("<6d", sw)
            assert all(math.isfinite(v) for v in struct.unpack("<49d", h) + struct.unpack("<85d", x) + scores)
            mask = graph["masks"][s]
            assert len(mask) == 6 and all(type(b) is bool for b in mask)
            assert all(mask[a] for a in (0, 4, 5))
            legal = [a for a in range(6) if mask[a]]
            terminal_order = tuple(sorted((0, 4, 5), key=lambda a: (-scores[a], a)))
            assert min(legal, key=lambda a: (-scores[a], a)) == keep[s]
            fixed = [a for a in legal if a in (1, 2, 3)] + [terminal_order[0]]
            edges = [[(exact(q), child, exact(fee)) for q, child, fee in er] for er in graph["edges"][s]]
            assert len(edges) == 3
            assert all(q >= 0 and fee >= 0 and type(child) is int and order[child] > order[s]
                       for er in edges for q, child, fee in er)
            fixed_words = b"".join(sw[a * 8:(a + 1) * 8] for a in (0, 4, 5))
            local.append({"world": wi, "state": s, "h": h, "x": x, "h_fixed": h + fixed_words,
                          "x_fixed": x + fixed_words, "mask": mask, "mask_key": tuple(mask),
                          "legal": legal, "fixed": fixed, "terminal_order": terminal_order,
                          "edges": edges, "terminal": {a: exact(graph["terminal"][s][a]) for a in (0, 4, 5)}})

        def value(s, a, v):
            if a in (0, 4, 5):
                return local[s]["terminal"][a]
            counts["action_edge_terms"] += len(local[s]["edges"][a - 1])
            return sum((q * (v[child] - fee) for q, child, fee in local[s]["edges"][a - 1]), F())

        full, fixed = [F()] * n, [F()] * n
        for s in reversed(graph["order"]):
            assert value(s, keep[s], kv) == kv[s]
            counts["exact_KEEP_equations"] += 1
            for name, domain, vector in (("full", local[s]["legal"], full), ("fixed", local[s]["fixed"], fixed)):
                q = {a: value(s, a, vector) for a in domain}
                vector[s] = max(q.values())
                local[s][name + "_best"] = tuple(a for a in domain if q[a] == vector[s])
                local[s][name + "_value"] = vector[s]
                counts["exact_oracle_state_equations"] += 1
            assert full[s] >= fixed[s] >= kv[s]
        r = graph["initial"]
        worlds.append({"world": label, "states": n, "root": r, "archive": pin(raw),
                       "KEEP": packed(kv[r]), "fixed_B_upper": packed(fixed[r]), "full_upper": packed(full[r]),
                       "fixed_B_root_headroom": packed(fixed[r] - kv[r]),
                       "full_minus_fixed_B_root_gap": packed(full[r] - fixed[r]),
                       "fixed_B_improvable_states": sum(a > b for a, b in zip(fixed, kv)),
                       "full_above_fixed_B_states": sum(a > b for a, b in zip(full, fixed))})
        oracle.append({"world": label, "full": [packed(v) for v in full], "fixed_B": [packed(v) for v in fixed],
                       "full_argmax": [r["full_best"] for r in local], "fixed_B_argmax": [r["fixed_best"] for r in local]})
        rows.extend(local)
    assert position == len(rows) == 8688 == len(prior["keep_values"])
    permutations = tuple(itertools.permutations(range(6)))
    audits = {}
    for key, profile in (("h", "full"), ("h_fixed", "fixed"), ("x", "full"), ("x_fixed", "fixed")):
        groups = {}
        for row in rows:
            groups.setdefault(row[key], []).append(row)
        repeated = [g for g in groups.values() if len(g) > 1]
        same_conflicts, order_conflicts = [], []
        for group in repeated:
            by_mask = {}
            for row in group:
                by_mask.setdefault(row["mask_key"], []).append(row)
            for subgroup in by_mask.values():
                common = set(subgroup[0][profile + "_best"])
                for row in subgroup[1:]:
                    common.intersection_update(row[profile + "_best"])
                if not common:
                    same_conflicts.append([[r["world"], r["state"]] for r in subgroup])
            if profile == "fixed":
                assert all(r["terminal_order"] == group[0]["terminal_order"] for r in group)
            found = False
            for perm in permutations:
                if profile == "fixed" and tuple(a for a in perm if a in (0, 4, 5)) != group[0]["terminal_order"]:
                    continue
                passed = True
                for row in group:
                    selected = next(a for a in perm if row["mask"][a])
                    counts["order_state_checks"] += 1
                    if selected not in row[profile + "_best"]:
                        passed = False
                        break
                if passed:
                    found = True
                    break
            if not found:
                order_conflicts.append([[r["world"], r["state"]] for r in group])
        audits[key + "_" + profile] = {"groups": len(groups), "repeated_groups": len(repeated),
            "states_in_repeated_groups": sum(map(len, repeated)), "same_mask_conflicts": same_conflicts,
            "score_order_relaxation_conflicts": order_conflicts}
    private_pin = write(output / "ORACLE.private.json", oracle)
    result = {"schema": "hepta-representation-recovery-v2", "protocol": pin(protocol_raw), "source": p["source"],
              "recovery_of_findings_not_original_run_bytes": True, "worlds": worlds, "audits": audits,
              "private_oracle": private_pin, "counts": counts, "states": len(rows),
              "CPU_seconds_before_final_write": time.process_time() - cpu,
              "wall_seconds_before_final_write": time.monotonic() - started,
              "maxrss_KiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "new_worlds": 0, "model_forwards": 0, "parameter_edits": 0, "training_steps": 0,
              "scope": "Exact stored finite-DAG retrospective diagnostic. No conflict does not imply Markov sufficiency, linear realizability, original-norm feasibility, simultaneous root optimality, future quality, or financial return."}
    result_pin = write(output / "RESULT.json", result)
    print(json.dumps({"result": result_pin, "states": len(rows), "groups": {k: v["groups"] for k, v in audits.items()},
                      "conflicts": {k: len(v["score_order_relaxation_conflicts"]) for k, v in audits.items()}}))


if __name__ == "__main__":
    main()
