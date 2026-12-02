"""One bounded outer-MILP proposal for every disclosed safe-action state.

The optimizer is never a certificate. Only serialized whole-model replay can
qualify an endpoint. No fresh worlds, desired-action anchors or second solve.
"""
from fractions import Fraction as F
from io import BytesIO
from pathlib import Path
import copy
import ctypes
import gzip
import hashlib
import importlib
import json
import math
import os
import resource
import sys
import time
import traceback
import warnings
import zipfile

_import_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
IMPORT_TOTAL_CPU0 = time.process_time() + _import_usage.ru_utime + _import_usage.ru_stime
IMPORT_WALL0 = time.monotonic()

import numpy as np
import scipy
from scipy import sparse
from scipy.optimize import Bounds, LinearConstraint, milp

_import_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
IMPORT_CPU_SECONDS = time.process_time() + _import_usage.ru_utime + _import_usage.ru_stime - IMPORT_TOTAL_CPU0
IMPORT_WALL_SECONDS = time.monotonic() - IMPORT_WALL0

EPS = F(1, 2**30)
TAU = F(1, 2**20)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, value):
    raw = (json.dumps(value, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def checked(path, expected):
    raw = Path(path).read_bytes()
    assert sha(raw) == expected, str(path)
    return raw


def outward(value, upper):
    x = float(value)
    assert math.isfinite(x)
    if (F(x) < value) if upper else (F(x) > value):
        x = math.nextafter(x, math.inf if upper else -math.inf)
    assert (F(x) >= value) if upper else (F(x) <= value)
    return x


def acts(mask):
    return [a for a in range(6) if int(mask) & (1 << a)]


def words(model):
    n = model["network"]
    return np.r_[np.asarray(n["w1"]).ravel(), n["b1"],
                 np.asarray(n["w2"]).ravel(), n["b2"]].astype("<f8")


def head_rows(model):
    n = model["network"]
    return np.c_[np.asarray(n["w2"], dtype=np.float64),
                 np.asarray(n["b2"], dtype=np.float64)]


def elapsed_cpu(start):
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.process_time() + child.ru_utime + child.ru_stime - start


def prepare_inputs(root, out, protocol, budget):
    parent = root.parent
    p = protocol["inputs"]
    structural = parent / "safe_union_diagnostic_v2" / "result"
    manifest = json.loads(checked(structural / "MANIFEST.json", p["structural_manifest_sha256"]))
    checked(structural / "RESULT.json", p["structural_result_sha256"])
    provenance = json.loads(checked(parent / "INPUT_PROVENANCE.private.json", p["original_provenance_sha256"]))
    archive_path = Path(provenance["archive_path"])
    assert archive_path.stat().st_size == p["old_archive_bytes"]
    with archive_path.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == p["old_archive_sha256"]
    packet_path = parent / "confidence_gauge_evidence_v1/bundle_v1/Hepta_Confidence_Gauge_Four_Arm_Actual_Words_20261201.zip"
    with packet_path.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == p["gauge_packet_sha256"]
    fixed_raw = checked(parent / "result/ALL_CORRECT_TERMINAL/PROPOSED_B49.MODEL.json.gz", p["fixed_B_gzip_sha256"])
    fixed = json.loads(gzip.decompress(fixed_raw))
    hidden, old_scores, new_terminal, legal, safe, effective, contexts, source_rows = [], [], [], [], [], [], [], [], []
    offset = 0
    with zipfile.ZipFile(archive_path) as archive, zipfile.ZipFile(packet_path) as packet:
        packed = archive.read("repair/candidates/KEEP.MODEL.json.gz")
        assert sha(packed) == p["KEEP_gzip_sha256"]
        original_raw = gzip.decompress(packed)
        assert sha(original_raw) == p["KEEP_raw_sha256"]
        original = json.loads(original_raw)
        restored = copy.deepcopy(fixed)
        restored["network"]["w2"][3] = original["network"]["w2"][3]
        restored["network"]["b2"][3] = original["network"]["b2"][3]
        assert restored == original
        original_words = words(original)
        fixed_words = words(fixed)
        b_indices = np.r_[np.arange(4272, 4320), 4323]
        keep_indices = np.setdiff1d(np.arange(4324), b_indices)
        assert original_words[keep_indices].tobytes() == fixed_words[keep_indices].tobytes()
        observations = [json.loads(line) for line in archive.read("repair/confirmation/OBSERVATIONS.jsonl").decode().splitlines()]
        assert len(observations) == 128
        for ordinal, observation in enumerate(observations):
            budget()
            prefix = f"repair/confirmation/world_{ordinal:03}/"
            graph_raw = gzip.decompress(archive.read(prefix + "graph.private.json.gz"))
            assert sha(graph_raw) == observation["graph_sha256"]
            graph = json.loads(graph_raw)
            array_raw = archive.read(prefix + "arrays.private.npz")
            with np.load(BytesIO(array_raw), allow_pickle=False) as arrays:
                h = arrays["hidden"].copy()
                scores = arrays["KEEP_scores"].copy()
                old_actions = arrays["KEEP_actions"].copy()
            composition_raw = packet.read(f"experiment/result/worlds/world_{ordinal:03}/COMPOSITION.private.npz")
            with np.load(BytesIO(composition_raw), allow_pickle=False) as arrays:
                assert arrays["KEEP_scores"].tobytes() == scores.tobytes()
                terminals = arrays["B_ONLY_scores"][:, 4:].copy()
            mask_name = f"worlds/world_{ordinal:03}.MASKS.private.npz"
            mask_raw = checked(structural / mask_name, manifest[mask_name]["sha256"])
            with np.load(BytesIO(mask_raw), allow_pickle=False) as arrays:
                s = arrays["safe"].copy()
                e = arrays["effective"].copy()
            n = len(graph["states"])
            masks = np.asarray([sum(1 << a for a, yes in enumerate(row) if yes) for row in graph["masks"]], dtype=np.uint8)
            assert np.all((masks & 49) == 49), "All fixed STOP/terminal actions must be legal"
            fixed_choice = np.asarray([max((0, 4, 5), key=lambda a: (0. if a == 0 else row[a - 4], -a)) for row in terminals])
            expect_effective = (masks & 14) | np.left_shift(np.uint8(1), fixed_choice.astype(np.uint8))
            assert np.array_equal(e, expect_effective)
            assert np.all(s & np.left_shift(np.uint8(1), old_actions.astype(np.uint8)))
            assert np.all(s & e) and np.all((s & masks) == s)
            assert h.shape == (n, 49) and h.dtype == np.dtype("float64")
            assert scores.shape == (n, 6) and terminals.shape == (n, 2)
            assert np.isfinite(h).all() and (np.abs(h) <= 1).all() and np.all(h[:, -1] == 1)
            assert np.isfinite(scores).all() and np.isfinite(terminals).all()
            hidden.append(h); old_scores.append(scores); new_terminal.append(terminals)
            legal.append(masks); safe.append(s); effective.append(e)
            contexts.append({"ordinal": ordinal, "domain": observation["domain"], "start": offset,
                             "end": offset + n, "initial": graph["initial"]})
            source_rows.append({"ordinal": ordinal, "graph_sha256": sha(graph_raw),
                                "arrays_sha256": sha(array_raw), "mask_sha256": sha(mask_raw),
                                "composition_sha256": sha(composition_raw), "states": n})
            offset += n
    assert offset == 59256
    rows0, rowsB = head_rows(original), head_rows(fixed)
    total2 = sum((F(float(q))**2 for q in rows0[:3].flat), F(0)) / 4
    bdelta2 = sum(((F(float(x)) - F(float(y)))**2 for x, y in zip(rowsB[3], rows0[3])), F(0))
    remaining2 = total2 - bdelta2
    assert remaining2 > 0
    radius = math.sqrt(float(remaining2))
    while F(radius)**2 < remaining2:
        radius = math.nextafter(radius, math.inf)
    q0 = rows0[:3].ravel()
    lower = np.asarray([outward(F(float(q)) - F(radius), False) for q in q0])
    upper = np.asarray([outward(F(float(q)) + F(radius), True) for q in q0])
    cap = max(max(F(float(q)) - F(float(lo)), F(float(hi)) - F(float(q)))
              for q, lo, hi in zip(q0, lower, upper))
    gamma = F(100, 2**53 - 100)
    error = gamma * (max(sum((abs(F(float(q))) for q in row), F(0)) for row in rows0[:3])
                     + 49 * cap) + 100 * (1 + gamma) * F(1, 2**1074)
    assert error <= EPS
    write(out / "INPUT_LINEAGE.private.json", {"pins": p, "worlds": source_rows,
          "original_provenance": provenance, "total_radius2_exact": str(total2),
          "fixed_B_delta2_exact": str(bdelta2), "remaining_Q_radius2_exact": str(remaining2),
          "remaining_radius_outward_hex": radius.hex(), "box_max_displacement_exact": str(cap),
          "Q_forward_error_bound_exact": str(error), "Q_error_epsilon_exact": str(EPS),
          "no_grouping_assumption": True, "new_worlds": 0, "fresh512_accessed": False})
    return {"original": original, "fixed": fixed, "original_raw": original_raw,
            "fixed_raw": gzip.decompress(fixed_raw), "archive_path": archive_path,
            "packet_path": packet_path, "structural": structural, "manifest": manifest,
            "provenance": provenance, "H": np.concatenate(hidden),
            "old_scores": np.concatenate(old_scores), "new_terminal": np.concatenate(new_terminal),
            "legal": np.concatenate(legal), "safe": np.concatenate(safe),
            "effective": np.concatenate(effective), "contexts": contexts,
            "q0": q0, "lower": lower, "upper": upper, "box_cap": cap,
            "total2": total2, "bdelta2": bdelta2, "remaining2": remaining2}


def construct(problem, out, protocol, budget):
    H = problem["H"]
    safe, effective = problem["safe"], problem["effective"]
    nonzero = np.count_nonzero(H, axis=1)
    row_count, entry_cap, selectors, nontrivial = 294, 588, 0, 0
    for k in range(len(H)):
        S, U = acts(safe[k] & effective[k]), acts(effective[k] & (~int(safe[k]) & 63))
        assert S
        if not U:
            continue
        nontrivial += 1
        multiple = len(S) > 1
        if multiple:
            selectors += len(S)
            row_count += 1
            entry_cap += len(S)
        for i in S:
            for j in U:
                row_count += 1
                entry_cap += int(nonzero[k]) * (int(1 <= i <= 3) + int(1 <= j <= 3)) + int(multiple)
    caps = protocol["resources"]
    assert row_count <= caps["rows_max"] and entry_cap <= caps["stored_coefficients_max"]
    assert selectors <= caps["selector_binaries_max"]
    variables = 294 + selectors
    # Only preallocated numeric buffers; no Python list of millions of triples.
    data = np.empty(entry_cap, dtype=np.float64)
    indices = np.empty(entry_cap, dtype=np.int32)
    indptr = np.empty(row_count + 1, dtype=np.int32)
    lo = np.full(row_count, -np.inf, dtype=np.float64)
    hi = np.empty(row_count, dtype=np.float64)
    row_state = np.full(row_count, -1, dtype=np.int32)
    row_safe = np.full(row_count, -1, dtype=np.int8)
    row_unsafe = np.full(row_count, -1, dtype=np.int8)
    row_kind = np.zeros(row_count, dtype=np.uint8)
    count, cursor = 0, 0
    indptr[0] = 0

    def append(columns, values, lower, upper, state=-1, safe_action=-1, unsafe_action=-1, kind=0):
        nonlocal cursor, count
        assert len(columns) == len(values) and count < row_count
        end = cursor + len(columns)
        assert end <= entry_cap
        indices[cursor:end] = columns
        data[cursor:end] = values
        lo[count], hi[count] = lower, upper
        row_state[count], row_safe[count], row_unsafe[count], row_kind[count] = state, safe_action, unsafe_action, kind
        cursor, count = end, count + 1
        indptr[count] = cursor

    for j, q in enumerate(problem["q0"]):
        append([j, 147 + j], [1., -1.], -np.inf, float(q), kind=1)
        append([j, 147 + j], [-1., -1.], -np.inf, -float(q), kind=1)
    next_selector = 294
    max_M = F(0)
    for k, h in enumerate(H):
        if k % 128 == 0:
            budget()
        S, U = acts(safe[k] & effective[k]), acts(effective[k] & (~int(safe[k]) & 63))
        if not U:
            continue
        multiple = len(S) > 1
        zmap = {}
        if multiple:
            zmap = {a: next_selector + j for j, a in enumerate(S)}
            next_selector += len(S)
            append(list(zmap.values()), [1.] * len(S), 1., 1., state=k, kind=2)
        # Exact sum of the supplied hidden words, once per nontrivial state.
        spread = problem["box_cap"] * sum((abs(F(float(v))) for v in h), F(0))
        low_bound, high_bound, const = {}, {}, {}
        for a in acts(effective[k]):
            if 1 <= a <= 3:
                center = F(float(problem["old_scores"][k, a]))
                low_bound[a], high_bound[a] = center - EPS - spread, center + EPS + spread
                const[a] = F(0)
            else:
                value = F(0) if a == 0 else F(float(problem["new_terminal"][k, a - 4]))
                low_bound[a] = high_bound[a] = const[a] = value
        nz = np.flatnonzero(h)
        for i in S:
            for j in U:
                e = EPS * (int(1 <= i <= 3) + int(1 <= j <= 3))
                columns, values = [], []
                if 1 <= j <= 3:
                    columns.extend(((j - 1) * 49 + nz).tolist())
                    values.extend(h[nz].tolist())
                if 1 <= i <= 3:
                    columns.extend(((i - 1) * 49 + nz).tolist())
                    values.extend((-h[nz]).tolist())
                rhs = e - (const[j] - const[i])
                if multiple:
                    M = F(outward(max(F(0), high_bound[j] - low_bound[i] - e), True))
                    max_M = max(max_M, M)
                    # Rounded M is itself an exact coefficient; RHS uses that word.
                    if M:
                        columns.append(zmap[i]); values.append(float(M))
                    rhs += M
                append(columns, values, -np.inf, outward(rhs, True), state=k, safe_action=i, unsafe_action=j, kind=3)
    assert count == row_count and next_selector == variables
    matrix_csr = sparse.csr_array((data[:cursor], indices[:cursor], indptr), shape=(row_count, variables))
    matrix_csc = matrix_csr.tocsc()
    matrix_csc.sort_indices()
    del matrix_csr, data, indices, indptr
    assert matrix_csc.indices.dtype == np.int32 and matrix_csc.indptr.dtype == np.int32
    assert np.isfinite(matrix_csc.data).all() and np.isfinite(hi).all()
    lower = np.r_[problem["lower"], np.zeros(147 + selectors)]
    tupper = np.asarray([outward(max(F(float(q))-F(float(a)), F(float(b))-F(float(q))), True)
                         for q, a, b in zip(problem["q0"], problem["lower"], problem["upper"])])
    upper = np.r_[problem["upper"], tupper, np.ones(selectors)]
    integrality = np.r_[np.zeros(294, dtype=np.uint8), np.ones(selectors, dtype=np.uint8)]
    objective = np.r_[np.zeros(147), np.ones(147), np.zeros(selectors)]
    sparse.save_npz(out / "MILP_CSC.private.npz", matrix_csc, compressed=True)
    np.savez_compressed(out / "MILP_METADATA.private.npz", objective=objective, lower=lower, upper=upper,
                        integrality=integrality, constraint_lower=lo, constraint_upper=hi,
                        row_state=row_state, row_safe=row_safe, row_unsafe=row_unsafe, row_kind=row_kind,
                        original_Q147=problem["q0"])
    record = {"states_covered": len(H), "nontrivial_states": nontrivial,
              "states_needing_no_selector_or_constraint": len(H) - nontrivial,
              "variables": variables, "selector_binaries": selectors, "rows": row_count,
              "stored_coefficients": matrix_csc.nnz, "allocated_CSR_coefficients": entry_cap,
              "constraint_bytes_after_CSC": matrix_csc.data.nbytes + matrix_csc.indices.nbytes + matrix_csc.indptr.nbytes,
              "temporary_CSR_plus_CSC_upper_bytes": entry_cap * 24 + (row_count + variables + 2) * 4,
              "maximum_M_exact": str(max_M), "all_original_states_included": True,
              "group_merges": 0, "fixed_desired_action_anchors": 0,
              "objective": "minimum L1 displacement only", "L2_constraint_in_MILP": False,
              "strict_ties_relaxed_only_here": True}
    write(out / "CONSTRUCTION.json", record)
    return objective, integrality, Bounds(lower, upper), LinearConstraint(matrix_csc, lo, hi), record


def run(root):
    cpu0, wall0 = IMPORT_TOTAL_CPU0, IMPORT_WALL0
    out = root / "result"
    out.mkdir(exist_ok=False)
    phase = "admission"
    calls = 0
    proposal_summary = None
    final = None
    protocol = json.loads((root / "PROTOCOL.json").read_text())

    def budget():
        if elapsed_cpu(cpu0) > 180 or time.monotonic() - wall0 > 900:
            raise TimeoutError("frozen whole study CPU/wall budget")

    try:
        assert ctypes.CDLL(None).fegetround() == 0
        seal = json.loads((root / "SOURCE_SEAL.json").read_text())
        for name, item in seal["files"].items():
            checked(root / name, item["sha256"])
        env = protocol["runtime"]
        assert sys.version == env["python"] and np.__version__ == env["numpy"] and scipy.__version__ == env["scipy"]
        for name, item in env["modules"].items():
            module = importlib.import_module(name)
            assert sha(Path(module.__file__).read_bytes()) == item["file"]["sha256"]
        assert all(os.environ.get(k) == "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"))
        write(out / "EXECUTION_INTENT.json", {"source_commit": seal["commit"], "protocol_sha256": sha((root / "PROTOCOL.json").read_bytes()),
              "maximum_solver_calls": 1, "options": protocol["solver_options"], "new_worlds": 0, "fresh512_accessed": False})
        phase = "authenticated_inputs"
        input_cpu0, input_wall0 = time.process_time(), time.monotonic()
        input_complete = False
        try:
            problem = prepare_inputs(root, out, protocol, budget)
            input_complete = True
        finally:
            write(out / "INPUT_PREPARATION_RECEIPT.json", {
                "completed": input_complete,
                "cpu_seconds": time.process_time() - input_cpu0,
                "wall_seconds": time.monotonic() - input_wall0,
                "solver_calls": 0, "model_forward_calls": 0})
        phase = "bounded_numeric_array_construction"
        construction0 = time.process_time()
        c, integrality, bounds, constraints, construction = construct(problem, out, protocol, budget)
        construction["cpu_seconds"] = time.process_time() - construction0
        write(out / "CONSTRUCTION_RECEIPT.json", construction)
        budget()
        phase = "single_outer_minL1_MILP"
        before, wall_before = time.process_time(), time.monotonic()
        calls += 1
        with warnings.catch_warnings(record=True) as captured:
            warnings.simplefilter("always")
            solution = milp(c, integrality=integrality, bounds=bounds, constraints=constraints,
                            options=dict(protocol["solver_options"]))
        duration, wall_duration = time.process_time() - before, time.monotonic() - wall_before
        proposal_summary = {"status": int(solution.status), "success": bool(solution.success),
                            "message": str(solution.message), "cpu_seconds": duration, "wall_seconds": wall_duration,
                            "warnings": [str(w.message) for w in captured],
                            "objective": None if solution.fun is None else float(solution.fun),
                            "mip_node_count": None if solution.get("mip_node_count") is None else int(solution.mip_node_count),
                            "mip_gap": None if solution.get("mip_gap") is None else float(solution.mip_gap),
                            "mip_dual_bound": None if solution.get("mip_dual_bound") is None else float(solution.mip_dual_bound),
                            "infeasibility_proven": False, "minimum_L2_or_NDU_claimed": False}
        write(out / "SOLVER_RESULT.json", proposal_summary)
        if solution.x is None or len(solution.x) != len(c) or not np.isfinite(solution.x).all():
            final = {"status": "NO_FINITE_ENDPOINT_UNPROVEN", "candidate_created": False}
        else:
            np.savez_compressed(out / "SOLVER_ENDPOINT.private.npz", x=solution.x)
            q = np.asarray(solution.x[:147], dtype=np.float64).reshape(3, 49)
            candidate = copy.deepcopy(problem["fixed"])
            candidate["network"]["w2"][:3] = q[:, :48].tolist()
            candidate["network"]["b2"][:3] = q[:, 48].tolist()
            candidate_raw = (json.dumps(candidate, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
            candidate_path = out / "PROPOSED_Q147.MODEL.json.gz"
            with candidate_path.open("xb") as stream:
                stream.write(gzip.compress(candidate_raw, mtime=0))
            actual = json.loads(gzip.decompress(candidate_path.read_bytes()))
            actual_rows, before_rows = head_rows(actual), head_rows(problem["original"])
            fixed_words = words(problem["fixed"])
            actual_words = words(actual)
            q_indices = np.r_[np.arange(4128, 4272), np.arange(4320, 4323)]
            fixed_indices = np.setdiff1d(np.arange(4324), q_indices)
            assert actual_words[fixed_indices].tobytes() == fixed_words[fixed_indices].tobytes()
            restore = copy.deepcopy(actual)
            restore["network"]["w2"][:3] = problem["fixed"]["network"]["w2"][:3]
            restore["network"]["b2"][:3] = problem["fixed"]["network"]["b2"][:3]
            assert restore == problem["fixed"]
            joint2 = sum(((F(float(a)) - F(float(b)))**2 for a, b in zip(actual_rows.flat, before_rows.flat)), F(0))
            q2 = sum(((F(float(a)) - F(float(b)))**2 for a, b in zip(actual_rows[:3].flat, before_rows[:3].flat)), F(0))
            assert joint2 == q2 + problem["bdelta2"]
            seal_candidate = {"json_sha256": sha(candidate_raw), "gzip_sha256": sha(candidate_path.read_bytes()),
                              "joint_delta2_exact": str(joint2), "joint_radius2_exact": str(problem["total2"]),
                              "Q_delta2_exact": str(q2), "exact_joint_L2_pass": joint2 <= problem["total2"],
                              "all_nonQ_words_identical_to_fixed_B": True,
                              "changed_Q_words": int(np.count_nonzero(actual_words[q_indices].view("<u8") != fixed_words[q_indices].view("<u8")))}
            write(out / "CANDIDATE_SEAL.json", seal_candidate)
            if joint2 > problem["total2"]:
                final = {"status": "PROPOSAL_REJECTED_EXACT_JOINT_NORM", "candidate_created": True,
                         "candidate": seal_candidate, "actual_replay_executed": False}
            else:
                phase = "actual_whole_checkpoint_replay"
                import verify
                result = verify.run(root, out, protocol, problem, actual, budget)
                final = {"status": "QUALIFIED_DISCLOSED_DOMAIN_ONLY" if result["qualified"] else "PROPOSAL_REJECTED_ACTUAL_GATES",
                         "candidate_created": True, "candidate": seal_candidate, "validation": result}
        del c, integrality, bounds, constraints
    except BaseException:
        final = {"status": "FAILED_OR_INCOMPLETE_PREFIX_PRESERVED", "error": traceback.format_exc(),
                 "candidate_created": (out / "PROPOSED_Q147.MODEL.json.gz").exists()}
    finally:
        final.update({"phase": phase, "solver_calls": calls, "solver": proposal_summary,
                      "new_worlds": 0, "fresh512_accessed": False, "second_endpoint": False,
                      "global_infeasibility_proven": False, "production_adoption": False,
                      "cpu_seconds": elapsed_cpu(cpu0), "wall_seconds": time.monotonic() - wall0,
                      "numpy_scipy_import_cpu_seconds": IMPORT_CPU_SECONDS,
                      "numpy_scipy_import_wall_seconds": IMPORT_WALL_SECONDS,
                      "timing_scope": "From immediately before NumPy/SciPy imports; interpreter startup and earlier stdlib imports excluded."})
        write(out / "RESULT.json", final)
        manifest = {str(p.relative_to(out)): {"bytes": p.stat().st_size, "sha256": sha(p.read_bytes())}
                    for p in sorted(out.rglob("*")) if p.is_file()}
        write(out / "MANIFEST.json", manifest)
        print(json.dumps(final, allow_nan=False), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
