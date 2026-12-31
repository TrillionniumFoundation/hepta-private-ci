//! Encode original observations for the bounded HIA revision decision.

use codex_utils_hia_native::NativeAbiError;

use crate::cognitive_model::CognitiveScope;
use crate::cognitive_model::MemoryLifecycleState;
use crate::cognitive_model::MemoryRevisionDraft;
use crate::cognitive_store::CognitiveStoreError;

const SOURCE_BYTES: usize = 512;
const OUTPUT_BYTES: usize = 64;
const VERSION: u64 = 1;
const DRAFT: u64 = 0;
const TRANSITION: u64 = 1;

fn boundary(message: impl Into<String>) -> CognitiveStoreError {
    CognitiveStoreError::NativeBoundary(message.into())
}

fn put_word(bytes: &mut [u8], offset: usize, value: u64) {
    bytes[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
}

fn word(bytes: &[u8], offset: usize) -> u64 {
    let mut value = [0; 8];
    value.copy_from_slice(&bytes[offset..offset + 8]);
    u64::from_le_bytes(value)
}

fn original_length(value: &[u8]) -> Result<u64, CognitiveStoreError> {
    u64::try_from(value.len()).map_err(|_| boundary("native length is not representable"))
}

fn copy_prefix(output: &mut [u8], value: &[u8]) {
    let count = output.len().min(value.len());
    output[..count].copy_from_slice(&value[..count]);
}

fn lifecycle_tag(draft: &MemoryRevisionDraft) -> u64 {
    match draft.lifecycle {
        MemoryLifecycleState::Active => 0,
        MemoryLifecycleState::Tombstoned { .. } => 1,
    }
}

fn encode_draft(draft: &MemoryRevisionDraft) -> Result<[u8; SOURCE_BYTES], CognitiveStoreError> {
    let mut source = [0; SOURCE_BYTES];
    put_word(&mut source, /*offset*/ 0, VERSION);
    put_word(&mut source, /*offset*/ 8, DRAFT);
    put_word(
        &mut source,
        /*offset*/ 16,
        original_length(draft.content.as_bytes())?,
    );
    source[24..32].copy_from_slice(&draft.valid_from_unix_seconds.to_le_bytes());
    if let Some(until) = draft.valid_to_unix_seconds {
        put_word(&mut source, /*offset*/ 32, /*value*/ 1);
        source[40..48].copy_from_slice(&until.to_le_bytes());
    }
    put_word(&mut source, /*offset*/ 48, lifecycle_tag(draft));
    if let MemoryLifecycleState::Tombstoned { reason } = &draft.lifecycle {
        put_word(
            &mut source,
            /*offset*/ 56,
            original_length(reason.as_bytes())?,
        );
        copy_prefix(&mut source[256..512], reason.as_bytes());
    }
    Ok(source)
}

fn encode_transition(
    current_revision: i64,
    expected_revision: u64,
    current_scope: &CognitiveScope,
    current_lifecycle: &str,
    draft: &MemoryRevisionDraft,
) -> Result<[u8; SOURCE_BYTES], CognitiveStoreError> {
    let mut source = [0; SOURCE_BYTES];
    put_word(&mut source, /*offset*/ 0, VERSION);
    put_word(&mut source, /*offset*/ 8, TRANSITION);
    put_word(&mut source, /*offset*/ 48, lifecycle_tag(draft));
    source[64..72].copy_from_slice(&current_revision.to_le_bytes());
    put_word(&mut source, /*offset*/ 72, expected_revision);
    if let CognitiveScope::WorkspacePrivate { workspace_sha256 } = current_scope {
        // The caller preserves decode_scope and authorization before this boundary.
        let digest = workspace_sha256.as_str().as_bytes();
        if digest.len() != 64 {
            return Err(boundary("native current scope was not decoded"));
        }
        put_word(&mut source, /*offset*/ 80, /*value*/ 1);
        source[112..176].copy_from_slice(digest);
    }
    if let CognitiveScope::WorkspacePrivate { workspace_sha256 } = &draft.scope {
        let digest = workspace_sha256.as_str().as_bytes();
        put_word(&mut source, /*offset*/ 88, /*value*/ 1);
        put_word(&mut source, /*offset*/ 104, original_length(digest)?);
        // Derived Deserialize permits arbitrary draft digest strings. Length plus
        // prefix preserves equality with the decoded 64-byte current value.
        copy_prefix(&mut source[176..240], digest);
    }
    put_word(
        &mut source,
        /*offset*/ 96,
        original_length(current_lifecycle.as_bytes())?,
    );
    copy_prefix(&mut source[240..250], current_lifecycle.as_bytes());
    Ok(source)
}

fn invoke_with(
    source: &[u8; SOURCE_BYTES],
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<(u64, u64), CognitiveStoreError> {
    let mut output = [0; OUTPUT_BYTES];
    let width = invoke(source, &mut output, &mut [])
        .map_err(|error| boundary(format!("native revision invocation failed: {error}")))?;
    if width != OUTPUT_BYTES as u32 {
        return Err(boundary("native revision reply width differs"));
    }
    let operation = word(source, /*offset*/ 8);
    if word(&output, /*offset*/ 0) != VERSION || word(&output, /*offset*/ 8) != operation {
        return Err(boundary("native revision reply protocol differs"));
    }
    for (reply_offset, request_offset) in [(32, 64), (40, 72), (48, 16), (56, 56)] {
        if word(&output, reply_offset) != word(source, request_offset) {
            return Err(boundary(
                "native revision reply is bound to different observations",
            ));
        }
    }
    let status = word(&output, /*offset*/ 16);
    let next = word(&output, /*offset*/ 24);
    if !matches!(
        (operation, status),
        (DRAFT, 0..=3) | (TRANSITION, 0 | 4..=8)
    ) {
        return Err(boundary("native revision reply status differs"));
    }
    if (operation == DRAFT || status != 0) && next != 0 {
        return Err(boundary("native revision failure carries a successor"));
    }
    if operation == TRANSITION {
        let current = i64::from_le_bytes(
            source[64..72]
                .try_into()
                .map_err(|_| boundary("native current extent differs"))?,
        );
        if status == 0 {
            let successor =
                i64::try_from(next).map_err(|_| boundary("native successor exceeds i64"))?;
            if successor <= 0
                || current.checked_add(1) != Some(successor)
                || u64::try_from(current).ok() != Some(word(source, /*offset*/ 72))
            {
                return Err(boundary(
                    "native successor is inconsistent with the observed revision",
                ));
            }
        } else if status == 8
            && (current != i64::MAX
                || word(source, /*offset*/ 72) != i64::MAX as u64
                || word(source, /*offset*/ 80) != word(source, /*offset*/ 88)
                || source[112..176] != source[176..240]
                || (word(source, /*offset*/ 80) == 1 && word(source, /*offset*/ 104) != 64)
                || (word(source, /*offset*/ 48) == 0
                    && word(source, /*offset*/ 96) == 10
                    && &source[240..250] == b"tombstoned"))
        {
            // An impossible native overflow must not enter the existing Corrupt recovery path.
            return Err(boundary(
                "native overflow is inconsistent with the observed revision",
            ));
        }
    }
    Ok((status, next))
}

fn domain_error(status: u64, current: i64, expected: u64) -> CognitiveStoreError {
    match status {
        1 => {
            CognitiveStoreError::Invalid("memory content must contain 1..=65536 bytes".to_string())
        }
        2 => CognitiveStoreError::Invalid("memory valid_to must be after valid_from".to_string()),
        3 => {
            CognitiveStoreError::Invalid("tombstone reason must contain 1..=256 bytes".to_string())
        }
        4 => CognitiveStoreError::AccessDenied(
            "memory scope cannot change across revisions".to_string(),
        ),
        5 => CognitiveStoreError::Invalid("revision exceeds i64".to_string()),
        6 => CognitiveStoreError::Conflict(format!(
            "expected memory revision {expected}, found {current}"
        )),
        7 => CognitiveStoreError::Conflict(
            "a tombstoned memory cannot be resurrected by correction".to_string(),
        ),
        8 => CognitiveStoreError::Corrupt("memory revision overflow".to_string()),
        _ => boundary("native revision status has no original domain mapping"),
    }
}

pub(crate) fn validate_revision_draft(
    draft: &MemoryRevisionDraft,
) -> Result<(), CognitiveStoreError> {
    let source = encode_draft(draft)?;
    let (status, _) = invoke_with(&source, codex_utils_hia_native::cognitive_revision)?;
    if status == 0 {
        Ok(())
    } else {
        Err(domain_error(
            status, /*current*/ 0, /*expected*/ 0,
        ))
    }
}

pub(crate) fn next_revision(
    current_revision: i64,
    expected_revision: u64,
    current_scope: &CognitiveScope,
    current_lifecycle: &str,
    draft: &MemoryRevisionDraft,
) -> Result<i64, CognitiveStoreError> {
    let source = encode_transition(
        current_revision,
        expected_revision,
        current_scope,
        current_lifecycle,
        draft,
    )?;
    let (status, next) = invoke_with(&source, codex_utils_hia_native::cognitive_revision)?;
    if status == 0 {
        i64::try_from(next).map_err(|_| boundary("native successor exceeds i64"))
    } else {
        Err(domain_error(status, current_revision, expected_revision))
    }
}

#[cfg(test)]
#[path = "cognitive_revision_native_tests.rs"]
mod tests;
