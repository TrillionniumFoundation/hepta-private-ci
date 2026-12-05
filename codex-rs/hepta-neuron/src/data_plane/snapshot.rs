//! Immutable shared features and a generation-scoped cache.

use std::collections::BTreeMap;
use std::sync::Arc;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::canonical_feature_vector_digest_v1;

use super::BatchReceiptV1;
use super::DataPlaneError;
use super::MAX_CACHE_ENTRIES;
use super::append_stable_id;
use super::tagged_digest;
use super::validate_digest;
use super::validate_features;

/// Identity dimensions that must agree before an encoder result is reused.
///
/// The legacy four-argument [`FeatureSnapshotV1::new`] constructor remains
/// available for callers that only have an encoder and input digest. New
/// callers should use [`FeatureSnapshotIdentityV1::new`] and
/// [`FeatureSnapshotV1::new_with_identity`] so that scope and model lineage
/// cannot be silently mixed in a cache.
#[derive(Clone, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub struct FeatureSnapshotIdentityV1 {
    pub scope: StableId,
    pub workspace: StableId,
    pub purpose: StableId,
    /// Exact question/input realization identity, distinct from the encoded
    /// feature digest so cache provenance remains inspectable.
    pub question: Digest32,
    /// Canonical options/tool configuration identity for the request.
    pub options: Digest32,
    pub source_frontier: Digest32,
    pub model: Digest32,
    pub adapter: Digest32,
    pub tokenizer: Digest32,
    pub normalizer: Digest32,
    pub calibration: Digest32,
}

/// Named principal and scope dimensions of a shared feature snapshot.
#[derive(Clone, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub struct FeatureSnapshotScopeV1 {
    pub scope: StableId,
    pub workspace: StableId,
    pub purpose: StableId,
}

/// Explicit model and input lineage. Named fields prevent positional mix-ups.
#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub struct FeatureSnapshotLineageV1 {
    pub source_frontier: Digest32,
    pub model: Digest32,
    pub adapter: Digest32,
    pub tokenizer: Digest32,
    pub normalizer: Digest32,
    pub calibration: Digest32,
}

impl FeatureSnapshotIdentityV1 {
    pub fn new(
        scope: FeatureSnapshotScopeV1,
        lineage: FeatureSnapshotLineageV1,
    ) -> Result<Self, DataPlaneError> {
        Self::new_with_question_options(
            scope,
            tagged_digest(b"legacy.question", lineage.source_frontier, lineage.model),
            tagged_digest(b"legacy.options", lineage.source_frontier, lineage.adapter),
            lineage,
        )
    }

    /// Builds a fully explicit cache identity, including the question and
    /// options that produced the shared feature request.
    pub fn new_with_question_options(
        scope: FeatureSnapshotScopeV1,
        question: Digest32,
        options: Digest32,
        lineage: FeatureSnapshotLineageV1,
    ) -> Result<Self, DataPlaneError> {
        let identity = Self {
            scope: scope.scope,
            workspace: scope.workspace,
            purpose: scope.purpose,
            question,
            options,
            source_frontier: lineage.source_frontier,
            model: lineage.model,
            adapter: lineage.adapter,
            tokenizer: lineage.tokenizer,
            normalizer: lineage.normalizer,
            calibration: lineage.calibration,
        };
        identity.validate()?;
        Ok(identity)
    }

    fn validate(&self) -> Result<(), DataPlaneError> {
        for (field, digest) in [
            ("question", self.question),
            ("options", self.options),
            ("source frontier", self.source_frontier),
            ("model", self.model),
            ("adapter", self.adapter),
            ("tokenizer", self.tokenizer),
            ("normalizer", self.normalizer),
            ("calibration", self.calibration),
        ] {
            validate_digest(digest, field)?;
        }
        Ok(())
    }

