"""Fixed initial-state HCSN path certificates; floating point only nominates v.

The run command evaluates the pinned outward geometry once. The check command
uses no NumPy and no geometry evaluation: it rebuilds each signed projection
from the stored A/A-prime enclosure and the original exact TABLES coefficients.
Neither command executes a network forward, fit, LP or task episode.
"""
import argparse
from contextlib import contextmanager
from fractions import Fraction as F
import hashlib
import importlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

CARRIER = "5824e1a5f23f7d7e735dd3bec8f9b6db2514ee4b"
PREFIX = "qualification/decentralized_learning_20261206/hcsn_signed_self_certificate/source_v2/"
TABLE_BLOB = "0993ee42752389f1f44ce81e382726c85e4392ec"
TABLE_SHA = "536c3e2b41e06e343e5eb0afd28a5dda042bee7aa08afc9686e230d076fb1c79"
SOURCE_BLOBS = {"contract.py": "f4a1c48a3420d8e19fcfb2b5a5bfb32ca6e88637",
                "verify.py": "194f2842efdfaa66d9a665e1e8768ddbf1945f20"}
DENOMINATOR = 1_000_000_000
TARGET = F(101, 100)
SCALE = 1 << 192
PATHS = (tuple(range(28)), (27, 26) + tuple(range(26)))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def ratio(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True, allow_nan=False).encode()


def git_blob(repository, oid):
    data = subprocess.check_output(["git", "-C", str(repository), "cat-file", "blob", oid])
    require(hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() == oid,
            "Git blob identity differs")
    return data


@contextmanager
def fixed_inputs(repository, with_geometry):
    table = git_blob(repository, TABLE_BLOB)
    require(sha(table) == TABLE_SHA, "TABLES bytes differ")
    with tempfile.TemporaryDirectory(prefix="hcsn-initial-state-") as temporary:
        directory = Path(temporary)
        names = ("contract.py", "verify.py") if with_geometry else ("contract.py",)
        identities = {}
        for name in names:
            data = git_blob(repository, SOURCE_BLOBS[name])
            (directory / name).write_bytes(data)
            identities[name] = {"git_blob_sha": SOURCE_BLOBS[name], "sha256": sha(data),
                                "path": PREFIX + name, "bytes": len(data)}
        table_path = directory / "TABLES.json"
        table_path.write_bytes(table)
        sys.path.insert(0, str(directory))
        sys.dont_write_bytecode = True
        contract = importlib.import_module("contract")
        require(Path(contract.__file__).parent == directory, "contract import differs")
        verifier = importlib.import_module("verify") if with_geometry else None
        if verifier is not None:
            require(Path(verifier.__file__).parent == directory, "geometry import differs")
        try:
            yield contract, verifier, contract.read_inputs(table_path), identities
        finally:
            sys.path.remove(str(directory))
            for name in ("contract", "verify"):
                sys.modules.pop(name, None)


def decoded_matrix(value):
    require(len(value) == 28 and all(len(row) == 28 for row in value), "geometry shape")
    result = [[tuple(int(x) for x in entry) for entry in row] for row in value]
    require(all(len(entry) == 2 and entry[0] <= entry[1] for row in result for entry in row),
            "geometry interval order")
    return result


def multiply_interval(value, coefficient):
    """Outward integer endpoints, keeping the same denominator SCALE."""
    endpoints = (value[0] * coefficient, value[1] * coefficient)
    low, high = min(endpoints), max(endpoints)
    return low.numerator // low.denominator, -((-high.numerator) // high.denominator)


