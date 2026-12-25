"""A single saved-data analysis process. No native calls, subprocesses or sampling."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
SOURCES = ("analyze.py", "input_gate.py", "saved_records.py", "exact_margin.py", "PROTOCOL_ZH.md",
           "INPUT_BINDINGS.json", "RUNTIME_BINDINGS.json", "THEORY_ZH.md")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(path):
    require(path.is_file() and not path.is_symlink(), "Regular immutable file: " + str(path))
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def read(path):
    return json.loads(path.read_bytes())


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return identity(path)


def source_guard(args):
    require(Path(__file__).name == "analyze.py" and not Path(__file__).is_symlink()
            and set(p.name for p in HERE.iterdir()) == set(SOURCES) | {"SOURCE_FREEZE.json"},
            "Exact source directory; no additional modules, cache or links")
    frozen_id = identity(HERE / "SOURCE_FREEZE.json")
    require(frozen_id["sha256"] == args.freeze_sha256, "Externally supplied source-freeze identity")
    frozen = read(HERE / "SOURCE_FREEZE.json")
    observed = {name: identity(HERE / name) for name in SOURCES}
    require(frozen["schema"] == "hepta.ordered-f64-margin.freeze.v1"
            and frozen["sources"] == observed, "Every own scientific source before helper import")
    runtime = read(HERE / "RUNTIME_BINDINGS.json")
    require(runtime["schema"] == "hepta.ordered-f64-margin.runtime.v1"
            and sys.flags.isolated == sys.flags.no_site == sys.flags.ignore_environment == sys.flags.no_user_site == 1
            and sys.flags.optimize == 0 and sys.dont_write_bytecode is True
            and sys.implementation.name == runtime["python"]["implementation"]
            and sys.implementation.cache_tag == runtime["python"]["cache_tag"]
            and sys.version == runtime["python"]["version"], "Fixed CPython and actual -I -S -B flags")
    python = Path(sys.executable).resolve()
    require(str(python) == runtime["python"]["resolved"]
            and identity(python) == {k: runtime["python"][k] for k in ("bytes", "sha256")}, "Fixed executable bytes")
    prefix = args.cache_prefix
    require(prefix.is_absolute() and not prefix.exists() and not prefix.is_symlink()
            and sys.pycache_prefix == str(prefix), "Fresh nonexistent -X pycache_prefix; never reused")
    stdlib = Path(runtime["stdlib_root"])
    stdids = {name: identity(stdlib / name) for name in runtime["stdlib_files"]}
    require(len(stdids) == 67 and stdids == runtime["stdlib_files"], "Declared 67 stdlib files, not whole OS closure")
    receipt_id = identity(args.publication_receipt)
    require(receipt_id["sha256"] == args.publication_receipt_sha256, "External real publication receipt hash")
    receipt = read(args.publication_receipt)
    require(len(args.publication) == 40 and all(c in "0123456789abcdef" for c in args.publication)
            and receipt["schema"] == "hepta.ordered-f64-margin.publication.v1"
            and receipt["publication"] == receipt["actual_remote_head"] == args.publication
            and receipt["actual_ls_remote_exit_code"] == 0
            and receipt["source_freeze_sha256"] == args.freeze_sha256, "Actual publication and remote-head observation")
    expected = dict(observed, **{"SOURCE_FREEZE.json": frozen_id})
    checks = receipt["readback_checks"]
    require(len(checks) == len(expected) and len({r["name"] for r in checks}) == len(expected), "One exact readback per file")
    require({r["name"]: {k: r[k] for k in ("bytes", "sha256")} for r in checks} == expected
            and all(r["content_equal"] is True and r["git_blob_equal"] is True for r in checks),
            "All source content and Git blob byte readbacks")
    require("numpy" not in sys.modules and "torch" not in sys.modules and "ctypes" not in sys.modules,
            "No array/model/native loader imported")
    return dict(sources=expected, python=identity(python), stdlib_files=stdids,
                publication_receipt=receipt_id, cache_prefix_absent=True)


def arguments():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("raw", "execution", "output", "cache-prefix", "publication-receipt"):
        p.add_argument("--" + name, type=Path, required=True)
    for name in ("freeze-sha256", "publication", "publication-receipt-sha256"):
        p.add_argument("--" + name, required=True)
    args = p.parse_args()
    for name in ("raw", "execution", "output", "cache_prefix", "publication_receipt"):
        path = getattr(args, name)
        require(path.is_absolute() and not path.is_symlink(), "Explicit absolute nonsymlink path")
        setattr(args, name, path.resolve())
    roots = [HERE, args.raw, args.execution, args.cache_prefix, args.publication_receipt]
    require(not args.output.exists() and args.output.parent.is_dir()
            and all(not args.output.is_relative_to(r) and not r.is_relative_to(args.output) for r in roots),
            "Fresh output disjoint from source, all evidence, receipt and cache")
    require(not args.cache_prefix.exists() and args.cache_prefix.parent.is_dir()
            and all(not args.cache_prefix.is_relative_to(r) and not r.is_relative_to(args.cache_prefix)
                    for r in [HERE, args.raw, args.execution, args.publication_receipt]), "Independent fresh cache prefix")
    return args


def summarize(rows, wire):
    counts = dict(cases=len(rows), singleton_menus=sum(r["singleton_menu"] for r in rows),
        strict_margin_holds=sum(r["strict_margin_holds"] for r in rows),
        nontrivial_strict_margins=sum(r["strict_margin_holds"] and not r["singleton_menu"] for r in rows),
        inconclusive=sum(not r["strict_margin_holds"] for r in rows), exact_ties=sum(r["exact_tie"] for r in rows),
        native_matches_exact_unique=sum(r["native_matches_exact_unique"] for r in rows),
        native_logit_bits_different=sum(not r["native_logits_bitwise_equal_legacy"] for r in rows),
        pairwise_equalities=sum(m["equality"] for r in rows for m in r["margin_checks"]),
        mathematical_failures=sum(not r["mathematical_checks_passed"] for r in rows))
    for name in ("native_vs_saved_logit", "native_vs_saved_softmax", "saved_softmax_vs_saved_logit"):
        counts[name] = sum(r["action_differences"][name] for r in rows)
    counts["strict_margin_with_legacy_softmax_difference"] = sum(
        r["strict_margin_holds"] and r["action_differences"]["native_vs_saved_softmax"] for r in rows)
    if rows:
        counts["max_saved_case_ideal_softmax_tv_linear_upper"] = max(r["ideal_softmax_tv_linear_upper"] for r in rows)
        counts["max_saved_case_ideal_softmax_tv_envelope_upper"] = max(r["ideal_softmax_tv_envelope_upper"] for r in rows)
    return wire(counts)


def write_csv(path, rows, scientific):
    fields = ["name", "ordinal", "comparison_row", "seed", "group", "legal", "native_action", "exact_winners",
              "exact_tie", "singleton_menu", "strict_margin_holds", "margin_status", "mathematical_checks_passed",
              "native_logits_bitwise_equal_legacy",
              "native_vs_saved_logit", "native_vs_saved_softmax", "saved_softmax_vs_saved_logit",
              "max_column_bound", "max_column_bound_display_truncated", "exact_error_span",
              "ideal_softmax_tv_linear_upper", "ideal_softmax_tv_envelope_upper", "ideal_softmax_tv_maxnorm_upper"]
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for r in rows:
            item = {k: r[k] for k in fields if k in r}
            item.update(r["action_differences"])
            item["legal"], item["exact_winners"] = json.dumps(r["legal"]), json.dumps(r["exact_winners"])
            item["max_column_bound_display_truncated"] = scientific(r["max_column_bound"])
            writer.writerow(item)
        stream.flush()
        os.fsync(stream.fileno())


def main():
    args = arguments()
    started = time.monotonic_ns()
    args.output.mkdir()
    result = dict(schema="hepta.ordered-f64-margin.analysis.v1", passed=False, exit_code=1,
        publication=args.publication, source_freeze_sha256=args.freeze_sha256, automatic_retry=False,
        new_native_calls=0, new_actor_calls=0, new_model_calls=0, new_random_draws=0, optimizer_updates=0,
        completed_cases=0, pending=None, failures=[], external_actual_exit_receipt_required=True,
        statement="Only saved cases; margin never establishes the original rounded-softmax or an all-history bound")
    save(args.output / "START.json", result)
    gate, pins, rows, attempted, deadline = None, None, [], False, None
    try:
        result["source_before"] = source_guard(args)
        pins = read(HERE / "INPUT_BINDINGS.json")
        plan = pins["plan"]
        space = os.statvfs(args.output)
        require(space.f_bavail * space.f_frsize >= plan["minimum_output_free_bytes"], "Predeclared output-space allowance")
        deadline = started + plan["inner_deadline_seconds"] * 1_000_000_000

        def tick():
            require(time.monotonic_ns() <= deadline, "Predeclared inner deadline; external hard timeout is separate")

        # Only now can the exact, fully enumerated sibling source directory be imported.
        sys.path.insert(0, str(HERE))
        import input_gate as gate
        import saved_records
        import exact_margin
        for module in (gate, saved_records, exact_margin):
            require(Path(module.__file__).resolve() == HERE / (module.__name__ + ".py"), "Actual helper source origin")
        tick()
        attempted = True
        result["input_before"] = gate.verify(args.raw, args.execution, pins)
        cases, ledger = saved_records.load(args.raw, pins, tick)
        result["saved_ledger"] = ledger
        with (args.output / "CASES.jsonl").open("x", encoding="utf-8") as journal:
            for item in cases:
                tick()
                result["pending"] = dict(name=item["name"], ordinal=item["ordinal"], seed=item["seed"],
                    comparison_row=item["comparison_row"], features_hex=item["features"].hex(),
                    parameter_file=item["parameter_file"], parameter_identity=item["parameter_identity"],
                    native_output_hex=item["output"].hex())
                row = exact_margin.analyze_case(item)
                journal.write(json.dumps(exact_margin.wire(row), sort_keys=True, allow_nan=False) + "\n")
                journal.flush()
                os.fsync(journal.fileno())
                rows.append(row)
                result["completed_cases"] = len(rows)
                require(row["mathematical_checks_passed"], "Saved full counterexample row; a mathematical bound failed")
                result["pending"] = None
        require(len(rows) == plan["selected_cases"] == 60, "All selected cases preserved, including ties and inconclusive margins")
        summary = dict(all=summarize(rows, exact_margin.wire),
            by_seed={str(s): summarize([r for r in rows if r["seed"] == s], exact_margin.wire) for s in plan["seeds"]},
            by_group={g: summarize([r for r in rows if r["group"] == g], exact_margin.wire) for g in sorted({r["group"] for r in rows})},
            selection=plan["selection"], ideal_softmax_only=True, all_history_uniformity_established=False,
            original_floating_softmax_equivalence_established=False)
        save(args.output / "SUMMARY.json", summary)
        write_csv(args.output / "CASES.csv", rows, exact_margin.scientific)
        result["summary"] = summary
        tick()
        result["passed"], result["exit_code"] = True, 0
    except BaseException:
        result["failures"].append(dict(stage="analysis", traceback=traceback.format_exc()))
    finally:
        if attempted:
            try:
                result["input_after"] = gate.verify(args.raw, args.execution, pins)
                require(result["input_after"] == result.get("input_before"), "Every old input identity unchanged")
            except BaseException:
                result["failures"].append(dict(stage="input_after", traceback=traceback.format_exc()))
        try:
            result["source_after"] = source_guard(args)
            require(result["source_after"] == result.get("source_before"), "Own source, runtime and publication receipt unchanged")
        except BaseException:
            result["failures"].append(dict(stage="source_after", traceback=traceback.format_exc()))
        if deadline is not None and time.monotonic_ns() > deadline:
            result["failures"].append(dict(stage="final_deadline", error="The fixed 120 s main deadline was exceeded"))
        if result["failures"]:
            result["passed"], result["exit_code"] = False, 1
            save(args.output / "FIRST_FAILURE.json", dict(first=result["failures"][0], pending=result["pending"],
                                                         completed_cases=result["completed_cases"]))
    result["main_elapsed_ns"] = time.monotonic_ns() - started
    result["timing_scope"] = "main body; excludes process startup and top-level imports; not an inference benchmark"
    save(args.output / "RESULT.json", result)
    files = {p.relative_to(args.output).as_posix(): identity(p) for p in args.output.rglob("*") if p.is_file()}
    save(args.output / "MANIFEST.json", dict(schema="hepta.ordered-f64-margin.manifest.v1", excludes_self=True,
        output_complete=result["passed"], files=files))
    print(json.dumps(dict(passed=result["passed"], exit_code=result["exit_code"], completed_cases=result["completed_cases"])), flush=True)
    return result["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
