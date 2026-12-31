//! Private bounded binary request/receipt encoding. No permission reconstruction.
use crate::cell_parameter_bundle::*;
use crate::cell_parameter_bundle_journal_types::CellBundleJournalErrorV1 as E;
use crate::cell_parameter_bundle_journal_types::MAX_FRAME_BYTES;
use crate::cell_parameter_bundle_journal_types::MAX_RECORDS;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

// The existing StableId profile is 128 bytes; future widening needs a new wire version.
const MAX_ID_BYTES: usize = 128;

pub(crate) fn encode_request(request: &CellParameterBundlePublishRequestV1) -> Result<Vec<u8>, E> {
    let mut out = Writer(Vec::new());
    out.byte(1);
    out.id(&request.operation_id)?;
    out.digest(request.expected_head_digest);
    out.bundle(&request.bundle)?;
    // Bound every caller-supplied ID and collection before the original
    // validation hashes any of those values.
    request.bundle.validate()?;
    out.finish()
}

pub(crate) fn encode_record(
    request: &CellParameterBundlePublishRequestV1,
    receipt: &CellParameterBundleReceiptV1,
) -> Result<Vec<u8>, E> {
    let mut out = Writer(encode_request(request)?);
    if receipt.disposition != CellParameterBundleAppendDispositionV1::Appended
        || receipt.authority != AuthorityPosture::DENY_ALL
        || receipt.operation_id != request.operation_id
        || receipt.bundle_id != request.bundle.bundle_id
        || receipt.bundle_digest != request.bundle.bundle_digest
        || receipt.predecessor_head_digest != request.expected_head_digest
        || receipt.sequence == 0
        || receipt.sequence > MAX_RECORDS as u64
        || receipt.head_digest
            != digest_head(
                request.expected_head_digest,
                receipt.sequence,
                request.bundle.bundle_digest,
            )
    {
        return Err(E::Corrupt);
    }
    out.id(&receipt.operation_id)?;
    out.u64(receipt.sequence);
    out.id(&receipt.bundle_id)?;
    out.digest(receipt.bundle_digest);
    out.digest(receipt.predecessor_head_digest);
    out.digest(receipt.head_digest);
    out.byte(0); // Appended, DENY_ALL only in this wire version.
    out.finish()
}

pub(crate) fn decode_record(
    bytes: &[u8],
) -> Result<
    (
        CellParameterBundlePublishRequestV1,
        CellParameterBundleReceiptV1,
    ),
    E,
> {
    if bytes.is_empty() || bytes.len() > MAX_FRAME_BYTES {
        return Err(E::Capacity);
    }
    let mut read = Reader(bytes);
    if read.byte()? != 1 {
        return Err(E::Corrupt);
    }
    let request = CellParameterBundlePublishRequestV1 {
        operation_id: read.id()?,
        expected_head_digest: read.digest()?,
        bundle: read.bundle()?,
    };
    let receipt = CellParameterBundleReceiptV1 {
        disposition: CellParameterBundleAppendDispositionV1::Appended,
        operation_id: read.id()?,
        sequence: read.u64()?,
        bundle_id: read.id()?,
        bundle_digest: read.digest()?,
        predecessor_head_digest: read.digest()?,
        head_digest: read.digest()?,
        authority: AuthorityPosture::DENY_ALL,
    };
    if read.byte()? != 0 || !read.0.is_empty() || encode_record(&request, &receipt)? != bytes {
        return Err(E::Corrupt);
    }
    Ok((request, receipt))
}

struct Writer(Vec<u8>);
impl Writer {
    fn byte(&mut self, byte: u8) {
        self.0.push(byte);
    }
    fn u64(&mut self, value: u64) {
        self.0.extend_from_slice(&value.to_be_bytes());
    }
    fn digest(&mut self, value: Digest32) {
        self.0.extend_from_slice(value.as_array());
    }
    fn id(&mut self, value: &StableId) -> Result<(), E> {
        let bytes = value.as_str().as_bytes();
        if bytes.is_empty() || bytes.len() > MAX_ID_BYTES {
            return Err(E::Capacity);
        }
        self.0
            .extend_from_slice(&(bytes.len() as u32).to_be_bytes());
        self.0.extend_from_slice(bytes);
        Ok(())
    }
    fn optional_digest(&mut self, value: Option<Digest32>) {
        match value {
            None => self.byte(0),
            Some(digest) => {
                self.byte(1);
                self.digest(digest);
            }
        }
    }
    fn artifact(&mut self, value: &CasArtifactRefV1) -> Result<(), E> {
        self.id(&value.artifact_id)?;
        self.digest(value.content_digest);
        self.digest(value.manifest_digest);
        self.digest(value.compatibility_digest);
        self.u64(value.encoded_size_bytes);
        Ok(())
    }
    fn component(&mut self, value: &CellComponentRefV1) -> Result<(), E> {
        self.id(&value.component_id)?;
        self.byte(match value.mode {
            CellComponentModeV1::Cloned => 0,
            CellComponentModeV1::Reinitialized => 1,
        });
        self.artifact(&value.artifact)?;
        self.optional_digest(value.source_artifact_digest);
        self.digest(value.compatibility_digest);
        Ok(())
    }
    fn predecessor(&mut self, value: Option<&CellBundlePredecessorV1>) -> Result<(), E> {
        match value {
            None => self.byte(0),
            Some(parent) => {
                self.byte(1);
                self.id(&parent.bundle_id)?;
                self.digest(parent.bundle_digest);
                self.u64(parent.generation.get());
                self.digest(parent.lineage_digest);
            }
        }
        Ok(())
    }
    fn bundle(&mut self, value: &CellParameterBundleV1) -> Result<(), E> {
        // A valid bundle has exactly its three original component references.
        if value.artifact_manifest.entries.len() != 3 {
            return Err(E::Corrupt);
        }
        self.id(&value.bundle_id)?;
        self.id(&value.identity.cell_id)?;
        self.id(&value.identity.child_id)?;
        self.u64(value.identity.generation.get());
        self.digest(value.identity.scope_digest);
        self.digest(value.identity.lineage_digest);
        self.predecessor(value.parent_predecessor.as_ref())?;
        self.artifact(&value.shared_base)?;
        self.component(&value.adapter)?;
        self.component(&value.head)?;
        self.digest(value.state_schema_digest);
        self.digest(value.optimizer_lineage_digest);
        self.id(&value.artifact_manifest.manifest_id)?;
        self.digest(value.artifact_manifest.cas_root_digest);
        self.byte(3);
        for entry in &value.artifact_manifest.entries {
            self.artifact(entry)?;
        }
        self.digest(value.artifact_manifest.manifest_digest);
        self.predecessor(value.rollback_target.as_ref())?;
        self.digest(value.bundle_digest);
        Ok(())
    }
    fn finish(self) -> Result<Vec<u8>, E> {
        if self.0.len() > MAX_FRAME_BYTES {
            return Err(E::Capacity);
        }
        Ok(self.0)
    }
}

