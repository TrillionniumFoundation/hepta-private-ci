"""One fixed joint-subtree postprocessing run; immutable originals, no new CDF or actor."""
import time
START = time.monotonic()
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import traceback
import types

TASK = Path("/Users/qianqi/HeptaRuntimeTasks/ndu-teacher-joint-subtree-tightening-20261217-v3")
ORIGINAL = Path("/Users/qianqi/HeptaRuntimeTasks/ndu-teacher-coarse-partition-20261217-v2/run_01/calculation")
PREVIOUS_TTT = Path("/Users/qianqi/HeptaRuntimeTasks/ndu-teacher-ttt-tightening-20261217-v1/run_01/calculation/result.json")
PREVIOUS_ONE = Path("/Users/qianqi/HeptaRuntimeTasks/ndu-teacher-one-d-tightening-20261217-v1/run_01/calculation/result.json")
PINS = {
    "strict_intervals.py": {
        "bytes": 12547,
        "sha256": "c946e41089631e26c7ed7943d651fcfd336ac129ace8822ca930b4b6da709f0d",
        "git_blob": "44ce191bc6aa9abd3ad7816218f32cae67a0b1bc"
    },
    "partition_rows.py": {
        "bytes": 10980,
        "sha256": "165c1509b25bb4fe740cb3920f6c5fa82e609f5e2f2cafe55cb6e28a32a67897",
        "git_blob": "c3e5c74bf0b0dd675aad08f984d28cd745a5e6c8"
    },
    "bounded_policy_partition_plan.py": {
        "bytes": 8661,
        "sha256": "dad3f7f8e47b6fc068f70cf7c557aa8bc9177f02cfe4ee4c556c7b6b5adfacc1",
        "git_blob": "97cc35cb31aebf7f5c068f4cbd712c2a7218cd9d"
    },
    "evaluate_bounded_partition.py": {
        "bytes": 14172,
        "sha256": "591b0fd0fe931ac3bbd424297ce1fee4dea8d814a8f67bf90f76a52ccc392e16",
        "git_blob": "6d45baf28faa556c60bdc0cc00a6ddf8f29735ad"
    },
    "tighten_ttt_pairs.py": {
        "bytes": 17912,
        "sha256": "86840a5c253d7f4c633e4f86d8545e440cc503ef94e53a0e571c1e46de274e0b",
        "git_blob": "778abd4867393c4bffbf3934952fd71d4acfe523"
    },
    "tighten_one_dimensional.py": {
        "bytes": 19951,
        "sha256": "0c63c9171e72e43fedc37099ece7c2a710b45c642b2b489071caa142a9f415fc",
        "git_blob": "bc7f19c30515e258c3d303e44c212796d2f3d3d5"
    },
    "joint_subtree_rows.py": {
        "bytes": 12142,
        "sha256": "89d4f0a75deaeb7e01e8ac18b833d1772b448057421b733ec5e826994b8e5915",
        "git_blob": "4eb7b4df4187450ee33bcc2cba5e43205ceb1975"
    },
    "tighten_joint_subtree.py": {
        "bytes": 18404,
        "sha256": "2e077db0454ca38ac7797cd633c70984be56ac6a5738c9a8dfbaa10516d4007d",
        "git_blob": "7559396ed889d9b1fdbad3c9067ee1c0116f1084"
    },
    "INPUTS_JOINT_SUBTREE.json": {
        "bytes": 4357,
        "sha256": "231d5cde98c9807eb1385f839534bf48ffc299a1db7ed2d7fe91241bd1a2e4ef",
        "git_blob": "e4bc4bff71080471953ccda467009932ab7c0b1d"
    },
    "JOINT_COUNT_GAP_SUBTREE_TIGHTENING_ZH.md": {
        "bytes": 12198,
        "sha256": "2fc6c6cb8f217e1fd77b791bc69a7dc68aef8db28b20f0cc1a850a50dcccbc94",
        "git_blob": "61bcefed077c3d487dd91ee072ae5c8d76c3bb7d"
    },
    "joint_prompt_codec.py": {
        "bytes": 4956,
        "sha256": "06dbdfd253f22b223683fe0ac568e6e95988bf4d2f61a4166389b11fda6677e2",
        "git_blob": "f29c2e430e176cd4f4e569cd19a935cfb34b2fd0"
    }
}
ORDER = ("strict_intervals", "bounded_policy_partition_plan", "partition_rows", "tighten_ttt_pairs",
         "tighten_one_dimensional", "joint_subtree_rows", "joint_prompt_codec", "tighten_joint_subtree")
