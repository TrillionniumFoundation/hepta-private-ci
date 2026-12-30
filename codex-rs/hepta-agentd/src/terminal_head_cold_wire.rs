//! Bounded metadata encoding for the terminal-head provenance protocol only.
//! It preserves the original owners' values; it confers no authentication.

use codex_hepta_learning_artifacts::*;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::DatasetSnapshotV2;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use super::ColdPublicationHeaderV1;
use super::TerminalHeadColdErrorV1 as E;

pub(super) const MAX_SOURCE_RECORDS: usize = 4096;
pub(super) const MAX_PROFILE_BYTES: usize = 32 * 1024;

pub(super) struct Writer(pub Vec<u8>);
impl Writer {
    pub fn byte(&mut self, value: u8) {
        self.0.push(value);
    }
    pub fn u32(&mut self, value: u32) {
        self.0.extend_from_slice(&value.to_be_bytes());
    }
    pub fn u64(&mut self, value: u64) {
        self.0.extend_from_slice(&value.to_be_bytes());
    }
    pub fn digest(&mut self, value: Digest32) {
        self.0.extend_from_slice(value.as_array());
    }
    pub fn bytes(&mut self, bytes: &[u8], maximum: usize) -> Result<(), E> {
        if bytes.len() > maximum {
            return Err(E::Encoding("field size"));
        }
        self.u32(u32::try_from(bytes.len()).map_err(|_| E::Encoding("length overflow"))?);
        self.0.extend_from_slice(bytes);
        Ok(())
    }
    pub fn id(&mut self, value: &StableId) -> Result<(), E> {
        self.bytes(value.as_str().as_bytes(), /*maximum*/ 128)
    }
    pub fn digests(&mut self, values: &[Digest32], maximum: usize) -> Result<(), E> {
        if values.len() > maximum {
            return Err(E::Encoding("digest count"));
        }
        self.u32(u32::try_from(values.len()).map_err(|_| E::Encoding("length overflow"))?);
        for value in values {
            self.digest(*value);
        }
        Ok(())
    }
}

pub(super) struct Reader<'a>(pub &'a [u8]);
impl<'a> Reader<'a> {
    pub fn take(&mut self, count: usize) -> Result<&'a [u8], E> {
        if count > self.0.len() {
            return Err(E::Encoding("truncated"));
        }
        let (value, rest) = self.0.split_at(count);
        self.0 = rest;
        Ok(value)
    }
    pub fn byte(&mut self) -> Result<u8, E> {
        Ok(self.take(/*count*/ 1)?[0])
    }
    pub fn u32(&mut self) -> Result<u32, E> {
        Ok(u32::from_be_bytes(
            self.take(/*count*/ 4)?
                .try_into()
                .map_err(|_| E::Encoding("u32"))?,
        ))
    }
    pub fn u64(&mut self) -> Result<u64, E> {
        Ok(u64::from_be_bytes(
            self.take(/*count*/ 8)?
                .try_into()
                .map_err(|_| E::Encoding("u64"))?,
        ))
    }
    pub fn digest(&mut self) -> Result<Digest32, E> {
        Ok(Digest32::from_array(
            self.take(/*count*/ 32)?
                .try_into()
                .map_err(|_| E::Encoding("digest"))?,
        ))
    }
    pub fn count(&mut self, maximum: usize, minimum_width: usize) -> Result<usize, E> {
        let count = usize::try_from(self.u32()?).map_err(|_| E::Encoding("count overflow"))?;
        if count > maximum || count > self.0.len() / minimum_width {
            return Err(E::Encoding("bounded count"));
        }
        Ok(count)
    }
    pub fn bytes(&mut self, maximum: usize) -> Result<&'a [u8], E> {
        let count = self.count(maximum, /*minimum_width*/ 1)?;
        self.take(count)
    }
    pub fn id(&mut self) -> Result<StableId, E> {
        StableId::new(
            std::str::from_utf8(self.bytes(/*maximum*/ 128)?)
                .map_err(|_| E::Encoding("identity UTF-8"))?,
        )
        .map_err(|_| E::Encoding("identity"))
    }
    pub fn digests(&mut self, maximum: usize) -> Result<Vec<Digest32>, E> {
        let count = self.count(maximum, /*minimum_width*/ 32)?;
        (0..count).map(|_| self.digest()).collect()
    }
    pub fn deny_all(&mut self) -> Result<AuthorityPosture, E> {
        if self.byte()? != 0 {
            return Err(E::Encoding("authority grant"));
        }
        Ok(AuthorityPosture::DENY_ALL)
    }
}

