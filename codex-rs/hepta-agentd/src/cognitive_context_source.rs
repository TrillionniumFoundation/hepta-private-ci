//! Bind the optional HNMF read to the attached SQLite owner's actual Engram.
//! External fields still come from the configured provider and are reread at
//! every existing boundary. No owner, registry, graph cache or writer is opened.

use std::sync::Arc;

use codex_hepta_contracts::AgentId;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::CognitiveStoreError;
use codex_hepta_memory::CurrentCognitiveEngramSourceV1;
use codex_hepta_memory::DurableCognitiveSnapshot;
use codex_hepta_memory::RetrievalExecutionContextV1;
use codex_hepta_types::Digest32;

use crate::CurrentMemoryRetrievalContext;
use crate::MemoryRetrievalEngramSource;

use super::CognitiveContextError;

const OWNER_BINDING_DOMAIN: &[u8] = b"hepta.agentd.sqlite-engram-context.v1\0";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) struct OwnerEngramBinding {
    source_digest: Digest32,
    observed_at_unix_seconds: i64,
}

#[derive(Clone, Copy, Debug, Default)]
pub(super) struct RetrievalBinding {
    pub(super) digest: Option<Digest32>,
    pub(super) owner_engram: Option<OwnerEngramBinding>,
}

impl RetrievalBinding {
    pub(super) fn revalidate(self, expected: Self) -> Result<(), CognitiveContextError> {
        revalidate_owner_binding(expected.owner_engram, self.owner_engram)?;
        if self.digest != expected.digest {
            return Err(CognitiveContextError::RetrievalContextUnavailable);
        }
        Ok(())
    }
}

pub(super) fn revalidate_owner_binding(
    expected: Option<OwnerEngramBinding>,
    actual: Option<OwnerEngramBinding>,
) -> Result<(), CognitiveContextError> {
    match (expected, actual) {
        (Some(expected), Some(actual)) => {
            if actual.observed_at_unix_seconds < expected.observed_at_unix_seconds {
                return Err(
                    CognitiveStoreError::Invalid("snapshot clock regressed".to_string()).into(),
                );
            }
            if actual.source_digest != expected.source_digest {
                return Err(CognitiveContextError::RetrievalContextUnavailable);
            }
        }
        (None, None) => {}
        _ => return Err(CognitiveContextError::RetrievalContextUnavailable),
    }
    Ok(())
}

pub(super) struct LoadedContext {
    pub(super) context: RetrievalExecutionContextV1,
    pub(super) source: MemoryRetrievalEngramSource,
    provider_binding_digest: Digest32,
}

pub(super) struct BoundContext {
    pub(super) context: RetrievalExecutionContextV1,
    pub(super) binding: RetrievalBinding,
}

pub(super) enum OwnerCut {
    Existing(DurableCognitiveSnapshot),
    Engram(CurrentCognitiveEngramSourceV1),
}

impl OwnerCut {
    pub(super) fn cut(&self) -> &DurableCognitiveSnapshot {
        match self {
            Self::Existing(cut) => cut,
            Self::Engram(source) => source.cut(),
        }
    }

    pub(super) fn into_cut(self) -> DurableCognitiveSnapshot {
        match self {
            Self::Existing(cut) => cut,
            Self::Engram(source) => source.cut().clone(),
        }
    }

