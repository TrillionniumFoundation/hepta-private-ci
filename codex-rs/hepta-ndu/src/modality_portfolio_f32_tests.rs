use std::fmt::Debug;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_hepta_neuron::ModalityF32InputV1;
use codex_hepta_neuron::ModalityF32SpecV1;
use codex_hepta_neuron::ModalityProjectorV1;
use codex_hepta_neuron::SharedEncoderDriverError;
use codex_hepta_neuron::SharedEncoderOutputV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::canonical_modality_projector_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use pretty_assertions::assert_eq;

use super::*;
use crate::modality_portfolio::ModalityV1;

const Q: i64 = 1 << 24;
const WEIGHTS: [[i64; 8]; 4] = [
    [Q / 2, Q / 4, 0, 0, 0, 0, 0, 0],
    [0, Q / 2, -Q / 2, 0, 0, 0, 0, 0],
    [Q / 2, 0, Q / 2, 0, 0, 0, 0, 0],
    [0, Q / 2, 0, Q / 2, 0, 0, 0, 0],
];

fn must<T, E: Debug>(r: Result<T, E>) -> T {
    match r {
        Ok(v) => v,
        Err(e) => panic!("unexpected fixture error: {e:?}"),
    }
}
fn id(s: &str) -> StableId {
    must(StableId::new(s))
}
fn generation() -> Generation {
    must(Generation::new(/*value*/ 1))
}

// Nonidentity, explicitly synthetic matrix. No learned checkpoint claim.
// Each returned coordinate is actually computed from the supplied stem.
struct LinearFixtureDriver {
    calls: Arc<AtomicUsize>,
    macs: Arc<AtomicUsize>,
    truncate: bool,
}
impl SharedEncoderDriver for LinearFixtureDriver {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
        if request.input_features_q24.len() != 8 {
            return Err(SharedEncoderDriverError::Rejected);
        }
        let mut values = Vec::new();
        for row in WEIGHTS {
            let mut sum = 0_i128;
            for (w, x) in row.into_iter().zip(&request.input_features_q24) {
                let product = i128::from(w)
                    .checked_mul(i128::from(*x))
                    .ok_or(SharedEncoderDriverError::Rejected)?;
                sum = sum
                    .checked_add(product)
                    .ok_or(SharedEncoderDriverError::Rejected)?;
                self.macs.fetch_add(/*val*/ 1, Ordering::SeqCst);
            }
            values.push(
                i64::try_from(sum / i128::from(Q))
                    .map_err(|_| SharedEncoderDriverError::Rejected)?,
            );
        }
        if self.truncate {
            values.pop();
        }
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&values),
            feature_vector_q24: values,
        })
    }
}