fn write_manifest(w: &mut Writer, validated: &ValidatedArtifactManifestV2) -> Result<(), E> {
    let m = &validated.manifest;
    if validated.authority != AuthorityPosture::DENY_ALL || m.predecessor_ids.len() > 64 {
        return Err(E::Encoding("manifest shape"));
    }
    w.id(&m.artifact_id)?;
    w.byte(match m.kind {
        ArtifactKind::Prompt => 0,
        ArtifactKind::Policy => 1,
        ArtifactKind::Model => 2,
        ArtifactKind::Workflow => 3,
        ArtifactKind::Skill => 4,
        ArtifactKind::Parameters => 5,
        ArtifactKind::Topology => 6,
        ArtifactKind::Code => 7,
        ArtifactKind::ExternalAdapter => 8,
        ArtifactKind::SensorCore => 9,
    });
    w.u64(m.generation.get());
    w.byte(match m.provenance_mode {
        ProvenanceModeV1::DatasetDerived => 0,
        ProvenanceModeV1::DatasetIndependent => 1,
    });
    w.digests(&m.source_dataset_digests, /*maximum*/ 64)?;
    w.digests(&m.lineage_digests, /*maximum*/ 1024)?;
    w.u32(u32::try_from(m.predecessor_ids.len()).map_err(|_| E::Encoding("predecessors"))?);
    for id in &m.predecessor_ids {
        w.id(id)?;
    }
    match &m.rollback_predecessor {
        None => w.byte(0),
        Some(id) => {
            w.byte(1);
            w.id(id)?;
        }
    }
    w.digest(m.bytes_digest);
    w.u64(m.encoded_size_bytes);
    for digest in [
        m.training_code_digest,
        m.runtime_tuple_digest,
        m.device_profile_digest,
        m.objective_class_digest,
        m.compatibility_digest,
        m.schema_profile_digest,
        m.normalization_digest,
    ] {
        w.digest(digest);
    }
    w.id(&m.producer_id)?;
    w.u64(m.created_at);
    w.u64(m.expires_at);
    w.digest(validated.manifest_digest);
    w.byte(0);
    Ok(())
}

fn read_manifest(r: &mut Reader<'_>) -> Result<ValidatedArtifactManifestV2, E> {
    let artifact_id = r.id()?;
    let kind = match r.byte()? {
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
        10..=u8::MAX => return Err(E::Encoding("artifact kind")),
    };
    let generation = Generation::new(r.u64()?).map_err(|_| E::Encoding("generation"))?;
    let provenance_mode = match r.byte()? {
        0 => ProvenanceModeV1::DatasetDerived,
        1 => ProvenanceModeV1::DatasetIndependent,
        2..=u8::MAX => return Err(E::Encoding("provenance mode")),
    };
    let source_dataset_digests = r.digests(/*maximum*/ 64)?;
    let lineage_digests = r.digests(/*maximum*/ 1024)?;
    let count = r.count(/*maximum*/ 64, /*minimum_width*/ 5)?;
    let predecessor_ids = (0..count).map(|_| r.id()).collect::<Result<Vec<_>, _>>()?;
    let rollback_predecessor = match r.byte()? {
        0 => None,
        1 => Some(r.id()?),
        2..=u8::MAX => return Err(E::Encoding("rollback option")),
    };
    Ok(ValidatedArtifactManifestV2 {
        manifest: LearningArtifactManifestV2 {
            artifact_id,
            kind,
            generation,
            provenance_mode,
            source_dataset_digests,
            lineage_digests,
            predecessor_ids,
            rollback_predecessor,
            bytes_digest: r.digest()?,
            encoded_size_bytes: r.u64()?,
            training_code_digest: r.digest()?,
            runtime_tuple_digest: r.digest()?,
            device_profile_digest: r.digest()?,
            objective_class_digest: r.digest()?,
            compatibility_digest: r.digest()?,
            schema_profile_digest: r.digest()?,
            normalization_digest: r.digest()?,
            producer_id: r.id()?,
            created_at: r.u64()?,
            expires_at: r.u64()?,
        },
        manifest_digest: r.digest()?,
        authority: r.deny_all()?,
    })
}

pub(super) fn write_header(w: &mut Writer, h: &ColdPublicationHeaderV1) -> Result<(), E> {
    w.id(&h.operation_id)?;
    write_manifest(w, &h.admission.validated_manifest)?;
    w.digest(h.admission.withdrawal_scope_digest);
    w.digest(h.admission.withdrawal_head_digest);
    w.u64(h.admission.admitted_at);
    w.digest(h.admission.admission_digest);
    if h.admission.authority != AuthorityPosture::DENY_ALL {
        return Err(E::Encoding("admission authority"));
    }
    w.byte(0);
    let signed = &h.signed_current_head;
    let v = &signed.witness;
    w.digest(signed.withdrawal_scope_digest);
    w.digest(signed.binding);
    w.id(&v.registry_id)?;
    w.u64(v.generation.get());
    w.digest(v.head_digest);
    w.digest(v.predecessor_head_digest);
    w.u64(v.authority_epoch);
    w.id(&v.signer_id)?;
    w.digest(v.signing_key_digest);
    w.u64(v.issued_at);
    w.u64(v.expires_at);
    w.0.extend_from_slice(&signed.signature);
    w.digest(h.expected_registry_predecessor_head);
    w.u64(h.request_time);
    Ok(())
}

