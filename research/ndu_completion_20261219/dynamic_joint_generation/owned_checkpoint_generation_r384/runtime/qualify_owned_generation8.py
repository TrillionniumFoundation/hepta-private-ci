"""SOURCE_ONLY fixed owned-generation mechanism qualification; no training.

Eight distinct cases, plus one same-process original-guard reference inside E1.
No old request is resumed. The entry must admit CPU Torch/runtime and six inputs.
"""
from fractions import Fraction
import threading
from owned_generation import OwnedGeneration
from owned_epoch_core import _Epoch
from owned_epoch_support import need, thaw, Reply
from owned_epoch_parameters import PARAMETER_BYTES

MENU = (
    ("E0", "STOP and data-only ownership/pre-work refusals"),
    ("E1", "image24 then image0 and exact original-guard reference"),
    ("E2", "joint image0 speech127 and exhausted-budget refusal"),
    ("E3", "00 consumes tick then speech0 and exhausted-clock refusal"),
    ("E4", "wrong complete public binding before model construction"),
    ("E5", "controlled final parameter change rejects publication"),
    ("E6", "controlled publication partial commit preserves UNKNOWN"),
    ("E7", "controlled real generation-history partial commit"),
)


def _show(reply):
    need(type(reply) is Reply, "exact immutable public reply")
    return dict(status=reply.status, value=thaw(reply.value), error=thaw(reply.error))


def _data_only(value):
    if value is None or type(value) in (bool, int, str, bytes, float, Fraction):
        return
    need(type(value) is tuple, "immutable primitive/tuple public tree; no Tensor or mutable list")
    for item in value:
        _data_only(item)


def _count(candidate, key):
    return sum(report["work_completed"][key]
               for report in candidate["final_bill"]["reports"].values())


def _joined_words(candidate):
    return {kind: (tree["generation_history"], tree["current_fast_state_words"],
                   tree["current_decoder_words"], tree["memory_history"])
            for kind, tree in candidate["stream_evidence"].items()}


def _complete_checks(candidate, expected_success):
    need(candidate["mutable_model_handles_released"] is True and
         candidate["release_effect"] == "COMPLETED", "mutable handles released before any accepted reply")
    need(candidate["source_OPENING"] == candidate["source_CLOSING"] and
         not candidate["source_errors"], "full original source closure before/after")
    need(candidate["restore"]["status"] == "COMPLETE" and
         candidate["restore"]["tensors_validated"] == candidate["restore"]["tensors_copied"] == 48,
         "one complete48 original restore")
    reads = candidate["parameter_reads"]
    need(len(reads) == 144 and all(row["status"] == "COMPLETE_RAW" for row in reads),
         "96 original restore identities plus48 actual closing full words")
    need([row["phase"] for row in reads] ==
         ["RESTORE_SOURCE"]*48 + ["RESTORE_TARGET"]*48 + ["CLOSING"]*48,
         "all parameter word scans at admitted boundaries")
    need(candidate["meter"]["work_completed"]["parameter_word_copy_bytes"] == 3*PARAMETER_BYTES and
         candidate["meter"]["work_completed"]["parameter_word_hash_bytes"] == 3*PARAMETER_BYTES and
         candidate["meter"]["work_completed"]["parameter_comparison_bytes"] == 4*PARAMETER_BYTES and
         candidate["meter"]["work_completed"]["restore_copy_bytes"] == PARAMETER_BYTES,
         "exact boundary copy/hash/full-byte comparison work")
    for row in reads[:48]:
        need(row["raw"] == candidate["initial_parameter_words"][row["name"]],
             "actual retained initial full bytes")
    for row in reads[48:96]:
        need(row["raw"] is None and row["raw_reference"] in candidate["initial_parameter_words"] and
             row["deduplicated_after_full_bytes_comparison"], "restore byte dedup only after comparison")
    for tree in candidate["stream_evidence"].values():
        report = tree["report"]
        labels = [stage["label"] for event in report["events"] for stage in event["stages"]]
        if not candidate["reference_full_guard"]:
            need(not any(v.startswith("checkpoint-integrity:") for v in labels),
                 "no hidden per-operation original full parameter word scans")
            need(report["per_operation_parameter_word_scan"] is False,
                 "new guard mode explicitly reported")
        else:
            need(any(v.startswith("checkpoint-integrity:") for v in labels),
                 "bounded reference really executes original full guards")
    if expected_success:
        need(candidate["status"] == "CLOSED" and candidate["first_error"] is None and
             candidate["final_parameter_check"]["status"] == "PASS" and
             candidate["publication_effect"] == "COMPLETED", "close-before-publish complete lifecycle")


