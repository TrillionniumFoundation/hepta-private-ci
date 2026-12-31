"""Twelve new bounded semantic groups; this file has not been executed."""
from pathlib import Path
import sys
BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))

from dataclasses import fields, replace
from fractions import Fraction as Q
import hashlib
import json
import traceback

import canonical_wire as wire
import data_axis as data
import parameter_axis as parameter
from contexts import context_bytes
from limits_work import ContractError, MAX_BYTES, canonical_bytes
from records import SharedBindings, DataContext, ParameterContext
from records import DataPartition, ParameterPartition, ParameterBlockInput

MAX_API_CALLS = 512


class Harness:
    def __init__(self):
        self.calls = []
        self.expected_rejections = 0
        self.invalid_trace_preflight_rejections = 0

    def call(self, function, *args):
        if len(self.calls) >= MAX_API_CALLS:
            raise AssertionError("qualification API-call cap")
        entry = {"api": function.__name__, "trace": {}, "returned": False}
        self.calls.append(entry)
        answer = function(*args, trace=entry["trace"])
        entry["returned"] = True
        assert entry["trace"]["status"] == "completed"
        return answer

    def reject(self, function, *args):
        index = len(self.calls)
        try:
            self.call(function, *args)
        except ContractError:
            assert len(self.calls) == index + 1
            assert self.calls[-1]["trace"]["status"] == "failed"
            self.expected_rejections += 1
            return self.calls[-1]["trace"]
        raise AssertionError("expected contract rejection")


def bindings():
    values = {}
    for item in fields(SharedBindings):
        values[item.name] = (1 if item.name == "version" else
                            hashlib.sha256(("synthetic:" + item.name).encode()).hexdigest())
    return SharedBindings(**values)


def data_fixture(h, blocks=None, regularizer=Q(2), prior=Q(1)):
    if blocks is None:
        blocks = ((((Q(1),),), (Q(0),), ((Q(1),),)),
                  (((Q(1),),), (Q(2),), ((Q(3),),)))
    n = len(blocks[0][0][0])
    parts = tuple(DataPartition(
        "d" + str(i), tuple("s" + str(i) + ":" + str(j) for j in range(len(block[0]))),
        h.call(data.data_source_digest, *block)) for i, block in enumerate(blocks))
    metric = tuple(tuple(Q(int(i == j)) for j in range(n)) for i in range(n))
    context = DataContext(bindings(), tuple("z" + str(i) for i in range(n)),
                          parts, regularizer, metric, tuple(prior for _ in range(n)))
    stats = tuple(h.call(data.make_data_stat, context, item.tag, *block)
                  for item, block in zip(parts, blocks))
    solution = h.call(data.solve_data, context, stats)
    return context, stats, solution, blocks


def parameter_fixture(h, specs=None, target=(Q(3),)):
    if specs is None:
        specs = ((((Q(1),),), ((Q(2),),)),
                 (((Q(2),),), ((Q(1),),)))
    parts = tuple(ParameterPartition(
        "p" + str(i), tuple("w" + str(i) + ":" + str(j) for j in range(len(spec[1]))),
        h.call(parameter.parameter_source_digest, *spec))
        for i, spec in enumerate(specs))
    axis = tuple(x for item in parts for x in item.parameter_ids)
    context = ParameterContext(
        bindings(), tuple("r" + str(i) for i in range(len(target))), axis, parts, target)
    blocks = tuple(ParameterBlockInput(item.tag, *spec) for item, spec in zip(parts, specs))
    stats = tuple(h.call(parameter.make_parameter_stat, context, block) for block in blocks)
    solution = h.call(parameter.solve_parameter, context, stats)
    return context, stats, solution, blocks


def group_01(h, d, p):
    context, stats, solution, blocks = d
    assert solution.point == (Q(4, 3),) and solution.objective_value == Q(5, 3)
    assert solution.point != (Q(5, 4),)  # Prior duplicated per shard changes the problem.
    for stat, block in zip(stats, blocks):
        h.call(data.verify_data_stat_source, context, stat, *block)
    h.call(data.verify_data_solution, context, stats, solution)
    z = solution.point[0]
    original = (z*z + Q(3)*(z-Q(2))**2)/2 + (z-Q(1))**2
    assert original == Q(5, 3)


