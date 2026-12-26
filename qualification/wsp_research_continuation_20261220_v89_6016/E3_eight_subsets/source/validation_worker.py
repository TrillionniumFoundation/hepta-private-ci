"""Eight fixed diagnostic subsets of the single retained E3 word set.

No program search, DAG execution, gradient, optimizer, candidate repair or retry.
Every ordinary path after a write attempts assignment of the saved original
words. This process-local cleanup is not an atomic live-model publication API.
"""
import base64
import hashlib
import json
import math
from pathlib import Path
import sys
import time

from candidate_words import validate_candidate
from public_support import encoded, require, sha_file
from worker_common import WorkerBase, NAMES, FORMATS, ORIGINAL_MANIFEST_SHA, ORIGINAL_SUPPORT_SHA
from candidate_binding import verify_binding
import scoring

WIKI_TEXT_SHA = "076d33efc4476dcc417a2bb249c0bc950bb54bbb471d73f69c15cef0010b53d0"
WIKI_TOKENS_SHA = "e5b415a06d3dbcd724d9e571490f6191fef1d0c43f065a7792c951a6f75de73f"


MASKS = tuple(format(i, "03b") for i in range(8))
FULL_CANDIDATE_SHA = "7f03680a8a0df0ee91f5879b36d06cbc2c784bf6905e9e29b3093ff0ffbd817c"
PROGRAM_SHA = "f3958eaf0aa5bfa3d5ae54afc6871fa24fdff07b9cb09438ca001d9321addd2c"


