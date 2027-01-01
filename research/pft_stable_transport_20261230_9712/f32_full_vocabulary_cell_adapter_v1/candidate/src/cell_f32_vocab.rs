//! Isolated F32 full-vocabulary field. This module is not registered in lib.rs.
//! No Q24 conversion, model loading, active publication or numerical head kernel.
#![forbid(unsafe_code)]

use std::sync::Arc;

use codex_hepta_types::Digest32;

#[path = "cell_f32_vocab_dispatch.rs"]
mod dispatch;
pub use dispatch::*;

pub const F32_HIDDEN: usize = 128;
pub const F32_VOCAB: usize = 50_304;
pub const F32_ROWS: [usize; 3] = [0, 2502, 4797];
pub const F32_HEAD_BYTES: usize = F32_HIDDEN * F32_VOCAB * 4;
pub const F32_LOGIT_BYTES: usize = F32_VOCAB * 4;
const FIELD_BYTES: usize = 7_776;
const GATE_BYTES: usize = 12_384;
const PATCH_BYTES: usize = 1_536;
const BIAS: i64 = 1 << 24;
const RADIUS_CAP: u64 = 1 << 55;

/// Original payload pins, supplied by the authoritative artifact owner.
/// This is a new Rust binding; it is NOT the research Python bundle codec.
/// body and head_kernel identify authenticated execution manifests, including
/// code, parameter roles, native arithmetic/layout and runtime version. A digest
/// string alone does not establish those facts; the owner verifies its source.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct F32FieldPinsV1 {
    pub generation: u64,
    pub model: Digest32,
    pub body: Digest32,
    pub parent_head: Digest32,
    pub tokenizer: Digest32,
    pub preprocessor: Digest32,
    pub gate_rules: Digest32,
    pub field_body: Digest32,
    pub gate_pack: Digest32,
    pub patch: Digest32,
    pub router: Digest32,
    pub head_kernel: Digest32,
    pub software: Digest32,
    pub source_freeze: Digest32,
}

impl F32FieldPinsV1 {
    fn digests(&self) -> [Digest32; 13] {
        [
            self.model, self.body, self.parent_head, self.tokenizer,
            self.preprocessor, self.gate_rules, self.field_body, self.gate_pack,
            self.patch, self.router, self.head_kernel, self.software, self.source_freeze,
        ]
    }
}