struct Fixture {
    stem: MultimodalStemProjectionV1,
    binding: MultimodalF32BindingV1,
    ids: [StableId; 4],
    tensor: StableId,
    bytes: [[u8; 4]; 4],
}
impl Fixture {
    fn model() -> Digest32 {
        Digest32::of_bytes(b"explicit-synthetic-f32-source")
    }
    fn contract() -> Digest32 {
        Digest32::of_bytes(b"four-scalar-fixture-v1")
    }
    fn encoder() -> Digest32 {
        let mut bytes = b"explicit-fixture-linear-i128-trunc-q24-v1".to_vec();
        for value in WEIGHTS.into_iter().flatten() {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        Digest32::of_bytes(&bytes)
    }
    fn new() -> Self {
        let ids = PORTFOLIO_F32_MODALITIES_V1.map(id);
        let projectors = ids
            .iter()
            .map(|name| {
                let weights = vec![Q];
                let bias = vec![0];
                let digest = canonical_modality_projector_digest_v1(
                    name,
                    generation(),
                    /*input_width*/ 1,
                    /*output_width*/ 1,
                    &weights,
                    &bias,
                );
                must(ModalityProjectorV1::new(
                    name.clone(),
                    generation(),
                    digest,
                    /*input_width*/ 1,
                    /*output_width*/ 1,
                    weights,
                    bias,
                ))
            })
            .collect();
        let stem = must(MultimodalStemProjectionV1::new(generation(), projectors));
        let tensor = id("fixture.scalar");
        let specs = ids
            .iter()
            .map(|name| ModalityF32SpecV1 {
                modality_id: name.clone(),
                tensor_id: tensor.clone(),
            })
            .collect();
        let binding = must(MultimodalF32BindingV1::new(
            &stem,
            Self::model(),
            Self::contract(),
            Self::encoder(),
            specs,
        ));
        Self {
            stem,
            binding,
            ids,
            tensor,
            bytes: [0x3f00_0000_u32, 0x3f80_0000, 0xbe80_0000, 0x3e00_0000].map(u32::to_le_bytes),
        }
    }
    fn inputs(&self) -> Vec<ModalityF32InputV1<'_>> {
        [3, 1, 0, 2]
            .map(|i| ModalityF32InputV1 {
                modality_id: &self.ids[i],
                tensor_id: &self.tensor,
                shape: &[1],
                values_f32le: &self.bytes[i],
            })
            .to_vec()
    }
    fn input<'a>(
        &'a self,
        inputs: &'a [ModalityF32InputV1<'a>],
        request_id: &str,
    ) -> F32PortfolioInputV1<'a> {
        F32PortfolioInputV1 {
            binding: &self.binding,
            stem: &self.stem,
            request_id: id(request_id),
            request: MultimodalF32RequestV1 {
                generation: generation(),
                source_model_digest: Self::model(),
                source_contract_digest: Self::contract(),
                inputs,
            },
        }
    }
    fn layout(&self) -> F32PortfolioLayoutV1 {
        must(F32PortfolioLayoutV1::new(
            &self.stem,
            &self.binding,
            Self::encoder(),
            [1; 4],
            F32PortfolioCostAdmissionV1 {
                encoder_macs_upper_bound: 32,
                cost_contract_digest: Digest32::of_bytes(b"fixture:4-stem+32-encoder-macs"),
            },
        ))
    }
}
fn parameters() -> F32PortfolioParametersV1 {
    F32PortfolioParametersV1 {
        session_id: 1,
        q_index: 0,
        q_digest: Digest32::of_bytes(b"fixture-query"),
        policy: PolicyV1::Adaptive,
    }
}
fn driver() -> (
    SharedEncoderOwnerV1<LinearFixtureDriver>,
    Arc<AtomicUsize>,
    Arc<AtomicUsize>,
) {
    let calls = Arc::new(AtomicUsize::new(/*v*/ 0));
    let macs = Arc::new(AtomicUsize::new(/*v*/ 0));
    let owner = must(SharedEncoderOwnerV1::new(
        Fixture::encoder(),
        generation(),
        LinearFixtureDriver {
            calls: Arc::clone(&calls),
            macs: Arc::clone(&macs),
            truncate: false,
        },
    ));
    (owner, calls, macs)
}
fn start(
    f: &Fixture,
    encoder: &mut SharedEncoderOwnerV1<LinearFixtureDriver>,
) -> F32PortfolioSessionV1 {
    let inputs = f.inputs();
    must(F32PortfolioSessionV1::encode_and_initialize(
        parameters(),
        f.layout(),
        encoder,
        f.input(&inputs, "first-forward"),
    ))
}
enum ChoiceFixture {
    RefineImage,
    Emit,
}
// A synthetic complete JOINT law computed from the actual returned feature.
// These test counterfactuals are not a calibrated natural-model reward law.
fn law(session: &F32PortfolioSessionV1, choice: ChoiceFixture) -> String {
    let amplitude = session.latents()[0].values_q24()[0];
    let next = amplitude as f64 / Q as f64;
    let mut fields = vec![
        "1".to_string(),
        Digest32::of_bytes(b"fixture-target").to_string(),
        "2".to_string(),
        "lo".to_string(),
        (-next).to_string(),
        "hi".to_string(),
        next.to_string(),
        "10".to_string(),
    ];
    for action in [
        "EMIT",
        "REFINE_text",
        "REFINE_audio",
        "REFINE_image",
        "REFINE_video",
    ] {
        for (state, sign) in [("lo", -1_i64), ("hi", 1_i64)] {
            let reward_q24 = match (&choice, action) {
                (ChoiceFixture::RefineImage, "EMIT") => sign * amplitude,
                (ChoiceFixture::RefineImage, "REFINE_image") | (ChoiceFixture::Emit, "EMIT") => {
                    -sign * amplitude
                }
                _ => -amplitude, // Original empirical reward domain is [-1, 1].
            };
            fields.extend([
                format!("{action}:{state}"),
                action.to_string(),
                state.to_string(),
                (reward_q24 * 256).to_string(),
                Digest32::of_parts(&[
                    b"synthetic-joint-observation-v1",
                    session.latents()[0].encoder_binding_digest().as_array(),
                    action.as_bytes(),
                    state.as_bytes(),
                    &reward_q24.to_be_bytes(),
                ])
                .to_string(),
            ]);
        }
    }
    fields.join("\t")
}

