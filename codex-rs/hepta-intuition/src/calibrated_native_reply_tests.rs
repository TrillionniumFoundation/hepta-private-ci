use super::*;
use pretty_assertions::assert_eq;

fn put(reply: &mut [u8], index: usize, value: u64) {
    reply[index * 8..index * 8 + 8].copy_from_slice(&value.to_le_bytes());
}

fn select_reply(reply: &mut [u8], index: usize) {
    put(reply, /*index*/ 2, /*value*/ 0);
    put(reply, /*index*/ 3, /*value*/ 0);
    put(reply, /*index*/ 4, index as u64);
    reply[48..].fill(/*value*/ 0);
    put(reply, 8 + index, ProbabilityQ32::ONE.raw());
}

fn assert_refused(
    request: CalibratedDecisionRequestV1,
    routing: KernelRiskRouting,
    mutate: impl FnOnce(&mut [u8]),
) {
    validate_request(&request).expect("admitted request");
    assert!(native::reduce(&request, routing).is_ok());
    let before = request.clone();
    let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
        native::reduce_with(&request, routing, |source, output, workspace| {
            let written = codex_utils_hia_native::intuition_calibrated(source, output, workspace)?;
            mutate(output);
            Ok(written)
        })
    }));
    assert!(
        result.is_err(),
        "inconsistent native reply was admitted: {result:?}"
    );
    assert_eq!(request, before);
}

fn request() -> CalibratedDecisionRequestV1 {
    let one = ProbabilityQ32::ONE.raw();
    request_with(
        vec![
            candidate("candidate:a", /*utility*/ 1, one, /*ood*/ 0, one),
            candidate("candidate:b", /*utility*/ 2, one, /*ood*/ 0, one),
        ],
        AssignmentModeV1::Deterministic,
    )
}

fn refuse_ineligible(mutate: impl FnOnce(&mut CalibratedActionCandidateV1)) {
    let mut request = request();
    mutate(&mut request.candidates[0]);
    request.completeness.candidate_set_digest =
        canonical_candidate_set_digest_v1(&request.candidates).expect("candidate set digest");
    assert_refused(request, KernelRiskRouting::RequestRisk, |reply| {
        select_reply(reply, /*index*/ 0);
    });
}

#[test]
fn native_reply_admission_rejects_illegal_selected_candidate() {
    refuse_ineligible(|candidate| candidate.legal = false);
}

#[test]
fn native_reply_admission_rejects_vetoed_selected_candidate() {
    refuse_ineligible(|candidate| candidate.hard_veto = true);
}

#[test]
fn native_reply_admission_rejects_ood_selected_candidate() {
    refuse_ineligible(|candidate| candidate.ood_score = ProbabilityQ32::ONE);
}

#[test]
fn native_reply_admission_rejects_low_confidence_selected_candidate() {
    refuse_ineligible(|candidate| candidate.calibrated_confidence = ProbabilityQ32::ZERO);
}

#[test]
fn native_reply_admission_rejects_selection_under_forced_slow_path() {
    for (risk, routing) in [
        (RiskClass::High, KernelRiskRouting::RequestRisk),
        (RiskClass::Low, KernelRiskRouting::ProfileSlowPath),
    ] {
        let mut request = request();
        request.risk_class = risk;
        assert_refused(request, routing, |reply| {
            select_reply(reply, /*index*/ 0)
        });
    }
}

#[test]
fn native_reply_admission_rejects_zero_mass_selected_candidate() {
    assert_refused(request(), KernelRiskRouting::RequestRisk, |reply| {
        put(reply, /*index*/ 8, ProbabilityQ32::ONE.raw());
        put(reply, /*index*/ 9, /*value*/ 0);
    });
}

#[test]
fn native_reply_admission_rejects_slow_mass_on_selected_state() {
    assert_refused(request(), KernelRiskRouting::RequestRisk, |reply| {
        put(reply, /*index*/ 7, ProbabilityQ32::ONE.raw() / 2);
        put(reply, /*index*/ 9, ProbabilityQ32::ONE.raw() / 2);
    });
}

