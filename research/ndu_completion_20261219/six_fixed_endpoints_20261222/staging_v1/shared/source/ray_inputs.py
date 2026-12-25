"""Pinned ray k0 candidates and original training bytes; no new optimizer or word formation."""
import hashlib
import json
from pathlib import Path
from exact_cost import need
from e96_saved_roles import words, PARAMETERS, WIDTHS
from ray_training_arrays import TrainingReads

SELECTED = ((7103, 0), (8207, 0), (9301, 0))
PAIR_PIN = dict(bytes=23389, sha256="af312a861b20a85b76df4b555a22c06043047edaf84b0595853f3db1c3643145")
LEGACY_PIN = dict(bytes=4839, sha256="c15cd7684fd324a2e7ad1db71af4a97a0e73f377071280789cb6b21eecd0fd5c")
DATA_PIN = dict(bytes=101091, sha256="1acfc1baaf0c969c411521ea559f0c4526ea7c4b30f273c40efb4dbaec986c47")
RAY_SOURCE = dict(bytes=3968, sha256="0c52f6acea09bc9a90e625ac3e902d892b47b1d7ed84a15919313b700fbfcd6a")
CAPS = dict(input_file_read_attempts=64, input_file_read_returned=64, input_bytes_read=64 << 20,
    NPZ_open_attempts=1, NPZ_open_returned=1, NPY_member_read_attempts=4,
    NPY_member_read_returned=4, NPY_uncompressed_bytes_read=2 << 20)


