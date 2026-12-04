//! Bounded, canonical owner-record codec. No deserialized value grants authority.

use super::*;
use crate::ArtifactKind;
use crate::LearningArtifactManifestV2;
use crate::ProvenanceModeV1;
use crate::ValidatedArtifactManifestV2;

const MAGIC: &[u8] = b"HEPTA-ARTIFACT-CURRENT-UNACK-CLOSURE-V1\0";

pub(super) fn encode_current_closure(
    record: &ArtifactCurrentClosureV1,
) -> Result<Vec<u8>, ArtifactOwnerHostError> {
    if record.authority.grants_any() || record.checkpoint.authority.grants_any() {
        return Err(ArtifactOwnerHostError::CurrentClosureMismatch);
    }
    crate::verify_artifact_admission_v3(
        &record.admission,
        record.admission.withdrawal_head_digest,
        record.admission.admitted_at,
    )
    .map_err(ArtifactPublicationError::from)?;
    let mut output = Encoder(Vec::new());
    output.raw(MAGIC)?;
    for digest in [
        record.owner_trust_digest,
        record.storage_binding,
        record.closing_writer_lease_digest,
        record.closure_withdrawal_head,
    ] {
        output.digest(digest)?;
    }
    for number in [
        record.original_withdrawal_sequence,
        record.closure_withdrawal_sequence,
        record.closed_at,
    ] {
        output.number(number)?;
    }
    output.bytes(&encode_checkpoint(&record.checkpoint))?;
    output.bytes(&encode_signed_head(&record.signed_current_head))?;
    output.digest(record.witness_receipt.binding)?;
    output.digest(record.witness_receipt.witness_digest)?;
    output.digest(record.witness_receipt.file_digest)?;
    output.number(record.witness_receipt.encoded_bytes as u64)?;
    output.manifest(&record.admission.validated_manifest.manifest)?;
    for digest in [
        record.admission.validated_manifest.manifest_digest,
        record.admission.withdrawal_scope_digest,
        record.admission.withdrawal_head_digest,
        record.admission.admission_digest,
    ] {
        output.digest(digest)?;
    }
    output.number(record.admission.admitted_at)?;
    Ok(output.0)
}

pub(super) fn decode_current_closure(
    bytes: &[u8],
) -> Result<ArtifactCurrentClosureV1, ArtifactOwnerHostError> {
    if bytes.len() > MAX_SMALL_RECORD_BYTES {
        return Err(ArtifactOwnerHostError::Capacity);
    }
    let mut input = Decoder(bytes);
    if input.take(MAGIC.len())? != MAGIC {
        return Err(ArtifactOwnerHostError::CurrentClosureMismatch);
    }
    let owner_trust_digest = input.digest()?;
    let storage_binding = input.digest()?;
    let closing_writer_lease_digest = input.digest()?;
    let closure_withdrawal_head = input.digest()?;
    let original_withdrawal_sequence = input.number()?;
    let closure_withdrawal_sequence = input.number()?;
    let closed_at = input.number()?;
    let checkpoint = decode_checkpoint(input.bytes()?)?;
    let signed_current_head = decode_signed_head(input.bytes()?)?;
    let witness_receipt = RegistryHeadWitnessReceipt {
        binding: input.digest()?,
        witness_digest: input.digest()?,
        file_digest: input.digest()?,
        encoded_bytes: input.length()?,
    };
    let manifest = input.manifest()?;
    let validated_manifest = ValidatedArtifactManifestV2 {
        manifest,
        manifest_digest: input.digest()?,
        authority: AuthorityPosture::DENY_ALL,
    };
    let admission = WithdrawalBoundArtifactAdmissionV3 {
        validated_manifest,
        withdrawal_scope_digest: input.digest()?,
        withdrawal_head_digest: input.digest()?,
        admission_digest: input.digest()?,
        admitted_at: input.number()?,
        authority: AuthorityPosture::DENY_ALL,
    };
    let record = ArtifactCurrentClosureV1 {
        checkpoint,
        admission,
        signed_current_head,
        witness_receipt,
        owner_trust_digest,
        storage_binding,
        closing_writer_lease_digest,
        original_withdrawal_sequence,
        closure_withdrawal_sequence,
        closure_withdrawal_head,
        closed_at,
        authority: AuthorityPosture::DENY_ALL,
    };
    if !input.0.is_empty() || encode_current_closure(&record)? != bytes {
        return Err(ArtifactOwnerHostError::CurrentClosureMismatch);
    }
    Ok(record)
}

