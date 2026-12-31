//! Both actual loaded tensors enter the existing complete Q24 kernel.
use std::sync::Arc;
use std::time::Instant;
use codex_hepta_agentd::{NativeQ24EncoderMaterialV1, native_cell_request_bytes_profile_v1, native_q24_encoder_law_v1};
use codex_hepta_infer_core::pinned_projection_v1::{PinnedQ24ProjectionConfigV1, PinnedQ24ProjectionV1, ProjectionSourcePinsV1};
use codex_hepta_infer_core::shared_feature_v2::{SharedFeatureCacheV2, SharedFeatureIdentityV2};
use codex_hepta_types::Digest32;
use super::{NativeQ24EncoderErrorV1 as E, NativeQ24EncoderWorkV1};

pub(super) struct Kernel {
    base: PinnedQ24ProjectionV1,
    adapter: PinnedQ24ProjectionV1,
    pins: ProjectionSourcePinsV1,
    digest: Digest32,
}
impl Kernel {
    pub(super) fn new(material: &NativeQ24EncoderMaterialV1) -> Result<Self, E> {
        let base = material.base();
        let adapter = material.adapter();
        let pins = ProjectionSourcePinsV1 {
            encoder_digest: material.binding().encoder_digest(),
            tokenizer_digest: native_cell_request_bytes_profile_v1(),
            preprocessor_digest: Digest32::of_parts(&[
                b"hepta.native-q24.declared-right-zero-pad.v1\0",
                native_cell_request_bytes_profile_v1().as_array(),
                &(base.input_width() as u64).to_be_bytes(),
            ]),
            normalizer_digest: Digest32::of_bytes(b"hepta.native-q24.complete-byte-over-256.input-units.v1\0"),
            quantization_digest: native_q24_encoder_law_v1(),
        };
        let base_kernel = PinnedQ24ProjectionV1::new(PinnedQ24ProjectionConfigV1 {
            source: pins, source_width: base.input_width(), cell_width: base.output_width(),
            weights_q24: Arc::from(base.weights_q24()), bias_q24: Arc::from(base.bias_q24()),
        })?;
        let mut adapter_pins = pins;
        adapter_pins.normalizer_digest = base_kernel.projected_normalizer_digest();
        let adapter_kernel = PinnedQ24ProjectionV1::new(PinnedQ24ProjectionConfigV1 {
            source: adapter_pins, source_width: adapter.input_width(), cell_width: adapter.output_width(),
            weights_q24: Arc::from(adapter.weights_q24()), bias_q24: Arc::from(adapter.bias_q24()),
        })?;
        let digest = Digest32::of_parts(&[
            b"hepta.native-q24.actual-two-kernel-bindings.v1\0",
            base.payload_digest().as_array(), adapter.payload_digest().as_array(),
            base_kernel.projection_digest().as_array(), adapter_kernel.projection_digest().as_array(),
        ]);
        Ok(Self { base: base_kernel, adapter: adapter_kernel, pins, digest })
    }
    pub(super) fn pins(&self) -> ProjectionSourcePinsV1 { self.pins }
    pub(super) fn digest(&self) -> Digest32 { self.digest }

    pub(super) fn evaluate(&self, original: &[i64], identity: &SharedFeatureIdentityV2,
        now: u64, expires: u64, work: &mut NativeQ24EncoderWorkV1) -> Result<Vec<i64>, E>
    {
        if original.is_empty() || original.len() > self.base.source_width()
            || original.iter().any(|x| !(0..=(255_i64 << 16)).contains(x) || x % (1 << 16) != 0)
        { return Err(E::Binding("complete byte profile or declared input capacity")); }
        let began = Instant::now();
        let result = (|| {
            // Explicit model preprocessing; original length and every original
            // byte stay in the request/plan. Nothing is truncated or retagged.
            let mut padded = original.to_vec();
            padded.resize(self.base.source_width(), /*value*/ 0);
            let mut cache = SharedFeatureCacheV2::new(/*maximum_entries*/ 2, /*maximum_bytes*/ 2 * 64 * std::mem::size_of::<i64>())
                .map_err(|_| E::Binding("bounded projection cache"))?;
            work.projection_invocations += 1;
            work.matrix_macs_upper_bound += (self.base.source_width() * self.base.cell_width()) as u64;
            let first = self.base.project_into_cache(&mut cache, now, expires, identity, &padded)?;
            work.projection_invocations += 1;
            work.matrix_macs_upper_bound += (self.adapter.source_width() * self.adapter.cell_width()) as u64;
            let second = self.adapter.project_into_cache(
                &mut cache, now, expires, &first.identity, &first.features_q24,
            )?;
            Ok(second.features_q24.to_vec())
        })();
        work.arithmetic_elapsed_micros = work.arithmetic_elapsed_micros.saturating_add(
            u64::try_from(began.elapsed().as_micros()).unwrap_or(u64::MAX));
        result
    }
}
