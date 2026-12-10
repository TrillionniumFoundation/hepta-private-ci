//! Logical residency accounting for shared encoders.
//!
//! This module does not load models, issue grants, or run inference.
//! It makes the resource claim explicit and testable: a frozen encoder is keyed
//! by its full preprocessing/runtime identity and can fan out to many private
//! Cell heads. A head never changes the encoder key or its bytes.

use std::collections::BTreeMap;
use std::fmt;

#[derive(Clone, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub struct CompositionKey {
    pub encoder_digest: String,
    pub weights_digest: String,
    pub tokenizer_digest: String,
    pub preprocessor_digest: String,
    pub normalization_digest: String,
    pub quantization_digest: String,
    pub runtime_digest: String,
    pub device_digest: String,
}

impl CompositionKey {
    pub fn validate(&self) -> Result<(), CompositionError> {
        for (name, value) in [
            ("encoder_digest", &self.encoder_digest),
            ("weights_digest", &self.weights_digest),
            ("tokenizer_digest", &self.tokenizer_digest),
            ("preprocessor_digest", &self.preprocessor_digest),
            ("normalization_digest", &self.normalization_digest),
            ("quantization_digest", &self.quantization_digest),
            ("runtime_digest", &self.runtime_digest),
            ("device_digest", &self.device_digest),
        ] {
            if value.is_empty() || value.len() > 256 || value.contains('\n') {
                return Err(CompositionError::InvalidIdentity(name));
            }
        }
        Ok(())
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CompositionManifestV1 {
    pub cell_id: String,
    pub encoder_digest: String,
    pub weights_digest: String,
    pub tokenizer_digest: String,
    pub preprocessor_digest: String,
    pub normalization_digest: String,
    pub quantization_digest: String,
    pub runtime_digest: String,
    pub device_digest: String,
    pub head_digest: String,
    pub shared_memory_bytes: u64,
    pub private_memory_bytes: u64,
    pub maximum_tokens: u32,
}

impl CompositionManifestV1 {
    pub fn validate(&self) -> Result<(), CompositionError> {
        self.key().validate()?;
        self.head().validate()
    }

    pub fn from_model_manifest(
        manifest: &crate::model_worker::ModelManifest,
        cell_id: String,
        normalization_digest: String,
        head_digest: String,
        shared_memory_bytes: u64,
        private_memory_bytes: u64,
    ) -> Self {
        Self {
            cell_id,
            encoder_digest: manifest.model_digest.clone(),
            weights_digest: manifest.weights_digest.clone(),
            tokenizer_digest: manifest.tokenizer_digest.clone(),
            preprocessor_digest: manifest.preprocessor_digest.clone(),
            normalization_digest,
            quantization_digest: manifest.quantization_digest.clone(),
            runtime_digest: manifest.runtime_digest.clone(),
            device_digest: manifest.device_digest.clone(),
            head_digest,
            shared_memory_bytes,
            private_memory_bytes,
            maximum_tokens: manifest.maximum_tokens,
        }
    }

    pub fn key(&self) -> CompositionKey {
        CompositionKey {
            encoder_digest: self.encoder_digest.clone(),
            weights_digest: self.weights_digest.clone(),
            tokenizer_digest: self.tokenizer_digest.clone(),
            preprocessor_digest: self.preprocessor_digest.clone(),
            normalization_digest: self.normalization_digest.clone(),
            quantization_digest: self.quantization_digest.clone(),
            runtime_digest: self.runtime_digest.clone(),
            device_digest: self.device_digest.clone(),
        }
    }

    pub fn head(&self) -> CellHeadManifest {
        CellHeadManifest {
            cell_id: self.cell_id.clone(),
            head_digest: self.head_digest.clone(),
            private_memory_bytes: self.private_memory_bytes,
            maximum_tokens: self.maximum_tokens,
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadManifest {
    pub cell_id: String,
    pub head_digest: String,
    pub private_memory_bytes: u64,
    pub maximum_tokens: u32,
}

impl CellHeadManifest {
    fn validate(&self) -> Result<(), CompositionError> {
        if self.cell_id.is_empty() || self.cell_id.len() > 128 || self.cell_id.contains('\n') {
            return Err(CompositionError::InvalidIdentity("cell_id"));
        }
        if self.head_digest.is_empty()
            || self.head_digest.len() > 256
            || self.head_digest.contains('\n')
        {
            return Err(CompositionError::InvalidIdentity("head_digest"));
        }
        if self.private_memory_bytes == 0 {
            return Err(CompositionError::InvalidMemory("private head"));
        }
        if self.maximum_tokens == 0 {
            return Err(CompositionError::InvalidTokens);
        }
        Ok(())
    }

    pub fn private_memory_bytes(&self) -> u64 {
        self.private_memory_bytes
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
struct ResidentEncoder {
    shared_memory_bytes: u64,
    references: usize,
}

#[derive(Clone, Debug, Eq, PartialEq)]
struct BoundCell {
    key: CompositionKey,
    head: CellHeadManifest,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CompositionReceipt {
    pub cell_id: String,
    pub encoder_loaded: bool,
    pub shared_memory_bytes: u64,
    pub private_head_memory_bytes: u64,
    pub active_cells: usize,
    pub resident_encoders: usize,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CompositionError {
    InvalidIdentity(&'static str),
    InvalidMemory(&'static str),
    InvalidTokens,
    EncoderCapacity,
    CellCapacity,
    CellAlreadyBound,
    CellNotBound,
    EncoderIdentityMismatch,
    CellKeyMismatch,
    DuplicateCellInFanout,
    ArithmeticOverflow,
}

impl fmt::Display for CompositionError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for CompositionError {}

#[derive(Clone, Debug)]
pub struct SharedEncoderPool {
    max_encoders: usize,
    max_cells: usize,
    encoders: BTreeMap<CompositionKey, ResidentEncoder>,
    cells: BTreeMap<String, BoundCell>,
}

impl SharedEncoderPool {
    pub fn new(max_encoders: usize, max_cells: usize) -> Result<Self, CompositionError> {
        if max_encoders == 0 {
            return Err(CompositionError::EncoderCapacity);
        }
        if max_cells == 0 {
            return Err(CompositionError::CellCapacity);
        }
        Ok(Self {
            max_encoders,
            max_cells,
            encoders: BTreeMap::new(),
            cells: BTreeMap::new(),
        })
    }

    pub fn attach_manifest(
        &mut self,
        manifest: CompositionManifestV1,
    ) -> Result<CompositionReceipt, CompositionError> {
        manifest.validate()?;
        self.attach_cell(
            manifest.key(),
            manifest.head(),
            manifest.shared_memory_bytes,
        )
    }

    pub fn attach_cell(
        &mut self,
        key: CompositionKey,
        head: CellHeadManifest,
        shared_memory_bytes: u64,
    ) -> Result<CompositionReceipt, CompositionError> {
        key.validate()?;
        head.validate()?;
        if shared_memory_bytes == 0 {
            return Err(CompositionError::InvalidMemory("shared encoder"));
        }
        if self.cells.contains_key(&head.cell_id) {
            return Err(CompositionError::CellAlreadyBound);
        }
        if self.cells.len() >= self.max_cells {
            return Err(CompositionError::CellCapacity);
        }
        // Reject bad memory receipts before changing references or Cell bindings.
        // A resident encoder is charged only once; every new head is private.
        let additional_shared_bytes = match self.encoders.get(&key) {
            Some(encoder) if encoder.shared_memory_bytes == shared_memory_bytes => 0,
            Some(_) => return Err(CompositionError::EncoderIdentityMismatch),
            None => shared_memory_bytes,
        };
        self.total_resident_memory_bytes()?
            .checked_add(additional_shared_bytes)
            .and_then(|bytes| bytes.checked_add(head.private_memory_bytes))
            .ok_or(CompositionError::ArithmeticOverflow)?;

        let encoder_loaded = match self.encoders.get_mut(&key) {
            Some(encoder) => {
                encoder.references = encoder
                    .references
                    .checked_add(1)
                    .ok_or(CompositionError::ArithmeticOverflow)?;
                false
            }
            None => {
                if self.encoders.len() >= self.max_encoders {
                    return Err(CompositionError::EncoderCapacity);
                }
                self.encoders.insert(
                    key.clone(),
                    ResidentEncoder {
                        shared_memory_bytes,
                        references: 1,
                    },
                );
                true
            }
        };
        self.cells.insert(
            head.cell_id.clone(),
            BoundCell {
                key: key.clone(),
                head: head.clone(),
            },
        );
        self.receipt_for(&key, &head.cell_id, encoder_loaded)
    }

    pub fn detach_cell(&mut self, cell_id: &str) -> Result<CompositionReceipt, CompositionError> {
        let key = self
            .cells
            .get(cell_id)
            .map(|cell| cell.key.clone())
            .ok_or(CompositionError::CellNotBound)?;
        let (references, shared_memory_bytes) = match self.encoders.get(&key) {
            Some(encoder) if encoder.references > 0 => {
                (encoder.references, encoder.shared_memory_bytes)
            }
            Some(_) => return Err(CompositionError::ArithmeticOverflow),
            None => return Err(CompositionError::CellKeyMismatch),
        };
        let cell = self
            .cells
            .remove(cell_id)
            .ok_or(CompositionError::CellNotBound)?;
        if references == 1 {
            self.encoders.remove(&key);
        } else {
            let encoder = self
                .encoders
                .get_mut(&key)
                .ok_or(CompositionError::CellKeyMismatch)?;
            encoder.references = references - 1;
        }
        Ok(CompositionReceipt {
            cell_id: cell_id.to_owned(),
            encoder_loaded: false,
            shared_memory_bytes,
            private_head_memory_bytes: cell.head.private_memory_bytes,
            active_cells: self.cells.len(),
            resident_encoders: self.encoders.len(),
        })
    }

    pub fn fanout(
        &self,
        key: &CompositionKey,
        cell_ids: &[String],
    ) -> Result<CompositionReceipt, CompositionError> {
        key.validate()?;
        if cell_ids.is_empty() {
            return Err(CompositionError::CellCapacity);
        }
        let encoder = self
            .encoders
            .get(key)
            .ok_or(CompositionError::CellKeyMismatch)?;
        let mut seen = std::collections::BTreeSet::new();
        let mut private_head_memory_bytes = 0_u64;
        for cell_id in cell_ids {
            if !seen.insert(cell_id) {
                return Err(CompositionError::DuplicateCellInFanout);
            }
            let cell = self
                .cells
                .get(cell_id)
                .ok_or(CompositionError::CellNotBound)?;
            if &cell.key != key {
                return Err(CompositionError::CellKeyMismatch);
            }
            private_head_memory_bytes = private_head_memory_bytes
                .checked_add(cell.head.private_memory_bytes)
                .ok_or(CompositionError::InvalidMemory("fanout total"))?;
        }
        Ok(CompositionReceipt {
            cell_id: format!("fanout:{}", cell_ids.len()),
            encoder_loaded: false,
            shared_memory_bytes: encoder.shared_memory_bytes,
            private_head_memory_bytes,
            active_cells: cell_ids.len(),
            resident_encoders: self.encoders.len(),
        })
    }

    pub fn resident_encoder_count(&self) -> usize {
        self.encoders.len()
    }

    pub fn active_cell_count(&self) -> usize {
        self.cells.len()
    }

    pub fn total_resident_memory_bytes(&self) -> Result<u64, CompositionError> {
        let shared = self.encoders.values().try_fold(0_u64, |total, item| {
            total
                .checked_add(item.shared_memory_bytes)
                .ok_or(CompositionError::ArithmeticOverflow)
        })?;
        self.cells.values().try_fold(shared, |total, item| {
            total
                .checked_add(item.head.private_memory_bytes)
                .ok_or(CompositionError::ArithmeticOverflow)
        })
    }

    pub fn key_for_cell(&self, cell_id: &str) -> Result<CompositionKey, CompositionError> {
        self.cells
            .get(cell_id)
            .map(|cell| cell.key.clone())
            .ok_or(CompositionError::CellNotBound)
    }

    pub fn head_for_cell(&self, cell_id: &str) -> Result<CellHeadManifest, CompositionError> {
        self.cells
            .get(cell_id)
            .map(|cell| cell.head.clone())
            .ok_or(CompositionError::CellNotBound)
    }

    pub fn encoder_reference_count(&self, key: &CompositionKey) -> Result<usize, CompositionError> {
        self.encoders
            .get(key)
            .map(|encoder| encoder.references)
            .ok_or(CompositionError::CellKeyMismatch)
    }

    fn receipt_for(
        &self,
        key: &CompositionKey,
        cell_id: &str,
        encoder_loaded: bool,
    ) -> Result<CompositionReceipt, CompositionError> {
        let encoder = self
            .encoders
            .get(key)
            .ok_or(CompositionError::CellKeyMismatch)?;
        let head = self
            .cells
            .get(cell_id)
            .ok_or(CompositionError::CellNotBound)?;
        Ok(CompositionReceipt {
            cell_id: cell_id.to_owned(),
            encoder_loaded,
            shared_memory_bytes: encoder.shared_memory_bytes,
            private_head_memory_bytes: head.head.private_memory_bytes,
            active_cells: self.cells.len(),
            resident_encoders: self.encoders.len(),
        })
    }
}

#[cfg(test)]
#[allow(clippy::expect_used)]
mod tests {
    use super::CellHeadManifest;
    use super::CompositionError;
    use super::CompositionKey;
    use super::CompositionManifestV1;
    use super::SharedEncoderPool;

    fn key(device: &str) -> CompositionKey {
        CompositionKey {
            encoder_digest: "encoder-v1".into(),
            weights_digest: "weights-v1".into(),
            tokenizer_digest: "tokenizer-v1".into(),
            preprocessor_digest: "preprocessor-v1".into(),
            normalization_digest: "normalization-v1".into(),
            quantization_digest: "quantization-v1".into(),
            runtime_digest: "runtime-v1".into(),
            device_digest: device.into(),
        }
    }

    fn head(cell_id: &str, bytes: u64) -> CellHeadManifest {
        CellHeadManifest {
            cell_id: cell_id.into(),
            head_digest: format!("head-{cell_id}"),
            private_memory_bytes: bytes,
            maximum_tokens: 128,
        }
    }

    fn manifest(cell_id: &str, weights: &str) -> CompositionManifestV1 {
        CompositionManifestV1 {
            cell_id: cell_id.into(),
            encoder_digest: "encoder-v1".into(),
            weights_digest: weights.into(),
            tokenizer_digest: "tokenizer-v1".into(),
            preprocessor_digest: "preprocessor-v1".into(),
            normalization_digest: "normalization-v1".into(),
            quantization_digest: "quantization-v1".into(),
            runtime_digest: "runtime-v1".into(),
            device_digest: "cuda-0".into(),
            head_digest: format!("head-{cell_id}"),
            shared_memory_bytes: 100,
            private_memory_bytes: 20,
            maximum_tokens: 128,
        }
    }

    #[test]
    fn manifest_bridge_binds_base_weights_and_private_head() {
        let mut pool = SharedEncoderPool::new(/*max_encoders*/ 2, /*max_cells*/ 8).expect("pool");
        let first = pool
            .attach_manifest(manifest("cell-a", "weights-v1"))
            .expect("manifest");
        let second = pool
            .attach_manifest(manifest("cell-b", "weights-v1"))
            .expect("manifest");
        assert!(first.encoder_loaded);
        assert!(!second.encoder_loaded);
        assert_eq!(pool.active_cell_count(), 2);
        let third = pool
            .attach_manifest(manifest("cell-c", "weights-v2"))
            .expect("new weights");
        assert!(third.encoder_loaded);
        assert_eq!(pool.resident_encoder_count(), 2);
    }

    #[test]
    fn legacy_model_manifest_bridge_preserves_runtime_identity() {
        let model = crate::model_worker::ModelManifest {
            model_id: "base.1".into(),
            model_digest: "a".repeat(64),
            weights_digest: "b".repeat(64),
            tokenizer_digest: "c".repeat(64),
            preprocessor_digest: "d".repeat(64),
            quantization_digest: "e".repeat(64),
            runtime_digest: "f".repeat(64),
            device_digest: "g".repeat(64),
            maximum_tokens: 128,
        };
        let manifest = CompositionManifestV1::from_model_manifest(
            &model,
            "cell-a".into(),
            "normalization-v1".into(),
            "head-a".into(),
            /*shared_memory_bytes*/ 100,
            /*private_memory_bytes*/ 20,
        );
        manifest.validate().expect("composition manifest");
        assert_eq!(manifest.key().weights_digest, model.weights_digest);
        assert_eq!(manifest.key().tokenizer_digest, model.tokenizer_digest);
        assert_eq!(manifest.head().cell_id, "cell-a");
    }

    #[test]
    fn shared_encoder_loads_once_and_heads_fan_out() {
        let mut pool = SharedEncoderPool::new(/*max_encoders*/ 2, /*max_cells*/ 8).expect("pool");
        let first = pool
            .attach_cell(
                key("cuda-0"),
                head("cell-a", /*bytes*/ 20),
                /*shared_memory_bytes*/ 100,
            )
            .expect("first");
        let second = pool
            .attach_cell(
                key("cuda-0"),
                head("cell-b", /*bytes*/ 20),
                /*shared_memory_bytes*/ 100,
            )
            .expect("second");
        assert!(first.encoder_loaded);
        assert!(!second.encoder_loaded);
        assert_eq!(pool.resident_encoder_count(), 1);
        assert_eq!(pool.total_resident_memory_bytes().expect("memory"), 140);
        let fanout = pool
            .fanout(&key("cuda-0"), &["cell-a".into(), "cell-b".into()])
            .expect("fanout");
        assert_eq!(fanout.shared_memory_bytes, 100);
        assert_eq!(fanout.private_head_memory_bytes, 40);
    }

    #[test]
    fn logical_cell_scale_accounts_for_one_encoder_and_each_head() {
        for count in [8, 64, 256, 1024] {
            let key = key("cuda-0");
            let mut pool = SharedEncoderPool::new(/*max_encoders*/ 1, count).expect("pool");
            let cell_ids: Vec<_> = (0..count).map(|index| format!("cell-{index}")).collect();

            for (index, cell_id) in cell_ids.iter().enumerate() {
                let receipt = pool
                    .attach_cell(
                        key.clone(),
                        head(cell_id, /*bytes*/ 20),
                        /*shared_memory_bytes*/ 100,
                    )
                    .expect("attach");
                assert_eq!(receipt.encoder_loaded, index == 0);
            }
            let fanout = pool.fanout(&key, &cell_ids).expect("fanout");
            let head_bytes = 20 * u64::try_from(count).expect("head count");
            assert_eq!(fanout.shared_memory_bytes, 100);
            assert_eq!(fanout.private_head_memory_bytes, head_bytes);
            assert_eq!(pool.total_resident_memory_bytes(), Ok(100 + head_bytes));

            let (last, rest) = cell_ids.split_last().expect("nonempty Cell set");
            for cell_id in rest {
                let receipt = pool.detach_cell(cell_id).expect("detach");
                assert_eq!(receipt.resident_encoders, 1);
            }
            let receipt = pool.detach_cell(last).expect("last detach");
            assert_eq!(receipt.active_cells, 0);
            assert_eq!(receipt.resident_encoders, 0);
            assert_eq!(pool.total_resident_memory_bytes(), Ok(0));
        }
    }

    #[test]
    fn encoder_identity_includes_runtime_and_device() {
        let mut pool = SharedEncoderPool::new(/*max_encoders*/ 2, /*max_cells*/ 8).expect("pool");
        pool.attach_cell(
            key("cuda-0"),
            head("cell-a", /*bytes*/ 20),
            /*shared_memory_bytes*/ 100,
        )
        .expect("first");
        let second = pool
            .attach_cell(
                key("cuda-1"),
                head("cell-b", /*bytes*/ 20),
                /*shared_memory_bytes*/ 100,
            )
            .expect("second");
        assert!(second.encoder_loaded);
        assert_eq!(pool.resident_encoder_count(), 2);
    }

    #[test]
    fn mismatched_shared_bytes_are_rejected() {
        let mut pool = SharedEncoderPool::new(/*max_encoders*/ 2, /*max_cells*/ 8).expect("pool");
        pool.attach_cell(
            key("cuda-0"),
            head("cell-a", /*bytes*/ 20),
            /*shared_memory_bytes*/ 100,
        )
        .expect("first");
        assert_eq!(
            pool.attach_cell(
                key("cuda-0"),
                head("cell-b", /*bytes*/ 20),
                /*shared_memory_bytes*/ 101
            ),
            Err(CompositionError::EncoderIdentityMismatch)
        );
    }

    #[test]
    fn detached_last_cell_releases_encoder() {
        let mut pool = SharedEncoderPool::new(/*max_encoders*/ 2, /*max_cells*/ 8).expect("pool");
        pool.attach_cell(
            key("cuda-0"),
            head("cell-a", /*bytes*/ 20),
            /*shared_memory_bytes*/ 100,
        )
        .expect("first");
        pool.attach_cell(
            key("cuda-0"),
            head("cell-b", /*bytes*/ 20),
            /*shared_memory_bytes*/ 100,
        )
        .expect("second");
        pool.detach_cell("cell-a").expect("detach first");
        assert_eq!(pool.resident_encoder_count(), 1);
        pool.detach_cell("cell-b").expect("detach last");
        assert_eq!(pool.resident_encoder_count(), 0);
        assert_eq!(pool.active_cell_count(), 0);
    }

    #[test]
    fn fanout_rejects_cross_device_cell() {
        let mut pool = SharedEncoderPool::new(/*max_encoders*/ 2, /*max_cells*/ 8).expect("pool");
        pool.attach_cell(
            key("cuda-0"),
            head("cell-a", /*bytes*/ 20),
            /*shared_memory_bytes*/ 100,
        )
        .expect("first");
        pool.attach_cell(
            key("cuda-1"),
            head("cell-b", /*bytes*/ 20),
            /*shared_memory_bytes*/ 100,
        )
        .expect("second");
        assert_eq!(
            pool.fanout(&key("cuda-0"), &["cell-a".into(), "cell-b".into()]),
            Err(CompositionError::CellKeyMismatch)
        );
    }

    #[test]
    fn capacity_is_fail_closed() {
        let mut pool = SharedEncoderPool::new(/*max_encoders*/ 1, /*max_cells*/ 1).expect("pool");
        pool.attach_cell(
            key("cuda-0"),
            head("cell-a", /*bytes*/ 20),
            /*shared_memory_bytes*/ 100,
        )
        .expect("first");
        assert_eq!(
            pool.attach_cell(
                key("cuda-1"),
                head("cell-b", /*bytes*/ 20),
                /*shared_memory_bytes*/ 100
            ),
            Err(CompositionError::CellCapacity)
        );
        assert_eq!(
            pool.attach_cell(
                key("cuda-0"),
                head("cell-c", /*bytes*/ 20),
                /*shared_memory_bytes*/ 100
            ),
            Err(CompositionError::CellCapacity)
        );
    }
    #[test]
    fn attachment_rejects_memory_overflow_without_mutation() {
        let mut pool = SharedEncoderPool::new(/*max_encoders*/ 2, /*max_cells*/ 8).expect("pool");
        let maximum_shared_bytes = u64::MAX - 20;
        pool.attach_cell(
            key("cuda-0"),
            head("cell-a", /*bytes*/ 20),
            maximum_shared_bytes,
        )
        .expect("first");
        assert_eq!(
            pool.attach_cell(
                key("cuda-0"),
                head("cell-b", /*bytes*/ 20),
                maximum_shared_bytes
            ),
            Err(CompositionError::ArithmeticOverflow)
        );
        assert_eq!(pool.active_cell_count(), 1);
        assert_eq!(pool.encoder_reference_count(&key("cuda-0")), Ok(1));
        assert_eq!(pool.total_resident_memory_bytes(), Ok(u64::MAX));
    }
}
