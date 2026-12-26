"""Fixed 64 x 8 context groups; existing owner callbacks perform all I/O.

Each context is INTENT -> full actual laws/reward -> AUDIT + SCORE -> COMMIT.
No next context starts without that COMMIT's whole-byte readback. An uncommitted
or partial context is never automatically rerun, skipped, or replaced.
"""
import copy
import hashlib
import json
import struct
import time
from single_path_support import need
from single_law_graph import new_law_work
from single_law_complete import enumerate_law
from holdout_at_reward import ARMS, new_record as new_reward, evaluate, new_factor, make_factor, factor_bounds
from holdout_at_budget import (COUNT, GROUP_SIZE, GROUPS, FIRST_ID, begin_context,
                               collect_context, validate_resume, validate_binding)
from holdout_at_storage import (CAPS as FILE_CAPS, new_work as new_serial,
                               encoded, write_verified, pack_audit, compact_scores)
from canonical_reward_compare import compare_contexts, new_compare_work


def new_group_record():
    return dict(schema="hepta.usps-next512.fixed-group.v1", complete=False, group=None,
        first_error=None, secondary_errors=[], active_context=None, completed_contexts=[],
        serialization=new_serial(), binding_hash_bytes=0, checkpoint_pin=None,
        model_calls_not_retried=True, full_batched_tree_calls=0, random_draws=0,
        training_updates=0, reverse_calls=0, wall_limit_seconds=None, physical_cost=None)