WALL, CLEANUP = 60.0, 2.0
RSS_LIMIT, OUTPUT_LIMIT = 256 * 1024**2, 2 * 1024**2
JSON_LIMIT, LOG_LIMIT, INPUT_LIMIT = 64 * 1024, 64 * 1024, 512 * 1024
INPUT_BYTES = 5237853
RUN = TASK / "run_01"


def need(ok, message):
    if not ok:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def read(path, limit=JSON_LIMIT):
    need(path == path.resolve(strict=True) and not path.is_symlink(), "canonical input")
    meta = path.stat()
    need(stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1 and meta.st_size <= limit,
         "bounded ordinary input")
    raw = path.read_bytes()
    need(len(raw) == meta.st_size, "input changed size")
    return raw


def write(path, raw, limit=JSON_LIMIT):
    need(type(raw) is bytes and len(raw) <= limit, "write byte cap")
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def publish(path, value, failure=False):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if failure:
        need(value["passed"] is False, "failure-only replacement")
        temporary = path.with_name(path.name + ".failure.tmp")
        write(temporary, raw)
        os.replace(str(temporary), str(path))
    else:
        write(path, raw)
    fd = os.open(str(path.parent), os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def source_bytes(source, args):
    own = read(Path(__file__).absolute())
    need(identity(own)["sha256"] == args.runner_sha256, "external runner SHA")
    manifest_raw = read(TASK / "incoming" / "manifest.json")
    need(identity(manifest_raw)["sha256"] == args.manifest_sha256, "external manifest SHA")
    manifest = json.loads(manifest_raw)
    expected = dict(PINS, **{"bounded_runner.py": identity(own)})
    need(manifest["task_root"] == str(TASK) and manifest["source_files"] == expected,
         "fixed source manifest closure")
    need({p.name for p in source.iterdir()} == set(expected), "exact source namespace")
    values = {name: read(source / name) for name in expected}
    need({name: identity(raw) for name, raw in values.items()} == expected, "source byte identities")
    return values, identity(manifest_raw)


def input_bytes(directory, index):
    paths = {"ttt_result.json": PREVIOUS_TTT, "one_dimensional_result.json": PREVIOUS_ONE}
    names = ["result.json"] + list(paths) + ["prompt_%02d.json" % i for i in range(16)]
    need(set(index["files"]) == set(names), "exact original19 inputs including completed TTT and 1D")
    need(directory == directory.resolve(strict=True), "canonical input directory")
    if directory == RUN / "input_snapshot":
        need({p.name for p in directory.iterdir()} == set(names), "exact input snapshot")
    values = {name: read(paths[name] if directory == ORIGINAL and name in paths
                         else directory / name, INPUT_LIMIT) for name in names}
    need({name: identity(raw) for name, raw in values.items()} == index["files"]
         and sum(map(len, values.values())) == INPUT_BYTES, "immutable original input identities")
    return values

def outputs(include_hashes):
    excluded = RUN / "input_snapshot"
    total, records = 0, {}
    for path in sorted(TASK.rglob("*")):
        if path == excluded or excluded in path.parents:
            continue
        need(not path.is_symlink(), "output symlink")
        if path.is_dir():
            continue
        meta = path.stat()
        need(stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1, "ordinary retained output")
        total += meta.st_size
        need(total <= OUTPUT_LIMIT, "whole new-task two-MiB output cap")
        if include_hashes:
            records[path.relative_to(TASK).as_posix()] = identity(read(path))
    return total, records


def alive(group):
    try:
        os.killpg(group, 0)
        return True
    except ProcessLookupError:
        return False


def observe(child):
    pid, status, usage = os.wait4(child.pid, os.WNOHANG)
    if not pid:
        return None
    child.returncode = os.waitstatus_to_exitcode(status)
    return usage


def limits():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (30, 31))
    current = os.getpriority(os.PRIO_PROCESS, 0)
    need(current <= 15, "fixed nice 15")
    os.nice(15 - current)