/// Immutable owned source bytes. Caller paths, file descriptors and mmap handles
/// are deliberately not accepted. The complete parent is F32LE, row-major,
/// untied, no bias; the patch contains three ABSOLUTE rows, in F32_ROWS order.
pub struct F32FieldPayloadsV1 {
    pub parent_head: Vec<u8>,
    pub field_body: Vec<u8>,
    pub gate_pack: Vec<u8>,
    pub patch: Vec<u8>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum F32AdapterError {
    InvalidBinding,
    PayloadLength,
    PayloadDigest,
    NonFiniteWeights,
    GeometryBinding,
    Allocation,
    InvalidRequest,
    Admission,
    LiveFence,
    StepEvidence,
    BodyShape,
    GateCode,
    OutputShape,
    NonFiniteOutput,
    OwnerRetention,
}

/// A separately owned, composed head is constructed once from the immutable
/// parent. Repeated inference never mutates or adds a delta to either head.
pub struct F32FieldV1 {
    pins: F32FieldPinsV1,
    binding: Digest32,
    parent: Arc<[u8]>,
    patched: Arc<[u8]>,
    patched_digest: Digest32,
    field_body: Arc<[u8]>,
    gate_pack: Arc<[u8]>,
    patch: Arc<[u8]>,
}

impl F32FieldV1 {
    pub fn from_payloads(
        pins: F32FieldPinsV1,
        payloads: F32FieldPayloadsV1,
    ) -> Result<Self, F32AdapterError> {
        if pins.generation == 0 || pins.digests().into_iter().any(Digest32::is_zero) {
            return Err(F32AdapterError::InvalidBinding);
        }
        for (raw, length, pin) in [
            (&payloads.parent_head, F32_HEAD_BYTES, pins.parent_head),
            (&payloads.field_body, FIELD_BYTES, pins.field_body),
            (&payloads.gate_pack, GATE_BYTES, pins.gate_pack),
            (&payloads.patch, PATCH_BYTES, pins.patch),
        ] {
            if raw.len() != length {
                return Err(F32AdapterError::PayloadLength);
            }
            if Digest32::of_bytes(raw) != pin {
                return Err(F32AdapterError::PayloadDigest);
            }
        }
        if !finite_words(&payloads.parent_head) || !finite_words(&payloads.patch) {
            return Err(F32AdapterError::NonFiniteWeights);
        }
        if &payloads.field_body[6_240..] != payloads.patch.as_slice() {
            return Err(F32AdapterError::GeometryBinding);
        }
        // Check every center/radius before an inference can return any hit.
        // No new quantization, fit, radius scaling or center reordering.
        for coordinate in 0..12 * F32_HIDDEN {
            let offset = coordinate * 4;
            let q = i32::from_le_bytes(
                payloads.field_body[offset..offset + 4].try_into().unwrap(),
            );
            if !(-BIAS..=BIAS).contains(&i64::from(q)) {
                return Err(F32AdapterError::GeometryBinding);
            }
            let packed = u64::from_le_bytes(
                payloads.gate_pack[coordinate * 8..coordinate * 8 + 8].try_into().unwrap(),
            );
            if packed != (i64::from(q) + BIAS) as u64 {
                return Err(F32AdapterError::GeometryBinding);
            }
        }
        for center in 0..12 {
            let raw = &payloads.field_body[6_144 + center * 8..6_152 + center * 8];
            if u64::from_le_bytes(raw.try_into().unwrap()) > RADIUS_CAP
                || raw != &payloads.gate_pack[12_288 + center * 8..12_296 + center * 8]
            {
                return Err(F32AdapterError::GeometryBinding);
            }
        }
        let mut patched = Vec::new();
        patched.try_reserve_exact(F32_HEAD_BYTES).map_err(|_| F32AdapterError::Allocation)?;
        patched.extend_from_slice(&payloads.parent_head);
        for (patch_row, vocabulary_row) in F32_ROWS.into_iter().enumerate() {
            let target = vocabulary_row * F32_HIDDEN * 4;
            let source = patch_row * F32_HIDDEN * 4;
            patched[target..target + F32_HIDDEN * 4]
                .copy_from_slice(&payloads.patch[source..source + F32_HIDDEN * 4]);
        }
        let patched_digest = Digest32::of_bytes(&patched);
        let mut bytes = b"hepta.cell.f32-vocab.bool12-shared-absolute.v1\0".to_vec();
        bytes.extend_from_slice(&pins.generation.to_be_bytes());
        for digest in pins.digests() {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.extend_from_slice(patched_digest.as_array());
        Ok(Self {
            pins,
            binding: Digest32::of_bytes(&bytes),
            parent: Arc::from(payloads.parent_head.into_boxed_slice()),
            patched: Arc::from(patched.into_boxed_slice()),
            patched_digest,
            field_body: Arc::from(payloads.field_body.into_boxed_slice()),
            gate_pack: Arc::from(payloads.gate_pack.into_boxed_slice()),
            patch: Arc::from(payloads.patch.into_boxed_slice()),
        })
    }

    pub fn pins(&self) -> &F32FieldPinsV1 { &self.pins }
    pub fn binding(&self) -> Digest32 { self.binding }
    pub fn patched_head_digest(&self) -> Digest32 { self.patched_digest }
    pub fn retained_payload_bytes(&self) -> usize {
        self.parent.len() + self.patched.len() + self.field_body.len()
            + self.gate_pack.len() + self.patch.len()
    }
    pub fn parent_head_le(&self) -> &[u8] { &self.parent }
    pub fn patched_head_le(&self) -> &[u8] { &self.patched }
}

fn finite_words(bytes: &[u8]) -> bool {
    bytes.len().is_multiple_of(4) && bytes.chunks_exact(4).all(|word| {
        u32::from_le_bytes(word.try_into().unwrap()) & 0x7f80_0000 != 0x7f80_0000
    })
}

#[cfg(test)]
#[path = "cell_f32_vocab_tests.rs"]
mod tests;
