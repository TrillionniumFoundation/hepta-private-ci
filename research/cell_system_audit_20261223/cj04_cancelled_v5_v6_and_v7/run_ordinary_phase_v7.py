#!/usr/bin/env python3
"""One frozen ordinary command per durable job; all jobs share one budget."""
import os
from pathlib import Path
import re
import sys
import time
import traceback

from inherit_ordinary_prefix_v1 import inherit_neuron
from nextest_records_v3 import ANSI, run_tests
from ordinary_phase_budget_v7 import SharedDeadline, prior_stage
from run_ordinary_resume_v6 import FLAGS, TESTS
from validation_common_v3 import check, dump, guard, load_request, pin, read_json, require, save


def native_exclusion(folder, full):
    label = "full-three-crates"
    ignored = "shared_sequence_real_mem_native_qualification"
    observed = read_json(folder / (label + ".NEXTEST_OBSERVED.json"))
    raw = "\n".join((folder / (label + "." + suffix)).read_text(errors="replace")
                    for suffix in ("stdout", "stderr"))
    rows = []
    for line in ANSI.sub("", raw).splitlines():
        match = re.fullmatch(r"\s*SKIP\s+\[[^\]]*\]\s+(?:\([-─]+\)\s+)?(\S+)\s+(.+?)\s*", line)
        if match and match[2].split("::")[-1] == ignored:
            rows.append({"classname": match[1], "name": match[2], "raw_line": line})
    require(len(rows) == 1 and rows[0]["classname"] == "codex-hepta-agentd::sequence_shared" and
            rows[0]["name"] == "native::" + ignored, "native was not observed exactly once as skipped")
    require(not any(r["name"].split("::")[-1] == ignored for r in observed["rows"]),
            "native unexpectedly appears as an executed JUnit case")
    dump(folder / "NATIVE_ORDINARY_EXCLUSION.json", {
        "status": "CONFIRMED_SKIPPED", "row": rows[0], "run_id": full["run_id"],
        "junit": full["junit"], "source": "same retained raw full command; JUnit omits ignored",
        "additional_test_runs": 0})


def body(folder, phase, args, request, source, env, budget, go):
    guard(folder, "BEFORE", request, source, env)
    protocol = read_json(request["static_protocol"]["path"])
    check(request["static_protocol"]["path"], request["static_protocol"])
    require(protocol["ordinary_tests"]["total_test_items"] == 12 and
            all(TESTS[key][2] == protocol["ordinary_tests"][key] for key in TESTS),
            "frozen targeted roster differs")
    previous = prior_stage("ordinary-v7-" + phase, args, request, go, budget.session_pin)
    cli = request["cli_prerequisite"]
    env = {**env, "CARGO_BIN_EXE_codex": cli["path"], "HEPTA_COGNITIVE_TEST_CODEX_EXE": cli["path"]}
    dump(folder / "CLI_PREREQUISITE.json", {
        **cli, "qualification_scope": "original sealed 797 fixture CLI, not same-head 555b qualification"})
    prefix_crate, prefix_kind, prefix_names = TESTS["neuron"]
    prefix_argv = ["just", "test", "-p", prefix_crate, *prefix_kind, *FLAGS, "-E",
                   " | ".join("test(" + name + ")" for name in prefix_names)]
    targeted, full = {}, None
    try:
        prefix = inherit_neuron(folder, request, source, env, prefix_names, prefix_argv)
        targeted["neuron"] = prefix
        if previous is not None:
            prior = read_json(previous["result"]["path"])
            targeted = prior["targeted"]
            require(targeted["neuron"] == prefix, "inherited original prefix changed")
        if phase in ("worker", "agentd"):
            crate, kind, names = TESTS[phase]
            argv = ["just", "test", "-p", crate, *kind, *FLAGS, "-E",
                    " | ".join("test(" + name + ")" for name in names)]
            label = "targeted-" + phase
            expected, exact = names, True
        else:
            argv = ["just", "test"]
            for crate, _, _ in TESTS.values():
                argv.extend(["-p", crate])
            argv.extend([*FLAGS, "--status-level", "skip", "--final-status-level", "none"])
            label = "full-three-crates"
            expected = [name for _, _, names in TESTS.values() for name in names]
            exact = False
        frozen = next(row for row in request["phased_ordinary"]["phases"] if row["phase"] == phase)
        require(argv == frozen["command"] and label == frozen["label"], "original command changed")
        budget.check()
        measured = run_tests(folder, label, argv, request, env, expected, exact)
        budget.check()
        if phase == "full":
            full = measured
            require(set(targeted) == set(TESTS) and sum(x["passed"] for x in targeted.values()) == 12,
                    "complete original targeted chain is absent")
            native_exclusion(folder, full)
        else:
            require(phase not in targeted, "a confirmed stage cannot be run twice")
            targeted[phase] = measured
        if phase == "agentd":
            require(sum(x["passed"] for x in targeted.values()) == 12, "targeted chain differs")
            dump(folder / "TARGETED_COMPLETE.json", {
                "status": "PASS", "count": 12, "commands": targeted,
                "original_neuron_inherited": 5, "new_targeted_tests": 7,
                "separate_durable_jobs": True, "real_mem_f0": 0,
                "fixture_boundary": "functional source/scorer/signer fixtures only; no training benefit"})
        return {"targeted": targeted, "full": full, "predecessor": previous,
                "completed_stage_chain": ([] if previous is None else previous["chain"]) +
                    ([] if previous is None else [{k: previous[k] for k in ("stage", "result", "job_id")}]),
                "new_targeted_tests_this_job": 0 if phase == "full" else len(TESTS[phase][2]),
                "real_mem_f0": 0, "retries": 0}
    finally:
        guard(folder, "AFTER", request, source, env)


