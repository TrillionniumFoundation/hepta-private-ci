"""A seed's first fully closed trial is the sole baseline origin; no recomputation fallback."""
import gzip
import io
import json
from pathlib import Path
import time
from baseline_state import FixedState, encoded, pin, physical, semantic, row_key
from baseline_blocks import array_pins, load as load_arrays, row as array_row, registry
from baseline_io import Reads, close_preserving, trace_line, trace_eof
from endpoint_row import attempt as actual_endpoint
from forward_ledger import need

SEEDS = (7103, 8207, 9301)


class BaselineReuse:
    def __init__(self, frozen, output, before, arrays, models, originals, ids, checkpoint):
        self.frozen, self.output, self.checkpoint = Path(frozen), output, checkpoint
        self.models, self.originals, self.ids = models, originals, [int(i) for i in ids]
        self.reads = Reads(checkpoint)
        self.before, self.loaded_arrays = before, arrays
        self.state = self.source_pin = self.key_fields = self.key = None
        self.origins, self.started, self.closed = {}, set(), []
        self.active = self.volume = self.failure = None
        self.cleanup_failures, self.trace_reads = [], []
        self.finished, self.wall_ns, self.cpu_ns = False, 0, 0

    def admit(self):
        need(self.key is None and self.failure is None, "one_baseline_cache_admission")
        self.state = FixedState(self.models, self.originals)
        _, self.source_pin = self.reads.read(self.frozen / "SOURCE_FREEZE.json", limit=1 << 20)
        self.key_fields = dict(schema="hepta.baseline-forward-reuse.key.v1",
            source_freeze=self.source_pin, original_inputs=self.before, loaded_arrays=self.loaded_arrays,
            original_model_roles={str(s): self.originals[s] for s in SEEDS},
            semantic_state={str(s): self.state.references[s] for s in SEEDS},
            fee_f64_hex=float(5e-6).hex(), semantic_graph="fixed_batch_one_320_leaf",
            reused_scope="26 physical arrays and returned node evidence; no CE cache")
        self.key = pin(encoded(self.key_fields))

    def begin(self, seed, k):
        need(self.key is not None and not self.finished and self.failure is None
             and self.active is None and self.volume is None
             and seed in SEEDS and type(k) is int and 0 <= k < 8
             and not any(t["seed"] == seed and t["k"] == k for t in self.closed),
             "one_fixed_cache_trial_no_resume_after_failure")
        hit = seed in self.origins
        need(hit or seed not in self.started, "only_one_origin_attempt_per_seed")
        self.started.add(seed)
        self.active = dict(seed=seed, k=k, kind="hit" if hit else "origin",
            origin_k=self.origins[seed]["k"] if hit else k, rows=0, volumes=0)
        return dict(self.active)

    def open_volume(self, seed, k, start):
        a = self.active
        need(a is not None and (a["seed"], a["k"]) == (seed, k) and self.volume is None
             and start == 32 * a["volumes"] and a["rows"] == start,
             "complete_ordered_baseline_volume")
        self.volume = dict(start=start, rows=0, raw_bytes=0, stream=None, arrays=None)
        if a["kind"] == "hit":
            origin = self.origins[seed]
            prefix = str(seed) + "/k" + str(origin["k"]) + "/"
            trace = prefix + "TRACE_" + str(start).zfill(3) + ".jsonl.gz"
            array = prefix + "ARRAYS_" + str(start).zfill(3) + ".npz"
            raw, _ = self.reads.read(self.output.root / array, origin["files"][array])
            values, evidence = load_arrays(raw, start, self.ids, self.reads, self.checkpoint)
            self.volume.update(arrays=values, array=origin["files"][array], array_name=array,
                               array_members=evidence)
            raw, _ = self.reads.read(self.output.root / trace, origin["files"][trace])
            evidence = dict(seed=seed, k=k, start=start, trace_name=trace, opened=False,
                line_read_calls=0, eof_read_calls=0, lines=0, bytes_read=0,
                data_bytes=0, sentinel_bytes=0, eof_checked=False,
                close_attempted=False, closed=False, complete=False)
            self.trace_reads.append(evidence)
            self.volume.update(trace_evidence=evidence, trace=origin["files"][trace], trace_name=trace)
            self.volume["stream"] = gzip.GzipFile(fileobj=io.BytesIO(raw), mode="rb")
            evidence["opened"] = True
        self.checkpoint()

    def attempt(self, model, inputs, spec, edit, checkpoint, record, arrays, target, label):
        wall, cpu = time.perf_counter_ns(), time.process_time_ns()
        a, volume = self.active, self.volume
        need(a is not None and volume is not None and spec["seed"] == a["seed"]
             and spec["weight_role"] == "baseline" and spec["input_index"] == a["rows"]
             and spec["identifier"] == self.ids[a["rows"]] and volume["rows"] < 32,
             "cache_baseline_only_same_row")
        if a["kind"] == "hit":
            record.update(spec=dict(spec), complete=False, baseline_restored=None,
                cached_reference_nodes=dict(attempted=0, returned=0),
                baseline_evaluation=dict(kind="hit", physical_forward_executed=False,
                    node_compilation_executed=False, role_copy_executed=False,
                    baseline_status="not_validated"))
        try:
            key = row_key(spec["seed"], spec["input_index"], spec["identifier"], inputs, target, label)
            state = self.state.check(a["seed"], model)
            if a["kind"] == "origin":
                result = actual_endpoint(model, inputs, spec, edit, checkpoint, record, arrays)
                need(self.state.check(a["seed"], model) == state, "baseline_has_no_semantic_state_effect")
                record["baseline_evaluation"] = dict(kind="origin", cache_key=self.key, row_key=key,
                    origin_seed=a["seed"], origin_k=a["k"], origin_index=spec["input_index"],
                    physical_record=pin(encoded(physical(record))), semantic_forward=semantic(record),
                    physical_arrays=array_pins(arrays), state_before=state, state_after=state)
            else:
                evidence = volume["trace_evidence"]
                raw = trace_line(volume["stream"], evidence)
                volume["raw_bytes"] = evidence["bytes_read"]
                old_pair = json.loads(raw)
                need(old_pair["complete"] is True and old_pair["seed"] == a["seed"]
                     and old_pair["input_index"] == spec["input_index"]
                     and old_pair["identifier"] == spec["identifier"], "exact_origin_trace_row_identity")
                old = old_pair["endpoints"]["baseline"]
                evidence = old["baseline_evaluation"]
                need(evidence["kind"] == "origin" and evidence["cache_key"] == self.key
                     and evidence["row_key"] == key and evidence["origin_seed"] == a["seed"]
                     and evidence["origin_k"] == a["origin_k"]
                     and evidence["origin_index"] == spec["input_index"]
                     and evidence["state_before"] == evidence["state_after"] == state
                     and old["spec"] == spec and old["complete"] is True and old["baseline_restored"] is True
                     and evidence["physical_record"] == pin(encoded(physical(old)))
                     and evidence["semantic_forward"] == semantic(old),
                     "one_completed_physical_origin_not_another_cache_hit")
                arrays.update(array_row(volume["arrays"], volume["rows"]))
                need(array_pins(arrays) == evidence["physical_arrays"], "all_original_physical_array_bits")
                record.update(spec=dict(spec), complete=False, role="posthoc_weight_endpoint",
                    nodes=old["nodes"], model_identity=self.originals[a["seed"]], baseline_restored=True,
                    baseline_evaluation=dict(evidence, kind="hit", trace_name=volume["trace_name"],
                        trace=volume["trace"], array_name=volume["array_name"], array=volume["array"],
                        source_trial=self.origins[a["seed"]]["trial_result"],
                        physical_forward_executed=False, node_compilation_executed=False,
                        role_copy_executed=False, baseline_status="already_original_no_restore_required"))
                result = registry(record, arrays)
                need(self.state.check(a["seed"], model) == state, "cache_read_preserves_candidate_state")
                record.update(complete=True, wall_ns=time.perf_counter_ns()-wall,
                              cpu_ns=time.process_time_ns()-cpu)
            a["rows"] += 1
            volume["rows"] += 1
            self.checkpoint()
            return result
        finally:
            self.wall_ns += time.perf_counter_ns()-wall
            self.cpu_ns += time.process_time_ns()-cpu

    def close_volume(self):
        a, v = self.active, self.volume
        need(a is not None and v is not None and v["rows"] == 32
             and a["rows"] == v["start"] + 32, "all_baseline_volume_rows_consumed")
        if v["stream"] is not None:
            evidence, primary = v["trace_evidence"], None
            try:
                trace_eof(v["stream"], evidence)
                v["raw_bytes"] = evidence["bytes_read"]
                origin = self.origins[a["seed"]]
                need(v["raw_bytes"] == origin["raw_trace_bytes"][v["trace_name"]],
                     "whole_original_trace_raw_extent")
            except BaseException as error:
                primary = error
                raise
            finally:
                stream, v["stream"] = v["stream"], None
                evidence["close_attempted"] = True
                error = close_preserving(stream, self.cleanup_failures, "complete_original_trace")
                evidence["closed"] = error is None
                if primary is None and error is not None:
                    raise error
            evidence["complete"] = True
        a["volumes"] += 1
        self.volume = None

    def close_trial(self, trial):
        a = self.active
        need(a is not None and self.volume is None and a["rows"] == 512 and a["volumes"] == 16
             and (trial["seed"], trial["k"]) == (a["seed"], a["k"])
             and all(trial[n] is True for n in
                     ("complete", "restored", "observer_restored", "gradients_clean", "evidence_closed"))
             and trial["failure"] is None and not trial["cleanup_errors"] and not self.output.errors,
             "origin_ready_only_after_complete_trial_and_restoration")
        if a["kind"] == "origin":
            prefix = trial["prefix"]
            names = [prefix + n for n in ("TRIAL_RESULT.json", "MODEL_ROLES.json")]
            names += [prefix + family + str(start).zfill(3) + suffix
                      for start in range(0, 512, 32)
                      for family, suffix in (("ARRAYS_", ".npz"), ("TRACE_", ".jsonl.gz"))]
            files, saved = {}, {}
            for name in names:
                raw, files[name] = self.reads.read(self.output.root / name)
                if name.endswith(".json"):
                    saved[name] = json.loads(raw)
            need(saved[prefix + "TRIAL_RESULT.json"] == trial
                 and saved[prefix + "MODEL_ROLES.json"]["current_identity"] == self.originals[a["seed"]]
                 and all(prefix + "TRACE_" + str(start).zfill(3) + ".jsonl.gz" in self.output.closed
                         and self.output.records[prefix + "TRACE_" + str(start).zfill(3) + ".jsonl.gz"] == 32
                         for start in range(0, 512, 32)), "complete_durable_origin_and_all_closed_volumes")
            self.origins[a["seed"]] = dict(seed=a["seed"], k=a["k"], ready=True, files=files,
                trial_result=files[prefix + "TRIAL_RESULT.json"], cache_key=self.key,
                raw_trace_bytes={n: self.output.raw_sizes[n] for n in files if n.endswith(".jsonl.gz")})
        self.closed.append(dict(a, complete=True))
        self.active = None
        self.checkpoint()

    def finish(self):
        need(self.active is None and self.volume is None and self.failure is None
             and not self.cleanup_failures
             and set(self.origins) == self.started == {r["seed"] for r in self.closed}
             and self.started <= set(SEEDS) and len(self.started) <= len(self.closed) <= 24,
             "complete_baseline_reuse_sequence")
        self.reads.read(self.frozen / "SOURCE_FREEZE.json", self.source_pin, 1 << 20)
        for seed in sorted(self.started):
            for name, expected in self.origins[seed]["files"].items():
                self.reads.read(self.output.root / name, expected)
        self.reads.require_closed()
        self.finished = True

    def abort(self, error):
        if self.failure is None:
            self.failure = dict(type=type(error).__name__, message=str(error))
        if self.volume is not None and self.volume["stream"] is not None:
            stream, self.volume["stream"] = self.volume["stream"], None
            evidence = self.volume["trace_evidence"]
            evidence["close_attempted"] = True
            cleanup = close_preserving(stream, self.cleanup_failures, "abort_original_trace")
            evidence["closed"] = cleanup is None

    def report(self):
        return dict(schema="hepta.baseline-forward-reuse.actual-started.v1", complete=self.finished,
            started_seeds=sorted(self.started),
            failure=self.failure, cleanup_failures=list(self.cleanup_failures), cache_key=self.key, key_fields=self.key_fields,
            origins={str(s): v for s, v in self.origins.items()}, closed_trials=list(self.closed),
            active=None if self.active is None else dict(self.active), IO=self.reads.report(),
            trace_reads=list(self.trace_reads),
            baseline_adapter_wall_ns=self.wall_ns, baseline_adapter_cpu_ns=self.cpu_ns,
            CE_cache_enabled=False, fallback_recomputation_allowed=False,
            original_forward_cost_is_counted_once=True, path_MAC_metric_unchanged=True)
