"""Independent fixed50 certificate audit from original native08 trace words; no solve."""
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


def npy_payload(npz_raw, member, expected_descr, expected_shape):
    with zipfile.ZipFile(BytesIO(npz_raw)) as z:
        assert len(z.namelist()) == len(set(z.namelist()))
        raw = z.read(member)
    assert raw[:6] == b"\x93NUMPY"
    version = tuple(raw[6:8])
    assert version in ((1, 0), (2, 0), (3, 0))
    size = 2 if version == (1, 0) else 4
    hlen = int.from_bytes(raw[8:8 + size], "little")
    begin = 8 + size
    header = ast.literal_eval(raw[begin:begin + hlen].decode("utf-8" if version == (3, 0) else "latin1").strip())
    assert set(header) == {"descr", "fortran_order", "shape"}
    assert header["descr"] == expected_descr and header["fortran_order"] is False
    assert header["shape"] == expected_shape
    itemsize = {"<f8": 8, "|i1": 1}[expected_descr]
    payload = raw[begin + hlen:]
    assert len(payload) == math.prod(expected_shape) * itemsize
    return payload


def xf(value):
    return F(*float(value).as_integer_ratio())


def main(root):
    out = root / "result"
    out.mkdir(mode=0o700, exist_ok=False)
    phase = "source_and_input_authentication"
    counts = {"optimizer_calls": 0, "exact_linear_solves": 0, "neural_backend_forwards": 0,
              "new_readout_evaluations": 0, "new_Bellman_DPs": 0, "new_checkpoints": 0,
              "capsule_members_authenticated": 0, "capsule_state_rows_counted": 0,
              "native_trace_worlds_read": 0, "native_trace_state_rows_bijected": 0,
              "fixed_support_rows_checked": 0, "native_coordinate_identities": 0,
              "original_coordinate_identities": 0, "convex_centroid_identities": 0}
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

    try:
        seal_raw = (root / "SOURCE_SEAL.json").read_bytes()
        seal = json.loads(seal_raw)
        assert seal["all_git_content_equals_H"] is True
        for name, pin in seal["files"].items():
            read_path(root / name, pin)
        protocol = json.loads((root / "PROTOCOL.json").read_bytes())
        assert sys.flags.optimize == 0 and sys.byteorder == "little"
        assert sys.version_info[:3] == tuple(protocol["python_version"])
        source_tree = ast.parse((root / "audit.py").read_text())
        prior_tree = ast.parse(input_raw("native_prior_audit_source"))
        prior_fn = next(n for n in prior_tree.body if isinstance(n, ast.FunctionDef) and n.name == "state_key")
        own_fn = next(n for n in source_tree.body if isinstance(n, ast.FunctionDef) and n.name == "state_key")
        assert ast.dump(prior_fn, include_attributes=False) == ast.dump(own_fn, include_attributes=False)
        blobs = {name: input_raw(name) for name in protocol["inputs"] if name != "native_prior_audit_source"}
        old_cert = json.loads(blobs["old_certificate"])
        new_cert = json.loads(blobs["recovered_certificate"])
        new_result = json.loads(blobs["recovery_result"])
        new_manifest = json.loads(blobs["recovery_manifest"])
        native_manifest = json.loads(blobs["native_manifest"])
        native_lineage = json.loads(blobs["native_lineage"])
        native_result = json.loads(blobs["native_result"])
        native_seal = json.loads(blobs["native_seal"])
        recovery_seal = json.loads(blobs["recovery_seal"])
        assert recovery_seal["commit"] == protocol["recovery_commit"]
        assert new_result["source_commit"] == protocol["recovery_commit"]
        assert new_result["status"] == "NATIVE_CAPTURE_REAL_AFFINE_NONSEPARABILITY_CERTIFIED"
        assert native_seal["commit"] == protocol["native_qualification_commit"]
        assert native_seal["runtime_baseline"] == protocol["native_source_commit"]
        assert native_result["status"] == protocol["native_result_status"]
        assert len(native_lineage["worlds"]) == 128
        assert old_cert["exact_certificate_valid"] is True
        assert new_cert["valid_nonnegative_certificate"] is True
        for alias, name in (("recovered_certificate", "FIXED_SUPPORT_RECOVERY.private.json"),
                            ("recovered_words", "FIXED_SUPPORT_WORDS.private.npz"),
                            ("recovery_result", "RESULT.json"),
                            ("recovery_group_summary", "NATIVE_ORIGINAL_LABEL_GROUPS.private.json")):
            p = protocol["inputs"][alias]
            assert new_manifest[name] == {"bytes": p["bytes"], "sha256": p["sha256"]}
        support = old_cert["support"]
        assert len(support) == len(new_cert["complete_50_input_rows"]) == 50
        assert len({r["row"] for r in support}) == 50
        old_lam = [F(r["lambda_exact"]) for r in support]
        lam = [F(v) for v in new_cert["recovered_lambda_exact"]]
        assert len(lam) == 50 and all(v > 0 for v in lam) and all(v > 0 for v in old_lam)
        assert sum(lam, F(0)) == sum(old_lam, F(0)) == 1
        assert list(map(str, old_lam)) == new_cert["original_lambda_exact"]
        by_world = {}
        for j, row in enumerate(support):
            ident = row["identity"]
            assert isinstance(ident["world"], int) and 0 <= ident["world"] < 128
            assert isinstance(ident["state"], int) and ident["state"] >= 0
            assert ident["y"] in (-1, 1)
            by_world.setdefault(ident["world"], []).append(j)
        original_rows, native_rows, labels, witness = [None] * 50, [None] * 50, [None] * 50, [None] * 50
        capsule_manifest = json.loads(blobs["capsule_manifest"])
        assert capsule_manifest["capsule_sha256"] == protocol["inputs"]["capsule"]["sha256"]
        assert capsule_manifest["capsule_bytes"] == len(blobs["capsule"])
        offset = 0
        phase = "original_capsule_and_raw_native_trace_join"
        with zipfile.ZipFile(BytesIO(blobs["capsule"])) as capsule:
            assert len(capsule.namelist()) == len(set(capsule.namelist())) == 257
            assert set(capsule.namelist()) == set(capsule_manifest["members"])

            def member(name):
                raw = capsule.read(name)
                pin = capsule_manifest["members"][name]
                actual = {"bytes": len(raw), "sha256": sha(raw)}
                assert actual == pin, name
                assert name not in attestation["capsule_members"], name
                attestation["capsule_members"][name] = actual
                counts["capsule_members_authenticated"] += 1
                return raw

            observations = [json.loads(line) for line in member("repair/confirmation/OBSERVATIONS.jsonl").decode().splitlines()]
            assert len(observations) == 128
            for world in range(128):
                budget()
                prefix = f"repair/confirmation/world_{world:03}/"
                graph_raw = gzip.decompress(member(prefix + "graph.private.json.gz"))
                array_raw = member(prefix + "arrays.private.npz")
                assert len(graph_raw) <= protocol["resources"]["maximum_graph_bytes"]
                assert sha(graph_raw) == observations[world]["graph_sha256"]
                graph = json.loads(graph_raw)
                n = len(graph["states"])
                assert len(graph["masks"]) == len(graph["posterior"]) == n
                lineage = native_lineage["worlds"][world]
                assert lineage["ordinal"] == world and lineage["states"] == n
                assert lineage["graph_sha256"] == sha(graph_raw)
                counts["capsule_state_rows_counted"] += n
                if world not in by_world:
                    offset += n
                    continue
                old_words = npy_payload(array_raw, "hidden.npy", "<f8", (n, 49))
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
                old_mapping = {state_key(s): i for i, s in enumerate(graph["states"])}
                assert len(old_mapping) == n and len(native["rows"]) == n
                native_for_old = {}
                for native_index, row in enumerate(native["rows"]):
                    raw_key = bytes.fromhex(row["state_key_hex"])
                    assert sha(raw_key) == row["state_sha256"]
                    key = state_key(row["state"])
                    assert state_key(json.loads(raw_key)) == key
                    assert key in old_mapping
                    old_index = old_mapping[key]
                    assert old_index not in native_for_old
                    assert row["legal"] == graph["masks"][old_index]
                    assert len(row["legal"]) == 6 and all(type(x) is bool for x in row["legal"])
                    native_for_old[old_index] = (native_index, row)
                assert set(native_for_old) == set(range(n))
                counts["native_trace_worlds_read"] += 1
                counts["native_trace_state_rows_bijected"] += n
                attestation["native_worlds"].append({"world": world, "states": n, "trace_sha256": pin["sha256"],
                                                     "graph_sha256": sha(graph_raw), "public_sha256": lineage["public_sha256"]})
                for j in by_world[world]:
                    s = support[j]["identity"]["state"]
                    assert 0 <= s < n and support[j]["row"] == offset + s
                    p = graph["posterior"][s]
                    assert math.isfinite(p) and 0 <= p <= 1 and p != 0.5
                    y = 1 if p > 0.5 else -1
                    identity = {"world": world, "state": s, "y": y, "posterior_hex": float(p).hex()}
                    assert identity == support[j]["identity"]
                    ni, row = native_for_old[s]
                    native_word = bytes.fromhex(row["hidden_f64_le_hex"])
                    old_word = old_words[s * 392:(s + 1) * 392]
                    assert len(native_word) == len(old_word) == 392
                    hn, ho = struct.unpack("<49d", native_word), struct.unpack("<49d", old_word)
                    assert all(math.isfinite(v) and abs(v) <= 1 for v in hn + ho)
                    assert native_word[-8:] == old_word[-8:] == struct.pack("<d", 1.)
                    mask = sum(1 << k for k, yes in enumerate(row["legal"]) if yes)
                    recorded = new_cert["complete_50_input_rows"][j]
                    assert recorded["original"] == identity and recorded["row"] == offset + s
                    assert recorded["legal_mask"] == mask and recorded["native_feature_sha256"] == sha(native_word)
                    original_rows[j], native_rows[j], labels[j] = ho, hn, y
                    witness[j] = {"support_ordinal": j, "global_old_row": offset + s, "identity": identity,
                                  "native_row": ni, "native_state_sha256": row["state_sha256"],
                                  "legal_mask": mask, "native_hidden49_le_hex": native_word.hex(),
                                  "original_hidden49_le_hex": old_word.hex(),
                                  "lambda_exact": str(lam[j]), "original_lambda_exact": str(old_lam[j])}
                    counts["fixed_support_rows_checked"] += 1
                offset += n
        assert offset == 59256 and counts["capsule_members_authenticated"] == 257
        assert counts["fixed_support_rows_checked"] == 50 and all(v is not None for v in witness)
        assert npy_payload(blobs["recovered_words"], "native_H.npy", "<f8", (50, 49)) == b"".join(bytes.fromhex(w["native_hidden49_le_hex"]) for w in witness)
        assert npy_payload(blobs["recovered_words"], "original_H.npy", "<f8", (50, 49)) == b"".join(bytes.fromhex(w["original_hidden49_le_hex"]) for w in witness)
        assert npy_payload(blobs["recovered_words"], "labels.npy", "|i1", (50,)) == struct.pack("<50b", *labels)
        phase = "independent_exact_certificate_multiplication"
        old_sums = [sum((a * y * xf(h[k]) for a, y, h in zip(old_lam, labels, original_rows)), F(0)) for k in range(49)]
        native_old_sums = [sum((a * y * xf(h[k]) for a, y, h in zip(old_lam, labels, native_rows)), F(0)) for k in range(49)]
        native_sums = [sum((a * y * xf(h[k]) for a, y, h in zip(lam, labels, native_rows)), F(0)) for k in range(49)]
        assert all(v == 0 for v in old_sums) and all(v == 0 for v in native_sums)
        assert list(map(str, old_sums)) == new_cert["original_coordinate_sums_exact"]
        assert list(map(str, native_old_sums)) == new_cert["native_sums_using_original_lambda_exact"]
        assert list(map(str, native_sums)) == new_cert["recovered_coordinate_sums_exact"]
        assert old_cert["coordinate_sums_exact"] == list(map(str, old_sums))
        positive = sum((a for a, y in zip(lam, labels) if y == 1), F(0))
        negative = sum((a for a, y in zip(lam, labels) if y == -1), F(0))
        assert positive == negative == F(1, 2)
        assert str(positive) == new_cert["positive_mass_exact"] and str(negative) == new_cert["negative_mass_exact"]
        assert new_cert["recovered_total_exact"] == "1"
        drift = sum((abs(a - b) for a, b in zip(lam, old_lam)), F(0))
        assert str(drift) == new_cert["lambda_L1_change_exact"]
        cp = [2 * sum((a * xf(h[k]) for a, y, h in zip(lam, labels, native_rows) if y == 1), F(0)) for k in range(48)]
        cn = [2 * sum((a * xf(h[k]) for a, y, h in zip(lam, labels, native_rows) if y == -1), F(0)) for k in range(48)]
        assert cp == cn
        counts["original_coordinate_identities"] = 49
        counts["native_coordinate_identities"] = 49
        counts["convex_centroid_identities"] = 48
        budget()
        exact = {"complete_support": witness, "native_coordinate_sums_exact": list(map(str, native_sums)),
                 "original_coordinate_sums_exact": list(map(str, old_sums)),
                 "original_lambda_native_sums_exact": list(map(str, native_old_sums)),
                 "lambda_sum_exact": "1", "positive_mass_exact": str(positive), "negative_mass_exact": str(negative),
                 "common_convex_centroid48_exact": list(map(str, cp)), "lambda_L1_change_exact": str(drift),
                 "no_elimination_or_new_solve": True}
        write(out / "EXACT_WITNESS.private.json", exact)
        write(out / "INPUT_ATTESTATION.private.json", attestation)
        assert sum(p.stat().st_size for p in out.iterdir() if p.is_file()) <= protocol["resources"]["maximum_output_bytes"]
        result = {"schema": protocol["schema"], "status": "DIRECT_NATIVE_TRACE_FIXED50_CERTIFICATE_INDEPENDENTLY_VERIFIED",
                  "source_commit": seal["git_commit"], "source_seal_sha256": sha(seal_raw),
                  "all_50_coefficients_strictly_positive": True, "lambda_sum_exact": "1",
                  "positive_label_mass_exact": "1/2", "negative_label_mass_exact": "1/2",
                  "positive_label_rows": labels.count(1), "negative_label_rows": labels.count(-1),
                  "original_lambda_native_nonzero_coordinates": sum(v != 0 for v in native_old_sums),
                  "native_lambda_exact_zero_coordinates": 49,
                  "native_words_directly_from_original_08_json": True,
                  "exported_support_npz_exactly_matches_direct_words": True,
                  "full_partition_or_all_label_group_claim_reaudited": False,
                  "rank_or_uniqueness_recomputed": False,
                  "scope": protocol["scope"], "counts": counts,
                  "cost": {"imports_cpu_seconds": IC, "imports_wall_seconds": IW,
                           "whole_cpu_seconds_through_audit": time.process_time() - C0,
                           "whole_wall_seconds_through_audit": time.monotonic() - W0,
                           "timing_scope": "After import time, before remaining stdlib imports; excludes interpreter startup and final RESULT/MANIFEST serialization."},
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