#[test]
fn native_reply_admission_rejects_candidate_mass_on_slow_state() {
    let mut request = request();
    request.risk_class = RiskClass::High;
    assert_refused(request, KernelRiskRouting::RequestRisk, |reply| {
        put(reply, /*index*/ 7, ProbabilityQ32::ONE.raw() / 2);
        put(reply, /*index*/ 8, ProbabilityQ32::ONE.raw() / 2);
    });
}

#[test]
fn native_reply_admission_rejects_random_abstention_in_deterministic_mode() {
    let mut request = request();
    for candidate in &mut request.candidates {
        candidate.legal = false;
    }
    request.completeness.candidate_set_digest =
        canonical_candidate_set_digest_v1(&request.candidates).expect("candidate set digest");
    assert_refused(request, KernelRiskRouting::RequestRisk, |reply| {
        put(reply, /*index*/ 3, /*value*/ 2);
    });
}

#[test]
fn native_reply_admission_rejects_fractional_deterministic_selection() {
    assert_refused(request(), KernelRiskRouting::RequestRisk, |reply| {
        put(reply, /*index*/ 8, ProbabilityQ32::ONE.raw() / 2);
        put(reply, /*index*/ 9, ProbabilityQ32::ONE.raw() / 2);
    });
}

#[test]
fn native_reply_admission_rejects_candidate_mass_without_legal_candidates() {
    let mut request = request();
    for candidate in &mut request.candidates {
        candidate.legal = false;
    }
    request.completeness.candidate_set_digest =
        canonical_candidate_set_digest_v1(&request.candidates).expect("candidate set digest");
    assert_refused(request, KernelRiskRouting::RequestRisk, |reply| {
        put(reply, /*index*/ 6, ProbabilityQ32::ONE.raw() / 2);
        put(reply, /*index*/ 8, ProbabilityQ32::ONE.raw() / 2);
    });
}

fn counter_request(abstain: ProbabilityQ32) -> CalibratedDecisionRequestV1 {
    let one = ProbabilityQ32::ONE.raw();
    let left = (one - abstain.raw()) / 2;
    let right = one - abstain.raw() - left;
    request_with(
        vec![
            candidate("candidate:a", /*utility*/ 1, one, /*ood*/ 0, left),
            candidate(
                "candidate:b",
                /*utility*/ 2,
                one,
                /*ood*/ 0,
                right,
            ),
        ],
        AssignmentModeV1::CounterBased {
            random_stream_digest: digest(b"native-reply-admission-stream"),
            draw: ProbabilityQ32::ZERO,
            abstain_probability: abstain,
        },
    )
}

#[test]
fn native_reply_admission_rejects_changed_counter_candidate_distribution() {
    let one = ProbabilityQ32::ONE.raw();
    assert_refused(
        counter_request(ProbabilityQ32::ZERO),
        KernelRiskRouting::RequestRisk,
        |reply| {
            put(reply, /*index*/ 8, one / 4);
            put(reply, /*index*/ 9, one * 3 / 4);
        },
    );
}

#[test]
fn native_reply_admission_rejects_changed_counter_abstention_distribution() {
    let one = ProbabilityQ32::ONE.raw();
    assert_refused(
        counter_request(probability(one / 2)),
        KernelRiskRouting::RequestRisk,
        |reply| {
            put(reply, /*index*/ 6, one / 4);
            put(reply, /*index*/ 8, one / 2);
        },
    );
}

#[test]
fn native_reply_admission_rejects_zero_mass_randomized_abstention() {
    assert_refused(
        counter_request(ProbabilityQ32::ZERO),
        KernelRiskRouting::RequestRisk,
        |reply| {
            put(reply, /*index*/ 2, /*value*/ 2);
            put(reply, /*index*/ 3, /*value*/ 2);
            put(reply, /*index*/ 4, u64::MAX);
        },
    );
}

#[test]
fn native_reply_admission_rejects_abstain_mass_on_deterministic_selection() {
    assert_refused(request(), KernelRiskRouting::RequestRisk, |reply| {
        put(reply, /*index*/ 6, ProbabilityQ32::ONE.raw() / 2);
        put(reply, /*index*/ 9, ProbabilityQ32::ONE.raw() / 2);
    });
}