struct Encoder(Vec<u8>);

impl Encoder {
    fn raw(&mut self, bytes: &[u8]) -> Result<(), ArtifactOwnerHostError> {
        if self
            .0
            .len()
            .checked_add(bytes.len())
            .is_none_or(|length| length > MAX_SMALL_RECORD_BYTES)
        {
            return Err(ArtifactOwnerHostError::Capacity);
        }
        self.0.extend_from_slice(bytes);
        Ok(())
    }

    fn number(&mut self, value: u64) -> Result<(), ArtifactOwnerHostError> {
        self.raw(&value.to_be_bytes())
    }

    fn bytes(&mut self, value: &[u8]) -> Result<(), ArtifactOwnerHostError> {
        self.number(value.len() as u64)?;
        self.raw(value)
    }

    fn digest(&mut self, value: Digest32) -> Result<(), ArtifactOwnerHostError> {
        self.raw(value.as_array())
    }

    fn id(&mut self, value: &StableId) -> Result<(), ArtifactOwnerHostError> {
        self.bytes(value.as_str().as_bytes())
    }

    fn digests(&mut self, values: &[Digest32]) -> Result<(), ArtifactOwnerHostError> {
        self.number(values.len() as u64)?;
        for value in values {
            self.digest(*value)?;
        }
        Ok(())
    }

    fn manifest(
        &mut self,
        value: &LearningArtifactManifestV2,
    ) -> Result<(), ArtifactOwnerHostError> {
        self.id(&value.artifact_id)?;
        self.number(u64::from(value.kind.tag()))?;
        self.number(value.generation.get())?;
        self.number(match value.provenance_mode {
            ProvenanceModeV1::DatasetDerived => 0,
            ProvenanceModeV1::DatasetIndependent => 1,
        })?;
        self.digests(&value.source_dataset_digests)?;
        self.digests(&value.lineage_digests)?;
        self.number(value.predecessor_ids.len() as u64)?;
        for id in &value.predecessor_ids {
            self.id(id)?;
        }
        self.number(u64::from(value.rollback_predecessor.is_some()))?;
        if let Some(id) = &value.rollback_predecessor {
            self.id(id)?;
        }
        self.digest(value.bytes_digest)?;
        self.number(value.encoded_size_bytes)?;
        for digest in [
            value.training_code_digest,
            value.runtime_tuple_digest,
            value.device_profile_digest,
            value.objective_class_digest,
            value.compatibility_digest,
            value.schema_profile_digest,
            value.normalization_digest,
        ] {
            self.digest(digest)?;
        }
        self.id(&value.producer_id)?;
        self.number(value.created_at)?;
        self.number(value.expires_at)
    }
}

struct Decoder<'a>(&'a [u8]);