#[test]
fn actual_encoder_initializes_canonical_latents_and_owner_permutation() {
    let f = Fixture::new();
    let (mut encoder, calls, macs) = driver();
    let session = start(&f, &mut encoder);
    assert_eq!(
        session
            .latents()
            .each_ref()
            .map(super::F32PortfolioLatentV1::values_q24),
        [
            &[Q / 2][..],
            &[5 * Q / 8][..],
            &[Q / 8][..],
            &[9 * Q / 16][..]
        ]
    );
    let state = session.snapshot();
    assert_eq!(
        (state.version, state.remaining_macs, state.phase),
        (0, 347_648, PhaseV1::Ready)
    );
    assert_eq!(
        state.latent_digests,
        OWNER_TO_CANONICAL.map(|i| session.latents()[i].digest())
    );
    assert_eq!(
        (calls.load(Ordering::SeqCst), macs.load(Ordering::SeqCst)),
        (1, 32)
    );
}

#[test]
fn joint_choice_real_forward_ack_and_computed_output_ack_are_distinct() {
    let mut f = Fixture::new();
    let (mut encoder, calls, macs) = driver();
    let mut session = start(&f, &mut encoder);
    let initial = session.clone();
    let wire = law(&session, ChoiceFixture::RefineImage);
    let reply = must(session.choose_joint(session.snapshot(), &wire));
    assert!(reply.contains("\tREFINE_image\t"));
    assert_eq!(
        session.snapshot().phase,
        PhaseV1::AwaitRefinement(ModalityV1::Image)
    );
    assert_eq!(session.snapshot().counts, [0, 0, 1, 0]);
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    f.bytes[1] = 0x3fc0_0000_u32.to_le_bytes();
    let inputs = f.inputs();
    must(session.refine_from_f32(
        session.snapshot(),
        &mut encoder,
        f.input(&inputs, "second-forward"),
    ));
    assert_eq!(session.latents()[1].values_q24(), &[7 * Q / 8]);
    for i in [0, 2, 3] {
        assert_eq!(session.latents()[i], initial.latents()[i]);
    }
    assert_ne!(
        session.latents()[1].encoder_binding_digest(),
        initial.latents()[1].encoder_binding_digest()
    );
    let wire = law(&session, ChoiceFixture::Emit);
    must(session.choose_joint(session.snapshot(), &wire));
    assert_eq!(
        (session.snapshot().phase, session.snapshot().remaining_macs),
        (PhaseV1::AwaitOutputs, 8_704)
    );
    // Honest fixture serialization, not a natural decoder checkpoint.
    let artifacts = session
        .latents()
        .each_ref()
        .map(|latent| format!("fixture-q24:{:?}", latent.values_q24()).into_bytes());
    let expected_hashes = OWNER_TO_CANONICAL.map(|i| Digest32::of_bytes(&artifacts[i]));
    must(session.confirm_output_bytes(session.snapshot(), artifacts.each_ref().map(Vec::as_slice)));
    assert_eq!(session.output_digests(), Some(expected_hashes));
    assert_eq!(session.snapshot().phase, PhaseV1::Sealed);
    assert_eq!(
        (calls.load(Ordering::SeqCst), macs.load(Ordering::SeqCst)),
        (2, 64)
    );
}

