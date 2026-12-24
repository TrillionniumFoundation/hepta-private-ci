"""One retained-record comparison: no old forward, gradient, compiler, LP or exp/log call."""
import gzip
import io
import json
import time
from pathlib import Path
from baseline_io import Reads, close_preserving
from baseline_saved import semantic

CAPS = dict(input_file_read_attempts=612, input_file_read_returned=612, input_bytes_read=1 << 32)
CHEAP_FLAGS = ("quality_decreases", "reward_decreases", "MAC_increases",
               "correctness_decreases", "pixel_error_increases")
CHEAP_GATES = ("mean_quality_nondecrease", "mean_pixel_error_nonincrease", "mean_path_MAC_nonincrease")


def difference(a, b, path=()):
    if type(a) is not type(b):
        return dict(path=list(path), observed_type=type(a).__name__, expected_type=type(b).__name__)
    if type(a) is dict:
        if set(a) != set(b):
            return dict(path=list(path), observed_keys=sorted(a), expected_keys=sorted(b))
        for key in sorted(a):
            row = difference(a[key], b[key], path + (key,))
            if row is not None:
                return row
        return None
    if type(a) is list:
        if len(a) != len(b):
            return dict(path=list(path), observed_length=len(a), expected_length=len(b))
        for index, (x, y) in enumerate(zip(a, b)):
            row = difference(x, y, path + (index,))
            if row is not None:
                return row
        return None
    same = a.hex() == b.hex() if type(a) is float else a == b
    return None if same else dict(path=list(path), observed=a, expected=b)