def main():
    origin_ns = time.monotonic_ns()
    actual_argv = list(sys.argv)
    require(len(sys.argv) > 1 and sys.argv[1] in ("worker", "agentd", "full"),
            "one explicit frozen phase is mandatory")
    phase = sys.argv.pop(1)
    stage = "ordinary-v7-" + phase
    args, request, source, env = load_request(stage)
    require(request["phased_ordinary"]["version"] == 7 and request["automatic_retry"] is False,
            "wrong phased request")
    folder = Path(request["evidence"]) / stage
    folder.mkdir(exist_ok=False)
    save(folder / "EXECUTION_REQUEST.json", args.request.read_bytes())
    save(folder / "ROOT_GO.json", args.go.read_bytes())
    go = read_json(args.go)
    require(go["allowed_stages"] == [stage], "each phase requires its own precise root GO")
    dump(folder / "STAGE_INTENT.json", {
        "stage": stage, "phase": phase, "request_sha256": args.request_sha256,
        "composition_manifest": request["composition_manifest"],
        "start_monotonic_ns": origin_ns, "start_observed_unix_ns": time.time_ns(),
        "actual_argv": actual_argv, "invocation_id": os.environ.get("INVOCATION_ID"),
        "automatic_retry": False})
    try:
        with SharedDeadline(folder, stage, args, request, origin_ns) as budget:
            require(os.environ.get("INVOCATION_ID"), "original managed unit identity is required")
            dump(folder / "SESSION_BINDING.json", {"path": request["phased_ordinary"]["session_path"],
                                                  **budget.session_pin, "session": budget.session})
            result = body(folder, phase, args, request, source, env, budget, go)
            observation = budget.check()
            artifacts = {p.name: pin(p) for p in sorted(folder.iterdir())}
            artifact_pin = dump(folder / "STAGE_ARTIFACTS.json", artifacts)
            dump(folder / "RESULT.json", {
                "status": "PASS", "stage": stage, "request_sha256": args.request_sha256,
                "composition_manifest": request["composition_manifest"],
                "session": budget.session_pin, "shared_deadline_passed": True,
                "budget_observation": observation, "actual_argv": actual_argv,
                "invocation_id": os.environ["INVOCATION_ID"], "stage_artifacts": artifact_pin,
                "original_v5_and_v6": "cancelled -15; retained, not successful attempts",
                "qualification_scope": "segmented ordinary qualification; no native/format authorization",
                **result})
            budget.check()
            print('{"status":"PASS","stage":"' + stage + '"}')
    except BaseException as error:
        dump(folder / "FAILURE.json", {"status": "FAIL", "stage": stage, "error": repr(error),
            "traceback": traceback.format_exc(), "automatic_retry": False,
            "a_written_RESULT_is_not_authoritative_without_outer_exit_0": True})
        raise


if __name__ == "__main__":
    main()
