// Oracle-only transport. Business decisions come from the unchanged Rust body.
const INPUT_MAGIC: &[u8; 8] = b"IADMSP01";
const OUTPUT_MAGIC: &[u8; 8] = b"IADMPA01";
const DIGEST_NAMES: [&str; 16] = [
    "objective",
    "objective class",
    "state",
    "policy",
    "completeness receipt",
    "generator",
    "grammar",
    "hard filter",
    "truncation",
    "candidate set",
    "candidate order",
    "calibration artifact",
    "calibration subgroup audit",
    "ood artifact",
    "ood detector",
    "ood support",
];

struct Reader<'a> {
    raw: &'a [u8],
    at: usize,
}
impl<'a> Reader<'a> {
    fn new(raw: &'a [u8]) -> Self {
        Self { raw, at: 0 }
    }
    fn take(&mut self, n: usize) -> &'a [u8] {
        let end = self
            .at
            .checked_add(n)
            .expect("oracle input offset overflow");
        assert!(end <= self.raw.len(), "truncated oracle input");
        let out = &self.raw[self.at..end];
        self.at = end;
        out
    }
    fn byte(&mut self) -> u8 {
        self.take(1)[0]
    }
    fn bool(&mut self) -> bool {
        match self.byte() {
            0 => false,
            1 => true,
            _ => panic!("bad oracle bool"),
        }
    }
    fn u32(&mut self) -> u32 {
        u32::from_le_bytes(self.take(4).try_into().expect("four bytes"))
    }
    fn u64(&mut self) -> u64 {
        u64::from_le_bytes(self.take(8).try_into().expect("eight bytes"))
    }
    fn text(&mut self, maximum: usize) -> String {
        let n = self.u32() as usize;
        assert!(n <= maximum, "oracle text bound");
        String::from_utf8(self.take(n).to_vec()).expect("typed UTF-8 oracle input")
    }
    fn id(&mut self) -> StableId {
        StableId::new(self.text(128)).expect("original StableId admission")
    }
    fn digest(&mut self) -> Digest32 {
        Digest32::from_array(self.take(32).try_into().expect("32 bytes"))
    }
    fn probability(&mut self) -> ProbabilityQ32 {
        ProbabilityQ32::from_raw(self.u64()).expect("original probability admission")
    }
    fn finish(self) {
        assert_eq!(self.at, self.raw.len(), "extra oracle input");
    }
}