def group_02(h, d, p):
    left = ((((Q(1),), (Q(0),)), (Q(1), Q(1)),
             ((Q(1), Q(0)), (Q(0), Q(1)))),)
    right = ((((Q(0),), (Q(1),)), (Q(1), Q(1)),
              ((Q(1), Q(0)), (Q(0), Q(1)))),)
    l = data_fixture(h, left, Q(0), Q(0))
    r = data_fixture(h, right, Q(0), Q(0))
    ls, rs = l[1][0], r[1][0]
    assert (ls.normal_matrix, ls.normal_vector, ls.constant) == (
        rs.normal_matrix, rs.normal_vector, rs.constant) == (((Q(1),),), (Q(1),), Q(2))
    assert ls.context_digest != rs.context_digest
    # Direct outer products, independent of the implementation's matrix multiply.
    a, b = (Q(1), Q(0)), (Q(0), Q(1))
    ga = tuple(tuple(x*y for y in a) for x in a)
    gb = tuple(tuple(x*y for y in b) for x in b)
    assert ga != gb


def group_03(h, d, p):
    context, stats, solution, blocks = p
    assert solution.dual == (Q(2, 3),) and solution.energy == Q(2)
    recovered = tuple(h.call(parameter.recover_parameter, context, stats, solution, block)
                      for block in blocks)
    assembly = h.call(parameter.assemble_parameter, context, stats, solution, blocks, recovered)
    assert assembly.values == (Q(1, 3), Q(4, 3))
    assert assembly.endpoint == (Q(3),) and assembly.energy == Q(2)
    for stat, block in zip(stats, blocks):
        h.call(parameter.verify_parameter_stat_source, context, stat, block)


def group_04(h, d, p):
    specs = ((((Q(1),),), ((Q(1),),)),) * 2
    context, stats, solution, blocks = parameter_fixture(h, specs, (Q(1),))
    recovered = tuple(h.call(parameter.recover_parameter, context, stats, solution, block)
                      for block in blocks)
    assert tuple(x.values for x in recovered) == ((Q(1, 2),), (Q(1, 2),))
    wrong = tuple(replace(x, values=(Q(1),), endpoint=(Q(1),), energy=Q(1))
                  for x in recovered)
    h.reject(parameter.assemble_parameter, context, stats, solution, blocks, wrong)
    h.reject(parameter.verify_parameter_solution, context, stats,
             replace(solution, dual=(Q(1),), energy=Q(1)))
    assert tuple(x.values for x in recovered) == ((Q(1, 2),), (Q(1, 2),))


def group_05(h, d, p):
    dc, ds, dz, _ = d
    pc, ps, pl, _ = p
    h.reject(data.solve_data, dc, ps)
    h.reject(parameter.solve_parameter, pc, ds)
    h.reject(data.verify_data_solution, dc, ds, pl)
    h.reject(parameter.verify_parameter_solution, pc, ps, dz)
    for context, stat, other in ((dc, ds[0], pc), (pc, ps[0], dc)):
        raw = h.call(wire.encode_stat, context, stat)
        sid = h.call(wire.statistic_digest, context, stat)
        h.reject(wire.decode_stat, other, raw, sid)


def group_06(h, d, p):
    context, stats, _, _ = d
    raw = h.call(wire.encode_stat, context, stats[0])
    sid = h.call(wire.statistic_digest, context, stats[0])
    for item in fields(SharedBindings):
        value = 2 if item.name == "version" else "e" * 64
        changed = replace(context, binding=replace(context.binding, **{item.name: value}))
        h.reject(wire.decode_stat, changed, raw, sid)


def group_07(h, d, p):
    dc, ds, _, _ = d
    pc, ps, _, _ = p
    h.reject(data.solve_data, replace(dc, primal_axis=("renamed",)), ds)
    h.reject(parameter.solve_parameter, replace(pc, residual_axis=("renamed",)), ps)
    h.reject(parameter.solve_parameter, replace(pc, parameter_axis=tuple(reversed(pc.parameter_axis))), ps)
    overlapping = (dc.partitions[0], replace(dc.partitions[1],
                                           sample_ids=dc.partitions[0].sample_ids))
    h.reject(data.solve_data, replace(dc, partitions=overlapping), ds)
    overlapping_p = (pc.partitions[0], replace(pc.partitions[1],
                                              parameter_ids=pc.partitions[0].parameter_ids))
    h.reject(parameter.solve_parameter, replace(pc, partitions=overlapping_p), ps)