def transformed(a, ap, reset, c, order):
    """P [A+(A-prime s0)c^T] B, s0=(reset,0,0), u=0 and g=1."""
    beta = []
    for row in range(28):
        low = sum((ap[row][j][0] * reset[j] for j in range(26)), F(0))
        high = sum((ap[row][j][1] * reset[j] for j in range(26)), F(0))
        beta.append((low.numerator // low.denominator,
                     -((-high.numerator) // high.denominator)))
    output = []
    for end in range(27):
        prefix = order[:end + 1]
        projected_beta = tuple(sum(beta[i][side] for i in prefix) for side in (0, 1))
        row = []
        for j in range(27):
            left, right = order[j], order[j + 1]
            base_low = sum(a[i][left][0] - a[i][right][1] for i in prefix)
            base_high = sum(a[i][left][1] - a[i][right][0] for i in prefix)
            feedback = multiply_interval(projected_beta, c[left] - c[right])
            row.append((base_low + feedback[0], base_high + feedback[1]))
        output.append(row)
    return output


def lower_matrix(enclosure):
    return [[(0 if lo <= 0 <= hi else min(abs(lo), abs(hi))) * DENOMINATOR // SCALE
             for lo, hi in row] for row in enclosure]


def exact_witness(lower, vector):
    require(len(lower) == 27 and all(len(row) == 27 for row in lower), "lower matrix shape")
    require(all(type(x) is int and x >= 0 for row in lower for x in row), "nonnegative lower")
    require(len(vector) == 27 and all(type(x) is int and x >= 0 for x in vector)
            and max(vector) > 0, "nonnegative nonzero vector")
    product = [sum(row[j] * vector[j] for j in range(27)) for row in lower]
    slacks = [100 * product[i] - 101 * DENOMINATOR * vector[i] for i in range(27)]
    support = [i for i in range(27) if vector[i]]
    minimum = min(F(product[i], DENOMINATOR * vector[i]) for i in support)
    return {"passed": min(slacks) >= 0, "integer_slacks_100Lv_minus_101Dv": slacks,
            "minimum_ratio_on_positive_support": ratio(minimum),
            "positive_support_size": len(support), "target": ratio(TARGET)}


def nominate(enclosure, numpy):
    started_cpu, started_wall = time.process_time(), time.perf_counter()
    midpoint = numpy.array([[(lo + hi) / (2 * SCALE) for lo, hi in row] for row in enclosure])
    values, vectors = numpy.linalg.eig(numpy.abs(midpoint))
    index = int(numpy.argmax(values.real))
    eigenvalue, eigenvector = values[index], vectors[:, index]
    require(abs(float(eigenvalue.imag)) < 1e-8, "nonreal Perron nomination")
    require(float(numpy.max(numpy.abs(eigenvector.imag))) < 1e-8,
            "nonreal Perron vector nomination")
    magnitude = numpy.abs(eigenvector.real)
    require(float(numpy.max(magnitude)) > 0, "empty Perron nomination")
    vector = [int(round(float(value))) for value in magnitude / numpy.max(magnitude) * DENOMINATOR]
    return {"vector": vector, "radius_estimate": float(eigenvalue.real),
            "method": "midpoint absolute matrix right Perron eigenvector, rounded to integer scale 10^9",
            "certificate_decision": False,
            "cost": {"self_cpu_seconds": time.process_time() - started_cpu,
                     "wall_seconds": time.perf_counter() - started_wall}}


def encoded_cells(cells):
    return [{**{key: value for key, value in cell.items() if key != "c"},
             "c": [ratio(value) for value in cell["c"]]} for cell in cells]


def generate(repository):
    started_cpu, started_wall = time.process_time(), time.perf_counter()
    import numpy

    with fixed_inputs(repository, True) as (contract, verifier, inputs, sources):
        physical, force, reset, cells, parents = inputs
        require(verifier.S == SCALE and contract.PATHS == PATHS, "fixed kernel parameters")
        require([(i, value) for i, value in enumerate(reset) if value]
                == [(2, F(1, 4)), (7, F(1, 2)), (12, F(1, 4))], "fixed initial state")
        require(len(cells) == 48 and len(parents) == 6, "fixed cell coverage")
        a_raw, ap_raw, gain, pivots = verifier.geometry(F(0), F(0), physical, force, reset)
        require(gain.lo == gain.hi == SCALE, "u=0 gain differs")
        encoded_a = [[x.encoded() for x in row] for row in a_raw]
        encoded_ap = [[x.encoded() for x in row] for row in ap_raw]
        a, ap = decoded_matrix(encoded_a), decoded_matrix(encoded_ap)
        records = []
        for cell in cells:
            for path_index, order in enumerate(PATHS):
                interval = transformed(a, ap, reset, cell["c"], order)
                proposal = nominate(interval, numpy)
                lower = lower_matrix(interval)
                proof = exact_witness(lower, proposal["vector"])
                records.append({"id": f"{cell['id']}_path{path_index}", "cell_id": cell["id"],
                                "path_index": path_index, "path": list(order),
                                "signed_projection_enclosure_sha256": sha(canonical(interval)),
                                "maximum_entry_absolute_upper": ratio(max(F(max(abs(lo), abs(hi)), SCALE)
                                    for row in interval for lo, hi in row)),
                                "lower_matrix_numerators": lower, "proposal": proposal, **proof})
        return {"schema": "hepta.cell-r12.hcsn-invariant-initial-path.v1",
                "carrier_commit": CARRIER, "upstream_commit": contract.UPSTREAM,
                "checker_sha256": sha(Path(__file__).read_bytes()), "source": sources,
                "tables": {"git_blob_sha": TABLE_BLOB, "sha256": TABLE_SHA},
                "reference": "exact real interpretation of fixed binary32 coefficients",
                "drive": ratio(F(0)), "self_gain": ratio(F(1)),
                "state": [ratio(x) for x in reset + [F(0), F(0)]],
                "state_belongs_to_K": {"active_mass": ratio(F(1)), "age1_mass": ratio(F(0)),
                                       "bounds": "m_active>=9/25, age1<=2/5"},
                "parameter_domain": "fixed 48 self blocks; independently relaxed (u=0,s=s0) in [-30,30] x K",
                "physical": {key: ratio(value) for key, value in physical.items()},
                "parents": parents, "cells": encoded_cells(cells),
                "interval_denominator": str(SCALE), "passive_A_enclosure": encoded_a,
                "passive_A_prime_enclosure": encoded_ap,
                "geometry_sha256": sha(canonical([encoded_a, encoded_ap])),
                "positive_pivots": pivots, "geometry_counts": dict(verifier.STATS),
                "lower_matrix_denominator": DENOMINATOR, "records": records,
                "counts": {"cells": 48, "paths_per_cell": 2, "nominations": len(records),
                           "integer_certificates_passed": sum(record["passed"] for record in records),
                           "integer_certificates_unresolved": sum(not record["passed"] for record in records),
                           "geometry_evaluations": 1, "K_vertices_checked": 0,
                           "network_forwards": 0, "fits": 0, "LP_calls": 0, "task_episodes": 0},
                "scope": {"actual_input_at_initial_state_established": False,
                          "physical_trajectory_instability_proved": False,
                          "actual_fp32_execution_proved": False,
                          "all_norms_ruled_out": False,
                          "K_invariant_domain_disproved": False},
                "runtime": {"python": sys.version, "numpy": numpy.__version__},
                "cost": {"self_cpu_seconds": time.process_time() - started_cpu,
                         "wall_seconds": time.perf_counter() - started_wall,
                         "scope": "This generation invocation including NumPy import, source reads, one geometry, 96 nominations and exact integer checks. Child-process CPU and independent review excluded."}}


def check(repository, artifact):
    started_cpu, started_wall = time.process_time(), time.perf_counter()
    document = json.loads(artifact.read_bytes())
    require(document["schema"] == "hepta.cell-r12.hcsn-invariant-initial-path.v1", "schema")
    require(document["tables"] == {"git_blob_sha": TABLE_BLOB, "sha256": TABLE_SHA}, "table identity")
    require(document["interval_denominator"] == str(SCALE)
            and document["lower_matrix_denominator"] == DENOMINATOR, "fixed scales")
    with fixed_inputs(repository, False) as (_, _, inputs, _):
        _, _, reset, cells, parents = inputs
        require(document["parents"] == parents and document["cells"] == encoded_cells(cells),
                "TABLES cell/parent binding")
        require(document["state"] == [ratio(x) for x in reset + [F(0), F(0)]]
                and document["drive"] == ratio(F(0)) and document["self_gain"] == ratio(F(1)),
                "fixed state and drive")
        a = decoded_matrix(document["passive_A_enclosure"])
        ap = decoded_matrix(document["passive_A_prime_enclosure"])
        require(document["geometry_sha256"] == sha(canonical(
            [document["passive_A_enclosure"], document["passive_A_prime_enclosure"]])),
            "stored geometry digest")
        require(len(document["records"]) == 96, "candidate count")
        checked, passed = 0, 0
        for cell in cells:
            for path_index, order in enumerate(PATHS):
                record = document["records"][checked]
                require(record["id"] == f"{cell['id']}_path{path_index}"
                        and record["cell_id"] == cell["id"] and record["path_index"] == path_index
                        and record["path"] == list(order), "candidate coverage/order")
                interval = transformed(a, ap, reset, cell["c"], order)
                require(sha(canonical(interval)) == record["signed_projection_enclosure_sha256"],
                        "signed projection enclosure")
                lower = lower_matrix(interval)
                require(lower == record["lower_matrix_numerators"], "lower projection differs")
                proof = exact_witness(lower, record["proposal"]["vector"])
                require(all(record[key] == value for key, value in proof.items()), "integer certificate differs")
                checked += 1
                passed += proof["passed"]
        require(document["counts"]["integer_certificates_passed"] == passed
                and document["counts"]["integer_certificates_unresolved"] == checked - passed,
                "aggregate result differs")
    return {"checked": checked, "passed": passed, "unresolved": checked - passed,
            "geometry_evaluations": 0, "numpy_imported": "numpy" in sys.modules,
            "scope": "Stored-enclosure rational projection and integer recheck; not a second independent geometry implementation",
            "cost": {"self_cpu_seconds": time.process_time() - started_cpu,
                     "wall_seconds": time.perf_counter() - started_wall}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("run", "check"))
    parser.add_argument("--git-repo", type=Path, required=True)
    parser.add_argument("--artifact", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "run":
        require(not args.artifact.exists(), "create-only artifact already exists")
        result = generate(args.git_repo)
        data = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        with args.artifact.open("xb") as stream:
            stream.write(data)
        print(json.dumps({"artifact_sha256": sha(data), "counts": result["counts"], "cost": result["cost"]}))
    else:
        print(json.dumps(check(args.git_repo, args.artifact)))


if __name__ == "__main__":
    main()