fn decode_typed(raw: &[u8]) -> CalibratedDecisionRequestV1 {
    let mut r = Reader::new(raw);
    let modes = [r.byte(), r.byte()];
    let indexes = [r.byte(), r.byte()];
    assert!(modes.iter().all(|x| *x <= 2));
    assert!(indexes.iter().all(|x| *x < 32));
    let decision_id = r.id();
    let objective_digest = r.digest();
    let objective_class_digest = r.digest();
    let state_digest = r.digest();
    let policy_digest = r.digest();
    let policy_generation = r.u64();
    let sequence = r.u64();
    let minimum_confidence = r.probability();
    let maximum_ece_ppm = r.u32();
    let maximum_ood_false_acceptance_ppm = r.u32();
    let risk_class = match r.byte() {
        0 => RiskClass::Low,
        1 => RiskClass::Elevated,
        2 => RiskClass::High,
        _ => panic!("bad risk"),
    };
    let completeness = CandidateSetCompletenessBindingV1 {
        receipt_digest: r.digest(),
        generator_digest: r.digest(),
        grammar_digest: r.digest(),
        hard_filter_digest: r.digest(),
        truncation_digest: r.digest(),
        candidate_set_digest: r.digest(),
        canonical_order_digest: r.digest(),
        candidate_count: r.u32(),
        omitted_count_bound: r.u32(),
    };
    let calibration = CalibrationArtifactV1 {
        artifact_digest: r.digest(),
        policy_digest: r.digest(),
        objective_class_digest: r.digest(),
        subgroup_audit_digest: r.digest(),
        generation: r.u64(),
        valid_from_sequence: r.u64(),
        expires_after_sequence: r.u64(),
        measured_ece_ppm: r.u32(),
    };
    let ood = OodArtifactV1 {
        artifact_digest: r.digest(),
        policy_digest: r.digest(),
        detector_digest: r.digest(),
        support_digest: r.digest(),
        generation: r.u64(),
        valid_from_sequence: r.u64(),
        expires_after_sequence: r.u64(),
        maximum_in_domain_score: r.probability(),
        measured_false_acceptance_ppm: r.u32(),
    };
    let assignment = match r.byte() {
        0 => AssignmentModeV1::Deterministic,
        1 => AssignmentModeV1::CounterBased {
            random_stream_digest: r.digest(),
            draw: r.probability(),
            abstain_probability: r.probability(),
        },
        _ => panic!("bad assignment mode"),
    };
    let n = r.u32() as usize;
    assert!(n <= 129, "bounded typed corpus count");
    let mut candidates = Vec::with_capacity(n);
    for _ in 0..n {
        candidates.push(CalibratedActionCandidateV1 {
            candidate_id: r.id(),
            legal: r.bool(),
            hard_veto: r.bool(),
            utility: FixedQ32::from_raw(r.u64() as i64),
            calibrated_confidence: r.probability(),
            ood_score: r.probability(),
            assignment_probability: r.probability(),
            support_digest: r.digest(),
        });
    }
    r.finish();
    let mut request = CalibratedDecisionRequestV1 {
        decision_id,
        objective_digest,
        objective_class_digest,
        state_digest,
        policy_digest,
        policy_generation,
        sequence,
        minimum_confidence,
        maximum_ece_ppm,
        maximum_ood_false_acceptance_ppm,
        risk_class,
        completeness,
        calibration,
        ood,
        assignment,
        candidates,
    };
    // Resolve constructor instructions using the exact original helpers. These
    // instructions are not fields of the native frame or substitutes for hashes.
    if (1..=MAX_CANDIDATES).contains(&n) {
        let actual = [
            canonical_candidate_set_digest_v1(&request.candidates).expect("bounded set encoding"),
            canonical_candidate_order_digest_v1(&request.candidates)
                .expect("bounded order encoding"),
        ];
        for i in 0..2 {
            if modes[i] != 1 {
                let mut bytes = actual[i].into_array();
                if modes[i] == 2 {
                    bytes[indexes[i] as usize] ^= 1;
                }
                let value = Digest32::from_array(bytes);
                if i == 0 {
                    request.completeness.candidate_set_digest = value;
                } else {
                    request.completeness.canonical_order_digest = value;
                }
            }
        }
    }
    request
}

fn put_u32(out: &mut Vec<u8>, value: u32) {
    out.extend_from_slice(&value.to_le_bytes());
}
fn put_u64(out: &mut Vec<u8>, value: u64) {
    out.extend_from_slice(&value.to_le_bytes());
}
fn put_bytes(out: &mut Vec<u8>, value: &[u8]) {
    put_u32(out, u32::try_from(value.len()).expect("bounded length"));
    out.extend_from_slice(value);
}
fn put_digest(out: &mut Vec<u8>, value: Digest32) {
    out.extend_from_slice(value.as_array());
}

