// Framing only: the original numeric body and its three helpers are inserted
// separately, byte for byte, from the fixed c9ae source manifest.
fn probability(raw: u64) -> ProbabilityQ32 {
    ProbabilityQ32::from_raw(raw).expect("bounded Q32 input")
}

fn request_from_words(words: &[u64]) -> (CalibratedDecisionRequestV1, KernelRiskRouting) {
    assert_eq!(words[0], 1);
    let count = usize::try_from(words[1]).expect("candidate count");
    assert!((1..=MAX_CANDIDATES).contains(&count));
    assert_eq!(words.len(), 10 + 6 * count);
    for index in [2, 3, 8, 9] {
        assert!(words[index] <= ProbabilityQ32::ONE.raw());
    }
    assert!(words[4] <= 2);
    for index in [5, 6, 7] {
        assert!(words[index] <= 1);
    }
    let digest = Digest32::from_array([1; 32]);
    let mut candidates = Vec::with_capacity(count);
    for (index, row) in words[10..].chunks_exact(6).enumerate() {
        assert!(row[0] <= 1 && row[1] <= 1);
        let candidate_id = StableId::new(format!("candidate:{index:03}"))
            .expect("original bounded canonical identifier");
        candidates.push(CalibratedActionCandidateV1 {
            candidate_id,
            legal: row[0] == 1,
            hard_veto: row[1] == 1,
            utility: FixedQ32::from_raw(i64::from_le_bytes(row[2].to_le_bytes())),
            calibrated_confidence: probability(row[3]),
            ood_score: probability(row[4]),
            assignment_probability: probability(row[5]),
            support_digest: digest,
        });
    }
    assert!(candidates
        .windows(2)
        .all(|pair| pair[0].candidate_id < pair[1].candidate_id));
    let assignment = match words[6] {
        0 => AssignmentModeV1::Deterministic,
        1 => AssignmentModeV1::CounterBased {
            random_stream_digest: if words[7] == 0 {
                Digest32::ZERO
            } else {
                digest
            },
            draw: probability(words[8]),
            abstain_probability: probability(words[9]),
        },
        _ => unreachable!(),
    };
    // The untouched typed caller validates real identity/artifact bindings.
    // These placeholders only make the original request type available to the
    // numeric projection; validate_request and receipt hashing are not invoked.
    let request = CalibratedDecisionRequestV1 {
        decision_id: StableId::new("decision:raw-oracle").unwrap(),
        objective_digest: digest,
        objective_class_digest: digest,
        state_digest: digest,
        policy_digest: digest,
        policy_generation: 1,
        sequence: 1,
        minimum_confidence: probability(words[2]),
        maximum_ece_ppm: 0,
        maximum_ood_false_acceptance_ppm: 0,
        risk_class: match words[4] {
            0 => RiskClass::Low,
            1 => RiskClass::Elevated,
            2 => RiskClass::High,
            _ => unreachable!(),
        },
        completeness: CandidateSetCompletenessBindingV1 {
            receipt_digest: digest,
            generator_digest: digest,
            grammar_digest: digest,
            hard_filter_digest: digest,
            truncation_digest: digest,
            candidate_set_digest: digest,
            canonical_order_digest: digest,
            candidate_count: u32::try_from(count).unwrap(),
            omitted_count_bound: 0,
        },
        calibration: CalibrationArtifactV1 {
            artifact_digest: digest,
            policy_digest: digest,
            objective_class_digest: digest,
            generation: 1,
            valid_from_sequence: 1,
            expires_after_sequence: 1,
            measured_ece_ppm: 0,
            subgroup_audit_digest: digest,
        },
        ood: OodArtifactV1 {
            artifact_digest: digest,
            policy_digest: digest,
            detector_digest: digest,
            support_digest: digest,
            generation: 1,
            valid_from_sequence: 1,
            expires_after_sequence: 1,
            maximum_in_domain_score: probability(words[3]),
            measured_false_acceptance_ppm: 0,
        },
        assignment,
        candidates,
    };
    let routing = if words[5] == 0 {
        KernelRiskRouting::RequestRisk
    } else {
        KernelRiskRouting::ProfileSlowPath
    };
    (request, routing)
}

fn reply_words(ids: &[StableId], result: Result<NumericResult, CalibratedError>) -> Vec<u64> {
    let mut words = vec![0; 8 + ids.len()];
    words[0] = 1;
    words[4] = u64::MAX;
    words[5] = u64::try_from(ids.len()).unwrap();
    match result {
        Ok((disposition, propensities, abstain, slow)) => {
            match disposition {
                CalibratedDispositionV1::Selected(id) => {
                    words[2] = 0;
                    words[4] =
                        ids.iter()
                            .position(|candidate| candidate == &id)
                            .expect("original selected ID exists") as u64;
                }
                CalibratedDispositionV1::SlowPath(reason) => {
                    words[2] = 1;
                    words[3] = match reason {
                        SlowPathReasonV1::HighRisk => 1,
                        SlowPathReasonV1::OutOfDistribution => 2,
                        SlowPathReasonV1::LowConfidence => 3,
                        SlowPathReasonV1::Unsupported => 4,
                    };
                }
                CalibratedDispositionV1::Abstained(reason) => {
                    words[2] = 2;
                    words[3] = match reason {
                        AbstentionReasonV1::NoLegalCandidate => 1,
                        AbstentionReasonV1::RandomizedAbstain => 2,
                    };
                }
            }
            words[6] = abstain.raw();
            words[7] = slow.raw();
            assert_eq!(propensities.len(), ids.len());
            for (index, propensity) in propensities.iter().enumerate() {
                assert_eq!(&propensity.candidate_id, &ids[index]);
                words[8 + index] = propensity.probability.raw();
            }
        }
        Err(error) => {
            words[2] = 3;
            words[1] = match error {
                CalibratedError::EmptyDigest("random stream") => 1,
                CalibratedError::RandomDrawOutOfRange => 2,
                CalibratedError::ProbabilityNotNormalized => 3,
                CalibratedError::ProbabilityForIneligibleCandidate(id) => {
                    words[4] =
                        ids.iter()
                            .position(|candidate| candidate.as_str() == id)
                            .expect("original offending ID exists") as u64;
                    5
                }
                other => panic!("unexpected original numeric error: {other:?}"),
            };
        }
    }
    words
}

fn main() {
    let mut input = Vec::new();
    io::stdin().lock().read_to_end(&mut input).unwrap();
    let mut output = io::BufWriter::new(io::stdout().lock());
    let mut offset = 0;
    while offset < input.len() {
        assert!(input.len() - offset >= 80, "partial oracle header");
        let count = u64::from_le_bytes(input[offset + 8..offset + 16].try_into().unwrap());
        let count = usize::try_from(count).unwrap();
        assert!((1..=MAX_CANDIDATES).contains(&count));
        let length = 80 + 48 * count;
        assert!(input.len() - offset >= length, "partial oracle request");
        let frame = &input[offset..offset + length];
        let words = frame
            .chunks_exact(8)
            .map(|word| u64::from_le_bytes(word.try_into().unwrap()))
            .collect::<Vec<_>>();
        let (request, routing) = request_from_words(&words);
        let ids = request
            .candidates
            .iter()
            .map(|candidate| candidate.candidate_id.clone())
            .collect::<Vec<_>>();
        let result = original_reduce(request, routing);
        for word in reply_words(&ids, result) {
            output.write_all(&word.to_le_bytes()).unwrap();
        }
        offset += length;
    }
    assert_eq!(offset, input.len());
    output.flush().unwrap();
}