def hp(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def closed_ray(status, dispatch, expected, profile):
    job = dispatch["start_response"]["job"]
    need(status["job_id"] == job["id"] == expected["job_id"]
        and job["request_digest"] == expected["request_digest"]
        and type(status["exit_code"]) is int and status["exit_code"] == 0
        and status["state"] == "succeeded"
        and all(status[k] is True for k in
            ("output_complete", "output_durable", "terminal_publication_confirmed"))
        and all(status[k] is False for k in ("cancelled", "timed_out", "automatic_retry"))
        and job["host"] == dispatch["request"]["host"] == "rog"
        and dispatch["request"]["args"][-3] == profile,
        "same_completed_actual_ray_H_and_fixed_profile")
    for stream in ("stdout", "stderr"):
        need(status["log_synced"][stream] is True and status["log_truncated"][stream] is False
            and status["log_errors"][stream] is None
            and status["log_bytes"][stream]["seen"] == status["log_bytes"][stream]["stored"],
            "whole_durable_original_ray_stream")


class Inputs:
    def __init__(self, root, checkpoint):
        self.root, self.checkpoint = Path(root), checkpoint
        self.reads = TrainingReads(checkpoint, CAPS)
        self.raw, self.events, self.values, self.tables, self.bindings = {}, [], {}, {}, {}
        self.loaded = self.finished = False

    def read(self, key, pin):
        need(key not in self.raw and len(self.raw) < 32
            and set(pin) >= {"path", "bytes", "sha256"}
            and type(pin["bytes"]) is int and 0 < pin["bytes"] <= 8 << 20,
            "finite_unique_whole_ray_input")
        raw, observed = self.reads.read(pin["path"], {k:pin[k] for k in ("bytes","sha256")}, 8 << 20)
        self.raw[key] = (dict(path=pin["path"], **observed), raw)
        self.events.append(dict(key=key, **self.raw[key][0]))
        return raw

    def document(self, key, pin):
        return json.loads(self.read(key, pin))

    def own(self, key, filename, pin):
        return self.document(key, dict(path=str(self.root/filename), **pin))

    def load(self, config):
        need(not self.raw and config["schema"] == "ndu.fixed-training-ray-inputs.v1"
            and config["coefficient_profile"] in ("old", "sharp_quarter")
            and config["fixed_pairs"] == [list(v) for v in SELECTED],
            "one_frozen_profile_three_k0_points")
        self.config, self.profile = config, config["coefficient_profile"]
        self.selection = self.own("baseline_roles", "FIXED_MODEL_PAIRS.json", PAIR_PIN)
        self.legacy = self.own("legacy", "SOURCE_BINDINGS.json", LEGACY_PIN)
        need(self.selection["schema"] == "ndu.fixed-accepted-three-before-external-inputs.v1"
            and self.selection["new_parameter_selection"] is False
            and [v["seed"] for v in self.selection["seeds"]] == [s for s,_ in SELECTED],
            "existing_full21_baseline_metadata_only")
        status = self.own("ray_H", "RAY_H_STATUS.json", config["ray_H_status"])
        dispatch = self.own("ray_dispatch", "RAY_DISPATCH.json", config["ray_dispatch"])
        closed_ray(status, dispatch, config["actual_ray_H"], self.profile)
        manifest = self.document("ray_manifest", config["ray_manifest"])
        result = self.document("ray_result", config["ray_result"])
        study = result["study"]
        need(manifest["schema"] == "hepta.e96.nominal-PSD-ray.files.v1"
            and manifest["files"]["RESULT.json"] == hp(self.raw["ray_result"][1])
            and result["schema"] == "hepta.e96.nominal-PSD-ray.result.v1"
            and result["passed"] is True and result["primary_failure"] is None
            and result["source_manifest"] == RAY_SOURCE
            and result["source_before_after_equal"] is result["runtime_before_after_equal"] is True
            and result["inputs"]["before"] == result["inputs"]["after"]
            and result["coefficient_profile"] == result["stage"] == self.profile
            and study["coefficient_profile"] == self.profile
            and study["complete"] is study["passed"] is study["all_slots_qualified"] is True
            and study["completed_word_forms"] == study["completed_independent_word_checks"] == 24
            and study["qualified_slots"] == 24 and study["unrun_slots"] == 0
            and study["eta"] == 5 and study["epsilon"] == [1,512]
            and study["radius"] == [1,16] and study["k"] == list(range(8))
            and result["actual_endpoint_feasibility"] is study["actual_endpoint_feasibility"] is None
            and result["actual_nine_gates_evaluated"] is study["actual_nine_gates_evaluated"] is False
            and result["progress"]["primary_failure"] is None
            and result["progress"]["cleanup_failures"] == [],
            "complete_actual_word_formation_is_not_a_physical_endpoint")
        need({k:self.legacy["data"][k] for k in DATA_PIN} == DATA_PIN, "original_training_archive")
        raw = self.read("training", self.legacy["data"])
        self.values, ids, row_hashes = self.reads.training_arrays(raw)
        hashes = {key:hashlib.sha256(self.values[name]).hexdigest() for key,name in
            (("x_sha256","x.npy"), ("target_sha256","target.npy"),
             ("label_sha256","labels.npy"), ("input_order_sha256","ids.npy"))}
        baseline_rows = {v["seed"]:v for v in self.selection["seeds"]}
        need(set(config["seeds"]) == {str(s) for s,_ in SELECTED}, "only_three_fixed_seed_sources")
        for seed,k in SELECTED:
            self.checkpoint()
            pins, baseline = config["seeds"][str(seed)], baseline_rows[seed]
            checkpoint = self.legacy["models"][str(seed)]["checkpoint"]
            need(checkpoint == baseline["checkpoint"], "same_original_STEP600_source")
            self.read(str(seed)+"/checkpoint", checkpoint)
            original = self.document(str(seed)+"/original_words", pins["original_words"])
            form = self.document(str(seed)+"/form", pins["form"])
            check = self.document(str(seed)+"/check", pins["check"])
            form_name, check_name = "S"+str(seed)+"_k0_form.json", "S"+str(seed)+"_k0_check.json"
            form_pin, check_pin = hp(self.raw[str(seed)+"/form"][1]), hp(self.raw[str(seed)+"/check"][1])
            stored = study["seed_outcomes"][str(seed)]
            selected = stored["slots"][0]
            need(stored["complete"] is True and len(stored["slots"]) == 8
                and [v["k"] for v in stored["slots"]] == list(range(8))
                and selected["k"] == k and selected["qualified"] is True
                and selected["form"] == dict(file=form_name,identity=form_pin)
                and selected["check"] == dict(file=check_name,identity=check_pin)
                and manifest["files"][form_name] == form_pin and manifest["files"][check_name] == check_pin
                and check["source_form"] == selected["form"]
                and result["inputs"]["before"][str(seed)+"/original_words"] ==
                    hp(self.raw[str(seed)+"/original_words"][1]),
                "k0_is_the_fixed_actual_form_check_and_original_word_source")
            slot = form["slot"]
            proposed = slot["reference_slot"]
            need(form["schema"] == "hepta.e96.nominal-PSD-ray.saved-word-form.v1"
                and form["coefficient_profile"] == self.profile
                and slot["schema"] == "hepta.e96.nominal-PSD-ray.word.v1"
                and slot["seed"] == seed and slot["k"] == k
                and slot["complete"] is slot["qualified"] is True
                and form["observation"]["complete"] is form["observation"]["qualified"] is True
                and form["observation"]["status"] == "formed"
                and check["schema"] == "hepta.e96.nominal-PSD-ray.saved-word-check.v1"
                and check["coefficient_profile"] == self.profile and check["seed"] == seed and check["k"] == k
                and check["complete"] is check["qualified"] is True
                and check["independent_full_2048_rows"] is check["independent_nominal_pixel_512_rows"] is True
                and check["observation"]["complete"] is True and check["observation"]["status"] == "verified"
                and check["actual_endpoints_evaluated"] is False
                and slot["actual_nine_gates_evaluated"] is False
                and slot["actual_endpoint_feasibility"] is None,
                "existing_actual_form_and_independent_check_before_new_model")
            need(proposed["schema"] == "hepta.e96.robust-vertex.word-slot.v1"
                and proposed["seed"] == seed and proposed["k"] == k and proposed["qualified"] is True
                and proposed["input_ids"] == ids and proposed["eta"] == 5 and proposed["epsilon"] == [1,512]
                and len(proposed["actual_steps"]) == 96 and proposed["reference_rows_checked"] == 2048
                and proposed["all_original_rows_rechecked_on_actual_stored_step"] is True
                and original["seed"] == seed and original["parameter_changes"] == original["new_model_calls"] == 0
                and original["original_checkpoint_pin"] == {n:checkpoint[n] for n in ("bytes","sha256")},
                "unchanged_reference_slot_on_identical_training_contexts")
            expected = dict(baseline["baseline_role_identity"])
            need(len(expected) == 21, "full21_original_roles")
            for name,width,prefix in zip(PARAMETERS,WIDTHS,("old","new"),strict=True):
                before = words(need,proposed[prefix+"_original_bias_hex"],width)
                after = words(need,proposed[prefix+"_proposed_bias_hex"],width)
                need(proposed[prefix+"_original_bias_hex"] == original[prefix+"_bias_hex"]
                    and expected["parameter::"+name] == original[prefix+"_role"] ==
                        dict(shape=[width],dtype="torch.float64",sha256=hashlib.sha256(before).hexdigest())
                    and hashlib.sha256(after).hexdigest() == proposed[prefix+"_candidate_bias_sha256"],
                    "canonical_exact_original_and_candidate_bias_words")
                expected["parameter::"+name] = dict(shape=[width],dtype="torch.float64",
                    sha256=hashlib.sha256(after).hexdigest())
            self.tables[seed] = proposed
            self.bindings[str(seed)] = dict(schema="ndu.fixed-training-ray-pair.v1",
                coefficient_profile=self.profile, seed=seed, selected_k=k,
                baseline_model_identity=baseline["baseline_role_identity"], candidate_model_identity=expected,
                input_identity=hashes, row_public_sha256=row_hashes, input_ids=ids,
                epsilon=[1,512], eta=5, actual_form=form_pin, actual_check=check_pin,
                ray_H=dict(config["actual_ray_H"]), new_parameter_selection=False)
        self.loaded = True
        return self.values,self.tables,self.bindings

    def finish(self):
        need(self.loaded and not self.finished, "complete_once_ray_input_final_read")
        for key,(pin,original) in self.raw.items():
            self.checkpoint()
            observed,_ = self.reads.read(pin["path"], {k:pin[k] for k in ("bytes","sha256")}, 8 << 20)
            need(observed == original, "whole_ray_inputs_unchanged:"+key)
        self.reads.require_closed()
        need(len(self.raw) == 19 and self.reads.actual["input_file_read_returned"] == 38
            and self.reads.actual["NPZ_open_returned"] == 1
            and self.reads.actual["NPY_member_read_returned"] == 4, "exact_ray_admission_read_counts")
        self.finished = True

    def report(self):
        return dict(schema="ndu.fixed-training-ray-input-admission.v1", loaded=self.loaded, complete=self.finished,
            source_files=list(self.events), IO=self.reads.report(), new_model_AD_exp_log_calls=0,
            fixed_three_pairs=[list(v) for v in SELECTED], no_new_normalization_or_noise=True,
            scope="Original training bytes and six prechosen k0 points; no new word verification or selection.")
