"""Static exact algebra of original4324; no neural execution or candidate creation."""
import time
CPU0, WALL0 = time.process_time(), time.monotonic()
from fractions import Fraction as F
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import sys
import traceback

def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def dump(path, value):
    raw = (json.dumps(value, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    assert path.read_bytes() == raw
    return {"bytes": len(raw), "sha256": sha(raw)}
def budget(protocol):
    assert time.process_time()-CPU0 <= protocol["resources"]["CPU_seconds"]
    assert time.monotonic()-WALL0 <= protocol["resources"]["wall_seconds"]
def exact_det(matrix):
    a = [row[:] for row in matrix]
    value, sign = F(1), 1
    for col in range(len(a)):
        pivot = next((row for row in range(col, len(a)) if a[row][col]), None)
        if pivot is None:
            return F(0)
        if pivot != col:
            a[pivot], a[col] = a[col], a[pivot]
            sign = -sign
        p = a[col][col]
        value *= p
        for row in range(col+1, len(a)):
            q = a[row][col]/p
            for j in range(col, len(a)):
                a[row][j] -= q*a[col][j]
    return sign*value
def nullspace_certificate(original, protocol):
    a = [row[:] for row in original]
    labels = list(range(len(a)))
    rank, pivots, selected = 0, [], []
    for col in range(48):
        budget(protocol)
        pivot = next((row for row in range(rank, len(a)) if a[row][col]), None)
        if pivot is None:
            continue
        a[rank], a[pivot] = a[pivot], a[rank]
        labels[rank], labels[pivot] = labels[pivot], labels[rank]
        p = a[rank][col]
        a[rank] = [value/p for value in a[rank]]
        for row in range(len(a)):
            if row != rank:
                q = a[row][col]
                a[row] = [x-q*y for x,y in zip(a[row],a[rank])]
        pivots.append(col)
        selected.append(labels[rank])
        rank += 1
        if rank == len(a):
            break
    free = [col for col in range(48) if col not in pivots]
    basis = []
    for col in free:
        v = [F(0)]*48
        v[col] = F(1)
        for row,pivot in enumerate(pivots):
            v[pivot] = -a[row][col]
        assert all(sum((x*y for x,y in zip(row,v)),F(0)) == 0 for row in original)
        assert [v[j] for j in free] == [F(int(j == col)) for j in free]
        basis.append(v)
    assert len(basis) == 48-rank
    determinant = exact_det([[original[row][col] for col in pivots] for row in selected])
    assert determinant != 0
    return {"rank":rank,"nullity":48-rank,"pivot_columns":pivots,"selected_original_rows":selected,
            "free_columns":free,"independent_minor_determinant":str(determinant),
            "rref":[[str(x) for x in row] for row in a],
            "nullspace_basis":[[str(x) for x in row] for row in basis],
            "original_matrix_annihilation_exact":True,"free_coordinate_identity_exact":True}, basis
def representable(value):
    try:
        nearest = float(value)
    except OverflowError:
        return False
    return math.isfinite(nearest) and F(nearest) == value

def run(root, expected_seal):
    raw = (root/"SOURCE_SEAL.json").read_bytes()
    assert sha(raw) == expected_seal
    seal = json.loads(raw)
    captured = {}
    for name,pin in seal["files"].items():
        data = (root/name).read_bytes()
        assert len(data) == pin["bytes"] and sha(data) == pin["sha256"]
        captured[name] = data
    protocol = json.loads(captured["PROTOCOL.json"])
    out = root/"execution_v1"
    out.mkdir(mode=0o700,exist_ok=False)
    phase, count = "input_admission", 0
    try:
        dump(out/"INTENT.json",{"source_seal_sha256":expected_seal,"source_commit":seal["git_commit"],
                               "new_neural_forwards":0,"new_worlds":0,"optimizer_calls":0})
        checkpoint_raw = Path(protocol["checkpoint_path"]).read_bytes()
        base_raw = Path(protocol["base_path"]).read_bytes()
        assert sha(checkpoint_raw) == protocol["checkpoint_sha256"]
        assert sha(base_raw) == protocol["base_sha256"]
        checkpoint = json.loads(checkpoint_raw)
        n = checkpoint["network"]
        assert len(n["w1"]) == len(n["b1"]) == 48 and all(len(row)==85 for row in n["w1"])
        assert len(n["w2"]) == len(n["b2"]) == 4 and all(len(row)==48 for row in n["w2"])
        words = [x for row in n["w1"] for x in row]+n["b1"]+[x for row in n["w2"] for x in row]+n["b2"]
        assert len(words) == 4324 and all(math.isfinite(x) for x in words)
        payload = struct.pack("<4324d",*words)
        header_len = struct.unpack("<Q",base_raw[:8])[0]
        assert 0 < header_len <= len(base_raw)-8
        header = json.loads(base_raw[8:8+header_len])
        assert set(header) == {"__metadata__","network.f64"}
        assert header["network.f64"] == {"dtype":"F64","shape":[4324],"data_offsets":[0,34592]}
        assert header["__metadata__"] == {"schema":"hepta.fit53.lossless-network-overlay.v1",
                                         "original_checkpoint_json":checkpoint_raw.decode(),
                                         "original_checkpoint_sha256":sha(checkpoint_raw)}
        assert base_raw[8+header_len:] == payload
        phase = "word_patterns"
        body = [row+[bias] for row,bias in zip(n["w1"],n["b1"])]
        keys = [struct.pack("<86d",*row) for row in body]
        bitrows = [struct.unpack("<86Q",key) for key in keys]
        opposite_keys = [struct.pack("<86Q",*(x^(1<<63) for x in row)) for row in bitrows]
        identical, opposite = [], []
        for i in range(48):
            for j in range(i+1,48):
                if keys[i] == keys[j]:
                    identical.append([i,j])
                if keys[j] == opposite_keys[i]:
                    opposite.append([i,j])
        Q = [[F(x) for x in row] for row in n["w2"][:3]]
        full = [[F(x) for x in row] for row in n["w2"]]
        scans = {}
        for name, heads in (("Q3",3),("ALL4",4)):
            numeric = [j for j in range(48) if all(n["w2"][i][j] == 0 for i in range(heads))]
            positive = [j for j in numeric if all(struct.pack("<d",n["w2"][i][j]) == bytes(8) for i in range(heads))]
            scans[name] = {"numeric_zero_columns":numeric,"all_positive_zero_columns":positive,
                           "zero_column_sign_bits":[[int(math.copysign(1,n["w2"][i][j])<0) for i in range(heads)] for j in numeric]}
        merge_checks = []
        for kind,pairs,sign in (("identical",identical,1),("opposite",opposite,-1)):
            for i,j in pairs:
                exact = [row[i]+sign*row[j] for row in full]
                merge_checks.append({"kind":kind,"pair":[i,j],"all_exact_merged_coefficients_F64_representable":all(representable(x) for x in exact),
                                     "all4_exact_real_output_cancellation":all(x == 0 for x in exact),
                                     "Q3_exact_real_output_cancellation":all(x == 0 for x in exact[:3]),
                                     "candidate_serialized":False,"F64_function_parity_proven":False})
        phase = "exact_output_linear_algebra"
        qcert,qbasis = nullspace_certificate(Q,protocol)
        count += 1
        fullcert,_ = nullspace_certificate(full,protocol)
        count += 1
        assert fullcert["rank"]-qcert["rank"] in (0,1)
        projections = [sum((x*y for x,y in zip(full[3],v)),F(0)) for v in qbasis]
        constant_units = [j for j,row in enumerate(n["w1"]) if all(x == 0 for x in row)]
        zero_affine_units = [j for j in constant_units if n["b1"][j] == 0]
        private = {"zero_columns":scans,"identical_pairs":identical,"opposite_pairs":opposite,
                   "merge_representability":merge_checks,"constant_affine_units":constant_units,
                   "numeric_zero_affine_units":zero_affine_units,"Q3":qcert,"ALL4":fullcert,
                   "Belief_projection_of_Q_null_basis":[str(x) for x in projections],
                   "body_affine_word_sha256":[sha(key) for key in keys]}
        private_pin = dump(out/"EXACT_CERTIFICATES.private.json",private)
        tested_patterns = bool(scans["ALL4"]["numeric_zero_columns"] or identical or opposite or zero_affine_units)
        result = {"schema":"hepta.original4324.static-channel-audit.v1","status":"COMPLETE",
                  "source_seal_sha256":expected_seal,"checkpoint_sha256":sha(checkpoint_raw),"base_sha256":sha(base_raw),
                  "network_words":4324,"hidden_units":48,
                  "Q3_rank":qcert["rank"],"Q3_nullity":qcert["nullity"],
                  "ALL4_rank":fullcert["rank"],"ALL4_nullity":fullcert["nullity"],
                  "Q3_numeric_zero_columns":len(scans["Q3"]["numeric_zero_columns"]),
                  "Q3_all_positive_zero_columns":len(scans["Q3"]["all_positive_zero_columns"]),
                  "ALL4_numeric_zero_columns":len(scans["ALL4"]["numeric_zero_columns"]),
                  "ALL4_all_positive_zero_columns":len(scans["ALL4"]["all_positive_zero_columns"]),
                  "identical_affine_pairs":len(identical),"sign_bit_opposite_affine_pairs":len(opposite),
                  "constant_affine_units":len(constant_units),"numeric_zero_affine_units":len(zero_affine_units),
                  "all4_exact_canceling_affine_pairs":sum(row["all4_exact_real_output_cancellation"] for row in merge_checks),
                  "Q3_exact_canceling_affine_pairs":sum(row["Q3_exact_real_output_cancellation"] for row in merge_checks),
                  "Q_null_basis_vectors_with_nonzero_Belief_projection":sum(x != 0 for x in projections),
                  "real_algebraic_all_head_reclamation_pattern_exists":tested_patterns,
                  "F64_reclamation_parity_established":False,"candidate_checkpoints_created":0,
                  "certificate":private_pin,"RREF_calls":count,"independent_minor_determinants":2,
                  "new_model_forward_calls":0,"new_worlds":0,"new_fit_calls":0,"LP_MILP_calls":0,
                  "fresh512_accessed":False,"final1024_accessed":False,"original_inputs_preserved":True,
                  "scope":"Nullspace directions are abstract activation directions, not freely realizable tanh units. Absence of exact simple patterns does not rule out other nonlinear body repairs."}
        assert Path(protocol["checkpoint_path"]).read_bytes() == checkpoint_raw
        assert Path(protocol["base_path"]).read_bytes() == base_raw
        assert (root/"SOURCE_SEAL.json").read_bytes() == raw
        assert all((root/name).read_bytes() == data for name,data in captured.items())
        budget(protocol)
        assert sum(path.stat().st_size for path in out.iterdir()) <= protocol["resources"]["max_output_bytes"]-65536
        result.update({"CPU_seconds":time.process_time()-CPU0,"wall_seconds":time.monotonic()-WALL0,
                       "timing_scope":"Before stdlib imports except time; interpreter startup and final result serialization excluded."})
        pin = dump(out/"RESULT.json",result)
        print(json.dumps({"result":result,"result_pin":pin}))
    except BaseException:
        dump(out/"FAILURE.json",{"phase":phase,"error":traceback.format_exc(),"completed_RREF_calls":count,
                                 "new_neural_forwards":0,"new_worlds":0,"candidate_checkpoints_created":0,
                                 "CPU_seconds":time.process_time()-CPU0,"wall_seconds":time.monotonic()-WALL0})
        raise

if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve(),sys.argv[2])