def group_08(h, d, p):
    for fixture, solve in ((d, data.solve_data), (p, parameter.solve_parameter)):
        context, stats, solution, _ = fixture
        assert h.call(solve, context, tuple(reversed(stats))) == solution
        h.reject(solve, context, (stats[0], stats[0]))
        h.reject(solve, context, stats[:1])
        h.reject(solve, context, stats + stats[:1])
    for context, stats, solution, _ in (d, p):
        bootstrap = h.call(context_bytes, context)
        cid = hashlib.sha256(bootstrap).hexdigest()
        assert h.call(wire.decode_context, bootstrap, cid) == context
        payload = h.call(wire.encode_solution, context, stats, solution)
        assert h.call(wire.decode_solution, context, stats, payload) == solution
        h.reject(wire.decode_context, bootstrap, "f" * 64)


def group_09(h, d, p):
    zero_data = (((Q(0), Q(0)),), (Q(1),), ((Q(1),),))
    zd = data_fixture(h, (zero_data,), Q(0), Q(0))
    assert zd[2].point == (Q(0), Q(0)) and zd[2].rank == 0
    assert zd[2].objective_value == Q(1, 2)
    singular = ((((Q(1),), (Q(1),)), ((Q(1),),)),)
    context, stats, solution, blocks = parameter_fixture(h, singular, (Q(1), Q(1)))
    assert solution.rank == 1 and solution.dual == (Q(1), Q(0))
    recovery = h.call(parameter.recover_parameter, context, stats, solution, blocks[0])
    assert recovery.values == (Q(1),)
    bad = replace(context, target=(Q(1), Q(0)))
    bad_stat = h.call(parameter.make_parameter_stat, bad, blocks[0])
    h.reject(parameter.solve_parameter, bad, (bad_stat,))
    zero_p = ((((Q(0),),), ((Q(1),),)),)
    zc, zs, zl, zb = parameter_fixture(h, zero_p, (Q(0),))
    zr = h.call(parameter.recover_parameter, zc, zs, zl, zb[0])
    assert zl.rank == 0 and zr.values == (Q(0),) and zl.energy == Q(0)


def group_10(h, d, p):
    h.reject(data.data_source_digest, ((Q(1),), (Q(0),)), (Q(0), Q(0)),
             ((Q(0), Q(1)), (Q(1), Q(0))))
    h.reject(parameter.parameter_source_digest, ((Q(1),),), ((Q(0),),))
    dc, ds, _, blocks = d
    h.reject(data.make_data_stat, dc, ds[0].tag, ((Q(2),),), *blocks[0][1:])
    plausible = replace(ds[0], normal_matrix=((Q(2),),))
    h.reject(data.verify_data_stat_source, dc, plausible, *blocks[0])
    impossible = replace(ds[0], normal_matrix=((Q(0),),), normal_vector=(Q(1),))
    h.reject(data.solve_data, dc, (impossible, ds[1]))
    pc, ps, _, pb = p
    changed = replace(pb[0], observation_matrix=((Q(3),),))
    h.reject(parameter.make_parameter_stat, pc, changed)
    h.reject(parameter.verify_parameter_stat_source, pc,
             replace(ps[0], gramian=((Q(7),),)), pb[0])


def group_11(h, d, p):
    context, stats, _, _ = d
    raw = h.call(wire.encode_stat, context, stats[0])
    sid = h.call(wire.statistic_digest, context, stats[0])
    assert h.call(wire.decode_stat, context, raw, sid) == stats[0]
    h.reject(wire.decode_stat, context, raw + b" ", sid)
    h.reject(wire.decode_stat, context, raw[:-1], sid)
    duplicate = raw[:-1] + b',"tag":"d0"}'
    h.reject(wire.decode_stat, context, duplicate, sid)
    obj = json.loads(raw)
    mutants = []
    obj1 = dict(obj); obj1["normal_matrix"] = [[["2", "2"]]]; mutants.append(obj1)
    obj2 = dict(obj); obj2["sample_count"] = True; mutants.append(obj2)
    obj3 = dict(obj); obj3["unknown"] = "x"; mutants.append(obj3)
    obj4 = dict(obj); obj4["axis"] = "shared-residual-coordinate"; mutants.append(obj4)
    for mutant in mutants:
        encoded = canonical_bytes(mutant)
        h.reject(wire.decode_stat, context, encoded, hashlib.sha256(encoded).hexdigest())
    nonfinite = raw.replace(b'"sample_count":1', b'"sample_count":NaN')
    assert nonfinite != raw
    h.reject(wire.decode_stat, context, nonfinite, sid)
    h.reject(wire.decode_stat, context, raw, "f" * 64)


