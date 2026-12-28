use super::*;
use codex_hepta_types::Generation;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

pub(super) const Q: i64 = 1 << 24;
pub(super) type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;
pub(super) enum HeadKind {
    Coordinates,
    Zero,
    Overflow,
}
pub(super) enum Abi {
    SignedIdentity,
    Opaque,
}
#[derive(Clone, Copy)]
pub(super) enum Mode {
    Identity,
    Shift,
    Short,
    Indeterminate,
}
pub(super) struct Driver {
    calls: Arc<AtomicUsize>,
    mode: Mode,
}
impl SharedEncoderDriver for Driver {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.calls.fetch_add(1, Ordering::SeqCst);
        if matches!(self.mode, Mode::Indeterminate) {
            return Err(SharedEncoderDriverError::Indeterminate);
        }
        let mut values = request.input_features_q24.clone();
        match self.mode {
            Mode::Identity => {}
            Mode::Shift => values[0] += 1,
            Mode::Short => {
                values.pop();
            }
            Mode::Indeterminate => return Err(SharedEncoderDriverError::Indeterminate),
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
pub(super) struct Fixture {
    pub parent: CellHeadArtifactV1,
    pub bytes: Vec<u8>,
    pub spec: CellHeadDualFeatureSpecV1,
    pub calls: Arc<AtomicUsize>,
}
pub(super) fn fixture(
    width: usize,
    actions: usize,
    kind: HeadKind,
    abi: Abi,
) -> TestResult<Fixture> {
    let cell = StableId::new("cell:dual-cold-head")?;
    let generation = Generation::new(1)?;
    let profile = Digest32::of_bytes(b"authored-signed-coordinate-observations");
    let identity = CellHeadDualIdentityEncoderV1::new(profile, generation, width)?;
    let encoder = match abi {
        Abi::SignedIdentity => identity.encoder_digest(),
        Abi::Opaque => Digest32::of_bytes(b"original-opaque-identity-driver"),
    };
    let mut weights = vec![0; width * (actions + 2)];
    match kind {
        HeadKind::Coordinates => {
            for i in 0..actions {
                weights[i * width + i % width] = Q;
            }
        }
        HeadKind::Zero => {}
        HeadKind::Overflow => weights[0] = 8 * Q,
    }
    let mut bias = vec![0; actions + 2];
    bias[actions] = Q / 4;
    bias[actions + 1] = Q / 2;
    let digest = canonical_cell_head_digest_v1(
        &cell, generation, encoder, width, actions, &weights, &bias, Q,
    );
    let head = CellHeadV1::new(
        cell, generation, encoder, digest, width, actions, weights, bias, Q,
    )?;
    let parent = CellHeadArtifactV1::from_head(head);
    let bytes = parent.to_bytes()?;
    Ok(Fixture {
        parent,
        spec: CellHeadDualFeatureSpecV1 {
            artifact_digest: Digest32::of_bytes(&bytes),
            source_profile_digest: profile,
            feature_input_width: width,
            candidate_ids: (0..actions)
                .map(|i| StableId::new(format!("action:{i}")))
                .collect::<Result<_, _>>()?,
        },
        bytes,
        calls: Arc::new(AtomicUsize::new(0)),
    })
}
impl Fixture {
    pub fn owner(&self, mode: Mode) -> TestResult<SharedEncoderOwnerV1<Driver>> {
        Ok(SharedEncoderOwnerV1::new(
            self.parent.head().encoder_digest(),
            self.parent.head().generation(),
            Driver {
                calls: Arc::clone(&self.calls),
                mode,
            },
        )?)
    }
    pub fn request(
        &self,
        binding: &CellHeadDualFeatureBindingV1,
    ) -> TestResult<CellHeadDualActionRequestV1> {
        let values = (0..self.spec.feature_input_width)
            .map(|i| (i as i64 % 7 - 3) * Q / 8)
            .collect::<Vec<_>>();
        Ok(CellHeadDualActionRequestV1 {
            request_id: StableId::new("request:dual-cold")?,
            binding_digest: binding.binding_digest,
            source_cell_id: StableId::new("cell:actual-feature-source")?,
            source_evidence_digest: Digest32::of_bytes(b"authored-observation-not-permission"),
            source_profile_digest: self.spec.source_profile_digest,
            input_digest: canonical_shared_encoder_input_digest_v1(&values),
            input_q24: values,
        })
    }
    pub fn batch(
        &self,
        generation: Generation,
        name: &str,
        values: Vec<i64>,
    ) -> TestResult<SharedFeatureBatchV1> {
        let mut owner = CellHeadDualIdentityEncoderV1::new(
            self.spec.source_profile_digest,
            generation,
            self.spec.feature_input_width,
        )?
        .into_owner()?;
        Ok(owner.encode_for_cells(
            &SharedEncoderRequestV1 {
                request_id: StableId::new(name)?,
                generation,
                encoder_digest: owner.encoder_digest(),
                input_digest: canonical_shared_encoder_input_digest_v1(&values),
                input_features_q24: values,
            },
            std::slice::from_ref(self.parent.head().cell_id()),
        )?)
    }
}