fn encode_typed(r: &CalibratedDecisionRequestV1) -> Vec<u8> {
    let mut out = vec![1, 1, 0, 0]; // resolved, explicit original digest values
    put_bytes(&mut out, r.decision_id.as_str().as_bytes());
    for d in [
        r.objective_digest,
        r.objective_class_digest,
        r.state_digest,
        r.policy_digest,
    ] {
        put_digest(&mut out, d);
    }
    for n in [r.policy_generation, r.sequence, r.minimum_confidence.raw()] {
        put_u64(&mut out, n);
    }
    put_u32(&mut out, r.maximum_ece_ppm);
    put_u32(&mut out, r.maximum_ood_false_acceptance_ppm);
    out.push(match r.risk_class {
        RiskClass::Low => 0,
        RiskClass::Elevated => 1,
        RiskClass::High => 2,
    });
    let c = &r.completeness;
    for d in [
        c.receipt_digest,
        c.generator_digest,
        c.grammar_digest,
        c.hard_filter_digest,
        c.truncation_digest,
        c.candidate_set_digest,
        c.canonical_order_digest,
    ] {
        put_digest(&mut out, d);
    }
    put_u32(&mut out, c.candidate_count);
    put_u32(&mut out, c.omitted_count_bound);
    let c = &r.calibration;
    for d in [
        c.artifact_digest,
        c.policy_digest,
        c.objective_class_digest,
        c.subgroup_audit_digest,
    ] {
        put_digest(&mut out, d);
    }
    for n in [
        c.generation,
        c.valid_from_sequence,
        c.expires_after_sequence,
    ] {
        put_u64(&mut out, n);
    }
    put_u32(&mut out, c.measured_ece_ppm);
    let c = &r.ood;
    for d in [
        c.artifact_digest,
        c.policy_digest,
        c.detector_digest,
        c.support_digest,
    ] {
        put_digest(&mut out, d);
    }
    for n in [
        c.generation,
        c.valid_from_sequence,
        c.expires_after_sequence,
        c.maximum_in_domain_score.raw(),
    ] {
        put_u64(&mut out, n);
    }
    put_u32(&mut out, c.measured_false_acceptance_ppm);
    match &r.assignment {
        AssignmentModeV1::Deterministic => out.push(0),
        AssignmentModeV1::CounterBased {
            random_stream_digest,
            draw,
            abstain_probability,
        } => {
            out.push(1);
            put_digest(&mut out, *random_stream_digest);
            put_u64(&mut out, draw.raw());
            put_u64(&mut out, abstain_probability.raw());
        }
    }
    put_u32(
        &mut out,
        r.candidates.len().try_into().expect("bounded count"),
    );
    for c in &r.candidates {
        put_bytes(&mut out, c.candidate_id.as_str().as_bytes());
        out.push(u8::from(c.legal));
        out.push(u8::from(c.hard_veto));
        for n in [
            c.utility.raw() as u64,
            c.calibrated_confidence.raw(),
            c.ood_score.raw(),
            c.assignment_probability.raw(),
        ] {
            put_u64(&mut out, n);
        }
        put_digest(&mut out, c.support_digest);
    }
    out
}

fn admission_frame(r: &CalibratedDecisionRequestV1) -> Vec<u8> {
    let n = r.candidates.len();
    let bounded = (1..=MAX_CANDIDATES).contains(&n);
    let computed = if bounded {
        [
            canonical_candidate_set_digest_v1(&r.candidates).expect("original set encoding"),
            canonical_candidate_order_digest_v1(&r.candidates).expect("original order encoding"),
        ]
    } else {
        [Digest32::ZERO; 2]
    };
    let mut out = Vec::with_capacity(800 + if bounded { 168 * n } else { 0 });
    for value in [
        1,
        u64::try_from(n).expect("native count"),
        u64::from(r.completeness.candidate_count),
        r.policy_generation,
        r.sequence,
        r.calibration.generation,
        r.calibration.valid_from_sequence,
        r.calibration.expires_after_sequence,
        u64::from(r.calibration.measured_ece_ppm),
        r.ood.generation,
        r.ood.valid_from_sequence,
        r.ood.expires_after_sequence,
        u64::from(r.ood.measured_false_acceptance_ppm),
        u64::from(r.maximum_ece_ppm),
        u64::from(r.maximum_ood_false_acceptance_ppm),
        0,
    ] {
        put_u64(&mut out, value);
    }
    for digest in [
        r.objective_digest,
        r.objective_class_digest,
        r.state_digest,
        r.policy_digest,
        r.completeness.receipt_digest,
        r.completeness.generator_digest,
        r.completeness.grammar_digest,
        r.completeness.hard_filter_digest,
        r.completeness.truncation_digest,
        r.completeness.candidate_set_digest,
        r.completeness.canonical_order_digest,
        r.calibration.artifact_digest,
        r.calibration.subgroup_audit_digest,
        r.ood.artifact_digest,
        r.ood.detector_digest,
        r.ood.support_digest,
        r.calibration.policy_digest,
        r.ood.policy_digest,
        r.calibration.objective_class_digest,
        computed[0],
        computed[1],
    ] {
        put_digest(&mut out, digest);
    }
    assert_eq!(out.len(), 800);
    if bounded {
        for candidate in &r.candidates {
            let id = candidate.candidate_id.as_str().as_bytes();
            assert!((1..=128).contains(&id.len()));
            put_u64(&mut out, id.len() as u64);
            out.extend_from_slice(id);
            out.resize(out.len() + 128 - id.len(), 0);
            put_digest(&mut out, candidate.support_digest);
        }
    }
    assert_eq!(out.len(), 800 + if bounded { 168 * n } else { 0 });
    out
}

