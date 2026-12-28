// Transport scaffold for byte-identical f713 Rust encoding fragments.
// The exact original value types, functions and expressions are substituted by
// the source-admitting Python runner. Sha256 forwards to the real sha2 crate;
// recording its input exposes the original preimage without reimplementing it.
use std::cell::RefCell;
use std::io::{Read, Write};

#[path = @BOUNDED_PATH@]
mod bounded;
#[path = @FIXED_PATH@]
mod fixed;
#[path = @IDENTITY_PATH@]
mod identity;

pub use bounded::{BoundedText, BoundedValueError};
use fixed::{FixedQ32, ProbabilityQ32};
use identity::{AuthorityPosture, StableId};

thread_local! {
    static LAST_PREIMAGE: RefCell<Vec<u8>> = const { RefCell::new(Vec::new()) };
}

struct Sha256;
impl Sha256 {
    fn digest(bytes: &[u8]) -> [u8; 32] {
        use sha2::Digest;
        LAST_PREIMAGE.with(|slot| *slot.borrow_mut() = bytes.to_vec());
        sha2::Sha256::digest(bytes).into()
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Digest32([u8; 32]);
impl Digest32 {
@DIGEST_METHODS@
}

@CANDIDATE_BOUND@
@CALIBRATED_TYPES@
@ORIGINAL_FUNCTIONS@

mod production {
    use super::{AbstentionReasonV1, CalibratedError, CalibratedIntuitionReceiptV1,
                Digest32, RiskClass, StableId};
@PRODUCTION_TYPES@
@PRODUCTION_HELPERS@

    pub(super) fn encode(
        request_digest: Digest32,
        profile_digest: Digest32,
        legacy: &CalibratedIntuitionReceiptV1,
        original_risk_class: RiskClass,
        matched_risk_rule: CanonicalRiskRuleV1,
        disposition: ProductionDispositionV1,
    ) -> Result<Digest32, ProductionPolicyError> {
        Ok(@PRODUCTION_EXPRESSION@)
    }
}

fn word(bytes: &[u8], offset: usize) -> u64 {
    u64::from_le_bytes(bytes[offset..offset + 8].try_into().unwrap_or_else(|_| panic!("word")))
}

fn small(bytes: &[u8], offset: usize) -> u32 {
    u32::try_from(word(bytes, offset)).unwrap_or_else(|_| panic!("u32 field"))
}

fn probability(bytes: &[u8], offset: usize) -> ProbabilityQ32 {
    ProbabilityQ32::from_raw(word(bytes, offset))
        .unwrap_or_else(|error| panic!("original probability admission: {error:?}"))
}

fn digest(bytes: &[u8], offset: usize) -> Digest32 {
    Digest32::from_array(bytes[offset..offset + 32].try_into().unwrap_or_else(|_| panic!("digest")))
}

fn identifier(bytes: &[u8], offset: usize) -> StableId {
    let length = usize::try_from(word(bytes, offset)).unwrap_or_else(|_| panic!("identifier length"));
    assert!((1..=128).contains(&length));
    assert!(bytes[offset + 8 + length..offset + 136].iter().all(|value| *value == 0));
    let value = std::str::from_utf8(&bytes[offset + 8..offset + 8 + length])
        .unwrap_or_else(|_| panic!("identifier UTF-8"));
    StableId::new(value).unwrap_or_else(|error| panic!("original identifier admission: {error:?}"))
}

fn risk(tag: u64) -> RiskClass {
    match tag {
        1001 => RiskClass::Low,
        1002 => RiskClass::Elevated,
        1003 => RiskClass::High,
        _ => panic!("risk tag"),
    }
}

fn candidate_rows(source: &[u8], operation: u64) -> Vec<CalibratedActionCandidateV1> {
    let count = usize::try_from(word(source, 16)).unwrap_or_else(|_| panic!("candidate count"));
    let stride = if operation == 0 { 216 } else { 136 };
    assert_eq!(source.len(), 32 + count * stride);
    (0..count).map(|index| {
        let at = 32 + index * stride;
        let mut candidate = CalibratedActionCandidateV1 {
            candidate_id: identifier(source, at),
            legal: false,
            hard_veto: false,
            utility: FixedQ32::from_raw(0),
            calibrated_confidence: ProbabilityQ32::ZERO,
            ood_score: ProbabilityQ32::ZERO,
            assignment_probability: ProbabilityQ32::ZERO,
            support_digest: Digest32::from_array([0; 32]),
        };
        if operation == 0 {
            assert!(word(source, at + 136) <= 1 && word(source, at + 144) <= 1);
            candidate.legal = word(source, at + 136) != 0;
            candidate.hard_veto = word(source, at + 144) != 0;
            candidate.utility = FixedQ32::from_raw(word(source, at + 152) as i64);
            candidate.calibrated_confidence = probability(source, at + 160);
            candidate.ood_score = probability(source, at + 168);
            candidate.assignment_probability = probability(source, at + 176);
            candidate.support_digest = digest(source, at + 184);
        }
        candidate
    }).collect()
}

fn request(source: &[u8], candidates: Vec<CalibratedActionCandidateV1>) -> CalibratedDecisionRequestV1 {
    assert_eq!(source.len(), 1008);
    assert_eq!(word(source, 328), 0);
    CalibratedDecisionRequestV1 {
        decision_id: identifier(source, 32),
        objective_digest: digest(source, 336),
        objective_class_digest: digest(source, 368),
        state_digest: digest(source, 400),
        policy_digest: digest(source, 432),
        policy_generation: word(source, 168),
        sequence: word(source, 176),
        minimum_confidence: probability(source, 184),
        maximum_ece_ppm: small(source, 192),
        maximum_ood_false_acceptance_ppm: small(source, 200),
        risk_class: risk(word(source, 208)),
        completeness: CandidateSetCompletenessBindingV1 {
            receipt_digest: digest(source, 496), generator_digest: digest(source, 528),
            grammar_digest: digest(source, 560), hard_filter_digest: digest(source, 592),
            truncation_digest: digest(source, 624), candidate_set_digest: digest(source, 656),
            canonical_order_digest: digest(source, 688), candidate_count: small(source, 216),
            omitted_count_bound: small(source, 224),
        },
        calibration: CalibrationArtifactV1 {
            artifact_digest: digest(source, 720), policy_digest: digest(source, 752),
            objective_class_digest: digest(source, 784), subgroup_audit_digest: digest(source, 816),
            generation: word(source, 232), valid_from_sequence: word(source, 240),
            expires_after_sequence: word(source, 248), measured_ece_ppm: small(source, 256),
        },
        ood: OodArtifactV1 {
            artifact_digest: digest(source, 848), policy_digest: digest(source, 880),
            detector_digest: digest(source, 912), support_digest: digest(source, 944),
            generation: word(source, 264), valid_from_sequence: word(source, 272),
            expires_after_sequence: word(source, 280), maximum_in_domain_score: probability(source, 288),
            measured_false_acceptance_ppm: small(source, 296),
        },
        assignment: match word(source, 304) {
            2001 => {
                assert_eq!(word(source, 312), 0);
                assert_eq!(word(source, 320), 0);
                assert_eq!(&source[976..1008], &[0; 32]);
                AssignmentModeV1::Deterministic
            }
            2002 => AssignmentModeV1::CounterBased {
                random_stream_digest: digest(source, 976), draw: probability(source, 312),
                abstain_probability: probability(source, 320),
            },
            _ => panic!("assignment tag"),
        },
        candidates,
    }
}

fn receipt_request(source: &[u8]) -> CalibratedDecisionRequestV1 {
    let mut empty = vec![0_u8; 1008];
    empty[0..32].copy_from_slice(source.get(..32).unwrap_or_else(|| panic!("header")));
    empty[32..216].copy_from_slice(&source[32..216]);
    empty[304..312].copy_from_slice(&2001_u64.to_le_bytes());
    for (from, to) in [(368, 336), (400, 368), (432, 400), (464, 432),
                       (496, 496), (528, 720), (560, 848)] {
        empty[to..to + 32].copy_from_slice(&source[from..from + 32]);
    }
    request(&empty, Vec::new())
}

fn abstention(tag: u64) -> AbstentionReasonV1 {
    match tag {
        12001 => AbstentionReasonV1::NoLegalCandidate,
        12002 => AbstentionReasonV1::RandomizedAbstain,
        _ => panic!("abstention tag"),
    }
}

fn disposition(source: &[u8]) -> CalibratedDispositionV1 {
    match word(source, 216) {
        10001 => CalibratedDispositionV1::Selected(identifier(source, 232)),
        10002 => CalibratedDispositionV1::SlowPath(match word(source, 224) {
            11001 => SlowPathReasonV1::HighRisk,
            11002 => SlowPathReasonV1::OutOfDistribution,
            11003 => SlowPathReasonV1::LowConfidence,
            11004 => SlowPathReasonV1::Unsupported,
            _ => panic!("slow tag"),
        }),
        10003 => CalibratedDispositionV1::Abstained(abstention(word(source, 224))),
        _ => panic!("disposition tag"),
    }
}

fn production_disposition(source: &[u8]) -> production::ProductionDispositionV1 {
    use production::{ProductionDispositionV1 as D, ProductionSlowPathReasonV1 as S};
    match word(source, 144) {
        10001 => D::Selected(identifier(source, 160)),
        10002 => D::SlowPath(match word(source, 152) {
            14001 => S::RequestHighRisk,
            14002 => S::ProfileRiskRule,
            14003 => S::OutOfDistribution,
            14004 => S::LowConfidence,
            14005 => S::Unsupported,
            _ => panic!("production slow tag"),
        }),
        10003 => D::Abstained(abstention(word(source, 152))),
        _ => panic!("production disposition tag"),
    }
}

fn legacy(items: Vec<CalibratedCandidatePropensityV1>, abstain: ProbabilityQ32,
          slow: ProbabilityQ32, receipt_digest: Digest32) -> CalibratedIntuitionReceiptV1 {
    CalibratedIntuitionReceiptV1 {
        decision_id: StableId::new("oracle").unwrap_or_else(|_| panic!("fixture identifier")),
        disposition: CalibratedDispositionV1::Abstained(AbstentionReasonV1::NoLegalCandidate),
        propensities: items, abstain_probability: abstain, slow_path_probability: slow,
        completeness_receipt_digest: Digest32::from_array([0; 32]),
        calibration_artifact_digest: Digest32::from_array([0; 32]),
        ood_artifact_digest: Digest32::from_array([0; 32]), receipt_digest,
        authority: AuthorityPosture::DENY_ALL,
    }
}

fn stream(frames: &[Vec<u8>]) -> (Vec<CalibratedCandidatePropensityV1>, ProbabilityQ32, ProbabilityQ32) {
    assert!(frames.len() >= 2);
    let total = word(&frames[0], 16);
    let mut items = Vec::new();
    for frame in &frames[1..frames.len() - 1] {
        assert_eq!(word(frame, 8), 4);
        assert_eq!(word(frame, 16), total);
        assert_eq!(word(frame, 24), u64::try_from(items.len()).unwrap_or_else(|_| panic!("cursor")));
        assert_eq!((frame.len() - 32) % 144, 0);
        for at in (32..frame.len()).step_by(144) {
            items.push(CalibratedCandidatePropensityV1 {
                candidate_id: identifier(frame, at), probability: probability(frame, at + 136),
            });
        }
    }
    let tail = &frames[frames.len() - 1];
    assert_eq!(tail.len(), 48);
    assert_eq!(word(tail, 8), 5);
    assert_eq!(word(tail, 16), total);
    assert_eq!(word(tail, 24), total);
    assert_eq!(u64::try_from(items.len()).unwrap_or_else(|_| panic!("count")), total);
    (items, probability(tail, 32), probability(tail, 40))
}

fn encode(frames: &[Vec<u8>], companion: &[u8]) -> Digest32 {
    let source = &frames[0];
    match word(source, 8) {
        0 => canonical_candidate_set_digest_v1(&candidate_rows(source, 0))
            .unwrap_or_else(|error| panic!("original set: {error:?}")),
        1 => canonical_candidate_order_digest_v1(&candidate_rows(source, 1))
            .unwrap_or_else(|error| panic!("original order: {error:?}")),
        2 => {
            let candidates = candidate_rows(companion, 0);
            assert_eq!(word(source, 16), word(companion, 16));
            let computed = canonical_candidate_set_digest_v1(&candidates)
                .unwrap_or_else(|error| panic!("original bind: {error:?}"));
            assert_eq!(digest(source, 464), computed);
            canonical_request_digest_with_risk(&request(source, candidates), risk(word(source, 208)))
                .unwrap_or_else(|error| panic!("original request: {error:?}"))
        }
        3 => {
            let (items, abstain, slow) = stream(frames);
            digest_receipt_with_risk(&receipt_request(source), &disposition(source), &items,
                                    abstain, slow, risk(word(source, 208)))
                .unwrap_or_else(|error| panic!("original receipt: {error:?}"))
        }
        6 => {
            let request_digest = digest(source, 32);
            let mut receipt = legacy(Vec::new(), ProbabilityQ32::ZERO, ProbabilityQ32::ZERO, digest(source, 64));
@V2_EXPRESSION@
        }
        7 => {
            let original_request_digest = digest(source, 32);
            let profile_digest = digest(source, 64);
            let mut receipt = legacy(Vec::new(), ProbabilityQ32::ZERO, ProbabilityQ32::ZERO, digest(source, 96));
            assert!(word(source, 128) <= 1);
            let force_slow_path = word(source, 128) != 0;
@V3_EXPRESSION@
        }
        8 => {
            use production::CanonicalRiskRuleV1 as R;
            let (items, abstain, slow) = stream(frames);
            let value = legacy(items, abstain, slow, digest(source, 96));
            let rule = match word(source, 136) {
                13001 => R::HighOnlySlowPath,
                13002 => R::ElevatedAndHighSlowPath,
                13003 => R::AlwaysSlowPath,
                _ => panic!("production risk rule"),
            };
            production::encode(digest(source, 32), digest(source, 64), &value,
                               risk(word(source, 128)), rule, production_disposition(source))
                .unwrap_or_else(|error| panic!("original production: {error:?}"))
        }
        _ => panic!("complete case operation"),
    }
}

fn take_blob<'a>(source: &'a [u8], cursor: &mut usize) -> &'a [u8] {
    let length = usize::try_from(word(source, *cursor)).unwrap_or_else(|_| panic!("blob length"));
    *cursor = (*cursor).checked_add(8).unwrap_or_else(|| panic!("cursor overflow"));
    let end = (*cursor).checked_add(length).unwrap_or_else(|| panic!("blob overflow"));
    let result = &source[*cursor..end];
    *cursor = end;
    result
}

