"""Read-only arithmetic on 19 existing originals; never runs a tool or learner."""
import hashlib
import itertools
import json
from pathlib import Path
import subprocess
import time


SOURCE = "c93055ddd142d99fac09c0aa67689468ff9d9096"
FIXTURES = Path("codex-rs/hepta-agentd/tests/fixtures/policy_tool_exposure_v2")
FUNCTIONS = ("increment", "decrement", "double", "negate", "square", "floor_half", "mod_five", "add_seven")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False) + "\n").encode()


def original(name, expected_count):
    path = FIXTURES / name
    raw = path.read_bytes()
    rows = json.loads(raw)["entries"]
    assert len(rows) == expected_count
    for row in rows:
        assert digest(row["body_utf8"].encode()) == row["body_sha256"]
    return rows, dict(path=str(path), bytes=len(raw), sha256=digest(raw))


def window(rows, indices):
    selected = [rows[i] for i in indices]
    before, stage, after = [json.loads(row["body_utf8"]) for row in selected]
    assert all(v[k] == before[k] for v in (stage, after) for k in ("context", "world_id", "episode_id"))
    assert len({v["source_id"] for v in (before, stage, after)}) == 3
    assert len({v["request"]["request_id"] for v in (before, stage, after)}) == 3
    assert [v["request"]["operation"] for v in (before, stage, after)] == ["read", "stage", "read"]
    assert all(v["observation"]["resolution"] == "new" for v in (before, stage, after))
    pre, ack, post = [v["observation"]["outcome"] for v in (before, stage, after)]
    args = stage["request"]["arguments"]
    x, version, revision = pre["value"], pre["version"], pre["stage_revision"]
    assert pre == dict(status="OBSERVED", value=x, version=version, stage_revision=revision, staged_value=None, staged_base=None)
    assert args["expected_version"] == version and args["expected_stage_revision"] == revision
    assert all(v["request"]["arguments"]["object_key"] == args["object_key"] for v in (before, after))
    assert ack == dict(status="ACCEPTED", version=version, stage_revision=revision+1)
    assert post == dict(status="OBSERVED", value=x, version=version, stage_revision=revision+1,
                        staged_value=post["staged_value"], staged_base=version)
    return dict(token=args["token"], input=x, output=post["staged_value"],
                ordered_public_body_sha256=[row["body_sha256"] for row in selected])


def main():
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    old, old_pin = original("public-originals.json", 14)
    new, new_pin = original("next-task-public-originals-v1.json", 5)
    values = [json.loads(row["body_utf8"]) for row in old+new]
    assert all(value["context"] == values[0]["context"] for value in values)
    assert len({row["body_sha256"] for row in old+new}) == 19
    source_pins = []
    for name in ("common.py", "belief.py", "stage_belief.py"):
        path = "experiments/stateful_tool_loop_v2/"+name
        raw = subprocess.check_output(["git", "show", SOURCE+":"+path])
        source_pins.append(dict(path=path, bytes=len(raw), sha256=digest(raw)))
    # Exactly four explicit arithmetic tables, 8 formula values each. No import
    # or execution of project code, candidate program, environment, or learner.
    table = {x: dict(zip(FUNCTIONS, (x+1, x-1, 2*x, -x, x*x, x//2, x % 5, x+7))) for x in (11, 13, 26, 17)}
    assert len(set(table[11].values())) == 8
    fixed, probes = {}, []
    for row, value in zip(old[:4], values[:4]):
        request, observed = value["request"], value["observation"]
        assert request["operation"] == "probe" and observed["resolution"] == "new"
        x, y = request["arguments"]["input"], observed["outcome"]["staged_value"]
        assert observed["outcome"] == dict(status="OBSERVED", input=x, staged_value=y) and x == 11
        matching = [f for f in FUNCTIONS if table[x][f] == y]
        assert len(matching) == 1
        token = request["arguments"]["token"]
        fixed[token] = matching[0]
        probes.append(dict(token=token, input=x, output=y, body_sha256=row["body_sha256"]))
    assert fixed == dict(k0="increment", k1="decrement", k2="double", k3="negate")
    remaining = tuple(f for f in FUNCTIONS if f not in fixed.values())
    hypotheses = [dict(fixed, **dict(zip(("k4", "k5", "k6", "k7"), p))) for p in itertools.permutations(remaining)]
    old_windows = [window(old, (4, 5, 6)), window(old, (9, 10, 11))]
    added_window = window(new, (0, 1, 2))
    def compatible(facts):
        return [h for h in hypotheses if all(table[f["input"]][h[f["token"]]] == f["output"] for f in facts)]
    before, after = compatible(old_windows), compatible(old_windows+[added_window])
    assert len(before) == len(after) == 24 and before == after
    partitions = {str(table[11][f]): sum(h["k4"] == f for h in before) for f in remaining}
    assert set(partitions.values()) == {6}
    result = dict(schema="hepta.original-tool-mapping-information-analysis.v1", source_commit=SOURCE,
        analysis_source_sha256=digest(Path(__file__).read_bytes()),
        source_pins=source_pins, input_pins=[old_pin, new_pin], context=values[0]["context"],
        public_body_sha256=[row["body_sha256"] for row in old+new], old_probe_facts=probes,
        old_stage_facts=old_windows, added_stage_fact=added_window, arithmetic_tables=table,
        complete_hypotheses_before=before, complete_hypotheses_after=after,
        compatible_count_before=24, compatible_count_after=24, strict_set_reduction=0,
        uniform_prior_information_bits=0, uniform_prior_required_for_bit_interpretation=True,
        fixed_unknown_k4_probe_x11_partitions=partitions,
        proposed_three_unknown_probes_compatible_counts=[24, 6, 2, 1],
        evidence_scope="conditional public arithmetic only; original owner-bound window admissibility is external and not recreated here",
        new_tool_calls=0, new_child_runs=0, new_model_updates=0, independent_science_n=0,
        arithmetic_formula_values=32, enumerated_bijections=24, native_authority=False, adoption="NO_ADOPTION",
        analysis_wall_ns=time.perf_counter_ns()-wall, analysis_parent_cpu_ns=time.process_time_ns()-cpu,
        cost_scope="original reads, git source reads and pure arithmetic; excludes final report serialization/write; git subprocess CPU not separately measured")
    target = Path(__file__).with_name("ORIGINAL-MAPPING-INFORMATION.json")
    with target.open("xb") as output:
        output.write(encode(result))
    print(json.dumps(dict(path=str(target), bytes=target.stat().st_size, sha256=digest(target.read_bytes()),
                         compatible_before=24, compatible_after=24, new_tool_calls=0)))


if __name__ == "__main__":
    main()