struct Reader<'a>(&'a [u8]);
impl Reader<'_> {
    fn take<const N: usize>(&mut self) -> Result<[u8; N], E> {
        let (head, tail) = self.0.split_at_checked(N).ok_or(E::Corrupt)?;
        let result = head.try_into().map_err(|_| E::Corrupt)?;
        self.0 = tail;
        Ok(result)
    }
    fn byte(&mut self) -> Result<u8, E> {
        Ok(self.take::<1>()?[0])
    }
    fn u64(&mut self) -> Result<u64, E> {
        Ok(u64::from_be_bytes(self.take()?))
    }
    fn digest(&mut self) -> Result<Digest32, E> {
        Ok(Digest32::from_array(self.take()?))
    }
    fn id(&mut self) -> Result<StableId, E> {
        let length = u32::from_be_bytes(self.take()?) as usize;
        if length == 0 || length > MAX_ID_BYTES {
            return Err(E::Corrupt);
        }
        let (bytes, tail) = self.0.split_at_checked(length).ok_or(E::Corrupt)?;
        let value = std::str::from_utf8(bytes).map_err(|_| E::Corrupt)?;
        let id = StableId::new(value).map_err(|_| E::Corrupt)?;
        self.0 = tail;
        Ok(id)
    }
    fn generation(&mut self) -> Result<Generation, E> {
        Generation::new(self.u64()?).map_err(|_| E::Corrupt)
    }
    fn optional_digest(&mut self) -> Result<Option<Digest32>, E> {
        match self.byte()? {
            0 => Ok(None),
            1 => Ok(Some(self.digest()?)),
            _ => Err(E::Corrupt),
        }
    }
    fn artifact(&mut self) -> Result<CasArtifactRefV1, E> {
        Ok(CasArtifactRefV1 {
            artifact_id: self.id()?,
            content_digest: self.digest()?,
            manifest_digest: self.digest()?,
            compatibility_digest: self.digest()?,
            encoded_size_bytes: self.u64()?,
        })
    }
    fn component(&mut self) -> Result<CellComponentRefV1, E> {
        let component_id = self.id()?;
        let mode = match self.byte()? {
            0 => CellComponentModeV1::Cloned,
            1 => CellComponentModeV1::Reinitialized,
            _ => return Err(E::Corrupt),
        };
        Ok(CellComponentRefV1 {
            component_id,
            mode,
            artifact: self.artifact()?,
            source_artifact_digest: self.optional_digest()?,
            compatibility_digest: self.digest()?,
        })
    }
    fn predecessor(&mut self) -> Result<Option<CellBundlePredecessorV1>, E> {
        match self.byte()? {
            0 => Ok(None),
            1 => Ok(Some(CellBundlePredecessorV1 {
                bundle_id: self.id()?,
                bundle_digest: self.digest()?,
                generation: self.generation()?,
                lineage_digest: self.digest()?,
            })),
            _ => Err(E::Corrupt),
        }
    }
    fn bundle(&mut self) -> Result<CellParameterBundleV1, E> {
        let bundle_id = self.id()?;
        let identity = CellIdentityV1 {
            cell_id: self.id()?,
            child_id: self.id()?,
            generation: self.generation()?,
            scope_digest: self.digest()?,
            lineage_digest: self.digest()?,
        };
        let parent_predecessor = self.predecessor()?;
        let shared_base = self.artifact()?;
        let adapter = self.component()?;
        let head = self.component()?;
        let state_schema_digest = self.digest()?;
        let optimizer_lineage_digest = self.digest()?;
        let manifest_id = self.id()?;
        let cas_root_digest = self.digest()?;
        if self.byte()? != 3 {
            return Err(E::Corrupt);
        }
        let entries = vec![self.artifact()?, self.artifact()?, self.artifact()?];
        let artifact_manifest = CellArtifactManifestV1 {
            manifest_id,
            cas_root_digest,
            entries,
            manifest_digest: self.digest()?,
        };
        Ok(CellParameterBundleV1 {
            bundle_id,
            identity,
            parent_predecessor,
            shared_base,
            adapter,
            head,
            state_schema_digest,
            optimizer_lineage_digest,
            artifact_manifest,
            rollback_target: self.predecessor()?,
            bundle_digest: self.digest()?,
        })
    }
}

#[cfg(test)]
#[path = "cell_parameter_bundle_journal_codec_tests.rs"]
mod tests;