    /// Deterministic identity used by the retained legacy constructor.
    fn legacy(encoder_digest: Digest32, input_digest: Digest32) -> Result<Self, DataPlaneError> {
        let stable =
            |value: &str| StableId::new(value).map_err(|_| DataPlaneError::InvalidIdentifier);
        Ok(Self {
            scope: stable("legacy.scope")?,
            workspace: stable("legacy.workspace")?,
            purpose: stable("legacy.purpose")?,
            question: tagged_digest(b"legacy.question", encoder_digest, input_digest),
            options: tagged_digest(b"legacy.options", encoder_digest, input_digest),
            source_frontier: tagged_digest(b"legacy.source-frontier", encoder_digest, input_digest),
            model: encoder_digest,
            adapter: tagged_digest(b"legacy.adapter", encoder_digest, input_digest),
            tokenizer: tagged_digest(b"legacy.tokenizer", encoder_digest, input_digest),
            normalizer: tagged_digest(b"legacy.normalizer", encoder_digest, input_digest),
            calibration: tagged_digest(b"legacy.calibration", encoder_digest, input_digest),
        })
    }

    #[must_use]
    pub fn semantic_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.neuron.feature-snapshot-identity.v1\0".to_vec();
        append_stable_id(&mut bytes, &self.scope);
        append_stable_id(&mut bytes, &self.workspace);
        append_stable_id(&mut bytes, &self.purpose);
        for digest in [
            self.question,
            self.options,
            self.source_frontier,
            self.model,
            self.adapter,
            self.tokenizer,
            self.normalizer,
            self.calibration,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        Digest32::of_bytes(&bytes)
    }
}

/// An immutable encoder output shared by all heads in one execution batch.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct FeatureSnapshotV1 {
    pub(super) encoder_digest: Digest32,
    pub(super) encoder_generation: Generation,
    pub(super) input_digest: Digest32,
    pub(super) identity: FeatureSnapshotIdentityV1,
    pub(super) features_q24: Arc<[i64]>,
}

impl FeatureSnapshotV1 {
    /// Builds a snapshot and verifies that its digest is the digest of the
    /// exact feature vector. The vector is copied once into shared storage.
    pub fn new(
        encoder_digest: Digest32,
        encoder_generation: Generation,
        input_digest: Digest32,
        features_q24: Vec<i64>,
    ) -> Result<Self, DataPlaneError> {
        Self::new_with_identity(
            encoder_digest,
            encoder_generation,
            input_digest,
            features_q24,
            FeatureSnapshotIdentityV1::legacy(encoder_digest, input_digest)?,
        )
    }

    /// Builds a snapshot with the complete cache and serving identity.
    pub fn new_with_identity(
        encoder_digest: Digest32,
        encoder_generation: Generation,
        input_digest: Digest32,
        features_q24: Vec<i64>,
        identity: FeatureSnapshotIdentityV1,
    ) -> Result<Self, DataPlaneError> {
        validate_digest(encoder_digest, "encoder")?;
        validate_digest(input_digest, "input")?;
        identity.validate()?;
        validate_features(&features_q24)?;
        if canonical_feature_vector_digest_v1(&features_q24) != input_digest {
            return Err(DataPlaneError::FeatureDigestMismatch);
        }
        Ok(Self {
            encoder_digest,
            encoder_generation,
            input_digest,
            identity,
            features_q24: features_q24.into(),
        })
    }

    #[must_use]
    pub fn encoder_digest(&self) -> Digest32 {
        self.encoder_digest
    }

    #[must_use]
    pub fn encoder_generation(&self) -> Generation {
        self.encoder_generation
    }

    #[must_use]
    pub fn input_digest(&self) -> Digest32 {
        self.input_digest
    }

    #[must_use]
    pub fn identity(&self) -> &FeatureSnapshotIdentityV1 {
        &self.identity
    }

    /// Returns the shared feature storage without materializing another vector.
    #[must_use]
    pub fn features_q24(&self) -> &[i64] {
        &self.features_q24
    }

