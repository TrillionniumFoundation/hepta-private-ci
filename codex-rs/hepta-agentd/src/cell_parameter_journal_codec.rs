//! Canonical bounded parameter-owner records. Existing bundle/head digests stay unchanged.
use codex_hepta_learning_artifacts::CasArtifactRefV1;
use codex_hepta_learning_artifacts::CellArtifactManifestV1;
use codex_hepta_learning_artifacts::CellBundlePredecessorV1;
use codex_hepta_learning_artifacts::CellComponentModeV1;
use codex_hepta_learning_artifacts::CellComponentRefV1;
use codex_hepta_learning_artifacts::CellIdentityV1;
use codex_hepta_learning_artifacts::CellParameterBundleAppendDispositionV1;
use codex_hepta_learning_artifacts::CellParameterBundlePublishRequestV1;
use codex_hepta_learning_artifacts::CellParameterBundleReceiptV1;
use codex_hepta_learning_artifacts::CellParameterBundleV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use super::AgentdCellParameterJournalConfigV1;
use super::AgentdCellParameterJournalErrorV1 as Error;

pub(super) const MAX_RECORD_BYTES: usize = 32_768;
const MAX_ID_BYTES: usize = 256;

pub(super) fn header(config: &AgentdCellParameterJournalConfigV1) -> Result<Vec<u8>, Error> {
    let mut out = Writer(b"HPTACP01".to_vec());
    out.id(&config.scope.agent_id)?;
    out.id(&config.scope.cell_id)?;
    out.id(&config.scope.run_id)?;
    out.digest(config.scope.principal_digest);
    out.digest(config.owner_binding);
    out.u64(config.maximum_records as u64);
    out.u64(config.maximum_journal_bytes);
    let digest = Digest32::of_bytes(&out.0);
    out.digest(digest);
    Ok(out.0)
}

pub(super) fn encode(
    request: &CellParameterBundlePublishRequestV1,
    receipt: &CellParameterBundleReceiptV1,
) -> Result<Vec<u8>, Error> {
    request.bundle.validate().map_err(Error::Owner)?;
    if receipt.disposition != CellParameterBundleAppendDispositionV1::Appended
        || receipt.authority != AuthorityPosture::DENY_ALL
    {
        return Err(Error::InvalidRecord);
    }
    let mut out = Writer(Vec::new());
    out.id(&request.operation_id)?;
    out.digest(request.expected_head_digest);
    let bundle = &request.bundle;
    out.id(&bundle.bundle_id)?;
    out.id(&bundle.identity.cell_id)?;
    out.id(&bundle.identity.child_id)?;
    out.u64(bundle.identity.generation.get());
    out.digest(bundle.identity.scope_digest);
    out.digest(bundle.identity.lineage_digest);
    out.predecessor(bundle.parent_predecessor.as_ref())?;
    out.artifact(&bundle.shared_base)?;
    out.component(&bundle.adapter)?;
    out.component(&bundle.head)?;
    out.digest(bundle.state_schema_digest);
    out.digest(bundle.optimizer_lineage_digest);
    out.id(&bundle.artifact_manifest.manifest_id)?;
    out.digest(bundle.artifact_manifest.cas_root_digest);
    if bundle.artifact_manifest.entries.len() != 3 {
        return Err(Error::InvalidRecord);
    }
    for entry in &bundle.artifact_manifest.entries {
        out.artifact(entry)?;
    }
    out.digest(bundle.artifact_manifest.manifest_digest);
    out.predecessor(bundle.rollback_target.as_ref())?;
    out.digest(bundle.bundle_digest);
    out.0.push(/*value*/ 0); // Appended. Replays never create another journal record.
    out.id(&receipt.operation_id)?;
    out.u64(receipt.sequence);
    out.id(&receipt.bundle_id)?;
    out.digest(receipt.bundle_digest);
    out.digest(receipt.predecessor_head_digest);
    out.digest(receipt.head_digest);
    out.0.push(/*value*/ 0); // DENY_ALL. Persistence cannot add authority.
    if out.0.len() > MAX_RECORD_BYTES {
        return Err(Error::Capacity);
    }
    Ok(out.0)
}

pub(super) fn decode(
    bytes: &[u8],
) -> Result<
    (
        CellParameterBundlePublishRequestV1,
        CellParameterBundleReceiptV1,
    ),
    Error,
> {
    if bytes.is_empty() || bytes.len() > MAX_RECORD_BYTES {
        return Err(Error::InvalidRecord);
    }
    let mut input = Reader(bytes);
    let operation_id = input.id()?;
    let expected_head_digest = input.digest()?;
    let bundle = CellParameterBundleV1 {
        bundle_id: input.id()?,
        identity: CellIdentityV1 {
            cell_id: input.id()?,
            child_id: input.id()?,
            generation: input.generation()?,
            scope_digest: input.digest()?,
            lineage_digest: input.digest()?,
        },
        parent_predecessor: input.predecessor()?,
        shared_base: input.artifact()?,
        adapter: input.component()?,
        head: input.component()?,
        state_schema_digest: input.digest()?,
        optimizer_lineage_digest: input.digest()?,
        artifact_manifest: CellArtifactManifestV1 {
            manifest_id: input.id()?,
            cas_root_digest: input.digest()?,
            entries: vec![input.artifact()?, input.artifact()?, input.artifact()?],
            manifest_digest: input.digest()?,
        },
        rollback_target: input.predecessor()?,
        bundle_digest: input.digest()?,
    };
    if input.byte()? != 0 {
        return Err(Error::InvalidRecord);
    }
    let receipt = CellParameterBundleReceiptV1 {
        disposition: CellParameterBundleAppendDispositionV1::Appended,
        operation_id: input.id()?,
        sequence: input.u64()?,
        bundle_id: input.id()?,
        bundle_digest: input.digest()?,
        predecessor_head_digest: input.digest()?,
        head_digest: input.digest()?,
        authority: AuthorityPosture::DENY_ALL,
    };
    if input.byte()? != 0 || !input.0.is_empty() {
        return Err(Error::InvalidRecord);
    }
    let request = CellParameterBundlePublishRequestV1 {
        operation_id,
        expected_head_digest,
        bundle,
    };
    if encode(&request, &receipt)? != bytes {
        return Err(Error::InvalidRecord);
    }
    Ok((request, receipt))
}