def group_12(h, d, p):
    context, stats, _, _ = d
    h.reject(wire.decode_stat, context, b"x" * (MAX_BYTES + 1), "f" * 64)
    giant = ((Q(2**2050),),)
    target, omega = (Q(0),), ((Q(1),),)
    rid = h.call(data.data_source_digest, giant, target, omega)
    late = DataContext(bindings(), ("z",), (DataPartition("late", ("s",), rid),),
                       Q(0), ((Q(1),),), (Q(0),))
    trace = h.reject(data.make_data_stat, late, "late", giant, target, omega)
    assert trace["arithmetic_attempts"] > 0
    assert trace["counts"]["multiply_attempted"] > trace["counts"].get("multiply_completed", 0)
    h.reject(data.data_source_digest, ((Q(2**4096),),), target, omega)
    nonempty = {"sentinel": 1}
    try:
        data.solve_data(context, stats, nonempty)
    except ContractError:
        assert nonempty == {"sentinel": 1}
        h.invalid_trace_preflight_rejections += 1
    else:
        raise AssertionError("nonempty trace accepted")


GROUPS = [group_01, group_02, group_03, group_04, group_05, group_06,
          group_07, group_08, group_09, group_10, group_11, group_12]


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output)
    if output.exists():
        raise RuntimeError("create-only control result")
    import os
    import resource
    external_attempts = {"process": 0, "network": 0}

    def audit(event, args):
        if event in ("subprocess.Popen", "os.fork", "os.posix_spawn", "os.system", "os.exec"):
            external_attempts["process"] += 1
            raise RuntimeError("qualification forbids nested process execution")
        if event.startswith("socket."):
            external_attempts["network"] += 1
            raise RuntimeError("qualification forbids network operations")

    sys.addaudithook(audit)
    h = Harness()
    rows = []
    try:
        d = data_fixture(h)
        p = parameter_fixture(h)
        for function in GROUPS:
            before = len(h.calls)
            record = {"group": function.__name__, "status": "running"}
            rows.append(record)
            try:
                function(h, d, p)
                record["status"] = "passed"
            except Exception as error:
                record.update(status="failed", error_type=type(error).__name__,
                              error=str(error), traceback=traceback.format_exc(limit=4))
            record["api_calls"] = len(h.calls) - before
    except Exception as error:
        rows.append({"group": "fixture_setup", "status": "failed",
                     "error_type": type(error).__name__, "error": str(error)})
    result = {"schema": "hepta.typed-cell-stats.boundary-controls.v1",
              "status": "passed" if len(rows) == 12
                        and all(x["status"] == "passed" for x in rows) else "failed",
              "groups": rows, "api_calls": len(h.calls),
              "expected_rejections": h.expected_rejections,
              "invalid_trace_preflight_rejections": h.invalid_trace_preflight_rejections,
              "calls": h.calls, "model_graph_calls": 0, "private_npz_reads": 0,
              "network_experiments": 0, "old_suites_reexecuted": 0,
              "external_attempts": external_attempts,
              "resource_limits": {
                  "cpu_affinity": sorted(os.sched_getaffinity(0)),
                  "address_space": list(resource.getrlimit(resource.RLIMIT_AS)),
                  "cpu_seconds": list(resource.getrlimit(resource.RLIMIT_CPU)),
                  "file_bytes": list(resource.getrlimit(resource.RLIMIT_FSIZE))}}
    encoded = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode()
    if len(encoded) > 4 * 1024 * 1024:
        raise RuntimeError("qualification result cap")
    with output.open("xb") as handle:
        handle.write(encoded)
    print(json.dumps({"status": result["status"], "groups": len(rows),
                      "api_calls": len(h.calls), "expected_rejections": h.expected_rejections}))
    raise SystemExit(0 if result["status"] == "passed" else 1)


if __name__ == "__main__":
    main()
