"""Single bounded exact qualification; no import-time computation or native calls."""
from pathlib import Path
from fractions import Fraction
from itertools import product
import hashlib
import importlib.util
import json
import os
import platform
import resource
import signal
import sys
import time

ROOT = Path(__file__).resolve().parent


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    if isinstance(value, Fraction):
        return [value.numerator, value.denominator]
    if isinstance(value, dict):
        return {key: encoded(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [encoded(item) for item in value]
    return value


def write_once(path, value):
    data = json.dumps(encoded(value), sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    if len(data) > 4 * 1024 * 1024:
        raise RuntimeError("bounded result encoding exceeded")
    pending = path.with_name(path.name + ".pending")
    with pending.open("xb") as stream:
        stream.write(data + b"\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.link(pending, path)
    pending.unlink()
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, ROOT / filename)
    result = importlib.util.module_from_spec(spec)
    sys.modules[name] = result
    spec.loader.exec_module(result)
    return result


def main():
    if len(sys.argv) != 4 or sys.argv[1] != "--execute":
        raise SystemExit("--execute PROTOCOL_SHA256 NEW_EVIDENCE_DIRECTORY required")
    protocol_bytes = (ROOT / "PROTOCOL.json").read_bytes()
    if digest(protocol_bytes) != sys.argv[2]:
        raise SystemExit("original frozen protocol digest differs")
    protocol = json.loads(protocol_bytes)
    if sys.flags.optimize != 0:
        raise SystemExit("qualification assertions must remain enabled")
    if sys.platform != "linux":
        raise SystemExit("bounded qualification runner requires Linux")
    actual_sources = {
        path: dict(bytes=len((ROOT / path).read_bytes()), sha256=digest((ROOT / path).read_bytes()))
        for path in protocol["sources"]
    }
    if actual_sources != protocol["sources"]:
        raise SystemExit("exact frozen source differs")
    output = Path(sys.argv[3]).resolve()
    output.mkdir(exist_ok=False)
    started = time.monotonic()
    counts = dict(dp_started=0, dp_completed=0, tree_started=0, tree_completed=0,
                  dp_expanded_states=0, tree_visited_nodes=0,
                  enumeration_started=0, enumeration_completed=0,
                  policies_evaluated=0, policy_visited_nodes=0, inflight=None)
    write_once(output / "INTENT.json", dict(
        protocol_sha256=sys.argv[2], sources=actual_sources,
        python_version=platform.python_version(),
        python_binary_sha256=digest(Path(sys.executable).resolve().read_bytes()),
        limits=protocol["execution_budget"], counts=counts,
        native_calls=0, provider_calls=0, automatic_retry=False,
    ))
    limits = protocol["execution_budget"]
    resource.setrlimit(resource.RLIMIT_CPU, (limits["cpu_soft_seconds"], limits["cpu_hard_seconds"]))
    resource.setrlimit(resource.RLIMIT_AS, (limits["address_space_bytes"],) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (limits["single_file_bytes"],) * 2)

    def stop(signum, _frame):
        signal.setitimer(signal.ITIMER_REAL, 0)
        raise RuntimeError("qualification budget/signal stop: " + str(signum))

    for sig in (signal.SIGALRM, signal.SIGTERM, signal.SIGXCPU, signal.SIGXFSZ):
        signal.signal(sig, stop)
    wall_timer_started = time.monotonic()
    wall_deadline = wall_timer_started + limits["wall_trigger_seconds"]
    signal.setitimer(signal.ITIMER_REAL, limits["wall_trigger_seconds"])
    try:
        dp = module("_finite_attempt_posterior_r0", "posterior.py")
        oracle = module("_finite_attempt_oracle_r0", "oracle.py")
        fractions = lambda values: [Fraction(*value) for value in values]
        grid = protocol["grid"]
        laws = list(product(*(fractions(grid[key]) for key in ("b", "p", "eta", "cost"))))
        table, rows = {}, []
        for law_id, (b, p, eta, cost) in enumerate(laws):
            values = {}
            for h, a in product(range(4), range(5)):
                counts["inflight"] = dict(kind="state", law_id=law_id, h=h, a=a)
                counts["dp_started"] += 1
                observed = dp.solve(b, h, a, dp.Law(p, eta, cost))
                counts["dp_completed"] += 1
                counts["dp_expanded_states"] += observed.expanded_states
                counts["tree_started"] += 1
                reference = oracle.tree_optimum(b, h, a, p, eta, cost)
                counts["tree_completed"] += 1
                counts["tree_visited_nodes"] += reference["visited_nodes"]
                assert (observed.value, observed.action, observed.q_observe) == (
                    reference["value"], reference["action"], reference["q_observe"])
                assert max(b, 1 - b) <= observed.value <= 1
                assert 0 <= reference["reward"] <= 1
                assert 0 <= reference["observations"] <= h
                assert 0 <= reference["attempts"] <= a
                assert reference["observations"] == eta * reference["attempts"]
                assert observed.value == reference["reward"] - cost * reference["attempts"]
                assert (observed.q_observe is None) == (h == 0 or a == 0)
                if eta == 0:
                    assert observed.value == max(b, 1 - b)
                values[h, a] = observed
                rows.append(dict(law=[b, p, eta, cost], state=[h, a],
                                 posterior=dict(value=observed.value, action=observed.action,
                                                q_observe=observed.q_observe),
                                 reference=reference))
            for h, a in product(range(4), range(5)):
                assert values[h, a].value == values[min(h, a), a].value
                if h:
                    assert values[h, a].value >= values[h - 1, a].value
                if a:
                    assert values[h, a].value >= values[h, a - 1].value
            table[b, p, eta, cost] = values
        for (b, p, eta, cost), values in table.items():
            mirror = table[1 - b, p, eta, cost]
            for state, value in values.items():
                assert (value.value, value.q_observe) == (
                    mirror[state].value, mirror[state].q_observe)
        enumeration = protocol["full_policy_enumeration"]
        small_laws = product(*(fractions(enumeration["grid"][key])
                               for key in ("b", "p", "eta", "cost")))
        enumerated = []
        for b, p, eta, cost in small_laws:
            for h, a in enumeration["states"]:
                counts["inflight"] = dict(kind="full_policy", law=[b, p, eta, cost], h=h, a=a)
                counts["enumeration_started"] += 1
                result = oracle.exhaustive_optimum(b, h, a, p, eta, cost)
                counts["enumeration_completed"] += 1
                counts["policies_evaluated"] += result["enumerated_policies"]
                counts["policy_visited_nodes"] += result["visited_nodes"]
                predicted = table[b, p, eta, cost][h, a]
                assert (result["value"], result["action"]) == (predicted.value, predicted.action)
                assert result["observations"] == eta * result["attempts"]
                enumerated.append(dict(law=[b, p, eta, cost], state=[h, a], reference=result))
        counter = table[Fraction(1, 2), Fraction(3, 4), Fraction(1, 2), Fraction(1, 5)][1, 1]
        mistaken = table[Fraction(1, 2), Fraction(3, 4), Fraction(1), Fraction(1, 5)][1, 1]
        assert (counter.q_observe, counter.value, counter.action) == (
            Fraction(17, 40), Fraction(1, 2), "stop_zero")
        assert (mistaken.q_observe, mistaken.value, mistaken.action) == (
            Fraction(11, 20), Fraction(11, 20), "observe")
        expected = protocol["expected_completed_counts"]
        for key, value in expected.items():
            assert counts[key] == value, (key, counts[key], value)
        bounds = protocol["operation_bounds"]
        for key in ("dp_expanded_states", "tree_visited_nodes", "policy_visited_nodes"):
            assert counts[key] <= bounds[key], (key, counts[key], bounds[key])
        assert actual_sources == {
            path: dict(bytes=len((ROOT / path).read_bytes()), sha256=digest((ROOT / path).read_bytes()))
            for path in protocol["sources"]
        }
        counts["inflight"] = None
        usage = resource.getrusage(resource.RUSAGE_SELF)
        write_once(output / "RESULT.json", dict(
            status="passed", protocol_sha256=sys.argv[2], sources=actual_sources,
            counts=counts, rows=rows, exhaustive=enumerated,
            elapsed_seconds=time.monotonic() - started,
            cpu_user_seconds=usage.ru_utime, cpu_system_seconds=usage.ru_stime,
            timing_scope="pre-publication; RESULT encoding/fsync is not included above",
            wall_deadline_elapsed_seconds=wall_deadline - started,
            acceptance_requires="original outer exit 0, RESULT present, FAILURE absent",
            native_calls=0, physical_attempts=0, calibration_established=False,
            scope="fixed exact known-law reference; not a native ABI or owner qualification",
        ))
        publication_completed = time.monotonic()
        if publication_completed >= wall_deadline:
            raise RuntimeError("qualification wall deadline exceeded after RESULT publication")
        publication_usage = resource.getrusage(resource.RUSAGE_SELF)
        print(json.dumps(dict(
            status="passed", protocol_sha256=sys.argv[2], counts=counts,
            result_publication_completed_elapsed_seconds=publication_completed - started,
            cpu_user_seconds_after_result_publication=publication_usage.ru_utime,
            cpu_system_seconds_after_result_publication=publication_usage.ru_stime,
            acceptance_requires="original outer exit 0, RESULT present, FAILURE absent",
        )), flush=True)
        if time.monotonic() >= wall_deadline:
            raise RuntimeError("qualification wall deadline exceeded after summary flush")
        return 0
    except BaseException as error:
        signal.setitimer(signal.ITIMER_REAL, 0)
        try:
            usage = resource.getrusage(resource.RUSAGE_SELF)
            write_once(output / "FAILURE.json", dict(
                status="failed", protocol_sha256=sys.argv[2], type=type(error).__name__,
                error=str(error), counts=counts,
                recursive_work_in_interrupted_query_not_in_completed_counts=True,
                elapsed_seconds=time.monotonic() - started,
                cpu_user_seconds=usage.ru_utime, cpu_system_seconds=usage.ru_stime,
                native_calls=0, automatic_retry=False,
            ))
        except BaseException as secondary:
            error.add_note("failure retention failed: " + repr(secondary))
        raise
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)


if __name__ == "__main__":
    raise SystemExit(main())
