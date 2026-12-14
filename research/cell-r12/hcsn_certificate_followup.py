"""Fixed HCSN passive-point certificates using a pinned integer geometry kernel.

No NumPy, solver, model forward or training is used. The historical geometry
kernel is reused; the prefix projection and certificate checks below are new.
"""
import argparse
from fractions import Fraction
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
BACKEND_BLOB = "46cf2c980f9017da7ea00bd606e6543fb7e4654f"
BACKEND_SHA = "fe8013f7d6a6d70f3c087ebd869d79fbbf533dd852ce287f5d9f1183853ab696"
DENOMINATOR = 1_000_000
TARGET = Fraction(101, 100)
VECTORS = (
    [152863, 386871, 516536, 569834, 593427, 626834, 703852, 913259, 973893,
     989781, 992007, 991481, 1000000, 941963, 878868, 812575, 743390, 671565,
     597332, 520900, 442463, 362201, 280276, 196842, 112043, 26011, 13283],
    [74941, 137558, 1000000, 990386, 813090, 807819, 804088, 790991, 729564,
     321078, 273324, 259125, 233605, 173051] + [0] * 13,
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def git(repository, *args):
    return subprocess.check_output(["git", "-C", str(repository), *args])


def blob(repository, oid):
    data = git(repository, "cat-file", "blob", oid)
    digest = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
    require(digest == oid, "Git blob identity differs")
    return data


def ratio(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def lower_projection(matrix, order, scale):
    """Lower-bound |P A B| by direct prefix differences, not verify.project."""
    require(len(order) == 28 and sorted(order) == list(range(28)), "path permutation")
    result = []
    for prefix_end in range(27):
        row = []
        for column in range(27):
            left, right = order[column], order[column + 1]
            lo = sum(matrix[i][left].lo - matrix[i][right].hi
                     for i in order[:prefix_end + 1])
            hi = sum(matrix[i][left].hi - matrix[i][right].lo
                     for i in order[:prefix_end + 1])
            require(lo <= hi, "transformed interval is empty")
            absolute_lower = 0 if lo <= 0 <= hi else min(abs(lo), abs(hi))
            row.append(absolute_lower * DENOMINATOR // scale)
        result.append(row)
    return result


def path_certificate(lower, vector):
    require(len(lower) == 27 and all(len(row) == 27 for row in lower), "matrix shape")
    require(len(vector) == 27 and all(type(x) is int and x >= 0 for x in vector)
            and max(vector) > 0, "nonnegative witness vector")
    require(all(type(x) is int and 0 <= x <= DENOMINATOR
                for row in lower for x in row), "matrix lower-bound domain")
    product = [sum(row[j] * vector[j] for j in range(27)) for row in lower]
    slacks = [100 * product[i] - 101 * DENOMINATOR * vector[i] for i in range(27)]
    require(min(slacks) >= 0, "integer lower certificate failed")
    positive = [i for i in range(27) if vector[i] > 0]
    minimum = min(Fraction(product[i], DENOMINATOR * vector[i]) for i in positive)
    require(minimum >= TARGET, "rational lower certificate failed")
    return {"lower_matrix_numerators": lower, "lower_matrix_denominator": DENOMINATOR,
            "vector": vector, "target": ratio(TARGET),
            "integer_slacks_100Lv_minus_101Dv": slacks,
            "minimum_ratio_on_positive_support": ratio(minimum),
            "positive_support_size": len(positive), "passed": True}


def block_certificate(matrix, scale):
    """Lower-bound the real nonnegative A^16, never a power of |P A B|."""
    lower = [[entry.lo for entry in row] for row in matrix]
    require(all(0 <= x <= scale for row in lower for x in row), "passive matrix domain")
    for _ in range(4):
        lower = [[sum(lower[i][j] * lower[j][k] for j in range(28)) // scale
                  for k in range(28)] for i in range(28)]
    overlaps = [(sum(min(lower[i][a], lower[i][b]) for i in range(28)), a, b)
                for a in range(28) for b in range(a + 1, 28)]
    overlap, left, right = min(overlaps)
    require(2000 * overlap >= scale, "fixed 16-step TV overlap certificate failed")
    rho, block_q = Fraction(39999, 40000), Fraction(1999, 2000)
    require(rho ** 16 >= block_q, "finite-lift factor is insufficient")
    return {"steps": 16, "matrix_power": "A(0)^16, not |P A(0) B|^16",
            "lower_matrix_numerators": [[str(x) for x in row] for row in lower],
            "lower_matrix_denominator": str(scale),
            "pair_overlap_numerators": [[str(value), a, b] for value, a, b in overlaps],
            "minimum_overlap": ratio(Fraction(overlap, scale)),
            "minimum_overlap_pair": [left, right], "required_overlap": ratio(Fraction(1, 2000)),
            "TV_block_upper": ratio(block_q), "lift_rho": ratio(rho),
            "lift_norm_TV_condition_upper": ratio(rho ** -15),
            "claim": "fixed passive A(0) only; no varying drive or nonlinear self-feedback product",
            "passed": True}


def invariant_domain(physical, force):
    """Exact constants for the analytic B(p)+B(-p)<=2+|p| rate bound."""
    diffusion, dx, top, dt = (physical[key] for key in ("diffusion", "dx", "top", "dt"))
    rate_upper = (2 * diffusion / dx ** 2
                  + max(abs(physical["reference"] - value) for value in force) / dx
                  + physical["drive_limit"] * diffusion / (dx * top))
    retention = 1 / (1 + dt * rate_upper)
    require(retention >= Fraction(3, 5), "fixed whole-drive retention bound failed")
    return {"drive_interval": [-30, 30], "total_exit_rate_upper": ratio(rate_upper),
            "dt_times_rate_upper": ratio(dt * rate_upper),
            "column_active_retention_lower": ratio(retention),
            "simple_retention_lower": ratio(Fraction(3, 5)),
            "minimum_active_mass": ratio(Fraction(9, 25)),
            "maximum_age1_mass": ratio(Fraction(2, 5)),
            "initial": "(reset, age0=0, age1=0)",
            "claim": "convex invariant domain for the fixed real-reference model; not a contraction certificate",
            "passed": True}


def prove(repository):
    started_wall, started_cpu = time.perf_counter(), time.process_time()
    table = blob(repository, TABLE_BLOB)
    require(hashlib.sha256(table).hexdigest() == TABLE_SHA, "TABLES digest differs")
    backend = blob(repository, BACKEND_BLOB)
    require(hashlib.sha256(backend).hexdigest() == BACKEND_SHA, "backend digest differs")
    sources = {}
    with tempfile.TemporaryDirectory(prefix="hcsn-path-certificate-") as tmp:
        directory = Path(tmp)
        for name in ("contract.py", "verify.py"):
            oid = git(repository, "rev-parse", CARRIER + ":" + PREFIX + name).decode().strip()
            data = blob(repository, oid)
            (directory / name).write_bytes(data)
            sources[name] = {"path": PREFIX + name, "git_blob_sha": oid,
                             "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
        table_path = directory / "TABLES.json"
        table_path.write_bytes(table)
        sys.path.insert(0, str(directory))
        sys.dont_write_bytecode = True
        contract = importlib.import_module("contract")
        verifier = importlib.import_module("verify")
        require(Path(contract.__file__).parent == directory, "contract import differs")
        require(Path(verifier.__file__).parent == directory, "verifier import differs")
        physical, force, reset, cells, parents = contract.read_inputs(table_path)
        require([(i, x) for i, x in enumerate(reset) if x]
                == [(2, Fraction(1, 4)), (7, Fraction(1, 2)), (12, Fraction(1, 4))],
                "fixed reset support differs")
        a, ap, _, pivots = verifier.geometry(Fraction(0), Fraction(0), physical, force, reset)
        require(all(0 <= value.lo <= value.hi <= verifier.S for row in a for value in row),
                "passive nonnegative enclosure differs")
        mass_bounds = [[sum(a[i][j].lo for i in range(28)),
                        sum(a[i][j].hi for i in range(28))] for j in range(28)]
        require(all(lo <= verifier.S <= hi for lo, hi in mass_bounds), "column mass enclosure")
        require(all(ap[i][j].lo == ap[i][j].hi == 0 for i in range(28) for j in (26, 27)),
                "age derivative columns are not exactly zero")
        proofs = []
        require(len(contract.PATHS) == len(VECTORS) == 2, "fixed path count")
        for index in range(2):
            order = contract.PATHS[index]
            proofs.append({"path_index": index, "order": list(order),
                           **path_certificate(lower_projection(a, order, verifier.S), VECTORS[index])})
        block = block_certificate(a, verifier.S)
        encoded_a = [[value.encoded() for value in row] for row in a]
        a_digest = hashlib.sha256(json.dumps(encoded_a, separators=(",", ":")).encode()).hexdigest()
        return {
            "schema": "hepta.cell-r12.hcsn-passive-path-and-block-proof.v1",
            "carrier_commit": CARRIER, "upstream_commit": contract.UPSTREAM,
            "checker_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "source": sources,
            "tables": {"git_blob_sha": TABLE_BLOB, "sha256": TABLE_SHA},
            "backend": {"git_blob_sha": BACKEND_BLOB, "sha256": BACKEND_SHA},
            "physical": {key: ratio(value) for key, value in physical.items()},
            "drive": ratio(Fraction(0)), "state_vertex": "age0=26",
            "reference": "exact real interpretation of fixed binary32 coefficients",
            "interval_denominator": str(verifier.S), "passive_A_enclosure": encoded_a,
            "passive_A_enclosure_sha256": a_digest, "positive_pivots": pivots,
            "column_mass_enclosures": [[str(x) for x in pair] for pair in mass_bounds],
            "mass_enclosure_is_not_stochastic_identity_proof": True,
            "geometry_counts": dict(verifier.STATS), "parents": parents,
            "unique_self_blocks": len(cells), "path_certificates": proofs,
            "fixed_passive_block_certificate": block,
            "fixed_real_state_invariant_domain": invariant_domain(physical, force),
            "actual_fp32_execution_proved": False, "nonlinear_instability_proved": False,
            "all_norms_ruled_out": False, "nonlinear_family_contraction_proved": False,
            "network_forwards": 0, "fits": 0, "fresh_episodes": 0, "new_lp_calls": 0,
            "new_geometry_evaluations_this_invocation": 1,
            "geometry_is_second_independent_implementation": False,
            "projection_uses_original_project_function": False,
            "cost": {"self_cpu_seconds": time.process_time() - started_cpu,
                     "wall_seconds": time.perf_counter() - started_wall,
                     "scope": "This invocation including Git reads; excludes earlier nomination, probe, source acquisition and review. Child-process CPU not measured."},
            "runtime": {"python": sys.version, "optimize": sys.flags.optimize},
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--git-repo", type=Path, required=True,
                        help="Git repository containing the pinned historical objects")
    parser.add_argument("--output", type=Path, required=True, help="Create-only JSON proof output")
    args = parser.parse_args()
    require(not args.output.exists(), "output already exists")
    result = prove(args.git_repo)
    data = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with args.output.open("xb") as stream:
        stream.write(data)
    print(json.dumps({"output": str(args.output), "sha256": hashlib.sha256(data).hexdigest(),
                      "paths_proved": len(result["path_certificates"]),
                      "block_proved": result["fixed_passive_block_certificate"]["passed"],
                      "cost": result["cost"]}))


if __name__ == "__main__":
    main()
