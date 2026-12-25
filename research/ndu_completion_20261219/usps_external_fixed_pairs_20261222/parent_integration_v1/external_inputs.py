"""Pinned saved inputs shared by child and parent; no model, RNG, AD or exp/log here."""
import hashlib
import json
import math
from pathlib import Path
import struct
from baseline_io import Reads
from exact_cost import need
from e96_saved_roles import words, PARAMETERS, WIDTHS, MEMBERS

SELECTED = ((7103, 4), (8207, 6), (9301, 4))
PAIR_PIN = dict(bytes=23389, sha256="af312a861b20a85b76df4b555a22c06043047edaf84b0595853f3db1c3643145")
LEGACY_PIN = dict(bytes=4839, sha256="c15cd7684fd324a2e7ad1db71af4a97a0e73f377071280789cb6b21eecd0fd5c")
RAW_PIN = dict(bytes=6579383, sha256="3771e9dd6ba685185f89867b6e249233dd74652389f263963b3b741e994b034f")
INDEX_FREEZE = "dd76c524941a3ab3e9ae987211f0e347a99bde0755268dae4923430a5e250ff8"
CAPS = dict(input_file_read_attempts=64, input_file_read_returned=64, input_bytes_read=64 << 20,
    NPZ_open_attempts=4, NPZ_open_returned=4, NPY_member_read_attempts=10,
    NPY_member_read_returned=10, NPY_uncompressed_bytes_read=2 << 20)
LAYOUTS = {"x.npy": ("<f8", (512, 128)), "target.npy": ("<f8", (512, 64)),
           "labels.npy": ("<i8", (512,)), "ids.npy": ("<i8", (512,))}