def run_owned_cases(repo, inputs, binding_raw, retained):
    need(type(retained) is dict and not retained, "fresh caller-owned whole qualification receipt")
    retained.update(schema="hepta.owned-generation.mechanism8.v1", status="STARTED",
                    menu=MENU, cases={}, reference=None, first_error=None,
                    candidate_calls_started=0, candidate_calls_returned=0,
                    no_target_or_H_menu=True, no_old_job_replay=True)
    from owned_epoch_support import issue
    def run_case(case_id, reference=False):
        row = dict(case_id=case_id, status="STARTED", calls=[], closed=None, cleanup_errors=[])
        if reference:
            retained["reference"] = row
        else:
            retained["cases"][case_id] = row
        handle = None
        first = None
        def call(name, *args):
            entry = dict(method=name, argument_types=tuple(type(v).__name__ for v in args),
                         outcome="STARTED")
            row["calls"].append(entry)
            retained["candidate_calls_started"] += 1
            try:
                reply = getattr(handle, name)(*args)
            except BaseException as error:
                entry.update(outcome="RAISED", error=issue(error))
                raise
            retained["candidate_calls_returned"] += 1
            _data_only(reply.value); _data_only(reply.error)
            entry.update(outcome="RETURNED", actual=_show(reply))
            return reply
        try:
            borrowed = dict(inputs)
            raw = binding_raw
            if case_id == "E4":
                raw = raw[:-1] + bytes((raw[-1] ^ 1,))
            fault = {"E5": "END_PARAMETER", "E6": "PUBLISH_PARTIAL",
                     "E7": "GENERATION_PARTIAL"}.get(case_id)
            handle = OwnedGeneration(_Epoch(repo, borrowed, raw, reference=reference, fault=fault))
            row["admission"] = _show(handle.admission())
            if case_id == "E4":
                need(row["admission"]["status"] == "FAILED", "actual bad binding rejection")
                row["closed"] = thaw(handle.closed_evidence())
                need(row["closed"]["construction"] == [] and row["closed"]["restore"] == {} and
                     "parameter_reads" not in row["closed"], "zero model/restore/parameter scan on bad binding")
                row["status"] = "PASS"
                return row["closed"]
            need(row["admission"]["status"] == "ACTIVE", "actual owned parent admission")
            initial = call("observation")
            need(initial.status == "ACTIVE", "public initial actor view")
            if case_id == "E0":
                borrowed["CURRENT.context_ndu.pt"] = b"changed only in caller dictionary"
                need(call("tick", 25, None).status == "REFUSED", "image address outside real full memory")
                need(call("tick", True, None).status == "REFUSED", "Boolean is not an exact address")
                need(call("tick", object(), None).status == "REFUSED", "arbitrary object is not a control")
                need(call("replace_checkpoint").status == "REFUSED", "no open-episode training/WSP")
                foreign = []
                thread = threading.Thread(target=lambda: foreign.append(handle.observation()))
                thread.start(); thread.join(5)
                need(not thread.is_alive() and len(foreign) == 1 and foreign[0].status == "REFUSED",
                     "foreign caller thread refused without model work")
                row["foreign_thread_reply"] = _show(foreign[0])
                need(thaw(call("observation").value)["streams"] ==
                     thaw(initial.value)["streams"], "caller dictionary change cannot mutate owned state")
                # Six same-thread calls above; the foreign-thread refusal did not enter.
                for _ in range(58):
                    need(call("observation").status == "ACTIVE", "bounded successful actor observation")
                need(call("observation").status == "REFUSED", "nonclosing public call limit")
                row["close_must_remain_available_after_call_limit"] = True
            if case_id == "E1":
                need(call("tick", 24, None).status == "ACTIVE" and
                     call("tick", 0, None).status == "ACTIVE", "two actual image generations")
            if case_id == "E2":
                need(call("tick", 0, 127).status == "ACTIVE", "two same-tick actual modal calls")
                need(call("tick", None, None).status == "REFUSED", "budget0 forces STOP")
            if case_id == "E3":
                after00 = call("tick", None, None)
                view = thaw(after00.value)
                need(after00.status == "ACTIVE" and view["economic_tick"] == 1 and
                     view["remaining_advance_budget"] == 2, "00 is continuing clock consumption")
                need(call("tick", None, 0).status == "ACTIVE", "real speech generation after00")
                need(call("tick", None, None).status == "REFUSED", "clock exhausted")
            if case_id == "E7":
                reply = call("tick", 0, None)
                need(reply.status == "FAILED" and reply.value is None, "actual generation partial fault")
            else:
                reply = call("close")
                need(reply.status == ("FAILED" if case_id in ("E5", "E6") else "CLOSED"),
                     "expected real closing outcome")
                if case_id in ("E5", "E6"):
                    need(reply.value is None, "failed terminal output is never published")
            row["closed"] = thaw(handle.closed_evidence())
            value = row["closed"]
            _complete_checks(value, case_id not in ("E5", "E6", "E7"))
            expected = {"E0": (0, 0), "E1": (2, 2), "E2": (2, 2), "E3": (1, 1),
                        "E5": (0, 0), "E6": (0, 0), "E7": (1, 1)}[case_id]
            need((_count(value, "recurrent_calls"), _count(value, "decoder_calls")) == expected,
                 "real completed work from original operation meter")
            before = len(value["parameter_reads"])
            need(call("close").status == call("tick", 0, None).status == "REFUSED",
                 "closed or failed owner cannot be reused")
            need(len(thaw(handle.closed_evidence())["parameter_reads"]) == before,
                 "rejected reuse does not repeat any full-word check")
            if case_id == "E5":
                need(value["final_parameter_check"]["status"] == "FAILED" and
                     len(value["final_parameter_check"]["differences"]) == 1 and
                     value["publication_effect"] == "NOT_ATTEMPTED",
                     "actual end mutation detected with all48 read and no publication")
            if case_id == "E6":
                need(value["final_parameter_check"]["status"] == "PASS" and
                     value["publication_effect"] == "STARTED_OUTCOME_UNKNOWN" and
                     value["partial_publication_present"] is True,
                     "assigned internal payload not mislabeled as a completed public result")
            if case_id == "E7":
                image = value["stream_evidence"]["image"]
                need(image["report"]["generation_steps_completed_field"] == 1 and
                     len(image["memory_history"]) == 1 and len(image["generation_history"]) == 1,
                     "actual partial generation commit fields are retained")
                last = image["report"]["events"][-1]
                need(last["state_commit_effect"] == "STARTED_OUTCOME_UNKNOWN" and
                     last["terminal_output_effect"] == "STARTED_OUTCOME_UNKNOWN" and
                     value["episode"]["journal"]["stop_attempt"] is None,
                     "failure retains UNKNOWN; no synthetic STOP or rollback")
            row["status"] = "PASS"
            return value
        except BaseException as error:
            first = error
            row.update(status="FAILED", error=issue(error))
            raise
        finally:
            if handle is not None and row["closed"] is None:
                try:
                    handle.close()
                    row["closed"] = thaw(handle.closed_evidence())
                except BaseException as error:
                    row["cleanup_errors"].append(issue(error))
                    if first is None:
                        raise
    try:
        for case_id, _ in MENU:
            value = run_case(case_id)
            if case_id == "E1":
                reference = run_case("E1", reference=True)
                need(_joined_words(value) == _joined_words(reference),
                     "actual full generated state/output/memory words equal original guard reference")
                retained["reference_full_words_equal"] = True
        models = [row["closed"] for row in retained["cases"].values()
                  if row["case_id"] != "E4"] + [retained["reference"]["closed"]]
        need(len(models) == 8, "eight internally restored owners including bounded reference")
        retained["actual_totals"] = dict(
            owners_with_model=len(models),
            restore_target_copies=sum(v["restore"]["tensors_copied"] for v in models),
            parameter_full_word_reads=sum(len(v["parameter_reads"]) for v in models),
            parameter_copy_bytes=sum(v["meter"]["work_completed"]["parameter_word_copy_bytes"] for v in models),
            body_calls=sum(_count(v, "recurrent_calls") for v in models),
            decoder_calls=sum(_count(v, "decoder_calls") for v in models))
        need(retained["actual_totals"] == dict(owners_with_model=8, restore_target_copies=384,
             parameter_full_word_reads=1152, parameter_copy_bytes=85994496,
             body_calls=8, decoder_calls=8), "frozen complete-path actual work")
        retained["status"] = "PASS"
        return dict(status="PASS", cases=8, reference_arms=1, actual_totals=retained["actual_totals"])
    except BaseException as error:
        retained.update(status="FAILED", first_error=issue(error))
        raise