fn put_blob(output: &mut Vec<u8>, value: &[u8]) {
    output.extend_from_slice(&u64::try_from(value.len()).unwrap_or_else(|_| panic!("output size")).to_le_bytes());
    output.extend_from_slice(value);
}

fn main() {
    let mode = std::env::args().nth(1).unwrap_or_else(|| panic!("bind or encode"));
    assert!(mode == "bind" || mode == "encode");
    let mut input = Vec::new();
    std::io::stdin().take(134_217_729).read_to_end(&mut input)
        .unwrap_or_else(|error| panic!("input: {error}"));
    assert!(input.len() <= 134_217_728);
    let mut cursor = 0;
    let mut output = Vec::new();
    while cursor < input.len() {
        let case = take_blob(&input, &mut cursor);
        let count = usize::try_from(word(case, 0)).unwrap_or_else(|_| panic!("frame count"));
        assert!(count > 0);
        let mut at = 8;
        let mut frames = (0..count).map(|_| take_blob(case, &mut at).to_vec()).collect::<Vec<_>>();
        let companion = take_blob(case, &mut at);
        assert_eq!(at, case.len());
        for frame in &frames {
            assert_eq!(word(frame, 0), 1);
        }
        if mode == "bind" {
            if word(&frames[0], 8) == 2 {
                let value = canonical_candidate_set_digest_v1(&candidate_rows(companion, 0))
                    .unwrap_or_else(|error| panic!("original binding: {error:?}"));
                frames[0][464..496].copy_from_slice(value.as_array());
            }
            let mut result = u64::try_from(count).unwrap_or_else(|_| panic!("frame count")).to_le_bytes().to_vec();
            for frame in frames {
                put_blob(&mut result, &frame);
            }
            put_blob(&mut result, companion);
            put_blob(&mut output, &result);
        } else {
            LAST_PREIMAGE.with(|slot| slot.borrow_mut().clear());
            let value = encode(&frames, companion);
            let mut result = value.as_array().to_vec();
            LAST_PREIMAGE.with(|slot| result.extend_from_slice(&slot.borrow()));
            put_blob(&mut output, &result);
        }
        assert!(output.len() <= 134_217_728);
    }
    std::io::stdout().write_all(&output).unwrap_or_else(|error| panic!("output: {error}"));
}
