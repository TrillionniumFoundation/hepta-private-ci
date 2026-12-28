//! Typed boundary for the calibrated integer decision; admission has its own HIA boundary.
use super::*;

pub(super) fn reduce(
    request: &CalibratedDecisionRequestV1,
    routing: KernelRiskRouting,
) -> Result<Reduction, CalibratedError> {
    reduce_with(
        request,
        routing,
        codex_utils_hia_native::intuition_calibrated,
    )
}

pub(super) fn reduce_with(
    request: &CalibratedDecisionRequestV1,
    routing: KernelRiskRouting,
    invoke: impl FnOnce(
        &[u8],
        &mut [u8],
        &mut [u8],
    ) -> Result<u32, codex_utils_hia_native::NativeAbiError>,
) -> Result<Reduction, CalibratedError> {
    let count = request.candidates.len();
    let risk = match request.risk_class {
        RiskClass::Low => 0,
        RiskClass::Elevated => 1,
        RiskClass::High => 2,
    };
    let routing = match routing {
        KernelRiskRouting::RequestRisk => 0,
        KernelRiskRouting::ProfileSlowPath => 1,
    };
    let assignment = match &request.assignment {
        AssignmentModeV1::Deterministic => [0, 0, 0, 0],
        AssignmentModeV1::CounterBased {
            random_stream_digest,
            draw,
            abstain_probability,
        } => [
            1,
            u64::from(!random_stream_digest.is_zero()),
            draw.raw(),
            abstain_probability.raw(),
        ],
    };
    let mut source = Vec::with_capacity(80 + 48 * count);
    for value in [
        1,
        count as u64,
        request.minimum_confidence.raw(),
        request.ood.maximum_in_domain_score.raw(),
        risk,
        routing,
    ]
    .into_iter()
    .chain(assignment)
    {
        source.extend_from_slice(&value.to_le_bytes());
    }
    for candidate in &request.candidates {
        for value in [
            u64::from(candidate.legal),
            u64::from(candidate.hard_veto),
            candidate.utility.raw() as u64,
            candidate.calibrated_confidence.raw(),
            candidate.ood_score.raw(),
            candidate.assignment_probability.raw(),
        ] {
            source.extend_from_slice(&value.to_le_bytes());
        }
    }
    let mut output = vec![0xa5; 64 + 8 * count];
    let written = invoke(&source, &mut output, &mut [])
        .unwrap_or_else(|error| panic!("HIA calibrated intuition ABI failed: {error}"));
    assert_eq!(
        written as usize,
        output.len(),
        "HIA intuition reply length differs"
    );
    let words = output
        .chunks_exact(8)
        .map(|bytes| {
            let mut word = [0; 8];
            word.copy_from_slice(bytes);
            u64::from_le_bytes(word)
        })
        .collect::<Vec<_>>();
    assert_eq!(
        (words[0], words[5]),
        (1, count as u64),
        "HIA intuition framing differs"
    );
    if words[1] != 0 {
        let index = if words[1] == 5 {
            assert!(
                words[4] < count as u64,
                "HIA intuition error index escaped the candidate set"
            );
            words[4]
        } else {
            u64::MAX
        };
        let mut expected = vec![0; 8 + count];
        expected[..8].copy_from_slice(&[1, words[1], 3, 0, index, count as u64, 0, 0]);
        assert_eq!(words, expected, "HIA intuition error carried a result");
        return Err(match words[1] {
            1 => CalibratedError::EmptyDigest("random stream"),
            2 => CalibratedError::RandomDrawOutOfRange,
            3 => CalibratedError::ProbabilityNotNormalized,
            5 => CalibratedError::ProbabilityForIneligibleCandidate(
                request.candidates[index as usize].candidate_id.to_string(),
            ),
            status => panic!("HIA intuition returned an unknown status: {status}"),
        });
    }
    let disposition = match (words[2], words[3], words[4]) {
        (0, 0, index) if index < count as u64 => {
            let candidate = &request.candidates[index as usize];
            assert!(
                risk != 2
                    && routing == 0
                    && candidate.legal
                    && !candidate.hard_veto
                    && candidate.ood_score <= request.ood.maximum_in_domain_score
                    && candidate.calibrated_confidence >= request.minimum_confidence,
                "HIA intuition selected outside admitted eligibility"
            );
            CalibratedDispositionV1::Selected(candidate.candidate_id.clone())
        }
        (1, 1, u64::MAX) => CalibratedDispositionV1::SlowPath(SlowPathReasonV1::HighRisk),
        (1, 2, u64::MAX) => CalibratedDispositionV1::SlowPath(SlowPathReasonV1::OutOfDistribution),
        (1, 3, u64::MAX) => CalibratedDispositionV1::SlowPath(SlowPathReasonV1::LowConfidence),
        (1, 4, u64::MAX) => CalibratedDispositionV1::SlowPath(SlowPathReasonV1::Unsupported),
        (2, 1, u64::MAX) => {
            CalibratedDispositionV1::Abstained(AbstentionReasonV1::NoLegalCandidate)
        }
        (2, 2, u64::MAX) => {
            CalibratedDispositionV1::Abstained(AbstentionReasonV1::RandomizedAbstain)
        }
        value => panic!("HIA intuition returned an invalid disposition: {value:?}"),
    };
    let probability = |value| {
        ProbabilityQ32::from_raw(value).unwrap_or_else(|error| {
            panic!("HIA intuition probability escaped Q32 bounds: {error:?}")
        })
    };
    let propensities = request
        .candidates
        .iter()
        .zip(&words[8..])
        .map(|(candidate, value)| CalibratedCandidatePropensityV1 {
            candidate_id: candidate.candidate_id.clone(),
            probability: probability(*value),
        })
        .collect::<Vec<_>>();
    let abstain = probability(words[6]);
    let slow_path = probability(words[7]);
    let total = words[6..]
        .iter()
        .map(|value| u128::from(*value))
        .sum::<u128>();
    assert_eq!(
        total,
        u128::from(ProbabilityQ32::ONE.raw()),
        "HIA intuition reply mass differs"
    );
    if let AssignmentModeV1::CounterBased {
        abstain_probability,
        ..
    } = &request.assignment
        && !matches!(&disposition, CalibratedDispositionV1::SlowPath(_))
    {
        assert_eq!(
            abstain, *abstain_probability,
            "HIA intuition counter-based abstention probability differs from its request"
        );
        for (candidate, propensity) in request.candidates.iter().zip(&propensities) {
            assert_eq!(
                propensity.probability, candidate.assignment_probability,
                "HIA intuition counter-based candidate probability differs from its request"
            );
        }
    }
    match &disposition {
        CalibratedDispositionV1::Selected(_) => {
            let selected_mass = words[8 + words[4] as usize];
            assert!(
                slow_path == ProbabilityQ32::ZERO && selected_mass > 0,
                "HIA intuition selected state has inconsistent probability mass"
            );
            if matches!(&request.assignment, AssignmentModeV1::Deterministic) {
                assert_eq!(
                    selected_mass,
                    ProbabilityQ32::ONE.raw(),
                    "HIA intuition deterministic selection must carry complete probability mass"
                );
            }
        }
        CalibratedDispositionV1::SlowPath(_) => assert_eq!(
            slow_path,
            ProbabilityQ32::ONE,
            "HIA intuition slow state has inconsistent probability mass"
        ),
        CalibratedDispositionV1::Abstained(reason) => {
            assert_eq!(
                slow_path,
                ProbabilityQ32::ZERO,
                "HIA intuition abstained state has slow-path probability mass"
            );
            match reason {
                AbstentionReasonV1::NoLegalCandidate => assert_eq!(
                    abstain,
                    ProbabilityQ32::ONE,
                    "HIA intuition no-legal-candidate state must carry complete abstention mass"
                ),
                AbstentionReasonV1::RandomizedAbstain => assert!(
                    matches!(&request.assignment, AssignmentModeV1::CounterBased { .. })
                        && abstain > ProbabilityQ32::ZERO,
                    "HIA intuition randomized abstention requires positive counter-based mass"
                ),
            }
        }
    }
    Ok((disposition, propensities, abstain, slow_path))
}
