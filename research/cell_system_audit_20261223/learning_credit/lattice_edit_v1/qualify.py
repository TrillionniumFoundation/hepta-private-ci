"""Frozen qualification of the fixed two-parameter Q24 fallback.

Preparation performs no module execution. The reviewed source is run once by
the authorized executor, against the unchanged original native library.
"""

import argparse
from collections import Counter
from dataclasses import asdict, replace
import gzip
import hashlib
import importlib
import json
from pathlib import Path
import platform
import shutil
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
LEARNING = HERE.parent
SOURCE_NAMES = ("lattice_edit.py", "cases.py", "qualify.py", "PROTOCOL.json")
HELPER_SHA = "ddcd1fdb2608b8109951de16262d8b1b2f7851dc2dea36ab2ed3ae9e91859be3"
CONTROL_NAMES = ("entry_domains", "cache_constructor_domains", "stencil_budgets",
                 "cache_semantics", "cache_bounds", "binding_rejections",
                 "native_limit_before_descent", "native_limit_after_descent",
                 "identity_guard", "incomplete_prefixes")


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value, *, fresh=False):
    with Path(path).open("x" if fresh else "w", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write("\n")


def manifest(base, names):
    return {name: dict(bytes=(base / name).stat().st_size, sha256=sha(base / name))
            for name in names}


def import_checked(name, expected):
    module = importlib.import_module(name)
    check(Path(module.__file__).resolve() == expected.resolve(), "import source mismatch: " + name)
    return module


class Records:
    def __init__(self, output, stream):
        self.output, self.stream = output, stream
        self.sequence = 0
        self.active = None
        self.last_returned = None

    def progress(self):
        write_json(self.output / "PROGRESS.json",
                   dict(records=self.sequence, active=self.active, last_returned=self.last_returned))

    def begin(self, **values):
        self.active, self.last_returned = values, None
        self.progress()

    def returned(self, value):
        self.last_returned = value
        self.progress()

    def add(self, kind, **values):
        self.sequence += 1
        self.stream.write(json.dumps(dict(sequence=self.sequence, kind=kind, **values),
                                     sort_keys=True) + "\n")
        self.stream.flush()
        self.progress()


class Ledger:
    """All phase caps are prepaid; unused allocations are never reallocated."""

    def __init__(self, allocations, records):
        self.caps = {row["name"]: row["native_cap"] for row in allocations}
        check(len(self.caps) == len(allocations) == 32, "unique prepaid phases")
        check(all(type(cap) is int and cap >= 0 for cap in self.caps.values()), "phase cap domain")
        check(sum(self.caps.values()) == 975 <= 1024, "frozen aggregate native allocation")
        self.records, self.kernels, self.done = records, [], {}
        self.phase, self.start_calls = None, 0

    def calls(self):
        return sum(sum(kernel.calls.values()) for kernel in self.kernels)

    def begin(self, name):
        check(self.phase is None and name in self.caps and name not in self.done, "phase lifecycle")
        self.phase, self.start_calls = name, self.calls()
        self.records.begin(phase=name, prepaid_native_cap=self.caps[name],
                           global_native_calls=self.start_calls)

    def before_native(self):
        check(self.phase is not None, "native call outside a prepaid phase")
        check(self.calls() < 975, "aggregate prepaid native budget exhausted")
        check(self.calls() - self.start_calls < self.caps[self.phase],
              "phase prepaid native budget exhausted")

    def finish(self):
        used = self.calls() - self.start_calls
        check(used <= self.caps[self.phase], "phase overspent its prepaid cap")
        self.done[self.phase] = dict(cap=self.caps[self.phase], actual_native_calls=used)
        self.records.add("phase_complete", phase=self.phase, **self.done[self.phase])
        self.phase = None


class NativeLog:
    def __init__(self, stream, kernel_name, ledger):
        self.stream, self.kernel_name, self.ledger = stream, kernel_name, ledger

    def write(self, text):
        row = json.loads(text)
        row.update(kernel=self.kernel_name, ledger_phase=self.ledger.phase)
        self.stream.write(json.dumps(row, sort_keys=True) + "\n")

    def flush(self):
        self.stream.flush()


class MeteredKernel:
    """Qualification-only aggregate accounting; raw Kernel still checks its own cap."""

    def __init__(self, raw, ledger):
        self.raw, self.ledger = raw, ledger

    @property
    def reference(self):
        return self.raw.reference

    @property
    def calls(self):
        return self.raw.calls

    @property
    def call_wall_ns(self):
        return self.raw.call_wall_ns

    def guard_identity(self):
        return self.raw.guard_identity()

    def step(self, phase, label, values):
        self.ledger.before_native()
        return self.raw.step(phase, label, values)


class ReturnedBindingFault:
    """Host failure fixture, never a successful HIA result producer."""

    def __init__(self, real_cache, field):
        self.real_cache, self.field = real_cache, field

    def evaluate(self, episode, theta, group, label):
        value = self.real_cache.evaluate(episode, theta, group, label)
        if "/stencil/" in label:
            value = dict(value)
            value[self.field] = (999, 999) if self.field == "theta" else "fixture-wrong-binding"
        return value


class PrefixFault(RuntimeError):
    pass


class IncompletePrefix:
    """Predeclared host exception before a slot; prior reads remain real cached reads."""

    def __init__(self, real_cache, ordinal):
        self.real_cache, self.ordinal = real_cache, ordinal

    def evaluate(self, episode, theta, group, label):
        if label.endswith("/stencil/" + str(self.ordinal)):
            raise PrefixFault("fixture incomplete prefix before slot " + str(self.ordinal))
        return self.real_cache.evaluate(episode, theta, group, label)


def verify_inputs(args, protocol, output):
    own = manifest(HERE, SOURCE_NAMES)
    write_json(output / "SOURCE_MANIFEST_AT_START.json", own, fresh=True)
    write_json(output / "SOURCE_AT_START.json",
               {name: (HERE / name).read_text() for name in SOURCE_NAMES}, fresh=True)
    check(own["lattice_edit.py"]["sha256"] == HELPER_SHA == protocol["helper_sha256"],
          "fixed helper source changed")
    references = {}
    for row in protocol["reference_files"]:
        path = LEARNING / row["path"]
        data = path.read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        check(len(data) == row["bytes"] and hashlib.sha256(data).hexdigest() == row["sha256"]
              and blob == row["git_blob"], "reference source changed: " + row["path"])
        references[row["path"]] = dict(bytes=len(data), sha256=row["sha256"], git_blob=blob)
    check(len(references) == 10, "ten fixed references")
    actual_reference = json.loads((LEARNING / "finite_edit_v1/KERNEL_REFERENCE.json").read_bytes())
    check(actual_reference == protocol["native_reference"], "native reference equality")
    kernel = kernel_manifest(args, actual_reference)
    compiler = dict(mode="build_receipt_only", actual_executable_checked=False,
                    compiler_sha256=actual_reference["compiler_sha256"],
                    compiler_revision=actual_reference["compiler_revision"])
    if args.compiler is not None:
        compiler.update(mode="actual_executable_and_receipt", actual_executable_checked=True,
                        path=str(args.compiler), bytes=args.compiler.stat().st_size,
                        actual_sha256=sha(args.compiler))
        check(compiler["actual_sha256"] == actual_reference["compiler_sha256"],
              "actual compiler executable changed")
    write_json(output / "REFERENCE_MANIFEST_AT_START.json", references, fresh=True)
    write_json(output / "KERNEL_MANIFEST_AT_START.json", kernel, fresh=True)
    for row in protocol["reference_files"]:
        target = output / "reference_snapshot" / row["path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(LEARNING / row["path"], target)
    shutil.copyfile(LEARNING / "finite_edit_v1/PROTOCOL.json",
                    output / "REFERENCE_PROTOCOL_AT_START.json")
    return own, references, kernel, compiler


def kernel_manifest(args, reference):
    source = manifest(args.kernel_source, tuple(reference["source_files"]))
    for name, expected in reference["source_files"].items():
        check(source[name]["sha256"] == expected, "kernel source changed: " + name)
    build = manifest(args.kernel_build, ("BUILD_RESULT.json", reference["library"]))
    check(build["BUILD_RESULT.json"]["sha256"] == reference["build_result_sha256"],
          "original build receipt changed")
    check(build[reference["library"]]["sha256"] == reference["library_sha256"]
          and build[reference["library"]]["bytes"] == 21288, "original library changed")
    receipt = json.loads((args.kernel_build / "BUILD_RESULT.json").read_bytes())
    check(receipt["status"] == "PASS" and receipt["source_files"] == reference["source_files"],
          "original kernel build source binding")
    check(receipt["compiler_sha256"] == reference["compiler_sha256"]
          and receipt["compiler_revision"] == reference["compiler_revision"],
          "original compiler receipt identity")
    return dict(source_files=source, build_files=build)


def load_modules():
    for directory in (HERE, LEARNING / "memoized_edit_v1", LEARNING / "finite_edit_v1"):
        sys.path.insert(0, str(directory))
    return dict(
        native=import_checked("native_client", LEARNING / "finite_edit_v1/native_client.py"),
        finite=import_checked("finite_edit", LEARNING / "finite_edit_v1/finite_edit.py"),
        fraction=import_checked("reference", LEARNING / "finite_edit_v1/reference.py"),
        memo=import_checked("memoized_edit", LEARNING / "memoized_edit_v1/memoized_edit.py"),
        lattice=import_checked("lattice_edit", HERE / "lattice_edit.py"),
        cases=import_checked("cases", HERE / "cases.py"),
    )

class Qualification:
    def __init__(self, args, protocol, modules, records, native_stream, cache_stream):
        self.args, self.protocol, self.modules, self.records = args, protocol, modules, records
        self.native_stream, self.cache_stream = native_stream, cache_stream
        self.ledger = Ledger(protocol["phase_allocations"], records)
        self.meters, self.caches, self.core_caches = {}, [], {}
        self.counts = Counter()
        self.rejections = {}
        self.old_rows = []
        self.by_record = {row["name"]: row for row in protocol["episodes"]}
        self.episodes = {name: modules["finite"].Episode.from_record(row)
                         for name, row in self.by_record.items()}
        self.main_kernel = self.make_kernel("main", protocol["planned"]["native_budget"])

    def make_kernel(self, name, budget):
        reference = json.loads(json.dumps(self.protocol["native_reference"]))
        raw = self.modules["native"].Kernel(
            self.args.kernel_source, self.args.kernel_build, reference,
            NativeLog(self.native_stream, name, self.ledger), budget)
        self.ledger.kernels.append(raw)
        meter = MeteredKernel(raw, self.ledger)
        self.meters[name] = meter
        return meter

    def cache(self, name, *, kernel=None, capacity=64, max_lookups=128):
        value = self.modules["memo"].MemoizedReplay(
            kernel or self.main_kernel, self.cache_stream,
            name=name, capacity=capacity, max_lookups=max_lookups)
        self.caches.append(value)
        return value

    def begin(self, phase, **context):
        self.ledger.begin(phase)
        self.records.begin(phase=phase, prepaid_native_cap=self.ledger.caps[phase], **context)

    def reject(self, name, function, phrase, *, error_type=ValueError, native_calls=0):
        phase = self.ledger.phase
        self.records.begin(phase=phase, expected_rejection=name, expected_message=phrase,
                           prior_native_calls=self.ledger.calls())
        before = self.ledger.calls()
        try:
            returned = function()
        except error_type as error:
            check(phrase in str(error), "wrong rejection reason for " + name + ": " + str(error))
            actual = self.ledger.calls() - before
            check(actual == native_calls, "rejection native accounting: " + name)
            key = phase.removeprefix("control/")
            self.rejections.setdefault(key, []).append(name)
            self.records.add("expected_rejection", phase=phase, name=name,
                             exception_type=type(error).__name__, message=str(error),
                             actual_native_calls=actual, completed_choice_returned=False)
            self.counts["expected_rejections"] += 1
        else:
            self.records.returned(dict(unexpected_return_type=type(returned).__name__,
                                       unexpected_return_repr=repr(returned)))
            raise AssertionError("expected rejection returned: " + name)

    def replay_check(self, record, episode, value, baseline=None):
        self.modules["fraction"].check_replay(episode, value, baseline)
        expected = self.modules["cases"].replay_value(record, value["theta"])
        for key in ("theta", "path", "final", "loss_numerator"):
            check(value[key] == expected[key], "independent integer replay: " + key)
        check(value["context"] == episode.binding and value["parent_version"] == episode.version,
              "complete actual replay binding")
        length = len(record["u_q24"])
        check(value["native_calls"] in (0, length), "complete replay call accounting")
        check(value["provenance"]["origin_native_calls"] == length, "cached origin length")
        check(value["native_calls"] == (0 if value["provenance"]["cache_hit"] else length),
              "cached hit/miss native accounting")
        self.counts["complete_replay_checks"] += 1

    def policy_check(self, record, episode, policy, actual):
        expected = self.modules["cases"].policy_reference(record, policy)
        check(actual["context"] == episode.binding and actual["parent_version"] == episode.version
              and actual["production_commit"] is False, "policy context and effect boundary")
        self.replay_check(record, episode, actual["baseline"])
        check(len(actual["trace_candidates"]) == 3, "three original trace candidates")
        for row, reference in zip(actual["trace_candidates"], expected["old"]["candidates"], strict=True):
            proposal = {key: reference[key] for key in ("eta", "signal", "raw_theta", "theta")}
            proposal.update(context=episode.binding, parent_version=episode.version, policy=policy)
            check(row["proposal"] == proposal and row["reason"] == reference["reason"],
                  "original proposal/reason parity")
            self.replay_check(record, episode, row["evaluation"], actual["baseline"])
        for field, reference in (("original_selection", expected["old"]["selection"]),
                                 ("selection", expected["selection"])):
            wanted = dict(reference, context=episode.binding, parent_version=episode.version,
                          production_commit=False)
            check(actual[field] == wanted, "literal selection parity: " + field)
        check(actual["stage"] == expected["stage"]
              and actual["neighborhood_conclusion"] == expected["neighborhood_conclusion"],
              "literal stage and conclusion")
        check(len(actual["stencil"]) == len(expected["stencil"]), "complete stencil roster")
        legal = 0
        for row, reference in zip(actual["stencil"], expected["stencil"], strict=True):
            wanted = dict(reference["candidate"], context=episode.binding, parent_version=episode.version)
            check(row["candidate"] == wanted, "literal candidate slot and binding")
            if wanted["admissible"]:
                legal += 1
                check(row["status"] == "evaluated" and row["evaluation"] is not None,
                      "legal slot must complete")
                self.replay_check(record, episode, row["evaluation"], actual["baseline"])
            else:
                check(row["status"] == "outside_parameter_domain" and row["evaluation"] is None,
                      "out-of-domain slot not evaluated or clipped")
        check(actual["stencil_evaluations"] == legal, "legal lookup count")
        check(actual["selection"]["loss_numerator"] <= actual["original_selection"]["loss_numerator"]
              <= actual["baseline"]["loss_numerator"], "new-versus-old monotonicity")
        if actual["selection"]["accepted"]:
            check(actual["selection"]["loss_numerator"] < actual["baseline"]["loss_numerator"],
                  "strict actual loss acceptance")
        if actual["original_selection"]["accepted"]:
            check(actual["selection"] == actual["original_selection"] and not actual["stencil"],
                  "preserve original successful choice")
        name = record["name"]
        if name in self.protocol["first_improvement_indices"]:
            check(actual["stage"] == "stencil"
                  and actual["selection"]["selected_index"] == self.protocol["first_improvement_indices"][name]
                  and actual["selection"]["loss_numerator"] == 0, "predeclared direction mechanism")
        if name in self.protocol["boundary_legal_counts"]:
            check(legal == self.protocol["boundary_legal_counts"][name]
                  and not actual["selection"]["accepted"], "boundary legality mechanism")
        if name == "radius_three_counterexample":
            check(not actual["selection"]["accepted"] and actual["selection"]["loss_numerator"] == 1,
                  "retained radius-limited counterexample")
        return expected

    def core(self):
        original_names = [row["name"] for row in self.protocol["episodes"][:10]]
        diagnostics = {row["episode"]: row for row in self.protocol["diagnostics"]}
        for record in self.protocol["episodes"]:
            name, episode = record["name"], self.episodes[record["name"]]
            cache = self.cache("core/" + name)
            self.core_caches[name] = cache
            self.begin("core/" + name, episode=record,
                       declared_stencil=self.modules["cases"].stencil_plan(record))
            old = dict(name=name, context=episode.binding, parameter_version=episode.version, policies={})
            for policy in ("full", "diagonal"):
                self.records.begin(phase=self.ledger.phase, episode=record, policy=policy,
                                   declared_stencil=self.modules["cases"].stencil_plan(record))
                before = cache.requests
                actual = self.modules["lattice"].run_policy(cache, episode, policy, stencil_budget=8)
                self.records.returned(actual)
                expected = self.policy_check(record, episode, policy, actual)
                check(cache.requests - before == 4 + actual["stencil_evaluations"],
                      "per-policy real logical request count")
                old["baseline"] = actual["baseline"]
                old["policies"][policy] = dict(candidates=actual["trace_candidates"],
                                               selection=actual["original_selection"])
                if name in original_names:
                    view = expected["old"]["view"]
                    for row in actual["trace_candidates"]:
                        row["finite_edit_certificate"] = self.modules["fraction"].certificate(
                            episode, actual["baseline"], row["evaluation"], view)
                        self.counts["original_trace_candidate_checks"] += 1
                        self.counts["original_finite_edit_certificate_checks"] += 1
                self.records.add("policy_result", episode=name, policy=policy, actual=actual,
                                 independent_integer_reference=expected, cache_metrics=cache.metrics())
                self.counts["policies"] += 1
            metrics = cache.metrics()
            check(metrics["requests"] <= 24 and metrics["entries"] <= 15, "core finite cache bounds")
            check(sum(metrics["native_calls_by_request_group"].values()) <= 15 * len(episode.inputs),
                  "core shared-cache native bound")
            self.ledger.finish()
            self.counts["episodes"] += 1
            if name in diagnostics:
                diagnostic = diagnostics[name]
                self.begin("witness/" + name, diagnostic=diagnostic)
                value = cache.evaluate(episode, tuple(diagnostic["theta_q24"]), "witness", "fixed-diagnostic")
                self.records.returned(value)
                self.replay_check(record, episode, value, old["baseline"])
                check(old["baseline"]["loss_numerator"] == 1 and value["loss_numerator"] == 0,
                      "predeclared diagnostic loss")
                if name == "full_trace_blind_spot":
                    old["diagnostic_witness"] = dict(
                        evaluation=value, eligible_for_policy_selection=False,
                        finite_edit_certificate=self.modules["fraction"].certificate(
                            episode, old["baseline"], value, old["baseline"]["final"][4:6]))
                    self.counts["original_finite_edit_certificate_checks"] += 1
                else:
                    check(all(tuple(item["theta"]) != value["theta"]
                              for item in self.modules["cases"].stencil_plan(record)),
                          "radius-three witness cannot enter the stencil")
                self.records.add("diagnostic", definition=diagnostic, evaluation=value,
                                 original_trace_selection_eligible=False,
                                 fixed_stencil_eligible=diagnostic["eligible_for_new_stencil"])
                self.counts["diagnostics"] += 1
                self.ledger.finish()
            if name in original_names:
                self.old_rows.append(old)
        self.modules["fraction"].check_named_cases(self.old_rows, check)
        self.records.add("original_named_cases", episodes=10, status="PASS",
                         scope="Original trace choices retained; new choices are recorded separately")

    def entry_domains(self):
        self.begin("control/entry_domains")
        episode = self.episodes["output_plateau"]
        run = self.modules["lattice"].run_policy
        cache = self.core_caches[episode.name]
        q, b = self.modules["cases"].Q, self.modules["cases"].B
        specs = [
            ("policy", lambda: run(cache, episode, "other"), "fixed trace policy"),
            ("budget_bool", lambda: run(cache, episode, "full", stencil_budget=True),
             "bounded legal-stencil lookup budget"),
            ("budget_negative", lambda: run(cache, episode, "full", stencil_budget=-1),
             "bounded legal-stencil lookup budget"),
            ("budget_large", lambda: run(cache, episode, "full", stencil_budget=9),
             "bounded legal-stencil lookup budget"),
            ("budget_string", lambda: run(cache, episode, "full", stencil_budget="8"),
             "bounded legal-stencil lookup budget"),
            ("theta_above", lambda: run(cache, replace(episode, theta=(q + 1, 0)), "full"),
             "episode numeric domain"),
            ("theta_below", lambda: run(cache, replace(episode, theta=(-q - 1, 0)), "full"),
             "episode numeric domain"),
            ("theta_bool", lambda: run(cache, replace(episode, theta=(True, 0)), "full"),
             "episode numeric domain"),
            ("theta_shape", lambda: run(cache, replace(episode, theta=(0,)), "full"), "state shape"),
            ("length_zero", lambda: run(cache, replace(episode, matrices=(), inputs=()), "full"),
             "bounded fixed sequence"),
            ("length_nine", lambda: run(cache, replace(episode, matrices=episode.matrices * 9,
                                                     inputs=episode.inputs * 9), "full"),
             "bounded fixed sequence"),
            ("matrix_domain", lambda: run(cache, replace(episode, matrices=((q // 2 + 1, 0, 0),)), "full"),
             "episode numeric domain"),
            ("input_domain", lambda: run(cache, replace(episode, inputs=((q + 1, 0),)), "full"),
             "episode numeric domain"),
            ("initial_domain", lambda: run(cache, replace(episode, initial=(b + 1, 0)), "full"),
             "episode numeric domain"),
            ("target_domain", lambda: run(cache, replace(episode, target=b + 1), "full"), "target domain"),
            ("mutable_initial", lambda: run(cache, replace(episode, initial=[0, 0]), "full"),
             "immutable episode arrays"),
            ("theta_float", lambda: run(cache, replace(episode, theta=(0.0, 0)), "full"),
             "episode numeric domain"),
            ("mutable_matrix", lambda: run(cache, replace(episode, matrices=([0, 0, 0],)), "full"),
             "immutable episode arrays"),
            ("version_type", lambda: run(cache, replace(episode, version=1), "full"),
             "immutable episode identity"),
            ("name_type", lambda: run(cache, replace(episode, name=1), "full"), "immutable episode identity"),
            ("target_bool", lambda: run(cache, replace(episode, target=True), "full"), "state shape"),
            ("input_bool", lambda: run(cache, replace(episode, inputs=((True, 0),)), "full"),
             "episode numeric domain"),
        ]
        requests = cache.requests
        for name, function, phrase in specs:
            self.reject(name, function, phrase)
        check(cache.requests == requests, "entry-domain rejection reached the replay cache")
        self.ledger.finish()

    def cache_constructor_domains(self):
        self.begin("control/cache_constructor_domains")
        specs = (("capacity_zero", dict(capacity=0), "bounded cache capacity"),
                 ("capacity_large", dict(capacity=65), "bounded cache capacity"),
                 ("capacity_bool", dict(capacity=True), "bounded cache capacity"),
                 ("lookups_zero", dict(max_lookups=0), "bounded cache lookups"),
                 ("lookups_large", dict(max_lookups=129), "bounded cache lookups"),
                 ("lookups_bool", dict(max_lookups=True), "bounded cache lookups"))
        for name, kwargs, phrase in specs:
            self.reject(name, lambda kwargs=kwargs: self.cache("invalid/" + name, **kwargs), phrase)
        self.ledger.finish()

    def stencil_budgets(self):
        self.begin("control/stencil_budgets")
        run = self.modules["lattice"].run_policy
        for name, budget, rejection in (("output_plateau", 7, "eight_legal_budget_seven"),
                                        ("upper_corner", 3, "four_legal_budget_three")):
            cache, episode = self.core_caches[name], self.episodes[name]
            before = cache.requests
            self.reject(rejection, lambda: run(cache, episode, "full", stencil_budget=budget),
                        "insufficient complete-stencil budget")
            check(cache.requests - before == 4, "short stencil budget dispatched a new stencil lookup")
        for name, budget in (("output_plateau", 8), ("upper_corner", 4),
                             ("overshoot_recovery", 0), ("already_exact", 0)):
            cache, episode = self.core_caches[name], self.episodes[name]
            actual = run(cache, episode, "full", stencil_budget=budget)
            self.records.returned(actual)
            self.policy_check(self.by_record[name], episode, "full", actual)
            self.records.add("complete_stencil_budget_control", episode=name, stencil_budget=budget,
                             actual=actual, native_replays_are_preexisting=True)
        self.ledger.finish()

    def record_from_episode(self, episode):
        return dict(name=episode.name, parameter_version=episode.version,
                    initial_state_q24=list(episode.initial), theta_q24=list(episode.theta),
                    target_q24=episode.target, A_lower_q24=[list(row) for row in episode.matrices],
                    u_q24=[list(row) for row in episode.inputs])

    def checked_cache_read(self, cache, episode, theta, label, group="boundary"):
        value = cache.evaluate(episode, tuple(theta), group, label)
        self.records.returned(value)
        self.replay_check(self.record_from_episode(episode), episode, value)
        self.records.add("cache_control_read", cache=cache.name, label=label, evaluation=value)
        return value

    def cache_semantics(self):
        self.begin("control/cache_semantics")
        episode = self.episodes["theta0_minus_one"]
        cache = self.cache("control/value-cache")
        baseline = self.checked_cache_read(cache, episode, episode.theta, "baseline")
        check(not baseline["provenance"]["cache_hit"], "initial cache read must miss")
        equivalent = self.modules["finite"].Episode.from_record(self.record_from_episode(episode))
        for item, label, group in ((equivalent, "equal-value-new-instance", "boundary"),
                                   (episode, "other-request-group", "candidate")):
            value = self.checked_cache_read(cache, item, item.theta, label, group)
            check(value["provenance"]["cache_hit"]
                  and value["provenance"]["execution_id"] == baseline["provenance"]["execution_id"],
                  "complete equal key must reuse the original execution")
        baseline["loss_numerator"], baseline["final"] = -999, ()
        value = self.checked_cache_read(cache, episode, episode.theta, "returned-envelope-isolation")
        check(value["provenance"]["cache_hit"], "outer envelope mutation must not remove the entry")
        changed_matrix = ((1, 0, 0),) + episode.matrices[1:]
        changed_input = ((self.modules["cases"].Q - 1, 0),) + episode.inputs[1:]
        mutations = [
            ("version", replace(episode, version=episode.version + ":changed"), episode.theta),
            ("target", replace(episode, target=episode.target + 1), episode.theta),
            ("initial", replace(episode, initial=(1, 0)), episode.theta),
            ("matrix", replace(episode, matrices=changed_matrix), episode.theta),
            ("input", replace(episode, inputs=changed_input), episode.theta),
            ("actual-theta", episode, (1, 0)),
        ]
        for label, item, theta in mutations:
            value = self.checked_cache_read(cache, item, theta, "changed-" + label)
            check(not value["provenance"]["cache_hit"], "changed complete key must miss: " + label)
        metrics = cache.metrics()
        check(metrics["entries"] == 7 and metrics["counts"] == dict(miss=7, hit=3)
              and metrics["requests"] == metrics["lookups"] == 10, "value-cache exact accounting")
        self.identity_cache, self.identity_episode = cache, episode
        self.records.add("cache_semantics_complete", metrics=metrics)
        self.ledger.finish()

    def cache_bounds(self):
        self.begin("control/cache_bounds")
        episode = self.episodes["theta0_minus_one"]
        capacity = self.cache("control/capacity-one", capacity=1)
        self.checked_cache_read(capacity, episode, episode.theta, "first")
        self.reject("capacity", lambda: capacity.evaluate(episode, (1, 0), "boundary", "second"),
                    "cache capacity exhausted")
        check(capacity.metrics()["entries"] == 1, "capacity rejection changed entries")
        lookups = self.cache("control/lookup-one", max_lookups=1)
        self.checked_cache_read(lookups, episode, episode.theta, "first")
        self.reject("lookup_even_if_hit",
                    lambda: lookups.evaluate(episode, episode.theta, "boundary", "would-have-hit"),
                    "cache lookup budget exhausted")
        check(lookups.metrics()["lookups"] == 1 and lookups.metrics()["entries"] == 1,
              "lookup rejection changed successful lookup count")
        self.ledger.finish()

    def binding_rejections(self):
        self.begin("control/binding_rejections")
        episode = self.episodes["output_plateau"]
        cache = self.core_caches[episode.name]
        baseline = cache.evaluate(episode, episode.theta, "boundary", "binding-baseline")
        proposal = self.modules["finite"].propose(
            episode, baseline["final"][1] - episode.target, baseline["final"][4:6], "full")[0]
        assess = self.modules["memo"].assess_cached
        q = self.modules["cases"].Q
        for name, bad, supplied, phrase in (
            ("proposal_context", replace(proposal, context="different-context"), baseline,
             "candidate context/parameter version mismatch"),
            ("proposal_version", replace(proposal, parent_version="different-version"), baseline,
             "candidate context/parameter version mismatch"),
            ("proposal_theta", replace(proposal, theta=(q + 1, 0)), baseline, "parameter domain"),
            ("baseline_context", proposal, dict(baseline, context="different-context"),
             "baseline must belong to the same context"),
            ("baseline_theta", proposal, dict(baseline, theta=(1, 0)),
             "baseline must belong to the same context"),
        ):
            self.reject(name, lambda bad=bad, supplied=supplied: assess(cache, episode, bad, supplied), phrase)
        for field, name in (("context", "returned_context"), ("parent_version", "returned_version"),
                            ("theta", "returned_theta")):
            fixture = ReturnedBindingFault(cache, field)
            self.records.add("host_fault_fixture", name=name, fixture_kind="returned-binding-substitution",
                             successful_hia_observation=False)
            self.reject(name, lambda fixture=fixture: self.modules["lattice"].run_policy(
                fixture, episode, "full"), "actual stencil result binding")
        self.ledger.finish()

    def native_limit(self, *, after_descent):
        if after_descent:
            control, name, limit, cap, entries = (
                "native_limit_after_descent", "theta0_plus_one_blind", 8, 9, 2)
            rejection = "later_candidate_after_observed_descent"
            completed = ((0, 0), (1, 0))
        else:
            control, name, limit, cap, entries = (
                "native_limit_before_descent", "full_trace_blind_spot", 7, 8, 3)
            rejection = "partial_improving_candidate"
            completed = ((0, 0), (1, 0), (-1, 0))
        self.begin("control/" + control, episode=self.by_record[name], raw_kernel_budget=limit,
                   expected_actual_calls=limit, expected_complete_entries=entries)
        check(self.ledger.caps[self.ledger.phase] == cap, "limited-kernel phase allocation")
        meter = self.make_kernel(control, limit)
        cache = self.cache("control/" + control, kernel=meter)
        episode = self.episodes[name]
        self.records.add("real_native_limit_definition", episode=self.by_record[name],
                         raw_kernel_budget=limit, preallocated_phase_cap=cap,
                         expected_completed_theta=completed, no_candidate_retry=True)
        self.reject(rejection, lambda: self.modules["lattice"].run_policy(cache, episode, "full"),
                    "native call budget exhausted", native_calls=limit)
        metrics = cache.metrics()
        check(metrics["entries"] == entries and metrics["counts"].get("rejected") == 1,
              "partial replay was cached or missing rejection")
        for theta in completed:
            value = self.checked_cache_read(cache, episode, theta, "read-completed-only")
            check(value["provenance"]["cache_hit"], "inspection must not retry a missing candidate")
            if after_descent and theta == (1, 0):
                check(value["loss_numerator"] == 0, "earlier completed descent was not preserved")
        check(sum(meter.calls.values()) == limit, "completed-value inspection added native work")
        self.records.add("real_native_limit_complete", kernel=control, actual_native_calls=limit,
                         cache_metrics=cache.metrics(), completed_choice_returned=False,
                         partial_replay_not_inserted=True)
        self.ledger.finish()

    def identity_guard(self):
        self.begin("control/identity_guard")
        cache, episode = self.identity_cache, self.identity_episode
        raw = self.main_kernel.raw
        original_reference = raw.reference
        try:
            raw.reference = dict(original_reference, policy="fixture-altered-reference")
            self.reject("reference", lambda: cache.evaluate(episode, episode.theta, "boundary", "identity"),
                        "kernel reference identity changed")
        finally:
            raw.reference = original_reference
        root = self.args.output / "identity_fault_copies"
        root.mkdir(exist_ok=False)
        original_library = raw.library_path
        bad_library = root / "changed-library.so"
        bad_library.write_bytes(original_library.read_bytes() + b"\x00")
        self.records.add("identity_fault_copy", name="library_bytes", path=str(bad_library),
                         sha256=sha(bad_library), original_sha256=sha(original_library),
                         original_modified=False)
        try:
            raw.library_path = bad_library
            self.reject("library_bytes", lambda: cache.evaluate(
                episode, episode.theta, "boundary", "identity"), "native bytes changed; stop")
        finally:
            raw.library_path = original_library
        original_build = raw.build
        bad_build = root / "changed-build"
        bad_build.mkdir()
        (bad_build / "BUILD_RESULT.json").write_bytes(
            (original_build / "BUILD_RESULT.json").read_bytes() + b"\n")
        self.records.add("identity_fault_copy", name="build_receipt", path=str(bad_build / "BUILD_RESULT.json"),
                         sha256=sha(bad_build / "BUILD_RESULT.json"),
                         original_sha256=sha(original_build / "BUILD_RESULT.json"), original_modified=False)
        try:
            raw.build = bad_build
            self.reject("build_receipt", lambda: cache.evaluate(
                episode, episode.theta, "boundary", "identity"), "kernel build changed; stop")
        finally:
            raw.build = original_build
        original_source = raw.source
        bad_source = root / "changed-source"
        bad_source.mkdir()
        for name in raw.reference["source_files"]:
            shutil.copyfile(original_source / name, bad_source / name)
        changed_name = next(iter(raw.reference["source_files"]))
        changed_path = bad_source / changed_name
        changed_path.write_bytes(changed_path.read_bytes() + b"\n")
        self.records.add("identity_fault_copy", name="source_bytes", path=str(changed_path),
                         sha256=sha(changed_path), original_sha256=sha(original_source / changed_name),
                         original_modified=False)
        try:
            raw.source = bad_source
            self.reject("source_bytes", lambda: cache.evaluate(episode, episode.theta, "boundary", "identity"),
                        "frozen kernel source changed: " + changed_name)
        finally:
            raw.source = original_source
        raw.guard_identity()
        self.records.add("identity_originals_restored", actual_native_calls=0,
                         scope="Only adapter attributes and isolated copies changed; originals were read-only")
        self.ledger.finish()

    def incomplete_prefixes(self):
        self.begin("control/incomplete_prefixes")
        episode = self.episodes["output_plateau"]
        cache = self.core_caches[episode.name]
        for ordinal, name in ((0, "before_slot_zero"), (1, "before_slot_one"), (7, "before_slot_seven")):
            fixture = IncompletePrefix(cache, ordinal)
            self.records.add("host_fault_fixture", name=name, fixture_kind="forced-prefix-exception",
                             successful_hia_observation=False, original_cached_values_are_real=True)
            self.reject(name, lambda fixture=fixture: self.modules["lattice"].run_policy(
                fixture, episode, "full"), "fixture incomplete prefix before slot " + str(ordinal),
                error_type=PrefixFault)
        self.ledger.finish()

    def controls(self):
        self.entry_domains()
        self.cache_constructor_domains()
        self.stencil_budgets()
        self.cache_semantics()
        self.cache_bounds()
        self.binding_rejections()
        self.native_limit(after_descent=False)
        self.native_limit(after_descent=True)
        self.identity_guard()
        self.incomplete_prefixes()

    def finish(self):
        expected = self.protocol["planned"]
        for field in ("episodes", "policies", "diagnostics", "original_trace_candidate_checks",
                      "original_finite_edit_certificate_checks", "expected_rejections"):
            check(self.counts[field] == expected[field], "frozen count: " + field)
        check(self.rejections == self.protocol["rejection_names"], "exact rejection roster")
        check(self.ledger.phase is None and len(self.ledger.done) == len(self.ledger.caps) == 32,
              "all prepaid phases complete")
        check(self.ledger.calls() <= 975, "aggregate actual native bound")
        for meter in self.meters.values():
            meter.guard_identity()
        return dict(counts=dict(self.counts), rejection_roster=self.rejections,
                    phase_accounting=self.ledger.done, actual_native_calls=self.ledger.calls(),
                    reserved_native_calls=975, unused_reservations_not_reallocated=True,
                    caches={cache.name: cache.metrics() for cache in self.caches},
                    kernels={name: dict(
                        actual_native_calls=sum(meter.calls.values()),
                        calls_by_phase=dict(meter.calls),
                        ctypes_call_wall_ns=dict(meter.call_wall_ns),
                        original_call_budget=meter.raw.call_budget,
                        identity_checks=meter.raw.identity_checks,
                        identity_wall_ns=meter.raw.identity_wall_ns)
                        for name, meter in self.meters.items()})


def validate_protocol(protocol, modules):
    old = json.loads((LEARNING / "finite_edit_v1/PROTOCOL.json").read_bytes())
    cases = modules["cases"]
    check(protocol["episodes"][:10] == old["episodes"], "unchanged original ten episode records")
    check(protocol["episodes"][10:] == cases.new_records(), "literal new mechanism roster")
    check(len(protocol["episodes"]) == len({r["name"] for r in protocol["episodes"]}) == 20,
          "twenty unique fixed episodes")
    check(sum(len(row["u_q24"]) for row in protocol["episodes"]) == 39, "literal episode lengths")
    check(protocol["proposal_policies"] == ["full", "diagonal"], "fixed policy order")
    check(tuple(tuple(row) for row in protocol["stencil_offsets"]) == cases.OFFSETS,
          "literal stencil offset order")
    wanted = tuple((0 if row[0] else 1, row[0] or row[1]) for row in cases.OFFSETS)
    check(modules["lattice"].STENCIL == wanted, "implementation stencil order")
    check(protocol["first_improvement_indices"] == cases.FIRST_IMPROVEMENT
          and protocol["boundary_legal_counts"] == cases.LEGAL_BOUNDARY_COUNTS,
          "literal expected mechanisms")
    check(protocol["stencil_budget"] == 8 and protocol["cache"]["capacity"] == 64
          and protocol["cache"]["max_lookups"] == 128, "fixed normal budgets")
    check(protocol["planned"]["native_budget"] == 975
          and protocol["planned"]["native_cap_limit"] == 1024, "native budget contract")
    check(sum(len(v) for v in protocol["rejection_names"].values()) == 49, "rejection roster size")
    expected_phases = []
    check(protocol["diagnostics"] == [
        dict(episode="full_trace_blind_spot", theta_q24=[0, 1], native_cap=2,
             eligible_for_original_trace=False, eligible_for_new_stencil=True,
             kind="original_predeclared_witness"),
        dict(episode="radius_three_counterexample", theta_q24=[4, 0], native_cap=2,
             eligible_for_original_trace=False, eligible_for_new_stencil=False,
             kind="predeclared_outside_stencil_counterexample"),
    ], "exact predeclared witnesses")
    for episode in protocol["episodes"]:
        expected_phases.append(dict(name="core/" + episode["name"], native_cap=24 * len(episode["u_q24"])))
        if episode["name"] in ("full_trace_blind_spot", "radius_three_counterexample"):
            expected_phases.append(dict(name="witness/" + episode["name"], native_cap=2))
    caps = (0, 0, 0, 14, 4, 0, 8, 9, 0, 0)
    expected_phases.extend(dict(name="control/" + name, native_cap=cap)
                           for name, cap in zip(CONTROL_NAMES, caps, strict=True))
    check(protocol["phase_allocations"] == expected_phases, "exact prepaid allocation roster")


def observed_references(protocol):
    result = {}
    for row in protocol["reference_files"]:
        data = (LEARNING / row["path"]).read_bytes()
        result[row["path"]] = dict(
            bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
            git_blob=hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest())
    return result


def main():
    if not __debug__:
        raise SystemExit("optimized Python execution is not part of this frozen qualification")
    parser = argparse.ArgumentParser()
    parser.add_argument("--kernel-source", type=Path, required=True)
    parser.add_argument("--kernel-build", type=Path, required=True)
    parser.add_argument("--compiler", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    protocol = json.loads((HERE / "PROTOCOL.json").read_bytes())
    report = dict(schema="hepta.cell-credit.lattice-edit.qualification.v1", status="FAIL",
                  training_updates=0, T_D_E_reads=0, production_commits=0, new_hia_builds=0,
                  attempted_reservations=protocol["phase_allocations"],
                  limits_are_not_measured_costs=True, scientific_execution_complete=False,
                  scope="Fixed two-parameter finite qualification; no general optimization or production authority")
    write_json(args.output / "START.json",
               dict(argv=sys.argv, python=sys.version, platform=platform.platform(),
                    epoch_ns=time.time_ns(), native_budget=975, source_modules_imported=False), fresh=True)
    shutil.copyfile(HERE / "PROTOCOL.json", args.output / "PROTOCOL_AT_START.json")
    qualification, initial = None, None
    with gzip.open(args.output / "RECORDS.jsonl.gz", "xt", encoding="utf-8") as record_stream, \
            gzip.open(args.output / "NATIVE_TRACE.jsonl.gz", "xt", encoding="utf-8") as native_stream, \
            gzip.open(args.output / "CACHE_REQUESTS.jsonl.gz", "xt", encoding="utf-8") as cache_stream:
        records = Records(args.output, record_stream)
        try:
            records.begin(phase="source_preflight", scientific_execution_started=False)
            initial = verify_inputs(args, protocol, args.output)
            report["compiler_identity"] = initial[3]
            modules = load_modules()
            validate_protocol(protocol, modules)
            records.add("source_preflight", status="PASS", source_manifest=initial[0],
                        reference_manifest=initial[1], kernel_manifest=initial[2],
                        compiler_identity=initial[3], module_imports_verified=True)
            qualification = Qualification(args, protocol, modules, records, native_stream, cache_stream)
            qualification.main_kernel.raw.snapshot(args.output / "kernel_snapshot")
            records.add("prepaid_native_allocations", allocations=protocol["phase_allocations"],
                        total_reserved=975, native_cap_limit=1024, unused_allocations_recycled=False)
            qualification.core()
            qualification.controls()
            report.update(qualification.finish())
            report["scientific_execution_complete"] = True
        except BaseException:
            report["error"] = traceback.format_exc()
            records.add("qualification_failure", active=records.active,
                        last_returned=records.last_returned, traceback=report["error"],
                        actual_native_calls=qualification.ledger.calls() if qualification else 0)
        finally:
            identity_errors = []
            for name, function in (
                ("SOURCE_MANIFEST_AT_END.json", lambda: manifest(HERE, SOURCE_NAMES)),
                ("REFERENCE_MANIFEST_AT_END.json", lambda: observed_references(protocol)),
                ("KERNEL_MANIFEST_AT_END.json", lambda: kernel_manifest(args, protocol["native_reference"])),
            ):
                try:
                    value = function()
                    write_json(args.output / name, value, fresh=True)
                    if initial is not None:
                        index = {"SOURCE_MANIFEST_AT_END.json": 0,
                                 "REFERENCE_MANIFEST_AT_END.json": 1,
                                 "KERNEL_MANIFEST_AT_END.json": 2}[name]
                        check(value == initial[index], "source/input changed after qualification: " + name)
                except BaseException:
                    identity_errors.append(dict(artifact=name, traceback=traceback.format_exc()))
            if args.compiler is not None:
                try:
                    check(sha(args.compiler) == protocol["native_reference"]["compiler_sha256"],
                          "actual compiler changed after qualification")
                except BaseException:
                    identity_errors.append(dict(artifact="actual_compiler", traceback=traceback.format_exc()))
            report["identity_unchanged"] = initial is not None and not identity_errors
            if identity_errors:
                report["identity_errors"] = identity_errors
            if qualification is not None:
                report.update(actual_native_calls=qualification.ledger.calls(),
                              completed_phases=qualification.ledger.done,
                              active_phase=qualification.ledger.phase,
                              partial_counts=dict(qualification.counts),
                              partial_rejections=qualification.rejections,
                              final_cache_metrics={cache.name: cache.metrics()
                                                   for cache in qualification.caches})
            if report["scientific_execution_complete"] and report["identity_unchanged"] and "error" not in report:
                report["status"] = "PASS"
            records.add("qualification_terminal", status=report["status"],
                        actual_native_calls=report.get("actual_native_calls", 0),
                        identity_unchanged=report["identity_unchanged"],
                        scientific_execution_complete=report["scientific_execution_complete"])
            report["raw_record_count"] = records.sequence
    report.update(wall_ns=time.perf_counter_ns() - started, process_cpu_ns=time.process_time_ns() - cpu,
                  timing_endpoint="After raw gzip streams close, before writing RESULT.json")
    write_json(args.output / "RESULT.json", report, fresh=True)
    print(json.dumps({key: report.get(key) for key in
                      ("status", "actual_native_calls", "raw_record_count", "wall_ns", "identity_unchanged")}))
    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()

