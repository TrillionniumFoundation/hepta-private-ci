"""CE5 root-mixture analysis of saved strict conditional intervals; no model execution."""
import argparse
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback

REFERENCE_SHA = "d676ccf409997dc7ffd40c9490a79b242c38de478416eba20105a611b1fa017d"
SEEDS, ROLES = (7103, 8207, 9301), ("baseline", "candidate")


def need(ok, name):
    if not ok:
        raise ValueError(name)


def identity(path):
    need(path.is_absolute() and path.resolve(strict=True) == path, "canonical_file")
    a = path.lstat()
    need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1, "single_link_file")
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1048576), b""):
            h.update(chunk)
    b = path.lstat()
    need(all(getattr(a, k) == getattr(b, k) for k in
        ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")), "stable_file")
    return dict(bytes=b.st_size, sha256=h.hexdigest())


def read(path):
    need(path.stat().st_size <= 1 << 24, "bounded_json")
    return json.loads(path.read_bytes())


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    need(len(raw) <= 2 << 20, "bounded_output")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def reference(path):
    need(identity(path)["sha256"] == REFERENCE_SHA, "interval_source_sha")
    name = "root_mixture_fixed_interval"
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    need(name not in sys.modules, "first_reference_import")
    sys.modules[name] = m
    spec.loader.exec_module(m)
    need(m.BITS == 160 and m.SCALE == 1 << 160, "fixed_interval_scale")
    return m


def stored(m, row):
    need(set(row) == {"lo", "hi", "denominator_power"} and row["denominator_power"] == 160, "interval_schema")
    for key in ("lo", "hi"):
        s = row[key]
        need(type(s) is str and len(s) <= 64 and str(int(s)) == s, "canonical_decimal_integer")
    v = m.Interval(int(row["lo"]), int(row["hi"]))
    need(-m.SCALE <= v.lo <= v.hi <= 2 * m.SCALE, "loose_physical_reward_range")
    return v


def root(m, rows):
    need(len(rows) > 0, "nonempty_law")
    return m.ce(m.total(m.exp(v.times(-5)) for v in rows).over(len(rows)))


def qualify(m):
    q = m.Interval.ratio
    zero = root(m, [q(0), q(0)])
    rows = [q(-1, 20), q(3, 50)]
    value = root(m, rows)
    shift = root(m, [x + q(1, 8) for x in rows]) - value
    change = root(m, [rows[0] + q(1, 200), rows[1] + q(1, 40)]) - value
    checks = dict(zero=zero.lo <= 0 <= zero.hi, conditional_positive=m.total(rows).over(2).lo > 0,
        root_negative=value.hi < 0, common_shift=shift.lo <= m.SCALE // 8 <= shift.hi,
        positive_change=change.lo > 0, lower_translation=change.hi >= q(1, 200).lo,
        upper_translation=change.lo <= q(1, 40).hi)
    need(len(checks) == 7 and all(checks.values()), "mathematical_qualification")
    return dict(cases=4, checks=checks, counterexample_root=value.record(),
                common_shift=shift.record(), pointwise_change=change.record(), counts=dict(m.COUNTS))


def analyze(m, b, output):
    need(b["schema"] == "hepta.image-bias.root-mixture-binding.v1" and b["rows"] == 512
         and b["seeds"] == list(SEEDS) and b["eta"] == 5, "analysis_profile")
    c = b["producer_actual"]
    need(c["H_exit_code"] == c["child_exit_code"] == 0 and c["passed"] is True
         and c["output_complete"] is True and c["output_durable"] is True
         and c["terminal_publication_confirmed"] is True, "actual_producer_success")
    base, deadline = Path(b["science_root"]), time.monotonic() + 180
    names = {"RESULT.json", "DRIVER_RESULT.json", "INPUT_ORDER.json"}
    for seed in SEEDS:
        names.update(str(seed) + "/" + n for n in ("SUMMARY.json", "MODEL_ROLES.json"))
        names.update(str(seed) + "/TRACE_" + str(k).zfill(3) + ".jsonl.gz" for k in range(0, 512, 32))
    need(len(names) == 57 and set(b["files"]) == names, "exact_input_set")

    def snapshot():
        got = {}
        for name in sorted(names):
            need(time.monotonic() < deadline, "analysis_deadline")
            got[name] = identity(base / name)
            need(got[name] == b["files"][name], "bound_file:" + name)
        return got

    before = snapshot()
    need(read(base / "RESULT.json")["passed"] is True and read(base / "DRIVER_RESULT.json")["passed"] is True,
         "saved_producer_success")
    ids = read(base / "INPUT_ORDER.json")["ids"]
    need(len(ids) == len(set(ids)) == 512 and all(type(v) is int for v in ids), "all_input_ids")
    summaries, contexts, expanded = {}, [], {}
    for seed in SEEDS:
        values, gains = {r: [] for r in ROLES}, []
        for start in range(0, 512, 32):
            name = str(seed) + "/TRACE_" + str(start).zfill(3) + ".jsonl.gz"
            size = 0
            with gzip.open(base / name, "rb") as stream:
                for offset in range(32):
                    need(time.monotonic() < deadline, "analysis_deadline")
                    raw = stream.readline((1 << 24) + 1)
                    size += len(raw)
                    need(raw.endswith(b"\n") and len(raw) <= 1 << 24 and size <= 1 << 27, "bounded_trace")
                    row, index = json.loads(raw), start + offset
                    need(row["complete"] is True and row["seed"] == seed and row["input_index"] == index
                         and row["identifier"] == ids[index] and set(row["endpoints"]) == set(ROLES), "row_identity")
                    pair = {}
                    for role in ROLES:
                        e = row["endpoints"][role]
                        need(e["complete"] is True and e["baseline_restored"] is True and e["spec"] ==
                             dict(seed=seed, weight_role=role, input_index=index, identifier=ids[index]), "endpoint_identity")
                        pair[role] = stored(m, e["metrics"]["qplus_CE"])
                        values[role].append(pair[role])
                    gains.append(pair["candidate"] - pair["baseline"])
                    contexts.append(dict(seed=seed, index=index, identifier=ids[index],
                        **{k: v.record() for k, v in pair.items()}))
                need(stream.read(1) == b"", "exact_32_rows")
            expanded[name] = size
        summary, roles = (read(base / str(seed) / n) for n in ("SUMMARY.json", "MODEL_ROLES.json"))
        conditional = m.total(gains).over(512)
        need(len(gains) == 512 and summary["input_ids"] == ids
             and conditional.record() == summary["mean_conditional_CE_gain"], "unchanged_conditional_metric")
        roots = {r: root(m, values[r]) for r in ROLES}
        raw_gain = roots["candidate"] - roots["baseline"]
        low, high = min(v.lo for v in gains), max(v.hi for v in gains)
        gain = m.Interval(max(raw_gain.lo, low), min(raw_gain.hi, high))
        means = {r: m.total(values[r]).over(512) for r in ROLES}
        need(all(roots[r].lo <= means[r].hi for r in ROLES), "jensen_compatibility")
        accepted = summary["accepted_for_retained_training_domain"]
        need(type(accepted) is bool, "original_acceptance")
        summaries[str(seed)] = dict(root_CE={k: v.record() for k, v in roots.items()},
            mean_conditional_CE={k: v.record() for k, v in means.items()},
            mean_conditional_gain=conditional.record(), raw_root_gain=raw_gain.record(),
            pointwise_gain_envelope=m.Interval(low, high).record(), tightened_root_gain=gain.record(),
            root_strict_increase=gain.lo > 0, root_strict_decrease=gain.hi < 0,
            original_three_gate_acceptance=accepted,
            original_gates_and_root_strict_increase=accepted and gain.lo > 0,
            candidate_full_identity=roles["candidate_identity"],
            original_full_identity=roles["original_identity"], production_adopted=False)
    after = snapshot()
    need(before == after and len(contexts) == 1536 and m.COUNTS["exp_interval_calls"] == 3072
         and m.COUNTS["CE_interval_calls"] == 6, "complete_fixed_work")
    save(output / "CONTEXT_CE.json", contexts)
    return dict(summaries=summaries, input_before=before, input_after=after,
        stream_uncompressed_bytes=expanded, counts=dict(m.COUNTS), model_calls=0, fits=0,
        qplus_compilations=0, new_leaf_scores=0, conditional_acceptance_unchanged=True)


def main():
    p = argparse.ArgumentParser()
    for key in ("reference", "output"):
        p.add_argument("--" + key, type=Path, required=True)
    p.add_argument("--binding", type=Path)
    p.add_argument("--binding-sha256")
    p.add_argument("--qualification", action="store_true")
    a = p.parse_args()
    began, cpu = time.perf_counter_ns(), time.process_time_ns()
    result = dict(schema="hepta.ce5.root-mixture-result.v1", passed=False, errors=[])
    a.output.mkdir(exist_ok=False)
    try:
        need(sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1
             and sys.flags.optimize == 0, "fixed_python_flags")
        original = identity(a.reference)
        m = reference(a.reference)
        if a.qualification:
            need(a.binding is None and a.binding_sha256 is None, "qualification_only")
            result["qualification"] = qualify(m)
        else:
            pin = identity(a.binding)
            need(pin["sha256"] == a.binding_sha256, "binding_sha")
            result["analysis"] = analyze(m, read(a.binding), a.output)
            need(identity(a.binding) == pin, "unchanged_binding")
            result["binding"] = pin
        need(identity(a.reference) == original, "unchanged_reference")
        result.update(passed=True, reference=original)
    except BaseException:
        result["errors"].append(traceback.format_exc())
    result.update(wall_before_seal_ns=time.perf_counter_ns() - began,
                  cpu_before_seal_ns=time.process_time_ns() - cpu,
                  scope="Fixed CE5 input mixture; no new model or population/global-training guarantee.")
    save(a.output / "RESULT.json", result)
    save(a.output / "MANIFEST.json", {f.name: identity(f) for f in sorted(a.output.iterdir())})
    print(json.dumps(dict(passed=result["passed"], errors=result["errors"])), flush=True)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
