"""Success means complete finite measurement, including honest negative outcomes."""
from f32_contract import EXPECTED_CALLS, CAST_WORDS, PRODUCTION_CAST_WORDS, MATH_CAP, OLD_OWNER, NEW_OWNER

def verify(meter,result):
    record=meter.record()
    if record["logging_errors"] or record["open_call_ids"]:raise AssertionError("Complete actual-call ledger")
    expected={"f32:"+key:value for key,value in EXPECTED_CALLS.items()}
    if set(record["calls"])!=set(expected):raise AssertionError("Exact operation names")
    for key,count in expected.items():
        row=record["calls"][key]
        if row!={"requested":count,"attempted":count,"returned":count,"failed":0,"refused_before_call":0}:
            raise AssertionError("All fixed actual returns "+key)
        if record["retained_by_role"].get(key)!=count:raise AssertionError("All actual returns retained")
    reports=result["storage_word_checks"]
    if len(reports)!=6 or sum(r["words_checked"] for r in reports)!=CAST_WORDS:
        raise AssertionError("Complete fixed storage-word checks")
    if sum(r["words_checked"] for r in reports[1:])!=PRODUCTION_CAST_WORDS:
        raise AssertionError("Production versus pure RN boundary words")
    if not all(r["all_words_match_independent_RN_even"] for r in reports):
        raise AssertionError("Actual storage format / independent reference")
    owners=result["owners"]
    if tuple(r["owner"] for r in owners)!=(OLD_OWNER,NEW_OWNER) or len(owners)!=2:
        raise AssertionError("Two fixed saved owners")
    for row in owners:
        c=row["certificate"]
        if c["exact_logits"]!=752 or c["margin_pairs"]!=744 or len(row["text_rows"])!=8:
            raise AssertionError("Complete fixed per-owner measurements")
        if not all(r["all_observed_bytes_preserved"] for r in row["text_rows"]):
            raise AssertionError("Visible bytes invariant")
        if c["arbitrary_BLAS_proved"] or c["full_400_F32_claim"]:raise AssertionError("Scope")
    w=result["math_work"]
    if w["named_Q_attempted"]!=w["named_Q_completed"] or not 0<w["named_Q_completed"]<=MATH_CAP:
        raise AssertionError("One complete bounded mathematical account")
    if result["scope"]["new_400_encoder_LP"] or result["scope"]["new_targets_or_eval"]:
        raise AssertionError("No unrequested work")
    return {"passed":True,"actual_calls":sum(expected.values()),
        "actual_F32_heads":2,"full_text_payloads":16,"cast_words":CAST_WORDS,
        "pure_storage_boundary_words":8,"actual_F32_matmul_return_words":263168,
        "actual_F32_added_logits_return_words":263168,"actual_argmax_entries":1024,
        "exact_logits":1504,"exact_margin_pairs":1488,
        "negative_precision_outcomes_allowed":True,
        "modeled_accumulation_bound_does_not_certify_arbitrary_BLAS":True,
        "actual_outer_exit_and_complete_archive_still_required":True}
