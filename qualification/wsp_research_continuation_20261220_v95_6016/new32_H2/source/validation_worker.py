"""Three fixed pre-existing endpoints on source-excluded32 entities and six fixed prompts.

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
from worker_common import WorkerBase, NAMES, ORIGINAL_MANIFEST_SHA, ORIGINAL_SUPPORT_SHA
from benchmark_contract import ARMS, FORMATS, PRIMARY_FORMATS, TOKENIZER_CALLS, validate_data, prompt
from tokenizer_contract import run_tokenizer_contract
from candidate_binding import verify_binding
import scoring

WIKI_TEXT_SHA = "076d33efc4476dcc417a2bb249c0bc950bb54bbb471d73f69c15cef0010b53d0"
WIKI_TOKENS_SHA = "e5b415a06d3dbcd724d9e571490f6191fef1d0c43f065a7792c951a6f75de73f"


C82_ARCHIVE_SHA = "604289be365bdf64373d878c4a9e5d5f54b09b652881080dc417ecd15c92e6ee"
PARENT_ENRICHED_MANIFEST_SHA = "2e45dfd79724b77eb022f92f86c2ddccaa45e00928300925c25fd1c71d706f97"
E3_MANIFEST_SHA = "fd74261363cf33328939137dcf93ea45cb6598c2ba4f8992b949f9459abaca09"
FULL_CANDIDATE_SHA = "7f03680a8a0df0ee91f5879b36d06cbc2c784bf6905e9e29b3093ff0ffbd817c"
PROGRAM_SHA = "f3958eaf0aa5bfa3d5ae54afc6871fa24fdff07b9cb09438ca001d9321addd2c"


class Validator(WorkerBase):
    def __init__(self, config, output, work):
        super().__init__(config, output, work)
        require(self.phase_id == "H", "new_entity_endpoint_evaluation_phase")
        self.candidate = self.binding = self.budget = None
        self.arm_candidate = self.arm_budget = self.current_arm = None
        self.candidate_identity = self.restored_identity = self.final_identity = None
        self.edit_attempted = self.edit_complete = self.restore_attempted = self.restore_complete = False
        self.wiki_ids = None
        self.ppl_calls = self.generate_calls = self.generate_calls_returned = self.generation_rows = 0
        self.tokenizer_calls = self.batch_decode_calls = 0
        self.primary, self.secondary, self.generations, self.ppl_results = {}, {}, {}, {}
        self.restorations, self.arm_records, self.completed_arms = {}, {}, []
        self.restoration = {}
        self.paired = None
        self.admission_counter = {"started":0,"returned":0}
        self.endpoint_bytes = self.endpoint_budgets = self.endpoint_manifests = None
        self.data = self.exposure = self.rows = self.admission = None

    def select_arm(self, arm):
        require(arm == ARMS[len(self.completed_arms)] and self.failure is None, "fixed_three_endpoint_order")
        require(self.current_arm is None or self.restore_complete, "prior_arm_restored")
        self.current_arm = arm
        self.arm_candidate = self.endpoint_bytes[arm]
        self.arm_budget = self.endpoint_budgets[arm]
        require(len(self.arm_candidate) == 10752 and self.arm_budget["admitted"] is True, "whole_fixed_endpoint")
        self.edit_attempted = self.edit_complete = self.restore_attempted = self.restore_complete = False
        self.restoration = {"attempted":False,"completed":False,"regenerated_rows":0,
            "scope":"ordinary Python finally; no process-kill/device-loss/concurrent-service atomicity claim"}
        self.arm_records[arm] = {"endpoint":arm,"support_order":["gate","up","down"],
            "word_sha256":hashlib.sha256(self.arm_candidate).hexdigest(),"budget":self.arm_budget,
            "expected_full_manifest":self.endpoint_manifests[arm],
            "new_editor_or_DAG_or_training":False,"selection_or_interpolation_or_projection":False}

    def candidate_preflight(self):
        """Only frozen input/endpoint checks; no quality read, model, solve or training."""
        values = {}
        for name,item in self.config["inputs"].items():
            raw = base64.b64decode(item["base64"],validate=True)
            require(len(raw)==item["bytes"] and hashlib.sha256(raw).hexdigest()==item["sha256"], "preflight_input:"+name)
            values[name]=raw
        original = values["ORIGINAL_2688.f32le"]
        self.candidate = values["CANDIDATE_2688.f32le"]
        self.budget = validate_candidate(original,self.candidate,ORIGINAL_SUPPORT_SHA)
        self.binding = verify_binding(values["CANDIDATE_BINDING.json"],values["CANDIDATE_PROGRAM.json"],self.candidate,self.budget)
        require(hashlib.sha256(self.candidate).hexdigest()==FULL_CANDIDATE_SHA and
                hashlib.sha256(values["CANDIDATE_PROGRAM.json"]).hexdigest()==PROGRAM_SHA,"original_E3_endpoint")
        provenance = json.loads(values["C82_ENDPOINT_PROVENANCE.json"])
        require(provenance["schema"]=="c82-opaque-endpoint-provenance-v1" and
                provenance["archive"]["sha256"]==C82_ARCHIVE_SHA and provenance["archive"]["bytes"]==3210826 and
                provenance["quality_members_read"]==[] and provenance["new_target_or_training_calls"]==0,
                "opaque_C82_original_archive_provenance")
        adam = values["ADAM_C82_2688.f32le"]
        require(len(adam)==provenance["endpoint"]["bytes"]==10752 and
                hashlib.sha256(adam).hexdigest()==provenance["endpoint"]["sha256"] and
                provenance["parent_support_sha256"]==provenance["restored_support_sha256"]==ORIGINAL_SUPPORT_SHA and
                provenance["parent_parameter_manifest_sha256"]==ORIGINAL_MANIFEST_SHA,
                "exact_already_fixed_C82_words_and_parent")
        self.endpoint_bytes={"parent":original,"E3":self.candidate,"Adam_C82":adam}
        self.endpoint_budgets={name:validate_candidate(original,raw,ORIGINAL_SUPPORT_SHA) for name,raw in self.endpoint_bytes.items()}
        require(self.endpoint_budgets["parent"]["word_changes"]==0 and
                self.endpoint_budgets["E3"]["word_changes"]==2688,"fixed_support_word_counts")
        self.endpoint_manifests={"parent":PARENT_ENRICHED_MANIFEST_SHA,"E3":E3_MANIFEST_SHA,
            "Adam_C82":provenance["candidate_parameter_manifest_sha256"]}
        self.data=json.loads(values["BENCHMARK_NEW32.json"])
        self.exposure=json.loads(values["EXPOSURE_UNION160.json"])
        self.rows=validate_data(self.data,self.exposure)
        self.admission=json.loads(values["TOKENIZER_ADMISSION.json"])
        require(self.admission["schema"]=="new32-tokenizer-only-admission-v1" and self.admission["completed"] is True and
                self.admission["target_calls"]==self.admission["editor_calls"]==self.admission["training_calls"]==0 and
                self.admission["data_sha256"]==hashlib.sha256(values["BENCHMARK_NEW32.json"]).hexdigest() and
                self.admission["exposure_sha256"]==hashlib.sha256(values["EXPOSURE_UNION160.json"]).hexdigest() and
                self.admission["source_sha256"]["tokenizer_contract.py"]==self.config["worker_sources"]["tokenizer_contract.py"]["sha256"] and
                self.admission["source_sha256"]["benchmark_contract.py"]==self.config["worker_sources"]["benchmark_contract.py"]["sha256"] and
                self.admission["source_sha256"]["scoring.py"]==self.config["worker_sources"]["scoring.py"]["sha256"],
                "successful_exact_tokenizer_admission_binding")

    def prepare_measurement_inputs(self):
        import pyarrow.parquet as pq
        torch = self.torch
        self.phase("new32_tokenizer_admission_replay_before_any_forward")
        view=run_tokenizer_contract(self.tok,self.rows,self.admission_counter)
        require(view==self.admission["view"],"exact_CPU_admission_and_target_tokenizer_view")
        self.files.json("TOKENIZER_CHECK.json",{"exact_view_equal":True,"target_forwards_before_check":self.meter.started,
            "view":view})
        require(self.meter.started==0,"tokenizer_gate_before_target_forward")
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
        require(condition in ARMS, "fixed_three_endpoint_PPL_condition")
        self.phase(condition + "/WikiText24")
        losses = []
        torch = self.torch
        for window in range(24):
            self.limits.check()
            require(self.ppl_calls < 72, "PPL_call_budget")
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
        require(condition in ARMS + ("restored",) and template in FORMATS and
                (condition != "restored" or template == "capital_field"), "fixed_generation_conditions")
        self.phase(condition + "/" + template + "/new32")
        torch, tok = self.torch, self.tok
        rows = [(r["country"],r["answers"]) for r in self.rows]
        prompts = [prompt(template,x) for x,answers in rows]
        require(len(prompts) == 32 and all(len(prompt.encode()) <= 4096 for prompt in prompts), "frozen_prompt_bound")
        returned = []
        tag = condition + "/" + template
        for start in range(0, 32, 32):
            self.limits.check()
            batch = prompts[start:start + 32]
            enc = tok(batch, return_tensors="pt", padding=True)
            self.tokenizer_calls += 1
            require(set(enc) == {"input_ids", "attention_mask"}, "generation_tokenizer_inputs")
            ids, masks = enc["input_ids"], enc["attention_mask"]
            require(ids.ndim == masks.ndim == 2 and ids.shape == masks.shape and
                    ids.shape[0] == len(batch) and 1 <= ids.shape[1] <= 64 and
                    bool(((masks == 0) | (masks == 1)).all()) and bool((masks[:, -1] == 1).all()),
                    "fixed_zero_shot_generation_shape")
            width, input_ids, attention = int(ids.shape[1]), ids.tolist(), masks.tolist()
            frozen=self.admission["view"]["batches"][template]
            require({"input_ids":input_ids,"attention_mask":attention,"width":width}==frozen,
                    "every_arm_exact_admitted_prompt_tokens")
            enc = enc.to("cuda:0")
            require(self.generate_calls < 19, "generate_call_budget")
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
                row = {"condition": condition, "template": template, "split": "new32_known_source_excluded", "row": start + j,
                    "m49":self.rows[start+j]["m49"],"iso3":self.rows[start+j]["iso3"],
                    "input": x, "answers": answers, "prompt": batch[j], "input_ids": input_ids[j],
                    "attention_mask": attention[j], "generated_suffix_ids": newids[j], "decoded_raw": generation,
                    "normalized": first, "full_normalized": full, "correct": scoring.is_correct(generation, answers),
                    "strict_firstline_exact": first_exact, "strict_fullgeneration_exact": full_exact,
                    "batch_start": start, "forward_first_ordinal": ordinal + 1,
                    "forward_last_ordinal": self.meter.started, "max_new_tokens": 8}
                require(self.generation_rows < 608, "generation_sequence_budget")
                shard = self.generation_rows // 128
                self.files.append(f"GENERATIONS_{shard}.jsonl", row, max_line=16384)
                self.generation_rows += 1
                returned.append(row)
            del suffix, generated, enc
            self.memory_check()
        require(len(returned) == 32 and tag not in self.generations, "complete_unique_generation_condition")
        self.generations[tag] = returned
        self.primary[tag] = {"rows": 32, "correct": sum(row["correct"] for row in returned),
                             "accuracy": sum(row["correct"] for row in returned) / 32}
        self.secondary[tag] = {"rows": 32, "strict_firstline_exact": sum(row["strict_firstline_exact"] for row in returned),
                               "strict_fullgeneration_exact": sum(row["strict_fullgeneration_exact"] for row in returned)}
        return returned

    def save_support(self, stage, raw):
        require(len(raw) == 10752, "complete_support_bytes")
        offset = self.files.append_bytes("EDIT_SLICES.bin", raw)
        self.files.append("EDIT.jsonl", {"event": "SUPPORT_WORDS", "endpoint": self.current_arm, "stage": stage, "artifact": "EDIT_SLICES.bin",
            "offset": offset, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "layout": "gate row4234, up row4234, down column4234; each896 little-endian F32"})

    def apply_candidate(self):
        import numpy as np
        self.phase("arm/" + self.current_arm + "/assignment_and_complete_support_validation")
        require(not self.edit_attempted and not self.restore_attempted and self.arm_budget["admitted"] is True and
                self.current_support_bytes() == self.input_raw["ORIGINAL_2688.f32le"], "single_assignment_parent_identity")
        self.save_support("before", self.current_support_bytes())
        self.files.append("EDIT.jsonl", {"event": "CANDIDATE_ASSIGNMENT_INTENT", "endpoint": self.current_arm, "candidate_sha256": hashlib.sha256(self.arm_candidate).hexdigest(),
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
        self.candidate_identity = self.parameters("ARM_" + self.current_arm + "_CANDIDATE", allow_support=True)
        require(self.candidate_identity["canonical_parameter_manifest_sha256"]==self.endpoint_manifests[self.current_arm],
                "whole_actual_model_equals_precommitted_endpoint")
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
        self.phase("arm/" + self.current_arm + "/restored_full_parameter_identity", check=False)
        self.save_support("restored", current)
        self.restored_identity = self.parameters("ARM_" + self.current_arm + "_RESTORED")
        require(self.restored_identity == self.before_identity, "restore_whole_model_identity")
        self.restore_complete = True
        self.restoration.update({"completed": True, "whole_identity_objects_equal": True,
            "before_full_manifest_sha256": self.before_identity["canonical_parameter_manifest_sha256"],
            "restored_full_manifest_sha256": self.restored_identity["canonical_parameter_manifest_sha256"],
            "original_assignment_not_subtraction": True})

    def verify_restored_generations(self):
        require(self.restore_complete, "restore_before_recheck")
        restored = self.evaluate("restored", "capital_field")
        baseline = self.generations["parent/capital_field"]
        fields = ("row", "input", "answers", "prompt", "input_ids", "attention_mask", "generated_suffix_ids",
                  "decoded_raw", "normalized", "full_normalized", "correct", "strict_firstline_exact", "strict_fullgeneration_exact")
        require(all(all(old[key] == new[key] for key in fields) for old, new in zip(baseline, restored)),
                "restored_generation_and_scoring_identity")
        self.restoration.update({"regenerated_rows": len(restored), "regenerated_template": "capital_field",
            "all_32_generation_token_lists_and_strings_identical": True,
            "regeneration_is_additional_validation_not_additional_candidate_search": True})
        self.limits.restoring = True
        self.phase("final_full_parameter_identity", check=False)
        self.final_identity = self.parameters("MODEL_FINAL.json")
        require(self.final_identity == self.before_identity and self.current_support_bytes() == self.input_raw["ORIGINAL_2688.f32le"],
                "final_whole_model_identity")
        self.restoration["final_whole_identity_objects_equal"] = True

    def compute_paired_diagnostics(self):
        """All predeclared endpoint pairs, formats and metrics; no selection/inference."""
        require(self.completed_arms==list(ARMS) and self.generation_rows==608 and
                self.generate_calls==self.generate_calls_returned==self.batch_decode_calls==19 and
                self.ppl_calls==72 and self.tokenizer_calls==20 and self.full_hash_returned==8 and
                self.admission_counter=={"started":TOKENIZER_CALLS,"returned":TOKENIZER_CALLS},
                "complete_predeclared_three_endpoint_schedule")
        metrics=("correct","strict_firstline_exact","strict_fullgeneration_exact")
        identity=("row","m49","iso3","input","answers","prompt","input_ids","attention_mask")
        pairs=(("E3","parent"),("Adam_C82","parent"),("E3","Adam_C82"))
        summary={};per_entity=[]
        for template in FORMATS:
            for row in range(32):
                observed=[self.generations[a+"/"+template][row] for a in ARMS]
                require(all(all(x[k]==observed[0][k] for k in identity) for x in observed),"paired_entity_and_token_identity")
                per_entity.append({"m49":observed[0]["m49"],"row":row,"template":template,
                    "values":{a:{metric:bool(self.generations[a+"/"+template][row][metric]) for metric in metrics} for a in ARMS}})
            summary[template]={}
            for left,right in pairs:
                record={}
                for metric in metrics:
                    x=[int(r[metric]) for r in self.generations[left+"/"+template]]
                    y=[int(r[metric]) for r in self.generations[right+"/"+template]]
                    record[metric]={"left_correct":sum(x),"right_correct":sum(y),"difference":sum(x)-sum(y),
                        "improved":sum(a>b for a,b in zip(x,y)),"worsened":sum(a<b for a,b in zip(x,y)),
                        "both_correct":sum(a==b==1 for a,b in zip(x,y)),"both_wrong":sum(a==b==0 for a,b in zip(x,y))}
                summary[template][left+"_vs_"+right]=record
        primary={a:sum(self.secondary[a+"/"+t]["strict_firstline_exact"] for t in PRIMARY_FORMATS) for a in ARMS}
        self.paired={"predeclared_primary":{"formats":list(PRIMARY_FORMATS),"metric":"strict_firstline_exact",
            "denominator_per_endpoint":64,"correct":primary,
            "differences":{a+"_vs_"+b:primary[a]-primary[b] for a,b in pairs}},
            "all_pairs_and_formats":summary,"per_entity":per_entity,
            "fixed_first32_not_population_random_sample":True,"two_formats_per_entity_are_not_independent_entities":True,
            "no_p_value_or_population_inference":True,"selection_or_repair":False}

    def execute(self):
        success = False
        self.files.json("PROTOCOL.json", self.config["protocol"])
        try:
            self.candidate_preflight()
            self.prepare(); self.load(); self.prepare_measurement_inputs()
            for arm in ARMS:
                self.limits.restoring = False
                self.select_arm(arm)
                try:
                    self.apply_candidate()
                    for template in FORMATS: self.evaluate(arm, template)
                    self.perplexity(arm)
                except BaseException as error:
                    self.failure = self.error(error)
                finally:
                    try:
                        self.restore()
                    except BaseException as error:
                        cleanup = self.error(error)
                        if self.failure is None: self.failure = cleanup
                        else: self.failure.setdefault("cleanup_failures", []).append(cleanup)
                    self.restorations[arm] = dict(self.restoration)
                    self.files.append("RESTORATIONS.jsonl", {"event": "ARM_RESTORATION", "endpoint": arm,
                        **self.restorations[arm]})
                if self.failure is not None: break
                require(self.edit_complete and self.restore_complete, "arm_completed_and_whole_model_restored")
                self.completed_arms.append(arm)
            if self.failure is None:
                # This final behaviour check is accounted scientific work, not hidden cleanup work.
                self.limits.restoring = False
                self.verify_restored_generations()
                self.files.append("RESTORATIONS.jsonl", {"event": "FINAL_BEHAVIOR_RESTORATION",
                    "compared_to": "parent/capital_field", **self.restoration})
                self.compute_paired_diagnostics()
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
                "tokenizer_call_sites": self.tokenizer_calls + self.admission_counter["started"],
                "tokenizer_admission_calls_started":self.admission_counter["started"],
                "tokenizer_admission_calls_returned":self.admission_counter["returned"],
                "tokenizer_scientific_input_call_sites":self.tokenizer_calls,"batch_decode_calls":self.batch_decode_calls,
                "arm_count_started": len(self.arm_records), "arm_count_complete": len(self.completed_arms),
                "restoration_attempts": sum(bool(r.get("attempted")) for r in self.restorations.values()),
                "restoration_completions": sum(bool(r.get("completed")) for r in self.restorations.values())})
            self.files.json("RUNTIME.json", self.runtime); self.files.json("FAILURE.json", self.failure)
            self.files.json("COSTS.json", costs)
            self.files.json("SECONDARY_SCORES.json",{"all_six_formats_precommitted_before_external_labels":True,
                "scores":self.secondary,"paired":self.paired,"used_for_selection":False})
            self.files.json("RESULT.json",{"schema":"wsp-known-source-excluded32-three-endpoint-v1",
                "scientific_key":self.config["key"],"phase":"H","completed":success,
                "completed_endpoints":self.completed_arms,"fixed_endpoints":list(ARMS),"arm_records":self.arm_records,
                "predeclared_primary":None if self.paired is None else self.paired["predeclared_primary"],
                "author_prefix_secondary_scores":self.primary,"strict_scores_all_formats":self.secondary,
                "WikiText_PPL":self.ppl_results,"endpoint_budgets":self.endpoint_budgets,
                "restorations":self.restorations,"final_behavior_restoration":self.restoration,
                "failure":self.failure,"operations":costs["operations"],"new_editor_or_DAG_calls":0,
                "new_training":0,"all_history_or_pretraining_novelty_claimed":False,
                "known_source_exclusion_entities":160,"selected_new_entities":32,
                "original_B_and_D8_results_not_revised":True,"candidate_acceptance_performed":False,
                "selected_best_endpoint":None,"production_model_published":False,"live_service_changed":False})
        return 0 if success else 2


def main():
    require(len(sys.argv) == 4, "worker_arguments")
    config_path, output, work = map(Path, sys.argv[1:])
    config = json.loads(config_path.read_bytes())
    require(set(config["worker_sources"]) == {"worker_common.py", "public_support.py", "scoring.py", "candidate_words.py",
        "candidate_binding.py", "validation_worker.py", "benchmark_contract.py", "tokenizer_contract.py"}, "validation_source_closure")
    return Validator(config, output, work).execute()


if __name__ == "__main__":
    raise SystemExit(main())