    pub(super) fn bind(
        &self,
        loaded: LoadedContext,
        now_unix_seconds: i64,
    ) -> Result<BoundContext, CognitiveContextError> {
        let original_digest = loaded.provider_binding_digest;
        let mut context = loaded.context;
        let binding = match (self, loaded.source) {
            (Self::Existing(_), MemoryRetrievalEngramSource::Provider) => RetrievalBinding {
                digest: Some(original_digest),
                owner_engram: None,
            },
            (Self::Engram(source), MemoryRetrievalEngramSource::CognitiveStore) => {
                let acquired = u64::try_from(now_unix_seconds)
                    .ok()
                    .and_then(|seconds| seconds.checked_mul(1000))
                    .ok_or_else(|| {
                        CognitiveStoreError::Unavailable(
                            "retrieval context acquisition time overflow".to_string(),
                        )
                    })?;
                let expires = acquired.checked_add(5_000).ok_or_else(|| {
                    CognitiveStoreError::Unavailable("retrieval context lease overflow".to_string())
                })?;
                context.engram_snapshot = source
                    .bind_context(context.generation_vector.clone(), acquired, expires)
                    .map_err(CognitiveContextError::Store)?;
                context
                    .validate()
                    .map_err(|_| CognitiveContextError::RetrievalContextUnavailable)?;
                let mut bytes = OWNER_BINDING_DOMAIN.to_vec();
                // Retain the full original provider binding, including its old
                // graph input. Replacing Engram authority must not weaken an
                // existing external provider's reread/failure contract.
                bytes.extend_from_slice(original_digest.as_array());
                bytes.extend_from_slice(source.source_digest().as_array());
                bytes.extend_from_slice(context.binding_digest().as_array());
                RetrievalBinding {
                    digest: Some(Digest32::of_bytes(&bytes)),
                    owner_engram: Some(OwnerEngramBinding {
                        source_digest: source.source_digest(),
                        observed_at_unix_seconds: now_unix_seconds,
                    }),
                }
            }
            _ => return Err(CognitiveContextError::RetrievalContextUnavailable),
        };
        Ok(BoundContext { context, binding })
    }
}

pub(super) async fn read_owner_cut(
    store: &CognitiveStore,
    owner: &AgentId,
    source: MemoryRetrievalEngramSource,
    now_unix_seconds: i64,
) -> Result<OwnerCut, CognitiveContextError> {
    let access = CognitiveAccess::agent_private(owner.clone());
    match source {
        MemoryRetrievalEngramSource::Provider => Ok(OwnerCut::Existing(
            store
                .lane_c_snapshot(&access, &CognitiveScope::AgentPrivate, now_unix_seconds)
                .await?,
        )),
        MemoryRetrievalEngramSource::CognitiveStore => Ok(OwnerCut::Engram(
            store
                .read_current_engram_source_if_available(
                    &access,
                    &CognitiveScope::AgentPrivate,
                    now_unix_seconds,
                )
                .await?
                .ok_or(CognitiveContextError::RetrievalContextUnavailable)?,
        )),
    }
}

pub(super) async fn load(
    current: &Arc<dyn CurrentMemoryRetrievalContext>,
    owner: &AgentId,
    body_generation: u64,
) -> Result<LoadedContext, CognitiveContextError> {
    let source = current.engram_source();
    let compact = current.compact_source();
    let current = Arc::clone(current);
    let compact_owner = owner.clone();
    let owner = owner.clone();
    let context = tokio::task::spawn_blocking(move || current.current(&owner, body_generation))
        .await
        .map_err(|_| CognitiveContextError::RetrievalContextUnavailable)?
        .map_err(|_| CognitiveContextError::RetrievalContextUnavailable)?;
    context
        .validate()
        .map_err(|_| CognitiveContextError::RetrievalContextUnavailable)?;
    let provider_binding_digest = if let Some(compact) = compact {
        crate::cognitive_compact_context::bind_current_compact(
            &compact,
            &context,
            &compact_owner,
            body_generation,
        )
        .await
        .map_err(|_| CognitiveContextError::RetrievalContextUnavailable)?
    } else {
        context.binding_digest()
    };
    Ok(LoadedContext {
        context,
        source,
        provider_binding_digest,
    })
}

pub(super) async fn current_binding(
    current: Option<&Arc<dyn CurrentMemoryRetrievalContext>>,
    store: &CognitiveStore,
    owner: &AgentId,
    body_generation: u64,
) -> Result<RetrievalBinding, CognitiveContextError> {
    let Some(current) = current else {
        return Ok(RetrievalBinding::default());
    };
    let loaded = load(current, owner, body_generation).await?;
    if loaded.source == MemoryRetrievalEngramSource::Provider {
        return Ok(RetrievalBinding {
            digest: Some(loaded.provider_binding_digest),
            owner_engram: None,
        });
    }
    let now_unix_seconds = super::core::now_seconds()?;
    let cut = read_owner_cut(store, owner, loaded.source, now_unix_seconds).await?;
    Ok(cut.bind(loaded, now_unix_seconds)?.binding)
}
