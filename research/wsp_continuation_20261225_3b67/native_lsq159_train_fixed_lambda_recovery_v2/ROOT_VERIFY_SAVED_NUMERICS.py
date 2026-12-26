"""Independently multiply saved rational witnesses; do not refit or call a model."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import resource
import signal
import struct
import sys
import time


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def words(raw):
    assert len(raw) % 8 == 0
    return [F.from_float(x[0]) for x in struct.iter_unpack("<d", raw)]


def verify(root):
    raw = {}
    def read(name):
        data = (root / name).read_bytes()
        raw[name] = data
        return data
    receipt_raw = read("run_q1/NUMERIC_RECEIPT.json")
    assert pin(receipt_raw) == {"bytes": 2551067, "sha256": "2f7f6cf9c9e14c2f127e40846878159c2750c51aae0fe345ccdc4f950f69948f"}
    receipt = json.loads(receipt_raw)
    result = json.loads(read("run_q1/RESULT.json"))
    done = json.loads(read("run_q1/CALL.done.json"))
    close = json.loads(read("run_q1/OWNER_CLOSE.json"))
    gram = json.loads(read("source/inputs/train/GRAM/GRAM.json"))
    values = {}
    for name in ("G", "b", "c"):
        value = read("source/inputs/train/GRAM/" + name + ".f64le")
        assert pin(value) == gram["files"][name + ".f64le"]
        values[name] = words(value)
    data = read("run_q1/buffers/2.bin")
    assert pin(data) == result["candidate"] == receipt["candidate"]
    delta = words(data)
    assert len(values["G"]) == 8427 and len(delta) == len(values["b"]) == 159
    assert len(values["c"]) == 1
    cert = receipt["certificate"]
    lam, m, radius = (F(cert[k]) for k in ("common_lambda", "matrix_lower_bound", "radius"))
    assert m == F(1, 131072) and lam >= 0 and radius > 0
    packet = read("run_q1/buffers/0.bin")
    assert packet[:-8] == raw["source/inputs/train/GRAM/G.f64le"] + raw["source/inputs/train/GRAM/b.f64le"]
    assert words(packet[-8:]) == [lam]
    assert done["result"]["status"] == "returned" and done["result"]["termination_confirmed"] is True
    assert done["result"]["generation"] == "1" and done["result"]["values"] == [0]
    assert result["passed"] and result["actual_native_call_count"] == 1
    assert close["closed"] and close["active"] == [] and close["blocked"] == []
    binding = receipt["record_binding"]
    for field, name in (("done", "run_q1/CALL.done.json"), ("input", "run_q1/buffers/0.bin"),
                        ("output", "run_q1/buffers/2.bin")):
        assert binding[field] == pin(raw[name])
    witnesses = receipt["SPD_certificate"]
    assert witnesses["claimed_matrix"] == "G minus lower_eigenvalue_bound times identity"
    assert F(witnesses["lower_eigenvalue_bound"]) == m and len(witnesses["blocks"]) == 3
    products, residual = [], []
    symmetric_pairs, witness_entries = 0, 0
    for block in range(3):
        G = [[values["G"][block * 2809 + i * 53 + j] for j in range(53)] for i in range(53)]
        d = delta[block * 53:(block + 1) * 53]
        rhs = values["b"][block * 53:(block + 1) * 53]
        witness = witnesses["blocks"][block]
        D = [F(x) for x in witness["D"]]
        lower = [[F(x) for x in row] for row in witness["L_strict_lower"]]
        assert len(D) == len(lower) == 53 and all(x > 0 for x in D)
        assert [len(row) for row in lower] == list(range(53))
        assert min(D) == F(witnesses["minimum_pivot_by_block"][block])
        L = [row + [F(1)] for row in lower]
        for i in range(53):
            for j in range(i + 1):
                assert G[i][j] == G[j][i]
                symmetric_pairs += 1
                actual = sum((L[i][k] * D[k] * L[j][k] for k in range(j + 1)), F(0))
                assert actual == G[i][j] - (m if i == j else 0)
                witness_entries += 1
            product = sum((G[i][j] * d[j] for j in range(53)), F(0))
            products.append(product)
            residual.append(product + lam * d[i] - rhs[i])
    assert residual == [F(x) for x in receipt["residual"]]
    norm2 = sum((x*x for x in delta), F(0))
    residual2 = sum((x*x for x in residual), F(0))
    objective = sum((delta[i] * products[i] - 2 * values["b"][i] * delta[i] for i in range(159)), values["c"][0])
    gap = lam * (radius*radius - norm2) + residual2 / (m + lam)
    assert norm2 <= radius*radius and gap >= 0
    expected = {"actual_norm_squared": norm2, "exact_residual_squared": residual2,
                "objective_on_f64_compiled_matrix": objective, "certified_suboptimality_upper": gap}
    for name, value in expected.items():
        assert value == F(cert[name])
    assert receipt["decision"] is None and receipt["adoption_authority"] is None
    assert receipt["production_eligible"] is False and receipt["quality_evaluated"] is False
    for name, data in raw.items():
        assert (root/name).read_bytes() == data
    return {"passed": True, "independent_method": "Direct exact LDL witness multiplication and saved-word quadratic arithmetic; no factorization or optimization.",
            "symmetric_pairs": symmetric_pairs, "exact_LDL_entries": witness_entries,
            "positive_diagonal_entries": 159, "residual_coordinates": 159,
            "exact_values": {k: str(v) for k, v in expected.items()},
            "radius_squared_slack": str(radius*radius-norm2),
            "native_output": pin(raw["run_q1/buffers/2.bin"]),
            "inputs_before_after": {k: pin(v) for k,v in raw.items()},
            "new_factorizations": 0, "new_native_calls": 0, "new_model_calls": 0,
            "new_training_updates": 0, "new_PMFs": 0, "TEST_reads": 0,
            "quality_decision": None, "production_adoption": False}


if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_CPU, (45, 50))
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("saved witness audit")))
    signal.alarm(60)
    sys.set_int_max_str_digits(0)
    start, cpu = time.monotonic(), time.process_time()
    result = verify(Path(sys.argv[1]))
    result.update(CPU_seconds=time.process_time()-cpu, wall_seconds=time.monotonic()-start,
                  schema="hepta.independent-saved-native-numerics-audit.v1")
    output = Path(sys.argv[2])
    with output.open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2); stream.write("\n")
    print(json.dumps({"passed": result["passed"], "result": pin(output.read_bytes()),
                      "CPU_seconds": result["CPU_seconds"], "wall_seconds": result["wall_seconds"]}))