def hp(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def actual_h(value):
    need(type(value) is dict and type(value["exit_code"]) is int and value["exit_code"] == 0
        and all(value[k] is True for k in
            ("complete", "durable", "terminal_confirmed", "stdout_eof", "stderr_eof"))
        and type(value["job_id"]) is str and 0 < len(value["job_id"]) <= 128
        and type(value["request_digest"]) is str and len(value["request_digest"]) == 64
        and all(c in "0123456789abcdef" for c in value["request_digest"]),
        "actual_root_verified_complete_H_not_future_template")


class Inputs:
    def __init__(self, root, checkpoint):
        self.root, self.checkpoint = Path(root), checkpoint
        self.reads = Reads(checkpoint, CAPS)
        self.raw, self.events, self.values, self.tables, self.bindings = {}, [], {}, {}, {}
        self.loaded = self.finished = False

    def read(self, key, pin):
        need(key not in self.raw and len(self.raw) < 32
             and set(pin) >= {"path", "bytes", "sha256"}
             and type(pin["bytes"]) is int and 0 < pin["bytes"] <= 8 << 20,
             "finite_unique_whole_input")
        expected = {k: pin[k] for k in ("bytes", "sha256")}
        raw, observed = self.reads.read(pin["path"], expected, 8 << 20)
        self.raw[key] = (dict(path=pin["path"], **observed), raw)
        self.events.append(dict(key=key, **self.raw[key][0]))
        return raw

    def document(self, key, pin):
        return json.loads(self.read(key, pin))

    def load(self, config):
        need(not self.raw and config["schema"] == "ndu.external-evaluation-inputs.v1",
             "fresh_frozen_external_input_configuration")
        for name in ("acquisition_H", "exposure_H", "cohort_H"):
            actual_h(config[name])
        self.selection = self.document("selection", dict(path=str(self.root/"FIXED_MODEL_PAIRS.json"), **PAIR_PIN))
        self.legacy = self.document("legacy", dict(path=str(self.root/"SOURCE_BINDINGS.json"), **LEGACY_PIN))
        need(self.selection["schema"] == "ndu.fixed-accepted-three-before-external-inputs.v1"
            and self.selection["new_parameter_selection"] is False
            and self.selection["dataset_read_for_new_selection"] is False
            and [(v["seed"], v["k"]) for v in self.selection["seeds"]] == list(SELECTED),
            "original_three_candidates_precede_new_external_data")
        self.read("raw_archive", dict(path=config["raw_archive"]["path"], **RAW_PIN))
        need({k: config["raw_archive"][k] for k in RAW_PIN} == RAW_PIN, "actual_official_archive_identity")
        index = self.document("index", config["exposure_index"])
        index_result = self.document("index_result", config["exposure_result"])
        index_mf = self.document("index_manifest", config["exposure_manifest"])
        need(index_result["complete"] is True and index_result["first_error"] is None
            and index_result["errors"] == [] and index_result["source_before_equal"] is True
            and index_result["source_after_equal"] is True
            and index_result["source_freeze_identity"]["sha256"] == INDEX_FREEZE
            and index_result["output_files"]["KNOWN_EXPOSURE_INDEX.json"] == hp(self.raw["index"][1])
            and index_mf["schema"] == "ndu.known-exposure-index.output-manifest.v1"
            and index_mf["files"]["RESULT.json"] == hp(self.raw["index_result"][1])
            and index_mf["files"]["KNOWN_EXPOSURE_INDEX.json"] == hp(self.raw["index"][1])
            and index["all_declared_sources_complete"] is True
            and index["source_before_and_after_equal"] is True
            and index["rows_by_domain"] == dict(digits_all_1797=1797, external_optdigits_3823=3823,
                usps_test_2007=2007, current_training_512=512),
            "complete_known_sources_not_private_history_proof")
        receipt = self.document("cohort_receipt", config["cohort_receipt"])
        prepared = self.document("cohort_result", config["cohort_result"])
        cohort_mf = self.document("cohort_manifest", config["cohort_manifest"])
        cohort_raw = self.read("cohort", config["cohort"])
        need(prepared["schema"] == "ndu.usps-train.cohort-preparation-result.v1"
            and prepared["complete"] is True and prepared["first_error"] is None
            and prepared["source_before_equal"] is prepared["source_after_equal"] is True
            and prepared["raw_archive"] == RAW_PIN
            and prepared["exposure_index"] == hp(self.raw["index"][1])
            and prepared["outputs"]["COHORT.npz"] == hp(cohort_raw)
            and prepared["outputs"]["COHORT_RECEIPT.json"] == hp(self.raw["cohort_receipt"][1])
            and cohort_mf["schema"] == "ndu.usps-train.cohort-output-manifest.v1"
            and cohort_mf["files"]["RESULT.json"] == hp(self.raw["cohort_result"][1])
            and cohort_mf["files"]["COHORT.npz"] == hp(cohort_raw)
            and cohort_mf["files"]["COHORT_RECEIPT.json"] == hp(self.raw["cohort_receipt"][1])
            and set(cohort_mf["files"]) == {"COHORT.npz", "COHORT_RECEIPT.json", "RESULT.json"}
            and prepared["errors"] == [],
            "cohort_preparation_complete_before_any_model")
        need(receipt["schema"] == "ndu.usps-train.first512-cohort.v1"
            and receipt["source_rows"] == 7291 and receipt["selected_raw_rows"] == [0, 512]
            and receipt["selected_count"] == 512 and receipt["unused_source_rows"] == 6779
            and receipt["replacement_rows"] == receipt["known_exact_duplicates"] == 0
            and receipt["score_based_selection"] is receipt["real_holdout_qualified"] is False
            and receipt["private_historical_exposure_certified"] is receipt["writer_disjointness_certified"] is False,
            "predeclared_first512_no_replacement_or_unseen_claim")
        self.values, self.member_pins = self.reads.selected(cohort_raw, set(LAYOUTS), LAYOUTS, self.checkpoint)
        ids = list(struct.unpack("<512q", self.values["ids.npy"]))
        labels = list(struct.unpack("<512q", self.values["labels.npy"]))
        need(ids == list(range(4000000, 4000512)) and all(0 <= v < 10 for v in labels),
             "actual_external_order_and_labels")
        hashes = {key: hashlib.sha256(self.values[name]).hexdigest() for key, name in
            (("x_sha256", "x.npy"), ("target_sha256", "target.npy"),
             ("label_sha256", "labels.npy"), ("input_order_sha256", "ids.npy"))}
        need(all(receipt[k] == v for k, v in hashes.items()), "cohort_array_level_identity")
        row_hashes = []
        for row in range(512):
            self.checkpoint()
            xraw = self.values["x.npy"][1024*row:1024*(row+1)]
            target = struct.unpack_from("<64d", self.values["target.npy"], 512*row)
            public = struct.unpack("<128d", xraw)
            mask = tuple(float((i//8+i%8)%2 == 0) for i in range(64))
            need(all(math.isfinite(v) and 0 <= v <= 1 for v in target+public)
                and public[64:] == mask and public[:64] == tuple(target[i]*mask[i] for i in range(64)),
                "same_fixed_checkerboard_observation_not_new_noise")
            row_hashes.append(hashlib.sha256(xraw).hexdigest())
        self.read("original_parent_result", self.selection["source_result"])
        search = self.document("original_search", self.selection["source_search"])
        need(search["complete"] is True and search["failed"] is None, "complete_original_training_search")
        for saved in self.selection["seeds"]:
            seed, k = saved["seed"], saved["k"]
            need(search["seeds"][str(seed)]["selected_k"] == k
                and self.legacy["models"][str(seed)]["checkpoint"] == saved["checkpoint"],
                "fixed_actual_selected_k_and_checkpoint")
            self.read(str(seed)+"/checkpoint", saved["checkpoint"])
            proposed = self.document(str(seed)+"/proposal", saved["proposal"])
            roles = self.document(str(seed)+"/roles", saved["roles"])
            raw = self.read(str(seed)+"/candidate", saved["candidate_npz"])
            need(proposed["schema"] == "hepta.e96.robust-vertex.word-slot.v1"
                and proposed["seed"] == seed and proposed["k"] == k and proposed["qualified"] is True
                and len(proposed["actual_steps"]) == 96
                and roles["original_identity"] == saved["baseline_role_identity"]
                and roles["candidate_identity"] == saved["expected_candidate_role_identity"]
                and roles["current_identity"] == roles["original_identity"]
                and len(roles["original_identity"]) == 21,
                "saved_complete_model_and_word_candidate")
            arrays, members = self.reads.selected(raw, set(MEMBERS),
                {n: ("<f8", (w,)) for n, w in zip(MEMBERS, WIDTHS, strict=True)}, self.checkpoint)
            expected = dict(roles["original_identity"])
            for name, width, member, prefix in zip(PARAMETERS, WIDTHS, MEMBERS, ("old", "new"), strict=True):
                before = words(need, proposed[prefix+"_original_bias_hex"], width)
                after = words(need, proposed[prefix+"_proposed_bias_hex"], width)
                need(expected["parameter::"+name] == dict(shape=[width], dtype="torch.float64",
                    sha256=hashlib.sha256(before).hexdigest()) and arrays[member] == after
                    and hashlib.sha256(after).hexdigest() == proposed[prefix+"_candidate_bias_sha256"],
                    "original_and_retained_candidate_raw_words")
                expected["parameter::"+name] = dict(shape=[width], dtype="torch.float64",
                    sha256=hashlib.sha256(after).hexdigest())
            need(expected == roles["candidate_identity"], "only_fixed_two_bias_roles_changed")
            self.tables[seed] = proposed
            self.bindings[str(seed)] = dict(schema="ndu.external-fixed-pair.v1", seed=seed, selected_k=k,
                baseline_model_identity=roles["original_identity"], candidate_model_identity=expected,
                input_identity=hashes, row_public_sha256=row_hashes, input_ids=ids, epsilon=[1, 512], eta=5)
        self.loaded = True
        return self.values, self.tables, self.bindings

    def finish(self):
        need(self.loaded and not self.finished, "complete_once_input_final_read")
        for key, (pin, original) in self.raw.items():
            self.checkpoint()
            observed, _ = self.reads.read(pin["path"], {k: pin[k] for k in ("bytes", "sha256")}, 8 << 20)
            need(observed == original, "whole_original_inputs_unchanged:"+key)
        self.reads.require_closed()
        need(self.reads.actual["input_file_read_returned"] == 2*len(self.raw)
            and self.reads.actual["NPZ_open_returned"] == 4
            and self.reads.actual["NPY_member_read_returned"] == 10, "exact_admission_read_counts")
        self.finished = True

    def report(self):
        return dict(schema="ndu.external-input-admission.v1", loaded=self.loaded, complete=self.finished,
            source_files=list(self.events), IO=self.reads.report(), new_model_AD_exp_log_calls=0,
            fixed_three_pairs=[list(v) for v in SELECTED], real_holdout_qualified=False)