class Validator(WorkerBase):
    def __init__(self, config, output, work):
        super().__init__(config, output, work)
        require(self.phase_id == "D", "eight_subset_diagnostic_phase")
        self.candidate = self.binding = self.budget = None
        self.arm_candidate = self.arm_budget = self.current_mask = None
        self.candidate_identity = self.restored_identity = self.final_identity = None
        self.edit_attempted = self.edit_complete = self.restore_attempted = self.restore_complete = False
        self.wiki_ids = None
        self.ppl_calls = self.generate_calls = self.generate_calls_returned = self.generation_rows = 0
        self.tokenizer_calls = self.batch_decode_calls = 0
        self.primary, self.secondary, self.generations, self.ppl_results = {}, {}, {}, {}
        self.restorations, self.arm_records, self.completed_masks = {}, {}, []
        self.restoration = {}
        self.factorial = None

    def select_arm(self, mask):
        require(mask == MASKS[len(self.completed_masks)] and self.failure is None,
                "fixed_lexicographic_mask_order")
        require(self.current_mask is None or self.restore_complete, "prior_arm_restored")
        self.current_mask = mask
        original = self.input_raw["ORIGINAL_2688.f32le"]
        self.arm_candidate = b"".join((self.candidate if bit == "1" else original)[i * 3584:(i + 1) * 3584]
                                      for i, bit in enumerate(mask))
        require(len(self.arm_candidate) == 10752, "entire_three_slice_words")
        self.arm_budget = validate_candidate(original, self.arm_candidate, ORIGINAL_SUPPORT_SHA)
        require(self.arm_budget["word_changes"] == self.arm_budget["numerical_changes"] == 896 * mask.count("1"),
                "subset_only_whole_frozen_slices")
        self.edit_attempted = self.edit_complete = self.restore_attempted = self.restore_complete = False
        self.restoration = {"attempted": False, "completed": False, "regenerated_rows": 0,
            "scope": "ordinary Python finally; no process-kill/device-loss/concurrent-service atomicity claim"}
        self.arm_records[mask] = {"mask": mask, "bit_order": ["gate", "up", "down"],
            "derived_word_sha256": hashlib.sha256(self.arm_candidate).hexdigest(), "budget": self.arm_budget,
            "full_candidate_unchanged": hashlib.sha256(self.candidate).hexdigest() == FULL_CANDIDATE_SHA,
            "new_editor_or_DAG_or_training": False, "selection_or_interpolation_or_projection": False}

    def candidate_preflight(self):
        """Data-only proof checks precede imports, dependencies and downloads."""
        values = {}
        for name in ("ORIGINAL_2688.f32le", "CANDIDATE_2688.f32le", "CANDIDATE_PROGRAM.json", "CANDIDATE_BINDING.json"):
            item = self.config["inputs"][name]
            raw = base64.b64decode(item["base64"], validate=True)
            require(len(raw) == item["bytes"] and hashlib.sha256(raw).hexdigest() == item["sha256"],
                    "candidate_preflight_input:" + name)
            values[name] = raw
        self.candidate = values["CANDIDATE_2688.f32le"]
        self.budget = validate_candidate(values["ORIGINAL_2688.f32le"], self.candidate, ORIGINAL_SUPPORT_SHA)
        self.binding = verify_binding(values["CANDIDATE_BINDING.json"], values["CANDIDATE_PROGRAM.json"],
                                      self.candidate, self.budget)
        require(hashlib.sha256(self.candidate).hexdigest() == FULL_CANDIDATE_SHA and
                hashlib.sha256(values["CANDIDATE_PROGRAM.json"]).hexdigest() == PROGRAM_SHA, "same_single_E3_candidate_and_program")

    def prepare_measurement_inputs(self):
        import pyarrow.parquet as pq
        torch = self.torch
        self.phase("frozen_WikiText_inputs_without_teacher")
        texts = pq.read_table(self.resources["dataset/test.parquet"], columns=["text"]).column("text").to_pylist()
        require(len(texts) == 4358 and all(isinstance(value, str) for value in texts), "WikiText_schema")
        text = "\n\n".join(value for value in texts if value.strip())[:400000]
        require(len(text) == 400000 and hashlib.sha256(text.encode()).hexdigest() == WIKI_TEXT_SHA, "same_WikiText_text")
        self.wiki_ids = self.tok(text, return_tensors="pt")["input_ids"][0][:12288]
        self.tokenizer_calls += 1
        require(tuple(self.wiki_ids.shape) == (12288,) and self.wiki_ids.dtype == torch.int64 and
                hashlib.sha256(self.wiki_ids.contiguous().numpy().tobytes()).hexdigest() == WIKI_TOKENS_SHA,
                "same_WikiText_24_windows_token_identity")
        self.files.append("WIKITEXT.jsonl", {"event": "FROZEN_WINDOWS", "tokens": self.wiki_ids.tolist(),
            "rows": len(texts), "joined_text_characters": len(text), "joined_text_utf8_sha256": WIKI_TEXT_SHA,
            "token_i64le_sha256": WIKI_TOKENS_SHA, "windows": 24, "tokens_per_window": 512,
            "causal_scored_tokens_per_window": 511, "attention_mask_passed": False}, max_line=131072)


    def perplexity(self, condition):
        require(condition in MASKS, "fixed_D8_PPL_condition")
        self.phase(condition + "/WikiText24")
        losses = []
        torch = self.torch
        for window in range(24):
            self.limits.check()
            require(self.ppl_calls < 192, "PPL_call_budget")
            ids = self.wiki_ids[window * 512:(window + 1) * 512][None].to("cuda:0")
            self.meter.phase = "ppl/" + condition + "/" + str(window)
            ordinal = self.meter.started
            try:
                with torch.no_grad():
                    output = self.model(input_ids=ids, labels=ids)
                torch.cuda.synchronize()
            finally:
                self.meter.phase = None
            loss = output.loss
            require(self.meter.started == ordinal + 1 and self.meter.returned == self.meter.started and
                    loss.dtype == torch.float32 and not loss.requires_grad and bool(torch.isfinite(loss)),
                    "finite_frozen_PPL_call")
            value = float(loss); losses.append(value); self.ppl_calls += 1
            self.files.append("WIKITEXT.jsonl", {"event": "LOSS", "condition": condition, "window": window,
                "tokens": 512, "causal_scored_tokens": 511, "loss": value, "loss_float64_hex": value.hex(),
                "loss_original_dtype": str(loss.dtype), "loss_original_bytes_hex": self.raw_tensor(loss).hex(),
                "forward_ordinal": ordinal + 1})
            del loss, output, ids
            self.memory_check()
        total = sum(losses)
        mean = torch.tensor(total / 24)
        result = torch.exp(mean)
        require(bool(torch.isfinite(result)), "finite_WikiText_aggregate")
        summary = {"windows": 24, "losses": losses, "sum_loss": total,
            "mean_tensor_f32_hex": mean.numpy().tobytes().hex(), "ppl_tensor_f32_hex": result.numpy().tobytes().hex(),
            "perplexity": float(result), "author_aggregation": "Python sum of float losses, torch.exp(torch.tensor(mean))"}
        self.ppl_results[condition] = summary
        self.files.append("WIKITEXT.jsonl", {"event": "PPL", "condition": condition, **summary})

    def evaluate(self, condition, template):
        require(condition in MASKS + ("restored",) and template in FORMATS and
                (condition != "restored" or template == "train"), "fixed_generation_conditions")
        self.phase(condition + "/" + template + "/test114")
        torch, tok = self.torch, self.tok
        scoring.set_template(template)
        rows = self.split["test"]
        prompts = [scoring.make_prompt(x, None) for x, answers in rows]
        require(len(prompts) == 114 and all(len(prompt.encode()) <= 4096 for prompt in prompts), "frozen_prompt_bound")
        returned = []
        tag = condition + "/" + template
        for start in range(0, 114, 32):
            self.limits.check()
            batch = prompts[start:start + 32]
            enc = tok(batch, return_tensors="pt", padding=True)
            self.tokenizer_calls += 1
            require(set(enc) == {"input_ids", "attention_mask"}, "generation_tokenizer_inputs")
            ids, masks = enc["input_ids"], enc["attention_mask"]
            require(ids.ndim == masks.ndim == 2 and ids.shape == masks.shape and
                    ids.shape[0] == len(batch) and 1 <= ids.shape[1] <= 32 and
                    bool(((masks == 0) | (masks == 1)).all()) and bool((masks[:, -1] == 1).all()),
                    "fixed_zero_shot_generation_shape")
            width, input_ids, attention = int(ids.shape[1]), ids.tolist(), masks.tolist()
            enc = enc.to("cuda:0")
            require(self.generate_calls < 132, "generate_call_budget")
            self.generate_calls += 1
            self.meter.phase = "generate/" + tag + "/batch" + str(start // 32)
            self.meter.generation_step = 0
            self.meter.generation_width, self.meter.generation_rows = width, len(batch)
            ordinal = self.meter.started
            try:
                with torch.no_grad():
                    generated = self.model.generate(**enc, max_new_tokens=8, do_sample=False,
                                                    use_cache=True, pad_token_id=tok.pad_token_id)
                torch.cuda.synchronize()
            finally:
                self.meter.phase = None
            self.generate_calls_returned += 1
            require(generated.ndim == 2 and generated.shape[0] == len(batch) and
                    width < generated.shape[1] <= width + 8 and
                    torch.equal(generated[:, :width], enc["input_ids"]) and
                    self.meter.returned == self.meter.started and 1 <= self.meter.started - ordinal <= 8,
                    "fixed_generated_shape_and_accounted_forwards")
            suffix = generated[:, width:].cpu()
            decoded = tok.batch_decode(suffix, skip_special_tokens=True)
            self.batch_decode_calls += 1
            newids = suffix.tolist()
            require(len(decoded) == len(batch), "decoded_batch_rows")
            for j, generation in enumerate(decoded):
                require(isinstance(generation, str) and len(generation.encode()) <= 8192, "decoded_row_byte_bound")
                x, answers = rows[start + j]
                first, full = scoring.normalize(generation), scoring.full_normalize(generation)
                first_exact = any(first == scoring.normalize(answer) for answer in answers)
                full_exact = any(full == scoring.full_normalize(answer) for answer in answers)
                row = {"condition": condition, "template": template, "split": "test", "row": start + j,
                    "input": x, "answers": answers, "prompt": batch[j], "input_ids": input_ids[j],
                    "attention_mask": attention[j], "generated_suffix_ids": newids[j], "decoded_raw": generation,
                    "normalized": first, "full_normalized": full, "correct": scoring.is_correct(generation, answers),
                    "strict_firstline_exact": first_exact, "strict_fullgeneration_exact": full_exact,
                    "batch_start": start, "forward_first_ordinal": ordinal + 1,
                    "forward_last_ordinal": self.meter.started, "max_new_tokens": 8}
                require(self.generation_rows < 3762, "generation_sequence_budget")
                shard = self.generation_rows // 512
                self.files.append(f"GENERATIONS_{shard}.jsonl", row, max_line=12264)
                self.generation_rows += 1
                returned.append(row)
            del suffix, generated, enc
            self.memory_check()
        require(len(returned) == 114 and tag not in self.generations, "complete_unique_generation_condition")
        self.generations[tag] = returned
        self.primary[tag] = {"rows": 114, "correct": sum(row["correct"] for row in returned),
                             "accuracy": sum(row["correct"] for row in returned) / 114}
        self.secondary[tag] = {"rows": 114, "strict_firstline_exact": sum(row["strict_firstline_exact"] for row in returned),
                               "strict_fullgeneration_exact": sum(row["strict_fullgeneration_exact"] for row in returned)}
        return returned

    def save_support(self, stage, raw):
        require(len(raw) == 10752, "complete_support_bytes")
        offset = self.files.append_bytes("EDIT_SLICES.bin", raw)
        self.files.append("EDIT.jsonl", {"event": "SUPPORT_WORDS", "mask": self.current_mask, "stage": stage, "artifact": "EDIT_SLICES.bin",
            "offset": offset, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "layout": "gate row4234, up row4234, down column4234; each896 little-endian F32"})

    def apply_candidate(self):
        import numpy as np
        self.phase("arm/" + self.current_mask + "/assignment_and_complete_support_validation")
        require(not self.edit_attempted and not self.restore_attempted and self.arm_budget["admitted"] is True and
                self.current_support_bytes() == self.input_raw["ORIGINAL_2688.f32le"], "single_assignment_parent_identity")
        self.save_support("before", self.current_support_bytes())
        self.files.append("EDIT.jsonl", {"event": "CANDIDATE_ASSIGNMENT_INTENT", "mask": self.current_mask, "candidate_sha256": hashlib.sha256(self.arm_candidate).hexdigest(),
            "word_count": 2688, "budget": self.arm_budget, "operation": "replacement assignment, not add_delta",
            "repair_or_projection": False})
        parameters = dict(self.model.named_parameters())
        self.edit_attempted = True
        with self.torch.no_grad():
            for section, name in enumerate(NAMES):
                self.limits.check()
                values = np.frombuffer(self.arm_candidate[section * 3584:(section + 1) * 3584], dtype="<f4").copy()
                tensor = self.torch.from_numpy(values).to("cuda:0")
                parameters[name].view(-1).index_copy_(0, self.indices[name].to("cuda:0"), tensor)
                self.files.append("EDIT.jsonl", {"event": "SLICE_ASSIGNED", "parameter": name, "section": section,
                    "source_bytes_sha256": hashlib.sha256(values.tobytes()).hexdigest(), "word_count": 896})
        self.torch.cuda.synchronize()
        current = self.current_support_bytes()
        require(current == self.arm_candidate, "candidate_actual_F32_word_identity")
        self.save_support("candidate", current)
        self.candidate_identity = self.parameters("ARM_" + self.current_mask + "_CANDIDATE", allow_support=True)
        self.edit_complete = True
        self.files.append("EDIT.jsonl", {"event": "CANDIDATE_FULL_SUPPORT_CHECK_COMPLETE",
            "complete_parameter_manifest": self.candidate_identity["canonical_parameter_manifest_sha256"],
            "non_support_words_unchanged": True, "candidate_science_started_before_full_check": False})

    def restore(self):
        if not self.edit_attempted:
            self.restoration["not_applicable_reason"] = "no candidate assignment attempted"
            return
        require(not self.restore_attempted, "single_restore_attempt")
        self.restore_attempted = True
        self.restoration["attempted"] = True
        self.limits.restoring = True
        # No deadline check, output write or quality work precedes these copies.
        # A failed slice does not prevent attempts for the other saved slices.
        errors = []
        parameters = dict(self.model.named_parameters())
        for name in NAMES:
            try:
                with self.torch.no_grad():
                    parameters[name].view(-1).index_copy_(0, self.indices[name].to("cuda:0"), self.original[name].to("cuda:0"))
            except BaseException as error:
                errors.append({"parameter": name, "type": type(error).__name__, "message": str(error)})
        try:
            self.torch.cuda.synchronize()
        except BaseException as error:
            errors.append({"phase": "restore_synchronize", "type": type(error).__name__, "message": str(error)})
        self.restoration["assignment_errors"] = errors
        require(not errors, "restore_assignment_failure")
        current = self.current_support_bytes()
        self.restoration["restored_support_sha256"] = hashlib.sha256(current).hexdigest()
        self.restoration["support_bytes_equal_original"] = current == self.input_raw["ORIGINAL_2688.f32le"]
        require(self.restoration["support_bytes_equal_original"], "restore_original_support_words")
        self.phase("arm/" + self.current_mask + "/restored_full_parameter_identity", check=False)
        self.save_support("restored", current)
        self.restored_identity = self.parameters("ARM_" + self.current_mask + "_RESTORED")
        require(self.restored_identity == self.before_identity, "restore_whole_model_identity")
        self.restore_complete = True
        self.restoration.update({"completed": True, "whole_identity_objects_equal": True,
            "before_full_manifest_sha256": self.before_identity["canonical_parameter_manifest_sha256"],
            "restored_full_manifest_sha256": self.restored_identity["canonical_parameter_manifest_sha256"],
            "original_assignment_not_subtraction": True})

    def verify_restored_generations(self):
        require(self.restore_complete, "restore_before_recheck")
        restored = self.evaluate("restored", "train")
        baseline = self.generations["000/train"]
        fields = ("row", "input", "answers", "prompt", "input_ids", "attention_mask", "generated_suffix_ids",
                  "decoded_raw", "normalized", "full_normalized", "correct", "strict_firstline_exact", "strict_fullgeneration_exact")
        require(all(all(old[key] == new[key] for key in fields) for old, new in zip(baseline, restored)),
                "restored_generation_and_scoring_identity")
        self.restoration.update({"regenerated_rows": len(restored), "regenerated_template": "train",
            "all_114_generation_token_lists_and_strings_identical": True,
            "regeneration_is_additional_validation_not_additional_candidate_search": True})
        self.limits.restoring = True
        self.phase("final_full_parameter_identity", check=False)
        self.final_identity = self.parameters("MODEL_FINAL.json")
        require(self.final_identity == self.before_identity and self.current_support_bytes() == self.input_raw["ORIGINAL_2688.f32le"],
                "final_whole_model_identity")
        self.restoration["final_whole_identity_objects_equal"] = True

    def compute_factorial_diagnostics(self):
        """All-arm descriptive factorial decomposition; no candidate selection."""
        from fractions import Fraction
        require(self.completed_masks == list(MASKS) and self.generation_rows == 3762 and
                self.generate_calls == self.generate_calls_returned == self.batch_decode_calls == 132 and
                self.ppl_calls == 192 and self.tokenizer_calls == 133 and self.full_hash_returned == 18,
                "complete_fixed_D8_schedule")
        def difference(values, target):
            return sum(((-1) ** (target.bit_count() - sub.bit_count())) * values[sub]
                       for sub in range(8) if sub & target == sub)
        def exact_record(value):
            return {"numerator": str(value.numerator), "denominator": str(value.denominator),
                    "display_approx": float(value)}
        metrics = ("correct", "strict_firstline_exact", "strict_fullgeneration_exact")
        counts, row_differences = {}, []
        input_fields = ("row", "input", "answers", "prompt", "input_ids", "attention_mask")
        for template in FORMATS:
            counts[template] = {}
            for row_id in range(114):
                observations = [self.generations[mask + "/" + template][row_id] for mask in MASKS]
                require(all(all(item[key] == observations[0][key] for key in input_fields) for item in observations),
                        "all_eight_paired_input_identities")
                row = {"template": template, "row": row_id, "input": observations[0]["input"], "metrics": {}}
                for metric in metrics:
                    values = [int(item[metric]) for item in observations]
                    diffs = {format(t, "03b"): difference(values, t) for t in range(1, 8)}
                    require(sum(diffs.values()) == values[7] - values[0], "row_factorial_exact_reconstruction")
                    row["metrics"][metric] = {"all_eight_values": values, "mobius_coefficients": diffs}
                row_differences.append(row)
            for metric in metrics:
                values = [sum(int(row[metric]) for row in self.generations[mask + "/" + template]) for mask in MASKS]
                diffs = {format(t, "03b"): difference(values, t) for t in range(1, 8)}
                require(sum(diffs.values()) == values[7] - values[0], "aggregate_factorial_exact_reconstruction")
                require(all(diffs[format(t, "03b")] == sum(row["metrics"][metric]["mobius_coefficients"][format(t, "03b")]
                    for row in row_differences if row["template"] == template) for t in range(1, 8)),
                    "row_to_aggregate_factorial_linearity")
                counts[template][metric] = {"all_eight_values": values, "mobius_coefficients": diffs}
        means = [sum((Fraction(value) for value in self.ppl_results[mask]["losses"]), Fraction(0)) / 24 for mask in MASKS]
        ppl = [Fraction(self.ppl_results[mask]["perplexity"]) for mask in MASKS]
        continuous = {}
        for label, values in (("mean_of_saved_window_losses", means), ("saved_F32_PPL", ppl)):
            diffs = {format(t, "03b"): difference(values, t) for t in range(1, 8)}
            require(sum(diffs.values()) == values[7] - values[0], "saved_scalar_factorial_exact_reconstruction")
            continuous[label] = {"all_eight_exact_values": [exact_record(v) for v in values],
                "mobius_coefficients": {key: exact_record(value) for key, value in diffs.items()}}
        self.factorial = {"all_eight_masks_reported": True, "masks": list(MASKS), "bit_order": ["gate", "up", "down"],
            "formula": "c(T)=sum_{U subset T} (-1)^(|T|-|U|) f(U); all omitted bits zero",
            "counts": counts, "row_differences": row_differences, "saved_loss_and_PPL": continuous,
            "PPL_exp_nonlinearity_not_a_weight_derivative": True,
            "diagnostic_only": True, "selection_or_repair_or_replacement_of_B_candidate": False}

    def execute(self):
        success = False
        self.files.json("PROTOCOL.json", self.config["protocol"])
        try:
            self.candidate_preflight()
            self.prepare(); self.load(); self.prepare_measurement_inputs()
            for mask in MASKS:
                self.limits.restoring = False
                self.select_arm(mask)
                try:
                    self.apply_candidate()
                    for template in FORMATS: self.evaluate(mask, template)
                    self.perplexity(mask)
                except BaseException as error:
                    self.failure = self.error(error)
                finally:
                    try:
                        self.restore()
                    except BaseException as error:
                        cleanup = self.error(error)
                        if self.failure is None: self.failure = cleanup
                        else: self.failure.setdefault("cleanup_failures", []).append(cleanup)
                    self.restorations[mask] = dict(self.restoration)
                    self.files.append("RESTORATIONS.jsonl", {"event": "ARM_RESTORATION", "mask": mask,
                        **self.restorations[mask]})
                if self.failure is not None: break
                require(self.edit_complete and self.restore_complete, "arm_completed_and_whole_model_restored")
                self.completed_masks.append(mask)
            if self.failure is None:
                # This final behaviour check is accounted scientific work, not hidden cleanup work.
                self.limits.restoring = False
                self.verify_restored_generations()
                self.files.append("RESTORATIONS.jsonl", {"event": "FINAL_BEHAVIOR_RESTORATION",
                    "compared_to": "000/train", **self.restoration})
                self.compute_factorial_diagnostics()
                success = True
        except BaseException as error:
            if self.failure is None: self.failure = self.error(error)
            else: self.failure.setdefault("subsequent_failures", []).append(self.error(error))
        finally:
            # A partial assignment has one restoration attempt; no retry or next arm follows a failure.
            if self.edit_attempted and not self.restore_attempted:
                try: self.restore()
                except BaseException as error:
                    cleanup = self.error(error)
                    if self.failure is None: self.failure = cleanup
                    else: self.failure.setdefault("cleanup_failures", []).append(cleanup)
            try: self.close_runtime()
            except BaseException as error:
                cleanup = self.error(error)
                if self.failure is None: self.failure = cleanup
                else: self.failure.setdefault("cleanup_failures", []).append(cleanup)
            success = bool(success and self.failure is None)
            costs = self.cost_record({"generate_calls_started": self.generate_calls,
                "generate_calls_returned": self.generate_calls_returned, "generated_sequence_rows": self.generation_rows,
                "ppl_windows_returned": self.ppl_calls, "teacher_calls_started": 0, "teacher_calls_returned": 0,
                "tokenizer_call_sites": self.tokenizer_calls, "batch_decode_calls": self.batch_decode_calls,
                "arm_count_started": len(self.arm_records), "arm_count_complete": len(self.completed_masks),
                "restoration_attempts": sum(bool(r.get("attempted")) for r in self.restorations.values()),
                "restoration_completions": sum(bool(r.get("completed")) for r in self.restorations.values())})
            self.files.json("RUNTIME.json", self.runtime); self.files.json("FAILURE.json", self.failure)
            self.files.json("COSTS.json", costs)
            self.files.json("SECONDARY_SCORES.json", {"scoring_rules_fixed_before_original_A_and_editor": True,
                "eight_subset_diagnostic_protocol_declared_after_B_before_D8": True,
                "scores": self.secondary, "factorial": self.factorial, "used_for_selection": False,
                "complete_factorial": self.factorial is not None})
            self.files.json("RESULT.json", {"schema": "wsp-v5-eight-subset-diagnostics-result-v1",
                "scientific_key": self.config["key"], "phase": "D", "completed": success,
                "completed_masks": self.completed_masks, "fixed_masks": list(MASKS), "arm_records": self.arm_records,
                "primary_scores": self.primary, "strict_secondary_scores": self.secondary,
                "WikiText_PPL": self.ppl_results, "full_candidate_budget": self.budget,
                "restorations": self.restorations, "final_behavior_restoration": self.restoration,
                "failure": self.failure, "operations": costs["operations"], "new_editor_or_DAG_calls": 0,
                "original_B_failure_not_revised": True, "candidate_acceptance_performed": False,
                "selected_best_mask": None, "production_model_published": False,
                "candidate_applied_to_live_service": False, "all_masks_are_diagnostics_not_new_editor_proposals": True})
        return 0 if success else 2


def main():
    require(len(sys.argv) == 4, "worker_arguments")
    config_path, output, work = map(Path, sys.argv[1:])
    config = json.loads(config_path.read_bytes())
    require(set(config["worker_sources"]) == {"worker_common.py", "public_support.py", "scoring.py", "candidate_words.py",
        "candidate_binding.py", "validation_worker.py"}, "validation_source_closure")
    return Validator(config, output, work).execute()


if __name__ == "__main__":
    raise SystemExit(main())