fn result_code(result: &Result<(), CalibratedError>, r: &CalibratedDecisionRequestV1) -> u64 {
    match result {
        Ok(()) => 0,
        Err(CalibratedError::CandidateCountOutOfRange) => 1,
        Err(CalibratedError::CandidateSetMismatch) => 2,
        Err(CalibratedError::CandidateOrderDigestMismatch) => 3,
        Err(CalibratedError::CandidateCountMismatch) => 4,
        Err(CalibratedError::ArtifactPolicyMismatch) => 5,
        Err(CalibratedError::ArtifactObjectiveMismatch) => 6,
        Err(CalibratedError::ArtifactGenerationMismatch) => 7,
        Err(CalibratedError::ArtifactWindowInvalid) => 8,
        Err(CalibratedError::ArtifactExpired) => 9,
        Err(CalibratedError::CalibrationQualityInsufficient) => 10,
        Err(CalibratedError::OodQualityInsufficient) => 11,
        Err(CalibratedError::NonCanonicalCandidateOrder) => {
            512 + 1
                + r.candidates
                    .windows(2)
                    .position(|w| w[0].candidate_id >= w[1].candidate_id)
                    .expect("original order witness") as u64
        }
        Err(CalibratedError::EmptyDigest("candidate support")) => {
            768 + r
                .candidates
                .iter()
                .position(|c| c.support_digest.is_zero())
                .expect("original support witness") as u64
        }
        Err(CalibratedError::EmptyDigest(name)) => {
            256 + DIGEST_NAMES
                .iter()
                .position(|n| n == name)
                .expect("original digest name") as u64
        }
        Err(error) => panic!("unexpected original admission result: {error:?}"),
    }
}

fn main() -> io::Result<()> {
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    let mut batch = Reader::new(&input);
    assert_eq!(batch.take(8), INPUT_MAGIC);
    let count = batch.u32();
    assert!(count <= 20_000);
    let mut output = io::BufWriter::new(io::stdout().lock());
    output.write_all(OUTPUT_MAGIC)?;
    output.write_all(&count.to_le_bytes())?;
    for _ in 0..count {
        let label = batch.text(256);
        let n = batch.u32() as usize;
        assert!(n <= 100_000, "bounded full typed request");
        let request = decode_typed(batch.take(n));
        let before = request.clone();
        let result = validate_request(&request); // exact, unchanged c9ae function
        assert_eq!(request, before, "original validation mutated the request");
        let code = result_code(&result, &request);
        let normalized = encode_typed(&request);
        assert_eq!(
            decode_typed(&normalized),
            request,
            "full typed transport roundtrip"
        );
        let frame = admission_frame(&request);
        let debug = format!("{result:?}");
        let mut row = Vec::new();
        put_bytes(&mut row, label.as_bytes());
        put_bytes(&mut row, &normalized);
        put_bytes(&mut row, &frame);
        for value in [1, request.candidates.len() as u64, code] {
            put_u64(&mut row, value);
        }
        put_bytes(&mut row, debug.as_bytes());
        output.write_all(&row)?;
    }
    batch.finish();
    output.flush()
}
