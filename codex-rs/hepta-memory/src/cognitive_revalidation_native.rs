//! Stream original snapshot values to the HIA revalidation decision.
//!
//! Authorization, head queries, explanation decoding and the SQLite read
//! transaction remain with the caller. HIA owns drift precedence and signed
//! validity. Frames are bounded; total strings and citation counts are not.

use codex_utils_hia_native::NativeAbiError;

use super::CognitiveScope;
use super::CognitiveStoreError;
use super::MemoryExplanation;
use super::MemoryLifecycleState;
use super::MemoryRevalidationBinding;
use super::MemoryVerification;
use super::RevalidationDrift;

const FRAME_BYTES: usize = 1280;
const OUTPUT_BYTES: usize = 32;
const WORKSPACE_BYTES: usize = 128;
const CHUNK_BYTES: usize = 512;

fn boundary(message: impl Into<String>) -> CognitiveStoreError {
    CognitiveStoreError::NativeBoundary(message.into())
}

fn original_length(length: usize) -> Result<u64, CognitiveStoreError> {
    u64::try_from(length)
        .map_err(|_| boundary("native revalidation original length is not representable"))
}

fn put_word(source: &mut [u8], offset: usize, value: u64) {
    source[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
}

fn word(source: &[u8], offset: usize) -> u64 {
    let mut bytes = [0; 8];
    bytes.copy_from_slice(&source[offset..offset + 8]);
    u64::from_le_bytes(bytes)
}

fn frame(operation: u64) -> [u8; FRAME_BYTES] {
    let mut source = [0; FRAME_BYTES];
    put_word(&mut source, 0, 1);
    put_word(&mut source, 8, operation);
    source
}

fn scope(value: &CognitiveScope) -> (u64, &[u8]) {
    match value {
        CognitiveScope::AgentPrivate => (0, b""),
        CognitiveScope::WorkspacePrivate { workspace_sha256 } => {
            (1, workspace_sha256.as_str().as_bytes())
        }
    }
}

fn verification(value: MemoryVerification) -> u64 {
    match value {
        MemoryVerification::Verified => 0,
        MemoryVerification::Provisional => 1,
    }
}

fn lifecycle(value: &MemoryLifecycleState) -> (u64, &[u8]) {
    match value {
        MemoryLifecycleState::Active => (0, b""),
        MemoryLifecycleState::Tombstoned { reason } => (1, reason.as_bytes()),
    }
}

struct Session<F> {
    invoke: F,
    workspace: [u8; WORKSPACE_BYTES],
    output: [u8; OUTPUT_BYTES],
}

impl<F> Session<F>
where
    F: FnMut(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
{
    fn call(
        &mut self,
        source: &[u8; FRAME_BYTES],
        completed_citations: u64,
    ) -> Result<u64, CognitiveStoreError> {
        self.output.fill(0xa5);
        let written = (self.invoke)(source, &mut self.output, &mut self.workspace)
            .map_err(|error| boundary(format!("native revalidation failed: {error}")))?;
        let operation = word(source, 8);
        let status = word(&self.output, 16);
        if written as usize != OUTPUT_BYTES
            || word(&self.output, 0) != 1
            || word(&self.output, 8) != operation
            || word(&self.output, 24) != completed_citations
            || status > 10
            || (operation != 5 && status != 0)
        {
            return Err(boundary(
                "native revalidation reply or ordered progress differs",
            ));
        }
        Ok(status)
    }

    fn field(
        &mut self,
        code: u64,
        left: &[u8],
        right: &[u8],
        completed_before: u64,
        completed_after: u64,
    ) -> Result<(), CognitiveStoreError> {
        let mut source = frame(1);
        put_word(&mut source, 16, code);
        put_word(&mut source, 24, original_length(left.len())?);
        put_word(&mut source, 32, original_length(right.len())?);
        self.call(&source, completed_before)?;
        // HIA compares original lengths and every common byte. An unpaired
        // suffix cannot change unequal lengths back into equal strings.
        let shared = left.len().min(right.len());
        let mut offset = 0;
        while offset < shared {
            let width = CHUNK_BYTES.min(shared - offset);
            let mut source = frame(2);
            put_word(&mut source, 16, original_length(offset)?);
            put_word(&mut source, 24, original_length(width)?);
            source[64..64 + width].copy_from_slice(&left[offset..offset + width]);
            source[576..576 + width].copy_from_slice(&right[offset..offset + width]);
            self.call(&source, completed_before)?;
            offset += width;
        }
        self.call(&frame(3), completed_after)?;
        Ok(())
    }
}

pub(super) fn revalidate(
    explanation: &MemoryExplanation,
    binding: &MemoryRevalidationBinding,
    now_unix_seconds: i64,
) -> Result<Option<RevalidationDrift>, CognitiveStoreError> {
    revalidate_with(
        explanation,
        binding,
        now_unix_seconds,
        codex_utils_hia_native::cognitive_revalidation,
    )
}

fn revalidate_with(
    explanation: &MemoryExplanation,
    binding: &MemoryRevalidationBinding,
    now_unix_seconds: i64,
    invoke: impl FnMut(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<Option<RevalidationDrift>, CognitiveStoreError> {
    let current = &explanation.memory;
    let mut session = Session {
        invoke,
        workspace: [0; WORKSPACE_BYTES],
        output: [0; OUTPUT_BYTES],
    };
    let (current_scope, current_workspace) = scope(&current.scope);
    let (binding_scope, binding_workspace) = scope(&binding.scope);
    let (current_lifecycle, current_reason) = lifecycle(&current.lifecycle);
    let (binding_lifecycle, binding_reason) = lifecycle(&binding.lifecycle);
    let mut source = frame(0);
    source[16..24].copy_from_slice(&now_unix_seconds.to_le_bytes());
    for (offset, value) in [
        (24, current_scope),
        (32, binding_scope),
        (40, verification(current.verification)),
        (48, verification(binding.verification)),
        (56, current_lifecycle),
        (64, binding_lifecycle),
        (88, u64::from(current.valid_to_unix_seconds.is_some())),
        (96, u64::from(binding.valid_to_unix_seconds.is_some())),
        (
            120,
            u64::from(explanation.kg_projection_generation.is_some()),
        ),
        (128, u64::from(binding.kg_projection_generation.is_some())),
        (
            136,
            explanation
                .kg_projection_generation
                .map_or(0, super::super::cognitive_model::ProjectionGeneration::get),
        ),
        (
            144,
            binding
                .kg_projection_generation
                .map_or(0, super::super::cognitive_model::ProjectionGeneration::get),
        ),
        (
            152,
            u64::from(explanation.kg_projection_generation_sha256.is_some()),
        ),
        (
            160,
            u64::from(binding.kg_projection_generation_sha256.is_some()),
        ),
        (168, original_length(explanation.citations.len())?),
        (176, original_length(binding.citations.len())?),
    ] {
        put_word(&mut source, offset, value);
    }
    for (offset, value) in [
        (72, current.valid_from_unix_seconds),
        (80, binding.valid_from_unix_seconds),
        (104, current.valid_to_unix_seconds.unwrap_or(0)),
        (112, binding.valid_to_unix_seconds.unwrap_or(0)),
    ] {
        source[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
    }
    session.call(&source, 0)?;
    session.field(0, current_workspace, binding_workspace, 0, 0)?;
    session.field(
        1,
        current.content_sha256.as_str().as_bytes(),
        binding.content_sha256.as_str().as_bytes(),
        0,
        0,
    )?;
    session.field(2, current_reason, binding_reason, 0, 0)?;
    session.field(
        3,
        explanation
            .kg_projection_generation_sha256
            .as_ref()
            .map_or(b"".as_slice(), |v| v.as_str().as_bytes()),
        binding
            .kg_projection_generation_sha256
            .as_ref()
            .map_or(b"".as_slice(), |v| v.as_str().as_bytes()),
        0,
        0,
    )?;
    let mut completed = 0_u64;
    for (current, expected) in explanation.citations.iter().zip(&binding.citations) {
        let (current_scope, current_workspace) = scope(&current.scope);
        let (binding_scope, binding_workspace) = scope(&expected.scope);
        let mut source = frame(4);
        for (offset, value) in [
            (16, completed),
            (24, current.id.revision),
            (32, expected.id.revision),
            (40, current_scope),
            (48, binding_scope),
        ] {
            put_word(&mut source, offset, value);
        }
        session.call(&source, completed)?;
        session.field(
            4,
            current.id.source_id.as_str().as_bytes(),
            expected.id.source_id.as_str().as_bytes(),
            completed,
            completed,
        )?;
        session.field(
            5,
            current_workspace,
            binding_workspace,
            completed,
            completed,
        )?;
        let next = completed
            .checked_add(1)
            .ok_or_else(|| boundary("native revalidation citation progress overflow"))?;
        session.field(
            6,
            current.content_sha256.as_str().as_bytes(),
            expected.content_sha256.as_str().as_bytes(),
            completed,
            next,
        )?;
        completed = next;
    }
    // A late ID mismatch overrides an early scope/hash mismatch. The native
    // state retains both classes until the complete ordered sequence ends.
    let drift = match session.call(&frame(5), completed)? {
        0 => None,
        1 => Some(RevalidationDrift::Scope),
        2 => Some(RevalidationDrift::ContentHash),
        3 => Some(RevalidationDrift::Verification),
        4 => Some(RevalidationDrift::Lifecycle),
        5 => Some(RevalidationDrift::Validity),
        6 => Some(RevalidationDrift::CitationSet),
        7 => Some(RevalidationDrift::SourceHash),
        8 => Some(RevalidationDrift::KgProjectionGeneration),
        9 => Some(RevalidationDrift::KgProjectionGenerationDigest),
        10 => Some(RevalidationDrift::NotEligible),
        _ => {
            return Err(boundary(
                "native revalidation drift is outside the closed set",
            ));
        }
    };
    Ok(drift)
}

#[cfg(test)]
#[path = "cognitive_revalidation_native_tests.rs"]
mod tests;