impl<'a> Decoder<'a> {
    fn take(&mut self, length: usize) -> Result<&'a [u8], ArtifactOwnerHostError> {
        if length > self.0.len() {
            return Err(ArtifactOwnerHostError::CurrentClosureMismatch);
        }
        let (value, remaining) = self.0.split_at(length);
        self.0 = remaining;
        Ok(value)
    }

    fn number(&mut self) -> Result<u64, ArtifactOwnerHostError> {
        let bytes = self
            .take(/*length*/ 8)?
            .try_into()
            .map_err(|_| ArtifactOwnerHostError::CurrentClosureMismatch)?;
        Ok(u64::from_be_bytes(bytes))
    }

    fn length(&mut self) -> Result<usize, ArtifactOwnerHostError> {
        let length =
            usize::try_from(self.number()?).map_err(|_| ArtifactOwnerHostError::Capacity)?;
        if length > MAX_SMALL_RECORD_BYTES {
            return Err(ArtifactOwnerHostError::Capacity);
        }
        Ok(length)
    }

    fn bytes(&mut self) -> Result<&'a [u8], ArtifactOwnerHostError> {
        let length = self.length()?;
        self.take(length)
    }

    fn digest(&mut self) -> Result<Digest32, ArtifactOwnerHostError> {
        parse_digest(&encode_hex(self.take(/*length*/ 32)?))
    }

    fn id(&mut self) -> Result<StableId, ArtifactOwnerHostError> {
        let value = std::str::from_utf8(self.bytes()?)
            .map_err(|_| ArtifactOwnerHostError::CurrentClosureMismatch)?;
        StableId::new(value.to_owned()).map_err(|_| ArtifactOwnerHostError::CurrentClosureMismatch)
    }

    fn digests(&mut self) -> Result<Vec<Digest32>, ArtifactOwnerHostError> {
        let count = self.length()?;
        if count > self.0.len() / 32 {
            return Err(ArtifactOwnerHostError::CurrentClosureMismatch);
        }
        (0..count).map(|_| self.digest()).collect()
    }

    fn manifest(&mut self) -> Result<LearningArtifactManifestV2, ArtifactOwnerHostError> {
        let artifact_id = self.id()?;
        let kind = match self.number()? {
            0 => ArtifactKind::Prompt,
            1 => ArtifactKind::Policy,
            2 => ArtifactKind::Model,
            3 => ArtifactKind::Workflow,
            4 => ArtifactKind::Skill,
            5 => ArtifactKind::Parameters,
            6 => ArtifactKind::Topology,
            7 => ArtifactKind::Code,
            8 => ArtifactKind::ExternalAdapter,
            9 => ArtifactKind::SensorCore,
            _ => return Err(ArtifactOwnerHostError::CurrentClosureMismatch),
        };
        let generation = Generation::new(self.number()?)
            .map_err(|_| ArtifactOwnerHostError::CurrentClosureMismatch)?;
        let provenance_mode = match self.number()? {
            0 => ProvenanceModeV1::DatasetDerived,
            1 => ProvenanceModeV1::DatasetIndependent,
            _ => return Err(ArtifactOwnerHostError::CurrentClosureMismatch),
        };
        let source_dataset_digests = self.digests()?;
        let lineage_digests = self.digests()?;
        let count = self.length()?;
        if count > self.0.len() / 8 {
            return Err(ArtifactOwnerHostError::CurrentClosureMismatch);
        }
        let predecessor_ids = (0..count)
            .map(|_| self.id())
            .collect::<Result<Vec<_>, _>>()?;
        let rollback_predecessor = match self.number()? {
            0 => None,
            1 => Some(self.id()?),
            _ => return Err(ArtifactOwnerHostError::CurrentClosureMismatch),
        };
        Ok(LearningArtifactManifestV2 {
            artifact_id,
            kind,
            generation,
            provenance_mode,
            source_dataset_digests,
            lineage_digests,
            predecessor_ids,
            rollback_predecessor,
            bytes_digest: self.digest()?,
            encoded_size_bytes: self.number()?,
            training_code_digest: self.digest()?,
            runtime_tuple_digest: self.digest()?,
            device_profile_digest: self.digest()?,
            objective_class_digest: self.digest()?,
            compatibility_digest: self.digest()?,
            schema_profile_digest: self.digest()?,
            normalization_digest: self.digest()?,
            producer_id: self.id()?,
            created_at: self.number()?,
            expires_at: self.number()?,
        })
    }
}