def validate(result, calculation, originals, codec):
    from decimal import Decimal
    from fractions import Fraction

    def interval(value):
        need(type(value) is list and len(value) == 2
             and all(type(s) is str and len(s) <= 512 and Decimal(s).is_finite() for s in value),
             "finite interval words")
        pair = tuple(Fraction(s) for s in value)
        need(pair[0] <= pair[1], "ordered interval")
        return pair

    def nested(old, new):
        a, b = interval(old)
        c, d = interval(new)
        need(a <= c <= d <= b, "same-quantity nesting")

    def sha(value):
        need(type(value) is str and len(value) == 64
             and all(c in "0123456789abcdef" for c in value), "SHA256 word")

    def tree(audit, leaves, nodes, words):
        need(audit["leaves"] == leaves and audit["nodes"] == nodes, "fixed tree shape")
        sha(audit["constraint_sha256"])
        need(audit["order"] == "preorder nodes and preorder leaves; L/U use prepared exact bounds",
             "exact prepared-node order")
        root = audit["root_mass_word_indices"]
        need(type(root) is list and len(root) == 2
             and all(type(i) is int and 0 <= i < len(words) for i in root), "root words")
        need(0 <= words[root[0]] <= words[root[1]] <= 1, "root probability domain")
        costs = []
        for label in ("lower", "upper"):
            certificate = audit[label]
            sha(certificate["complete_allocation_sha256"])
            index = certificate["objective_word_index"]
            need(type(index) is int and 0 <= index < len(words), "exact objective word")
            costs.append(words[index])
            for field, length in (("leaf_mass", leaves), ("internal_mass", nodes - leaves)):
                code = certificate[field]["bounds"]
                pairs = certificate[field]["interior_word_indices"]
                need(type(code) is str and len(code) == length and set(code) <= set("LUI")
                     and type(pairs) is list, "complete mass encoding")
                expected = [i for i, c in enumerate(code) if c == "I"]
                need(all(type(p) is list and len(p) == 2
                         and all(type(x) is int for x in p) for p in pairs)
                     and [p[0] for p in pairs] == expected, "all and only interior masses")
                need(all(0 <= p[1] < len(words) and 0 <= words[p[1]] <= 1 for p in pairs),
                     "explicit interior probability")
            root_code = certificate["internal_mass"]["bounds"][0]
            need(root_code == ("L" if label == "lower" or words[root[0]] == words[root[1]] else "U"),
                 "exact extremal root mass")
        need(0 <= costs[0] <= costs[1], "exact LP objective order")

    need(result["schema"] == "hepta.bounded_teacher.joint_subtree_tightening.v1"
         and result["arithmetic_complete"] is True, "complete joint result")
    for key in ("accepted", "statistical_acceptance", "original_training_trial_modified",
                "candidate_changed", "F64_sampler_error_verified"):
        need(result[key] is False, "scope: " + key)
    need(result["ideal_real_constants_only"] is True and result["grid"] == "original_heldout16_only"
         and result["input_index_sha256"] == PINS["INPUTS_JOINT_SUBTREE.json"]["sha256"],
         "fixed ideal scope/index")
    expected_work = {"completed_prompts": 16, "LP_calls": 448, "exact_extrema": 896,
        "tree_leaves": 22176, "tree_nodes": 27216, "cached_CDF_entries_read": 12208,
        "count_gap_cells_recomposed": 9216, "cached_image_exp_evaluations": 1088,
        "new_CDF_calls": 0, "new_physical_rows": 0, "mesh_refinements": 0, "actor_calls": 0,
        "RNG_calls": 0, "TTT_full_gate_rerun": False, "exp_re_evaluated": True}
    need(result["work"] == expected_work, "fixed joint work")
    histories = [json.loads(originals[name]) for name in
                 ("result.json", "ttt_result.json", "one_dimensional_result.json")]
    old, ttt, previous = histories
    need(result["historical_result_identities"] == {name: identity(originals[name]) for name in
         ("result.json", "ttt_result.json", "one_dimensional_result.json")}, "three actual identities")
    for history in histories:
        for key in ("retained_mixture", "full_pi_infinity_mixture", "finite_lambda_500_mixture"):
            nested(history[key], result[key])
        for key in ("domain_partition_upper_added_once", "finite_lambda_log_ratio_upper", "eta", "normalization"):
            need(result[key] == history[key], "unchanged target/tail/lambda")
    step = Fraction(1200, 10**12) + Fraction(3, 5 * 2**50)
    gap = Fraction(1200, 10**12) + Fraction(2, 5 * 2**50)
    need(result["conditional_step_tail"] == str(step) and result["conditional_gap_tail"] == str(gap)
         and 9 * step == Fraction(result["domain_partition_upper_added_once"]), "conditional tail contract")
    finite = interval(result["finite_lambda_500_mixture"])
    verdict = ("strict_ideal_gain" if finite[1] < 1 else
               "strict_ideal_loss_for_this_candidate" if finite[0] > 1 else "inconclusive")
    need(result["verdict"] == verdict and len(result["prompt_summaries"]) == 16, "verdict/complete16")
    for i, summary in enumerate(result["prompt_summaries"]):
        name = "prompt_%02d.json" % i
        row, original = codec.unpack(read(calculation / name)), json.loads(originals[name])
        one_summary, ttt_summary = previous["prompt_summaries"][i], ttt["prompt_summaries"][i]
        need(row["index"] == summary["index"] == i
             and row["prompt"] == summary["prompt"] == original["prompt"]
             and row["target"] == summary["target"] == original["target"]
             and row["original_identity"] == identity(originals[name])
             and row["LP_calls"] == 28 and row["new_CDF_calls"] == 0 and row["new_mesh"] is False,
             "fixed original-derived prompt")
        need(row["zero_dimension_unchanged"] == original["components_by_dimension"]["0"]
             and row["old_one_dimensional"] == one_summary["new_one_dimensional"]
             and row["old_TTT"] == one_summary["reused_TTT"] == ttt_summary["new_TTT"]
             and row["previous_retained"] == one_summary["new_retained"]
             and row["new_retained"] == summary["new_retained"]
             and row["previous_joint"] == summary["previous_joint"]
             and row["new_joint"] == summary["new_joint"]
             and row["conditional_step_tail"] == str(step) and row["conditional_gap_tail"] == str(gap),
             "historical prompt binding")
        a, b = interval(row["old_one_dimensional"])
        c, d = interval(row["old_TTT"])
        need(interval(row["previous_joint"])[0] <= a + c and interval(row["previous_joint"])[1] >= b + d,
             "historical joint contains exact endpoint sum")
        nested(row["previous_joint"], row["new_joint"])
        nested(row["proposed_joint"], row["new_joint"])
        for prior in (original["retained_partition"], one_summary["new_retained"], ttt_summary["new_retained"]):
            nested(prior, row["new_retained"])

        words = row["exact_words"]
        need(type(words) is list and len(set(words)) == len(words)
             and all(type(s) is str and 0 < len(s) <= 768 and set(s) <= set("0123456789.")
                     and Decimal(s).is_finite() for s in words), "exact finite-decimal dictionary")
        exact = [Fraction(s) for s in words]
        need(all(x >= 0 for x in exact)
             and sum(map(len, words)) == row["exact_word_bytes"] <= 32 * 1024
             and row["exact_encoding"] == "finite decimal strings; all indices local to this prompt",
             "bounded unrounded exact words")
        sha(row["coefficient_ledger_sha256"])
        groups = row["coefficient_groups"]
        need([g["operator"] for g in groups] == [[0, 15], [0, 29], [1, 15], [1, 29]],
             "four unchanged shared operators")
        indices = [j for group in groups for j in group["atom_indices"]]
        need(len(indices) == len(set(indices)) == 64
             and all(type(j) is int and 0 <= j < 129 for j in indices), "64 original atoms")
        for group in groups:
            need(set(group["coefficients"]) == {"zero", "plus_target", "plus_wrong"},
                 "fixed terminal roles")
            need(all(interval(v)[0] >= 0 for v in group["coefficients"].values()),
                 "nonnegative common coefficients")
        need(len(row["cached_rows"]) == 10 and len(row["terminal_rows"]) == 9
             and len(row["joint_children"]) == 18, "complete conditional trees")
        for j, terminal in enumerate(row["terminal_rows"]):
            need(terminal["input_bin"] == j, "terminal input-bin identity")
            tree(terminal["tree"], 8, 10, exact)
            nested(terminal["old_separate"], terminal["intersection"])
        for j, child in enumerate(row["joint_children"]):
            need(child["first_flag"] == j // 9 and child["input_bin"] == j % 9,
                 "joint flag/bin identity")
            tree(child["tree"], 80 if j % 9 < 8 else 8, 98 if j % 9 < 8 else 10, exact)
            nested(child["old_separate"], child["intersection"])
        tree(row["outer_tree"], 18, 23, exact)
        need(0 <= interval(row["outer_retained_mass"])[0]
             <= interval(row["outer_retained_mass"])[1] <= 1, "outer probability mass")
        physical = original["gap_rows"] + [original["initial_row"]]
        for j, (audit, prior_row) in enumerate(zip(row["cached_rows"], physical)):
            need(audit["gap"] == prior_row["gap"]
                 and audit["full_cached_recomposition"] is (j < 8), "cached physical row identity")
            for key in ("count_mass", "plus_mass"):
                a, b = interval(audit[key])
                need(0 <= a <= b <= 1, "unweighted physical mass")
            if j < 8:
                need(audit["count_gap_cells"] == 72 and audit["outside_bound_each"] == str(gap)
                     and audit["sum_outside_bound_not_enforced"] == str(gap),
                     "per-count outside cap, not an imposed shared cap")
                sha(audit["recomposed_constraint_sha256"])
    return {"prompts": 16, "LP_calls": 448, "exact_extrema": 896, "new_CDF_calls": 0,
            "complete_primal_encodings": 896, "independent_LP_replayed": False,
            "lossless_prompt_encoding": codec.SCHEMA,
            "verdict": result["verdict"], "accepted": False}