class Historical:
    def __init__(self, boot, root, output):
        self.boot, self.root, self.output = boot, root, output
        self.reads = Reads(boot.checkpoint, CAPS)
        self.actual = self.reads.actual
        self.pins, self.checks, self.volumes, self.trials = {}, {}, [], []
        self.active, self.failure, self.finished = None, None, False
        self.rows = self.CE_rows = 0
        self.started = time.perf_counter_ns(), time.process_time_ns()

    def bump(self, key, amount):
        self.reads.bump(key, amount)

    def equal(self, label, observed, expected):
        delta = difference(observed, expected)
        self.checks[label] = self.checks.get(label, 0) + 1
        if delta is not None:
            self.failure = dict(kind="equivalence_failed", field=label, difference=delta,
                active=None if self.active is None else {k:self.active[k] for k in ("seed","k","start","checked")})
            raise ValueError("fixed_original_endpoint_equivalence:" + label)

    def raw(self, relative, pin):
        self.boot.checkpoint()
        value, _ = self.reads.read(self.original / relative, pin, 8 << 20)
        if relative in self.pins:
            self.equal("same_historical_pin", pin, self.pins[relative])
        self.pins[relative] = pin
        return value

    def open(self, result):
        bindings = json.loads((self.root / "HISTORY_BINDINGS.json").read_bytes())
        self.boot.need(bindings["schema"] == "hepta.baseline-reuse.historical-inputs.v1"
                       and bindings["original_H_exit_code"] == 0
                       and bindings["original_job_id"] == "1a2a70903b1-d253-199f6"
                       and bindings["source_commit"] == "25bf188261c28bd02aff01ad4dbac23101ae6a3a"
                       and all(bindings[k] is True for k in ("output_complete","output_durable",
                           "terminal_publication_confirmed","stdout_eof","stderr_eof")),
                       "actual_completed_staged_original_scope")
        self.original = Path(bindings["original_root"])
        self.boot.need(self.original.is_absolute() and self.original.resolve(strict=True) == self.original,
                       "canonical_retained_history_root")
        self.boot.save(self.output / "HISTORICAL_COMPARISON_PLAN.json",
            dict(schema="hepta.baseline-reuse.historical-plan.v1", bindings=bindings,
                 registered_caps=CAPS, expected_trials=16, expected_rows=8192,
                 old_model_calls=0, old_LP_solves=0, exp_log_calls=0, before_any_reference_read=True))
        self.bindings = bindings
        self.manifest = json.loads(self.raw("MANIFEST.json", bindings["manifest"]))
        self.old = json.loads(self.raw("science/RESULT.json", bindings["science_result"]))
        self.equal("reference_RESULT_manifest_binding", self.manifest["science/RESULT.json"], bindings["science_result"])
        self.boot.need(self.old["schema"]=="hepta.root-law-bias.staged-backtrack-result.v1"
                       and self.old["passed"] is True and self.old["failure"] is None
                       and self.old["search"]["complete"] is True and len(self.old["trials"]) == 16,
                       "complete_original_inner_reference_only")
        old_order = [[t["seed"], t["k"]] for t in self.old["trials"]]
        self.equal("all_original_16_trials_same_order", [[t["seed"], t["k"]] for t in result["trials"]], old_order)
        self.equal("frozen_original_trial_order", old_order, bindings["trial_order"])
        for field in ("array_before", "array_after", "input_before", "input_after"):
            self.equal("same_" + field, result[field], self.old[field])
        for phase in ("reference","witness"):
            self.equal("same_actual_"+phase,result["actual_work"]["phases"][phase],self.old["actual_work"]["phases"][phase])
        old_endpoint=self.old["actual_work"]["phases"]["endpoint"]
        self.boot.need(all(type(v) is int and v>=0 and v%32==0 for v in old_endpoint.values()),
                       "sixteen_old_paired_trial_blocks")
        expected_endpoint={key:value//32*19 for key,value in old_endpoint.items()}
        self.equal("actual_three_origins_plus_sixteen_candidates",
                   result["actual_work"]["phases"]["endpoint"],expected_endpoint)
        for seed in ("7103", "8207", "9301"):
            new_seed, old_seed = result["search"]["seeds"][seed], self.old["search"]["seeds"][seed]
            for field in ("status", "selected_k", "accepted_for_retained_training_domain"):
                self.equal("same_selection_" + field, new_seed[field], old_seed[field])
        self.expected = [(s,k,start) for s,k in old_order for start in range(0,512,32)]
        for trial, old_trial in zip(result["trials"], self.old["trials"]):
            now, prior = trial["summary"], old_trial["summary"]
            for field in ("seed", "rows", "input_ids", "mean_before", "mean_after", "mean_delta",
                          "mean_integer_MAC_delta", "integer_MAC_identity_verified",
                          "pointwise_quality_nondecrease", "pointwise_pixel_error_nonincrease"):
                self.equal("same_trial_" + field, now[field], prior[field])
            for name in CHEAP_FLAGS:
                for field in ("negative_rows", "negative_counts"):
                    self.equal("same_all_cheap_" + field, now[field][name], prior[field][name])
            for name in CHEAP_GATES:
                self.equal("same_cheap_gate", trial["decision"]["checks"][name], old_trial["decision"]["checks"][name])
            self.equal("same_complete_conjunction", trial["decision"]["accepted"], old_trial["decision"]["accepted"])
            for name in ("reference_prediction", "armijo_rhs"):
                self.equal("same_actual_word_" + name, trial["decision"][name], old_trial["decision"][name])
            if now["CE_evaluation_status"] == "evaluated":
                for field in ("root_moment", "root_net_CE", "root_net_CE_gain", "mean_conditional_net_CE_gain",
                              "independent_acceptance_checks", "accepted_for_retained_training_domain"):
                    self.equal("same_evaluated_" + field, now[field], prior[field])
                self.equal("same_all_five_evaluated_gates", trial["decision"]["checks"], old_trial["decision"]["checks"])
                for name in ("CE_upper_negative", "CE_lower_nonpositive"):
                    for field in ("negative_rows", "negative_counts"):
                        self.equal("same_evaluated_CE_" + field, now[field][name], prior[field][name])
            self.trials.append(dict(seed=trial["seed"],k=trial["k"],CE_evaluation_status=now["CE_evaluation_status"],
                accepted=trial["decision"]["accepted"],old_root_gain=prior["root_net_CE_gain"],
                new_root_gain=now["root_net_CE_gain"],old_CE_is_historical_only_when_skipped=True))
        self.new = result

    def open_volume(self, seed, k, start):
        self.boot.need(self.active is None and len(self.volumes) < len(self.expected)
                       and (seed,k,start) == self.expected[len(self.volumes)], "historical_volume_order")
        name = str(seed)+"/k"+str(k)+"/TRACE_"+str(start).zfill(3)+".jsonl.gz"
        raw = self.raw("science/"+name, self.manifest["science/"+name])
        stream = gzip.GzipFile(fileobj=io.BytesIO(raw), mode="rb")
        self.active = dict(seed=seed,k=k,start=start,name=name,stream=stream,checked=0,raw_bytes=0,
                           CE_stream=None,CE_raw_bytes=0)
        trial=next(t for t in self.new["trials"] if (t["seed"],t["k"])==(seed,k))
        if trial["summary"]["CE_evaluation_status"]=="evaluated":
            ce_name=str(seed)+"/k"+str(k)+"/CE_TRACE_"+str(start).zfill(3)+".jsonl.gz"
            raw=self.raw("science/"+ce_name,self.manifest["science/"+ce_name])
            self.active.update(CE_name=ce_name,CE_stream=gzip.GzipFile(fileobj=io.BytesIO(raw),mode="rb"))

    def row(self, current, ce_row):
        a = self.active
        self.boot.need(a is not None and a["checked"] < 32, "historical_row_active")
        raw = a["stream"].readline((1 << 24)+1)
        a["raw_bytes"] += len(raw)
        self.boot.need(raw.endswith(b"\n") and len(raw) <= 1 << 24 and a["raw_bytes"] <= 1 << 27,
                       "bounded_complete_historical_row")
        old = json.loads(raw)
        old_CE=None
        if ce_row is not None:
            self.boot.need(a["CE_stream"] is not None,"same_optional_historical_CE_stream")
            ce_raw=a["CE_stream"].readline((1<<24)+1)
            a["CE_raw_bytes"]+=len(ce_raw)
            self.boot.need(ce_raw.endswith(b"\n") and len(ce_raw)<=1<<24 and a["CE_raw_bytes"]<=1<<27,
                           "bounded_complete_historical_CE_row")
            old_CE=json.loads(ce_raw)
            self.boot.need(old_CE["complete"] is True and old_CE["seed"]==current["seed"]
                           and old_CE["input_index"]==current["input_index"]
                           and old_CE["identifier"]==current["identifier"]
                           and old_CE["CE_evaluation_status"]=="evaluated","same_historical_CE_row_identity")
        else:
            self.boot.need(a["CE_stream"] is None,"no_hidden_skipped_historical_CE")
        for key in ("seed","input_index","identifier","complete","integer_MAC_identity"):
            self.equal("same_row_" + key, current[key], old[key])
        for role in ("baseline","candidate"):
            now, prior = current["endpoints"][role], old["endpoints"][role]
            for field in ("spec","model_identity","complete","baseline_restored"):
                self.equal("same_physical_" + field, now[field], prior[field])
            for field in ("expected","Pstar_history","qplus_denominator_power","quality_threshold","fee_binary64_hex"):
                self.equal("same_row_metric_" + field, now["metrics"][field], prior["metrics"][field])
            strip = lambda values: [{key:value for key,value in member.items() if key not in ("wall_ns","cpu_ns")}
                                    for member in values]
            if role=="baseline" and now.get("baseline_evaluation",{}).get("kind")=="hit":
                self.equal("same_verified_origin_semantic_forward",
                           now["baseline_evaluation"]["semantic_forward"],semantic(prior))
            else:
                self.equal("same_dense_input_output_bytes", strip(now["dense"]["calls"]), strip(prior["dense"]["calls"]))
            self.equal("same_actual_probability_words_and_tables", strip(now["nodes"]), strip(prior["nodes"]))
            if ce_row is not None:
                self.equal("same_evaluated_row_CE", ce_row["endpoints"][role]["qplus_CE"], old_CE["endpoints"][role]["qplus_CE"])
                self.equal("same_evaluated_row_moment", ce_row["endpoints"][role]["root_mixture_row_moment"],
                           old_CE["endpoints"][role]["root_mixture_row_moment"])
        for field in ("expected_deltas","history_qplus_TV","output_bytes_qplus_TV","changed_image_slots","output_key"):
            self.equal("same_paired_" + field, current["paired"][field], old["paired"][field])
        for field in CHEAP_FLAGS:
            self.equal("same_per_input_cheap_flag", current["paired"]["negative_or_unresolved"][field],
                       old["paired"]["negative_or_unresolved"][field])
        if ce_row is not None:
            self.equal("same_evaluated_pair_CE", ce_row["paired_CE_gain"], old_CE["paired_CE_gain"])
            self.CE_rows += 1
        a["checked"] += 1
        self.rows += 1
        self.boot.checkpoint()

    def finish_volume(self):
        a = self.active
        self.boot.need(a is not None and a["checked"] == 32 and a["stream"].read(1) == b"",
                       "complete_original_trace_EOF")
        a["stream"].close()
        if a["CE_stream"] is not None:
            self.boot.need(a["CE_stream"].read(1)==b"","whole_historical_CE_EOF")
            a["CE_stream"].close()
            self.equal("same_original_CE_raw_size",a["CE_raw_bytes"],
                       self.old["io_before_final_result"]["raw_reserved_bytes"][a["CE_name"]])
        self.equal("same_original_uncompressed_trace_size", a["raw_bytes"],
                   self.old["io_before_final_result"]["raw_reserved_bytes"][a["name"]])
        self.volumes.append({key:a[key] for key in ("seed","k","start","name","checked","raw_bytes")})
        self.active = None

    def finish(self):
        self.boot.need(self.active is None and self.rows == 8192 and len(self.volumes) == 256,
                       "all_original_sixteen_trial_rows_compared")
        for relative,pin in list(self.pins.items()):
            self.raw(relative,pin)
        self.boot.need(len(self.pins) == 306 and self.actual["input_file_read_attempts"]
                       == self.actual["input_file_read_returned"] == 612, "historical_whole_input_first_last")
        old_work,new_work=self.old["interval_work"],self.new["interval_work"]
        self.equal("same_actual_interval_work_without_CE_cache",new_work,old_work)
        self.boot.need(self.new["actual_work"]["totals"]["macs_returned"]
                       < self.old["actual_work"]["totals"]["macs_returned"],
                       "actual_registered_forward_MAC_reduced")
        self.boot.need(self.CE_rows==1536,"all_three_complete_optional_CE_trials_compared")
        self.reads.require_closed()
        self.finished = True

    def close(self):
        failures=[];first=None
        if self.active is not None:
            for name in ("stream","CE_stream"):
                stream=self.active.get(name);self.active[name]=None
                error=close_preserving(stream,failures,"historical_"+name)
                if first is None and error is not None:first=error
        if not self.finished and self.failure is None:
            self.failure = dict(kind="incomplete", reason="parent_did_not_finish_historical_comparison",
                                details="The outer first_error retains the actual exception.")
        record = dict(schema="hepta.baseline-reuse.historical-comparison.v1",
            complete=self.finished and not failures,failure=self.failure,cleanup_failures=failures,
            checks_completed=self.checks,
            pair_rows=self.rows,CE_rows=self.CE_rows,volumes=self.volumes,trials=self.trials,
            original_inputs=self.pins,registered_work=self.actual,registered_caps=CAPS,evidence_IO=self.reads.report(),
            wall_ns=time.perf_counter_ns()-self.started[0],cpu_ns=time.process_time_ns()-self.started[1],
            new_models_in_this_parent_comparison=0,old_model_replays=0,new_exp_log_calls=0,
            physical_forward_MAC_reduction_verified=self.finished,wall_speedup_claimed=False,
            original_H_exit_code=0,original_job_id="1a2a70903b1-d253-199f6",
            CE_cache_enabled=False,expected_path_MAC_metric_changed=False)
        if hasattr(self,"old") and hasattr(self,"new"):
            record.update(old_interval_work=self.old["interval_work"],new_interval_work=self.new["interval_work"],
                old_child_wall_ns=self.old["elapsed_before_result_ns"],new_child_wall_ns=self.new["elapsed_before_result_ns"],
                old_child_cpu_ns=self.old["cpu_before_result_ns"],new_child_cpu_ns=self.new["cpu_before_result_ns"],
                old_actual_forward=self.old["actual_work"],new_actual_forward=self.new["actual_work"])
        self.close_record=record
        try:
            self.boot.save(self.output/"HISTORICAL_COMPARISON_RESULT.json",record)
        except BaseException as error:
            failures.append(dict(stage="historical_result_save",type=type(error).__name__,message=str(error)))
            record["complete"]=False
            if first is None:first=error
        if first is not None:
            first.add_note("historical_cleanup:"+json.dumps(failures,sort_keys=True,separators=(",",":")))
            raise first
        return record