def digest(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def group_boundary(book, group_number):
    need(type(group_number) is int and 0 <= group_number < GROUPS
         and group_number * GROUP_SIZE <= book["committed"] < (group_number + 1) * GROUP_SIZE,
         "predeclared_group_and_complete_prefix")
    return (group_number + 1) * GROUP_SIZE


def binding_digest(binding):
    # Small fixed source/input/18-parameter/3-buffer identity, never an assumed old aggregate pin.
    raw = (json.dumps(binding, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    need(len(raw) <= 8192, "bounded_complete_binding")
    return digest(raw), len(raw)


def cumulative(book):
    keys = ("context_slots_reserved", "context_output_bytes_reserved",
            "context_serial_bytes_reserved", "context_document_slots_reserved", "network", "auxiliary", "reward", "path_calls_started",
            "path_calls_returned", "factor_products", "union_exp_started", "union_exp_returned")
    return copy.deepcopy({k: book[k] for k in keys})


def run_group(prepared, data, binding, book, group_number, write_owned, *, record, deadline):
    try:
        need(type(record) is dict and record == new_group_record(), "fresh_fixed_group_record")
        validate_resume(book, binding)
        need(getattr(write_owned, "output_namespace", None) == binding["output_namespace"],
             "original_owner_bound_context_namespace")
        end = group_boundary(book, group_number)
        record["group"] = group_number
        policies, publics, expected = prepared
        need(len(publics) == COUNT and data["ids"].tolist() == list(range(FIRST_ID, FIRST_ID + COUNT))
             and expected["mean600"]["parameter_identity"] == binding["mean_parameters"]
             and expected["mean600"]["buffers"] == binding["mean_buffers"],
             "fixed_prepared_models_and_actual_public_IDs")
        source_binding, n = binding_digest(binding)
        record["binding_hash_bytes"] += n
        if book["factor"] is None:
            need(book["committed"] == 0 and book["factor_pin"] is None, "one_initial_common_factor")
            book["factor"] = new_factor()
            make_factor(book["factor"], deadline)
            raw, pin = encoded(book["factor"], "factor", record["serialization"], deadline)
            book["factor_pin"] = write_verified(write_owned, "FACTOR.json", raw, pin)
        else:
            factor_bounds(book["factor"])
            need(type(book["factor_pin"]) is dict, "authenticated_persisted_common_factor")
        while book["committed"] < end:
            index, identity = book["committed"], FIRST_ID + book["committed"]
            begin_context(book, index, deadline)
            context = dict(index=index, identity=identity, groups=[], group_pins=[], reward=None,
                           phase="intent", error=None, audit_pin=None, score_pin=None, commit_pin=None)
            record["active_context"] = context
            metadata = dict(index=index, identity=identity, group=group_number,
                source_binding=source_binding, factor_pin=book["factor_pin"],
                output_namespace=binding["output_namespace"],
                original_training_C512=False, prospective_external_block=[512, 1024],
                real_holdout_qualified=False, model_dispatch_repeated=False)
            intent = dict(schema="hepta.usps-next512.context-intent.v1", metadata=metadata,
                previous_commit=None if index == 0 else book["commits"][-1]["commit"],
                endpoint_order=list(ARMS), original_model_expected=expected["mean600"],
                reservations_before_any_model=cumulative(book), automatic_retry=False)
            raw, pin = encoded(intent, "intent", record["serialization"], deadline)
            context["intent_pin"] = write_verified(write_owned, "INTENT_%04d.json" % index, raw, pin)
            public = publics[index]
            public_raw = public.detach().numpy().tobytes(order="C")
            need(len(public_raw) == 1024 and public_raw == data["x"][index:index + 1].tobytes(order="C"),
                 "actual_public_words_before_three_laws")
            context["public_pin"] = digest(public_raw)
            record["binding_hash_bytes"] += 1024
            context["phase"] = "actual_three_positive_laws"
            for arm in ARMS:
                group = dict(schema="hepta.canonical-single-path-law.group.v1", policy="mean600",
                    arm=arm, index=index, identity=identity, status="started", error=None,
                    work=new_law_work(), law=None)
                context["groups"].append(group)
                try:
                    group["law"] = enumerate_law(policies, public, "mean600", work=group["work"],
                        deadline=deadline, at_control=None if arm == "old_mean" else arm)
                    group["status"] = "law_complete"
                except BaseException as error:
                    group["status"] = "failed"
                    group["error"] = dict(type=type(error).__name__, message=str(error)[:1000])
                    raise
                _, law_pin = encoded(group, "law", record["serialization"], deadline)
                context["group_pins"].append(law_pin)
            # Targets and labels enter only after all three actual output laws have returned.
            target_raw = data["target"][index].tobytes(order="C")
            label = int(data["labels"][index])
            label_raw = struct.pack("<q", label)
            need(len(target_raw) == 512 and 0 <= label < 10, "fixed_scoring_target_label")
            target_pin, label_pin = digest(target_raw), digest(label_raw)
            record["binding_hash_bytes"] += 520
            target_words = tuple(float(v).hex() for v in data["target"][index].tolist())
            bindings = [dict(law_sha256=p["sha256"],
                canonical_freeze_sha256=binding["source_freeze_sha256"],
                input_archive_sha256=binding["cohort_sha256"],
                public_sha256=context["public_pin"]["sha256"],
                target_sha256=target_pin["sha256"], label_sha256=label_pin["sha256"],
                index=index, identity=identity) for p in context["group_pins"]]
            context["phase"], context["reward"] = "union_reward", new_reward()
            evaluate(context["groups"], target_words, label, bindings, book["factor"],
                     record=context["reward"], deadline=deadline)
            collect_context(book, context["groups"], context["reward"])
            need(book["active"]["fully_reconciled"], "complete_context_work_before_commit")
            context["phase"] = "owned_audit_and_score_write"
            audit = pack_audit(context["groups"], context["reward"], context["group_pins"], metadata)
            raw, pin = encoded(audit, "audit", record["serialization"], deadline)
            context["audit_pin"] = write_verified(write_owned, "AUDIT_%04d.json" % index, raw, pin)
            scores = compact_scores(context["reward"], dict(metadata, audit_pin=pin))
            raw, pin = encoded(scores, "score", record["serialization"], deadline)
            context["score_pin"] = write_verified(write_owned, "SCORE_%04d.json" % index, raw, pin)
            context["phase"] = "owned_commit_write"
            commit = dict(schema="hepta.usps-next512.context-commit.v1", metadata=metadata,
                intent=context["intent_pin"], audit=context["audit_pin"], score=context["score_pin"],
                previous_commit=None if index == 0 else book["commits"][-1]["commit"],
                committed_after=index + 1, complete=True, scientific_totals=cumulative(book),
                outer_source_epoch_finalization="separate mandatory original-owner gate")
            raw, pin = encoded(commit, "commit", record["serialization"], deadline)
            context["commit_pin"] = write_verified(write_owned, "COMMIT_%04d.json" % index, raw, pin)
            row = dict(index=index, identity=identity, group=group_number, audit=context["audit_pin"],
                       score=context["score_pin"], commit=context["commit_pin"])
            book["commits"].append(row)
            book["committed"] += 1
            book["active"]["output_commit_returned"] = True
            book["active"] = None
            record["completed_contexts"].append(dict(row, positive_union=context["reward"]["positive_union"],
                old_zero_anchors=context["reward"]["old_zero_anchors"],
                calls=[g["work"]["calls_returned"] for g in context["groups"]]))
            record["active_context"] = None
            del context, audit, scores, raw, group
        validate_resume(book, binding)
        raw, pin = encoded(book, "checkpoint", record["serialization"], deadline)
        record["checkpoint_pin"] = write_verified(write_owned, "CHECKPOINT_G%02d.json" % group_number, raw, pin)
        record["complete"] = True
        return record
    except BaseException as error:
        primary = dict(type=type(error).__name__, message=str(error)[:1000])
        record["first_error"] = primary
        if book.get("first_error") is None:
            book["first_error"] = dict(primary)
        context = record.get("active_context")
        if context is not None:
            context["error"] = dict(primary)
            if book.get("active") is not None and not book["active"]["scientific_account_collected"]:
                try:
                    collect_context(book, context["groups"], context["reward"])
                except BaseException as secondary:
                    record["secondary_errors"].append(dict(type=type(secondary).__name__, message=str(secondary)[:1000]))
        raise


def new_fold_record():
    return dict(schema="hepta.usps-next512.all-vertices.v1", complete=False, first_error=None,
        score_reads=0, score_bytes=0, score_hash_bytes=0, comparisons=[],
        serialization=new_serial(), output_pin=None, new_model_calls=0,
        new_exp_calls=0, new_log_calls=0, population_generalization_certified=False)


def fold_saved(book, binding, read_owned_score, write_owned, *, record, deadline):
    """Only authenticated compact projections; no repeated law, model, or quantizer."""
    try:
        need(type(record) is dict and record == new_fold_record(), "fresh_all_vertex_fold")
        validate_resume(book, binding)
        need(book["committed"] == COUNT and callable(read_owned_score), "all512_committed_before_fold")
        need(getattr(write_owned, "output_namespace", None) == binding["output_namespace"]
             and getattr(read_owned_score, "output_namespace", None) == binding["output_namespace"],
             "original_owner_bound_context_namespace")
        factor_bounds(book["factor"])
        need(type(book["factor_pin"]) is dict, "saved_common_factor_pin")
        book["fold_started"] = True
        source_binding, _ = binding_digest(binding)
        by_arm = [[] for _ in ARMS]
        for index, receipt in enumerate(book["commits"]):
            need(time.monotonic() < deadline and 0 < receipt["score"]["bytes"] <= FILE_CAPS["score"],
                 "bounded_saved_score")
            raw = read_owned_score("SCORE_%04d.json" % index, receipt["score"], FILE_CAPS["score"])
            record["score_reads"] += 1
            record["score_bytes"] += len(raw)
            record["score_hash_bytes"] += len(raw)
            need(type(raw) is bytes and digest(raw) == receipt["score"]
                 and record["score_reads"] <= COUNT
                 and record["score_bytes"] <= COUNT * FILE_CAPS["score"], "exact_authenticated_score_bytes")
            saved = json.loads(raw)
            meta = saved["metadata"]
            need(saved["schema"] == "hepta.usps-next512.context-scores.v1"
                 and saved["unchanged_projection"] is True and len(saved["scores"]) == 3
                 and meta["index"] == index and meta["identity"] == FIRST_ID + index
                 and meta["group"] == index // GROUP_SIZE and meta["source_binding"] == source_binding
                 and meta["output_namespace"] == binding["output_namespace"]
                 and meta["audit_pin"] == receipt["audit"] and meta["factor_pin"] == book["factor_pin"]
                 and meta["original_training_C512"] is False
                 and meta["prospective_external_block"] == [512, 1024]
                 and meta["real_holdout_qualified"] is False, "fixed_actual_score_projection")
            for position, (arm, row) in enumerate(zip(ARMS, saved["scores"])):
                need(row["policy"] == arm and row["index"] == index and row["identity"] == FIRST_ID + index
                     and row["binding"]["canonical_freeze_sha256"] == binding["source_freeze_sha256"]
                     and row["binding"]["input_archive_sha256"] == binding["cohort_sha256"],
                     "score_profile_identity_before_fold")
                by_arm[position].append(row)
        ids = tuple(range(FIRST_ID, FIRST_ID + COUNT))
        # Both finite full-comparison reservations precede the first comparison.
        book["comparison_work"] = [new_compare_work(), new_compare_work()]
        record["reserved_comparison_expression_units"] = 2 * (12288 * COUNT + 4096)
        record["reserved_context_pairs"] = record["reserved_vertices"] = 2 * COUNT
        for position, arm in enumerate(ARMS[1:], 1):
            item = dict(arm=arm, reference="old_mean", result=None, work=book["comparison_work"][position - 1])
            record["comparisons"].append(item)
            item["result"] = compare_contexts(by_arm[0], by_arm[position], ids,
                                             work=item["work"], deadline=deadline)
            result = item["result"]
            upper = result["uniform_moment_ratio_upper"]
            item["uniform_strict_moment_improvement"] = (
                int(upper["numerator_hex"], 16) < int(upper["denominator_hex"], 16))
            item["all_vertex_strict_moment_improvement"] = (
                int(result["supports"]["moment"]["upper"]["numerator_hex"], 16) < 0)
            item["original_four_gates_pass"] = result["all_local_four_hard_upper_bounds_nonpositive"]
            item["raw_MAC_gate_pass"] = result["supports"]["raw_linear_mac"]["status"] == "certified_nonpositive"
            item["physical_feasibility"] = None
        need(record["score_reads"] == COUNT
             and all(w["completed"] and w["context_pairs_returned"] == w["vertices_returned"] == COUNT
                     for w in book["comparison_work"]), "complete_two_all512_comparisons")
        record["complete"] = True
        # A negative scientific outcome is retained; only integrity/operation errors fail this function.
        result = dict(schema="hepta.usps-next512.final-comparisons.v1", binding=binding,
            context_ids=list(ids), primary="omit_at", mechanistic_secondary="keep_at",
            reference="old_mean", epsilon=dict(numerator=1, denominator=512),
            comparisons=record["comparisons"], work=book["comparison_work"],
            original_training_C512=False, new_context_count=COUNT, favorable_result_required=False,
            real_holdout_qualified=False, target_used_for_action=False,
            physical_feasibility=None, unknown_costs=["selector/ticket", "loading", "nonlinear/scalar", "decoder/delivery"],
            comparison_scope="Frozen prospective external block; exact saved-word reward and fixed linear-MAC only.")
        raw, pin = encoded(result, "comparison", record["serialization"], deadline)
        record["output_pin"] = write_verified(write_owned, "ALL512_COMPARISONS.json", raw, pin)
        book["fold_complete"] = True
        return record
    except BaseException as error:
        record["complete"] = False
        record["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        if book.get("first_error") is None:
            book["first_error"] = dict(record["first_error"])
        raise