def child_main(args):
    remaining = float(args.remaining_seconds)
    need(math.isfinite(remaining) and 0 < remaining <= WALL, "finite remaining duration")
    deadline, source, out = START + remaining, RUN / "source_snapshot", RUN / "calculation"
    out.mkdir(mode=0o700)
    record = {"passed": False, "compiled_modules": [], "completed_prompts": [],
              "CDF_calls_attempted": 0, "inherited_remaining_seconds": remaining,
              "local_start_monotonic": START, "local_deadline_monotonic": deadline,
              "clock_scope": "child_local_rebase_parent_whole_phase_authority",
              "cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
              "core": list(resource.getrlimit(resource.RLIMIT_CORE)),
              "nice": os.getpriority(os.PRIO_PROCESS, 0)}
    publish(out / "started.json", record)
    payload = 0
    try:
        need(record["cpu"] == [30, 31] and record["core"] == [0, 0]
             and record["nice"] == 15, "child observed limits")
        sources, manifest = source_bytes(source, args)
        record["source_before"] = {name: identity(raw) for name, raw in sources.items()}
        record["manifest_identity"] = manifest
        index_raw = sources["INPUTS_JOINT_SUBTREE.json"]
        index = json.loads(index_raw)
        originals = input_bytes(RUN / "input_snapshot", index)
        record["input_before"] = index["files"]
        modules = {}

        def forbidden_cdf(*unused_args, **unused_kwargs):
            record["CDF_calls_attempted"] += 1
            raise RuntimeError("new CDF request forbidden")

        for name in ORDER:
            need(time.monotonic() < deadline and name not in sys.modules, "bounded fresh module")
            module = types.ModuleType(name)
            module.__file__ = str(source / (name + ".py"))
            sys.modules[name] = module
            exec(compile(sources[name + ".py"], module.__file__, "exec"), module.__dict__)
            modules[name] = module
            record["compiled_modules"].append(name)
            if name == "strict_intervals":
                module.normal_cdf_details = forbidden_cdf
                if hasattr(module, "normal_cdf"):
                    module.normal_cdf = forbidden_cdf

        def emit(i, raw):
            nonlocal payload
            need(i == len(record["completed_prompts"]) and i < 16
                 and type(raw) is bytes and len(raw) <= JSON_LIMIT, "ordered bounded output")
            need(payload + len(raw) + 2 * JSON_LIMIT <= 1024**2, "child one-MiB payload")
            need(time.monotonic() < deadline, "deadline before prompt write")
            write(out / ("prompt_%02d.json" % i), raw)
            payload += len(raw)
            record["completed_prompts"].append({"index": i, **identity(raw),
                "logical_bytes": json.loads(raw)["logical_bytes"]})
            need(time.monotonic() <= deadline, "deadline after prompt write")

        result = modules["tighten_joint_subtree"].tighten_original(
            originals["result.json"], tuple(originals["prompt_%02d.json" % i] for i in range(16)),
            originals["ttt_result.json"], originals["one_dimensional_result.json"],
            index_raw, PINS["INPUTS_JOINT_SUBTREE.json"]["sha256"], emit, deadline)
        need(record["CDF_calls_attempted"] == 0, "zero CDF attempts")
        record["coverage"] = validate(result, out, originals, modules["joint_prompt_codec"])
        raw = modules["tighten_ttt_pairs"].encoded(result)
        write(out / "result.json", raw)
        record["result_identity"] = identity(raw)
        record["passed"] = True
    except BaseException as error:
        record["error"] = type(error).__name__ + ": " + str(error)
        record["traceback"] = traceback.format_exc()
    try:
        sources_after, manifest_after = source_bytes(source, args)
        record["source_after"] = {name: identity(raw) for name, raw in sources_after.items()}
        need(record["source_after"] == record["source_before"]
             and manifest_after == record["manifest_identity"], "child sources changed")
        input_bytes(RUN / "input_snapshot", json.loads(sources_after["INPUTS_JOINT_SUBTREE.json"]))
        record["input_after"] = record["input_before"]
    except BaseException as error:
        record["passed"], record["identity_error"] = False, type(error).__name__ + ": " + str(error)
    if time.monotonic() > deadline:
        record["passed"], record["late_publication"] = False, True
    publish(out / "child_receipt.json", record)
    if record["passed"] and time.monotonic() > deadline:
        record["passed"], record["late_publication"] = False, True
        publish(out / "child_receipt.json", record, failure=True)
    return 0 if record["passed"] else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--runner-sha256", required=True)
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--remaining-seconds")
    args = parser.parse_args()
    need(sys.platform == "darwin" and sys.version_info[:3] == (3, 9, 6)
         and sys.flags.isolated == 1 and sys.flags.optimize == 0, "fixed Mac interpreter")
    if args.child:
        return child_main(args)
    need(TASK == TASK.resolve(strict=True), "canonical task")
    RUN.mkdir(mode=0o700)
    record = {"passed": False, "child_launches": 0, "child_reaped": False, "group_absent": False,
              "wall_limit_seconds": WALL, "cleanup_limit_seconds": CLEANUP,
              "rss_observed_limit_bytes": RSS_LIMIT, "hard_AS_or_cgroup_limit": False,
              "affinity_enforced": False, "serial_stdlib_child": True,
              "new_output_limit_bytes": OUTPUT_LIMIT, "original_input_bytes_separately_retained": INPUT_BYTES,
              "automatic_retry": False, "clock_scope": "parent_local_whole_phase_authority",
              "parent_start_monotonic": START, "parent_deadline_monotonic": START + WALL}
    child, usage, logs = None, None, []
    deadline, source = START + WALL, TASK / "staged"
    try:
        sources, manifest = source_bytes(source, args)
        record["source_before"] = {name: identity(raw) for name, raw in sources.items()}
        record["manifest_identity"] = manifest
        index = json.loads(sources["INPUTS_JOINT_SUBTREE.json"])
        originals = input_bytes(ORIGINAL, index)
        record["input_before"] = index["files"]
        for directory, values, cap in ((RUN / "source_snapshot", sources, JSON_LIMIT),
                                        (RUN / "input_snapshot", originals, INPUT_LIMIT)):
            directory.mkdir(mode=0o700)
            for name, raw in values.items():
                need(time.monotonic() < deadline, "deadline during immutable snapshots")
                write(directory / name, raw, cap)
        need(outputs(False)[0] <= OUTPUT_LIMIT - 1024**2 - 7 * JSON_LIMIT,
             "reserve fixed child payload and final metadata")
        need(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss <= RSS_LIMIT, "pre-child parent RSS")
        for name in ("stdout.txt", "stderr.txt"):
            fd = os.open(str(RUN / name), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            logs.append(os.fdopen(fd, "wb", buffering=0))
        remaining = deadline - time.monotonic()
        need(math.isfinite(remaining) and 0 < remaining <= WALL, "remaining parent duration")
        record["child_remaining_seconds_sent"] = remaining
        command = ["/usr/bin/python3", "-I", "-B", str(RUN / "source_snapshot" / "bounded_runner.py"),
                   "--manifest-sha256", args.manifest_sha256, "--runner-sha256", args.runner_sha256,
                   "--child", "--remaining-seconds", str(remaining)]
        env = os.environ.copy()
        for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                    "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
            env[key] = "1"
        child = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=logs[0], stderr=logs[1],
                                 start_new_session=True, close_fds=True, preexec_fn=limits, env=env)
        record["child_launches"], record["child_pid"] = 1, child.pid
        while usage is None:
            usage = observe(child)
            if usage is not None:
                record["child_reaped"] = True
                break
            need(time.monotonic() < deadline, "parent whole-phase deadline")
            need(all(os.fstat(f.fileno()).st_size <= LOG_LIMIT for f in logs), "live log cap")
            time.sleep(min(0.02, max(0.0, deadline - time.monotonic())))
        need(time.monotonic() <= deadline and child.returncode == 0, "bounded child success")
        need(not alive(child.pid), "group must disappear after leader")
        record["group_absent"] = True
        need(all(os.fstat(f.fileno()).st_size <= LOG_LIMIT for f in logs), "final log cap")
        child_record = json.loads(read(RUN / "calculation" / "child_receipt.json"))
        need(child_record["passed"] is True and child_record["compiled_modules"] == list(ORDER)
             and child_record["CDF_calls_attempted"] == 0
             and child_record["source_before"] == child_record["source_after"] == record["source_before"]
             and child_record["input_before"] == child_record["input_after"] == record["input_before"]
             and len(child_record["completed_prompts"]) == 16, "child identity and completion")
        need(child_record["cpu"] == [30, 31] and child_record["core"] == [0, 0]
             and child_record["nice"] == 15 and child_record["inherited_remaining_seconds"] == remaining
             and child_record["local_deadline_monotonic"] == child_record["local_start_monotonic"] + remaining
             and child_record["clock_scope"] == "child_local_rebase_parent_whole_phase_authority",
             "observed resources and process-local clock")
        result_raw = read(RUN / "calculation" / "result.json")
        need(identity(result_raw) == child_record["result_identity"], "child result identity")
        for i, item in enumerate(child_record["completed_prompts"]):
            need(item["index"] == i and {key: item[key] for key in ("bytes", "sha256", "git_blob")}
                 == identity(read(RUN / "calculation" / ("prompt_%02d.json" % i))), "prompt output identity")
        result = json.loads(result_raw)
        codec = types.ModuleType("joint_prompt_codec_parent")
        exec(compile(sources["joint_prompt_codec.py"], str(source / "joint_prompt_codec.py"), "exec"), codec.__dict__)
        record["coverage"] = validate(result, RUN / "calculation", originals, codec)
        record["finite_lambda_500_mixture"] = result["finite_lambda_500_mixture"]
        record["passed"] = True
    except BaseException as error:
        record["error"] = type(error).__name__ + ": " + str(error)
        record["traceback"] = traceback.format_exc()
    finally:
        if child is not None:
            cleanup_start = time.monotonic()
            cleanup_deadline = cleanup_start + CLEANUP
            try:
                if alive(child.pid):
                    record["passed"], record["cleanup_signal"] = False, "SIGKILL"
                    os.killpg(child.pid, signal.SIGKILL)
                while time.monotonic() <= cleanup_deadline:
                    if usage is None:
                        usage = observe(child)
                        record["child_reaped"] = usage is not None
                    if record["child_reaped"] and not alive(child.pid):
                        record["group_absent"] = True
                        break
                    time.sleep(min(0.02, max(0.0, cleanup_deadline - time.monotonic())))
                need(record["child_reaped"] and record["group_absent"]
                     and time.monotonic() <= cleanup_deadline, "group cleanup not verified")
            except BaseException as error:
                record["passed"], record["cleanup_error"] = False, type(error).__name__ + ": " + str(error)
            record["cleanup_elapsed_seconds"] = time.monotonic() - cleanup_start
            record["returncode"] = child.returncode
        for stream in logs:
            try:
                need(os.fstat(stream.fileno()).st_size <= LOG_LIMIT, "final log cap")
                os.fsync(stream.fileno())
            except BaseException as error:
                record["passed"], record["log_error"] = False, type(error).__name__ + ": " + str(error)
            finally:
                stream.close()
        if usage is not None:
            record["child_usage"] = {"user_seconds": usage.ru_utime, "system_seconds": usage.ru_stime,
                                    "peak_rss_bytes": usage.ru_maxrss, "rss_units": "Darwin bytes"}
        try:
            sources_after, manifest_after = source_bytes(source, args)
            record["source_after"] = {name: identity(raw) for name, raw in sources_after.items()}
            need(record["source_before"] == record["source_after"]
                 and record["manifest_identity"] == manifest_after, "original sources changed")
            snapshots, snapshot_manifest = source_bytes(RUN / "source_snapshot", args)
            need(snapshots == sources_after and snapshot_manifest == manifest_after, "snapshot sources changed")
            index_after = json.loads(sources_after["INPUTS_JOINT_SUBTREE.json"])
            input_bytes(ORIGINAL, index_after)
            input_bytes(RUN / "input_snapshot", index_after)
            record["input_after"] = index_after["files"]
        except BaseException as error:
            record["passed"], record["identity_error"] = False, type(error).__name__ + ": " + str(error)
        try:
            need(child is None or record["group_absent"], "no inventory of an unquiet owned group")
            total, files = outputs(True)
            need(total + 2 * JSON_LIMIT <= OUTPUT_LIMIT, "reserve final inventory and receipt")
            publish(RUN / "artifact_manifest.json", {"files": files, "new_output_bytes_before_final_metadata": total,
                    "input_snapshot_bytes_excluded": INPUT_BYTES, "input_identity_index": record.get("input_before"),
                    "actual_input_files_are_retained": True, "source_and_staging_included": True})
        except BaseException as error:
            record["passed"], record["inventory_error"] = False, type(error).__name__ + ": " + str(error)
        parent = resource.getrusage(resource.RUSAGE_SELF)
        record["parent_peak_rss_bytes_before_receipt"] = parent.ru_maxrss
        record["parent_cpu_seconds_before_receipt"] = parent.ru_utime + parent.ru_stime
        record["sum_of_observed_parent_child_RSS_peaks"] = parent.ru_maxrss + (usage.ru_maxrss if usage else 0)
        if record["sum_of_observed_parent_child_RSS_peaks"] > RSS_LIMIT or time.monotonic() > deadline:
            record["passed"], record["late_or_RSS_failure"] = False, True
        record["elapsed_before_receipt_seconds"] = time.monotonic() - START
        publish(RUN / "receipt.json", record)
    try:
        total, _ = outputs(False)
        need(time.monotonic() <= deadline and resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
             + (usage.ru_maxrss if usage else 0) <= RSS_LIMIT, "final publication deadline or RSS")
    except BaseException as error:
        record["passed"], record["final_publication_error"] = False, type(error).__name__ + ": " + str(error)
        publish(RUN / "receipt.json", record, failure=True)
        total = None
    print(json.dumps({"passed": record["passed"], "elapsed_seconds": time.monotonic() - START,
                      "coverage": record.get("coverage"), "new_output_bytes": total,
                      "finite_lambda_500_mixture": record.get("finite_lambda_500_mixture"),
                      "receipt": str(RUN / "receipt.json")}), flush=True)
    if record["passed"] and (time.monotonic() > deadline or resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
                            + (usage.ru_maxrss if usage else 0) > RSS_LIMIT):
        record["passed"], record["late_or_RSS_after_stdout"] = False, True
        publish(RUN / "receipt.json", record, failure=True)
    return 0 if record["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