struct Writer(Vec<u8>);
impl Writer {
    fn id(&mut self, id: &StableId) -> Result<(), Error> {
        let bytes = id.as_str().as_bytes();
        if bytes.is_empty() || bytes.len() > MAX_ID_BYTES {
            return Err(Error::Capacity);
        }
        self.0
            .extend_from_slice(&(bytes.len() as u16).to_be_bytes());
        self.0.extend_from_slice(bytes);
        Ok(())
    }
    fn u64(&mut self, value: u64) {
        self.0.extend_from_slice(&value.to_be_bytes());
    }
    fn digest(&mut self, value: Digest32) {
        self.0.extend_from_slice(value.as_array());
    }
    fn predecessor(&mut self, value: Option<&CellBundlePredecessorV1>) -> Result<(), Error> {
        match value {
            Some(value) => {
                self.0.push(/*value*/ 1);
                self.id(&value.bundle_id)?;
                self.digest(value.bundle_digest);
                self.u64(value.generation.get());
                self.digest(value.lineage_digest);
            }
            None => self.0.push(/*value*/ 0),
        }
        Ok(())
    }
    fn artifact(&mut self, value: &CasArtifactRefV1) -> Result<(), Error> {
        self.id(&value.artifact_id)?;
        self.digest(value.content_digest);
        self.digest(value.manifest_digest);
        self.digest(value.compatibility_digest);
        self.u64(value.encoded_size_bytes);
        Ok(())
    }
    fn component(&mut self, value: &CellComponentRefV1) -> Result<(), Error> {
        self.id(&value.component_id)?;
        self.0.push(match value.mode {
            CellComponentModeV1::Cloned => 0,
            CellComponentModeV1::Reinitialized => 1,
        });
        self.artifact(&value.artifact)?;
        match value.source_artifact_digest {
            Some(digest) => {
                self.0.push(/*value*/ 1);
                self.digest(digest);
            }
            None => self.0.push(/*value*/ 0),
        }
        self.digest(value.compatibility_digest);
        Ok(())
    }
}

struct Reader<'a>(&'a [u8]);
impl<'a> Reader<'a> {
    fn take(&mut self, size: usize) -> Result<&'a [u8], Error> {
        let (value, remaining) = self.0.split_at_checked(size).ok_or(Error::InvalidRecord)?;
        self.0 = remaining;
        Ok(value)
    }
    fn byte(&mut self) -> Result<u8, Error> {
        Ok(self.take(/*size*/ 1)?[0])
    }
    fn u64(&mut self) -> Result<u64, Error> {
        Ok(u64::from_be_bytes(
            self.take(/*size*/ 8)?
                .try_into()
                .map_err(|_| Error::InvalidRecord)?,
        ))
    }
    fn digest(&mut self) -> Result<Digest32, Error> {
        Ok(Digest32::from_array(
            self.take(/*size*/ 32)?
                .try_into()
                .map_err(|_| Error::InvalidRecord)?,
        ))
    }
    fn generation(&mut self) -> Result<Generation, Error> {
        Generation::new(self.u64()?).map_err(|_| Error::InvalidRecord)
    }
    fn id(&mut self) -> Result<StableId, Error> {
        let size = u16::from_be_bytes(
            self.take(/*size*/ 2)?
                .try_into()
                .map_err(|_| Error::InvalidRecord)?,
        ) as usize;
        if size == 0 || size > MAX_ID_BYTES {
            return Err(Error::InvalidRecord);
        }
        let raw = std::str::from_utf8(self.take(size)?).map_err(|_| Error::InvalidRecord)?;
        StableId::new(raw).map_err(|_| Error::InvalidRecord)
    }
    fn predecessor(&mut self) -> Result<Option<CellBundlePredecessorV1>, Error> {
        match self.byte()? {
            0 => Ok(None),
            1 => Ok(Some(CellBundlePredecessorV1 {
                bundle_id: self.id()?,
                bundle_digest: self.digest()?,
                generation: self.generation()?,
                lineage_digest: self.digest()?,
            })),
            _ => Err(Error::InvalidRecord),
        }
    }
    fn artifact(&mut self) -> Result<CasArtifactRefV1, Error> {
        Ok(CasArtifactRefV1 {
            artifact_id: self.id()?,
            content_digest: self.digest()?,
            manifest_digest: self.digest()?,
            compatibility_digest: self.digest()?,
            encoded_size_bytes: self.u64()?,
        })
    }
    fn component(&mut self) -> Result<CellComponentRefV1, Error> {
        let component_id = self.id()?;
        let mode = match self.byte()? {
            0 => CellComponentModeV1::Cloned,
            1 => CellComponentModeV1::Reinitialized,
            _ => return Err(Error::InvalidRecord),
        };
        let artifact = self.artifact()?;
        let source_artifact_digest = match self.byte()? {
            0 => None,
            1 => Some(self.digest()?),
            _ => return Err(Error::InvalidRecord),
        };
        Ok(CellComponentRefV1 {
            component_id,
            mode,
            artifact,
            source_artifact_digest,
            compatibility_digest: self.digest()?,
        })
    }
}