    #[must_use]
    pub fn semantic_digest(&self) -> Digest32 {
        Digest32::of_parts(&[
            b"hepta.neuron.feature-snapshot.v1\0",
            self.encoder_digest.as_array(),
            &self.encoder_generation.get().to_be_bytes(),
            self.input_digest.as_array(),
            self.identity.semantic_digest().as_array(),
        ])
    }
}

#[derive(Clone, Debug, Eq, PartialEq, Ord, PartialOrd)]
struct CacheKey {
    encoder_digest: Digest32,
    encoder_generation: Generation,
    input_digest: Digest32,
    identity: FeatureSnapshotIdentityV1,
}

/// Generation-scoped feature cache. Invalidation advances the generation and
/// clears all entries, making stale snapshots unservable by construction.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct FeatureSnapshotCacheV1 {
    generation: Generation,
    entries: BTreeMap<CacheKey, FeatureSnapshotV1>,
    maximum_entries: usize,
}

impl FeatureSnapshotCacheV1 {
    pub fn new(generation: Generation, maximum_entries: usize) -> Result<Self, DataPlaneError> {
        if maximum_entries == 0 {
            return Err(DataPlaneError::InvalidCacheCapacity);
        }
        Ok(Self {
            generation,
            entries: BTreeMap::new(),
            maximum_entries: maximum_entries.min(MAX_CACHE_ENTRIES),
        })
    }

    #[must_use]
    pub fn generation(&self) -> Generation {
        self.generation
    }

    pub fn insert(
        &mut self,
        snapshot: FeatureSnapshotV1,
    ) -> Result<BatchReceiptV1, DataPlaneError> {
        if snapshot.encoder_generation != self.generation {
            return Err(DataPlaneError::StaleCacheGeneration);
        }
        let key = CacheKey {
            encoder_digest: snapshot.encoder_digest,
            encoder_generation: snapshot.encoder_generation,
            input_digest: snapshot.input_digest,
            identity: snapshot.identity.clone(),
        };
        if !self.entries.contains_key(&key) && self.entries.len() >= self.maximum_entries {
            return Err(DataPlaneError::CacheCapacityExceeded);
        }
        let snapshot_digest = snapshot.semantic_digest();
        self.entries.insert(key, snapshot);
        BatchReceiptV1::new("cache-insert", &[snapshot_digest.as_array()])
    }

    #[must_use]
    pub fn get(
        &self,
        encoder_digest: Digest32,
        input_digest: Digest32,
        expected_generation: Generation,
    ) -> Option<FeatureSnapshotV1> {
        let Ok(identity) = FeatureSnapshotIdentityV1::legacy(encoder_digest, input_digest) else {
            return None;
        };
        self.get_with_identity(encoder_digest, input_digest, expected_generation, &identity)
    }

    /// Looks up a snapshot using the complete scope/model/cache identity.
    #[must_use]
    pub fn get_with_identity(
        &self,
        encoder_digest: Digest32,
        input_digest: Digest32,
        expected_generation: Generation,
        identity: &FeatureSnapshotIdentityV1,
    ) -> Option<FeatureSnapshotV1> {
        if expected_generation != self.generation {
            return None;
        }
        if identity.validate().is_err() {
            return None;
        }
        self.entries
            .get(&CacheKey {
                encoder_digest,
                encoder_generation: expected_generation,
                input_digest,
                identity: identity.clone(),
            })
            .filter(|snapshot| snapshot.encoder_generation == expected_generation)
            .cloned()
    }

    pub fn invalidate_generation(
        &mut self,
        next_generation: Generation,
    ) -> Result<BatchReceiptV1, DataPlaneError> {
        if next_generation <= self.generation {
            return Err(DataPlaneError::StaleCacheGeneration);
        }
        self.entries.clear();
        self.generation = next_generation;
        BatchReceiptV1::new("cache-invalidate", &[&next_generation.get().to_be_bytes()])
    }
}