#[test]
fn stale_and_incomplete_joint_law_leave_owner_and_latents_unchanged() {
    let f = Fixture::new();
    let (mut encoder, calls, _) = driver();
    let mut session = start(&f, &mut encoder);
    let before = session.clone();
    let mut stale = session.snapshot();
    stale.remaining_macs -= 1;
    assert!(
        session
            .choose_joint(stale, &law(&session, ChoiceFixture::Emit))
            .is_err()
    );
    let full = law(&session, ChoiceFixture::Emit);
    let mut fields: Vec<_> = full.split('\t').map(str::to_string).collect();
    fields[7] = "8".to_string();
    fields.truncate(fields.len() - 10); // No video action: not a complete menu.
    assert!(
        session
            .choose_joint(session.snapshot(), &fields.join("\t"))
            .is_err()
    );
    assert_eq!(session, before);
    assert_eq!(calls.load(Ordering::SeqCst), 1);
}

#[test]
fn invalid_input_never_calls_driver_and_wrong_return_width_counts_one_call() {
    let mut f = Fixture::new();
    let (mut encoder, calls, _) = driver();
    f.bytes[0] = 0x7fc0_0000_u32.to_le_bytes();
    let inputs = f.inputs();
    assert!(
        F32PortfolioSessionV1::encode_and_initialize(
            parameters(),
            f.layout(),
            &mut encoder,
            f.input(&inputs, "nan"),
        )
        .is_err()
    );
    assert_eq!(calls.load(Ordering::SeqCst), 0);
    let f = Fixture::new();
    let mut raw_driver = encoder.into_driver();
    raw_driver.truncate = true;
    let mut encoder = must(SharedEncoderOwnerV1::new(
        Fixture::encoder(),
        generation(),
        raw_driver,
    ));
    let inputs = f.inputs();
    let result = F32PortfolioSessionV1::encode_and_initialize(
        parameters(),
        f.layout(),
        &mut encoder,
        f.input(&inputs, "wrong-width"),
    );
    assert!(matches!(
        result,
        Err(F32PortfolioError::Layout("returned output width"))
    ));
    assert_eq!(calls.load(Ordering::SeqCst), 1);
}

#[test]
fn admitted_layout_macs_and_pending_phase_are_not_bypassed() {
    let f = Fixture::new();
    let rejected = F32PortfolioLayoutV1::new(
        &f.stem,
        &f.binding,
        Fixture::encoder(),
        [1; 4],
        F32PortfolioCostAdmissionV1 {
            encoder_macs_upper_bound: 3_584,
            cost_contract_digest: Digest32::of_bytes(b"too-large-with-four-stem-macs"),
        },
    );
    assert!(rejected.is_err());
    let (mut encoder, calls, _) = driver();
    let mut session = start(&f, &mut encoder);
    let before = session.clone();
    let inputs = f.inputs();
    assert!(
        session
            .refine_from_f32(
                session.snapshot(),
                &mut encoder,
                f.input(&inputs, "not-selected"),
            )
            .is_err()
    );
    assert!(
        session
            .confirm_output_bytes(session.snapshot(), [b""; 4])
            .is_err()
    );
    assert_eq!(session, before);
    assert_eq!(calls.load(Ordering::SeqCst), 1);
}

#[path = "modality_portfolio_f32_riccati_tests.rs"]
mod riccati_tests;

#[path = "modality_portfolio_ledger_tests.rs"]
mod ledger;

#[cfg(unix)]
#[path = "modality_portfolio_preference_tests.rs"]
mod preference_adoption;