pub(super) fn read_header(r: &mut Reader<'_>) -> Result<ColdPublicationHeaderV1, E> {
    let operation_id = r.id()?;
    let admission = WithdrawalBoundArtifactAdmissionV3 {
        validated_manifest: read_manifest(r)?,
        withdrawal_scope_digest: r.digest()?,
        withdrawal_head_digest: r.digest()?,
        admitted_at: r.u64()?,
        admission_digest: r.digest()?,
        authority: r.deny_all()?,
    };
    verify_artifact_admission_v3(
        &admission,
        admission.withdrawal_head_digest,
        admission.admitted_at,
    )
    .map_err(|_| E::Encoding("original admission verification"))?;
    let signed_current_head = SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: r.digest()?,
        binding: r.digest()?,
        witness: RegistryHeadWitnessV1 {
            registry_id: r.id()?,
            generation: Generation::new(r.u64()?).map_err(|_| E::Encoding("generation"))?,
            head_digest: r.digest()?,
            predecessor_head_digest: r.digest()?,
            authority_epoch: r.u64()?,
            signer_id: r.id()?,
            signing_key_digest: r.digest()?,
            issued_at: r.u64()?,
            expires_at: r.u64()?,
        },
        signature: r
            .take(/*count*/ 64)?
            .try_into()
            .map_err(|_| E::Encoding("signature"))?,
    };
    Ok(ColdPublicationHeaderV1 {
        operation_id,
        admission,
        signed_current_head,
        expected_registry_predecessor_head: r.digest()?,
        request_time: r.u64()?,
    })
}

pub(super) fn write_receipt(w: &mut Writer, v: &ArtifactPublicationReceiptV1) -> Result<(), E> {
    if v.authority != AuthorityPosture::DENY_ALL {
        return Err(E::Encoding("ACK authority"));
    }
    w.id(&v.operation_id)?;
    for d in [
        v.admission_digest,
        v.registry_head_digest,
        v.witness_digest,
        v.state_digest,
    ] {
        w.digest(d);
    }
    w.u64(v.acknowledged_at);
    w.byte(0);
    Ok(())
}
pub(super) fn read_receipt(r: &mut Reader<'_>) -> Result<ArtifactPublicationReceiptV1, E> {
    Ok(ArtifactPublicationReceiptV1 {
        operation_id: r.id()?,
        admission_digest: r.digest()?,
        registry_head_digest: r.digest()?,
        witness_digest: r.digest()?,
        state_digest: r.digest()?,
        acknowledged_at: r.u64()?,
        authority: r.deny_all()?,
    })
}

pub(super) fn write_dataset(w: &mut Writer, d: &DatasetSnapshotReceiptV3) -> Result<(), E> {
    let s = &d.snapshot;
    let p = &d.producer;
    if s.authority != AuthorityPosture::DENY_ALL {
        return Err(E::Encoding("dataset authority"));
    }
    w.id(&s.snapshot_id)?;
    w.digest(s.ledger_head_digest);
    w.digest(s.objective_digest);
    w.u64(s.eligible_frontier);
    w.u64(s.outcome_watermark);
    w.digests(&s.source_record_digests, MAX_SOURCE_RECORDS)?;
    w.u32(s.pending_outcomes);
    w.u32(s.censored_outcomes);
    w.digest(s.dataset_digest);
    w.byte(0);
    w.id(&p.principal_id)?;
    for value in [
        p.credential_chain_digest,
        p.signing_key_digest,
        p.scope_digest,
    ] {
        w.digest(value);
    }
    w.u64(p.authority_epoch);
    w.u64(p.authenticated_at);
    w.u64(p.expires_at);
    for value in [
        d.correction_cut_digest,
        d.revocation_cut_digest,
        d.inclusion_policy_digest,
    ] {
        w.digest(value);
    }
    Ok(())
}
pub(super) fn read_dataset(r: &mut Reader<'_>) -> Result<DatasetSnapshotReceiptV3, E> {
    Ok(DatasetSnapshotReceiptV3 {
        snapshot: DatasetSnapshotV2 {
            snapshot_id: r.id()?,
            ledger_head_digest: r.digest()?,
            objective_digest: r.digest()?,
            eligible_frontier: r.u64()?,
            outcome_watermark: r.u64()?,
            source_record_digests: r.digests(MAX_SOURCE_RECORDS)?,
            pending_outcomes: r.u32()?,
            censored_outcomes: r.u32()?,
            dataset_digest: r.digest()?,
            authority: r.deny_all()?,
        },
        producer: AuthenticatedPrincipalV1 {
            principal_id: r.id()?,
            credential_chain_digest: r.digest()?,
            signing_key_digest: r.digest()?,
            scope_digest: r.digest()?,
            authority_epoch: r.u64()?,
            authenticated_at: r.u64()?,
            expires_at: r.u64()?,
        },
        correction_cut_digest: r.digest()?,
        revocation_cut_digest: r.digest()?,
        inclusion_policy_digest: r.digest()?,
    })
}
