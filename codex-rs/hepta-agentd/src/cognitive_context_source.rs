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
use crate::cognitive_authority_context::VerifiedProductionAuthority;

use super::CognitiveContextError;
use super::core::ContextReadExecution;
use crate::retrieval_executor::RetrievalBlockingKind;
use crate::retrieval_executor::RetrievalExecutor;
use crate::retrieval_executor::RetrievalWorkClass;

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
    authority: Option<VerifiedProductionAuthority>,
    provider_binding_digest: Digest32,
    lease_expires_unix_ms: Option<u64>,
}

impl LoadedContext {
    fn binding_digest(&self) -> Digest32 {
        let original = self.provider_binding_digest;
        let Some(authority) = &self.authority else {
            return original;
        };
        let mut bytes = b"hepta.agentd.authority-bound-retrieval-context.v1\0".to_vec();
        bytes.extend_from_slice(original.as_array());
        bytes.extend_from_slice(authority.digest.as_array());
        Digest32::of_bytes(&bytes)
    }
}

pub(super) struct BoundContext {
    pub(super) context: RetrievalExecutionContextV1,
    pub(super) binding: RetrievalBinding,
    pub(super) lease_expires_unix_ms: Option<u64>,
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
        require_lease_current(loaded.lease_expires_unix_ms)?;
        let original_digest = loaded.binding_digest();
        let lease_expires_unix_ms = loaded.lease_expires_unix_ms;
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
                let expires = lease_expires_unix_ms.map_or(expires, |lease| lease.min(expires));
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
        Ok(BoundContext {
            context,
            binding,
            lease_expires_unix_ms,
        })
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
    store: &CognitiveStore,
    owner: &AgentId,
    body_generation: u64,
) -> Result<LoadedContext, CognitiveContextError> {
    let neural = crate::NeuralCognitiveExecutionV1::bounded_read();
    let executor = RetrievalExecutor::new();
    let request = executor.begin_with_execution(RetrievalWorkClass::Delivery, &neural);
    let scheduling = ContextReadExecution {
        neural: &neural,
        executor: &executor,
        request: &request,
    };
    load_with_execution(current, store, owner, body_generation, &scheduling).await
}

pub(super) async fn load_with_execution(
    current: &Arc<dyn CurrentMemoryRetrievalContext>,
    store: &CognitiveStore,
    owner: &AgentId,
    body_generation: u64,
    scheduling: &ContextReadExecution<'_>,
) -> Result<LoadedContext, CognitiveContextError> {
    scheduling.checkpoint()?;
    let source = current.engram_source();
    let compact = current.compact_source();
    let request_source = current.request_source();
    let authority = match current.production_authority() {
        Some(host) => {
            let store = store.clone();
            let owner = owner.clone();
            Some(
                scheduling
                    .executor
                    .run_async(scheduling.request, async move {
                        VerifiedProductionAuthority::acquire(host, &store, &owner, body_generation)
                            .await
                    })
                    .await
                    .map_err(CognitiveContextError::ReadUnavailable)??,
            )
        }
        None => None,
    };
    let current = Arc::clone(current);
    let provider_owner = owner.clone();
    let deadline = scheduling.request.deadline();
    let (context, lifecycle_binding, lease_expires_unix_ms) = scheduling
        .executor
        .run(scheduling.request, RetrievalBlockingKind::Core, move |_| {
            current.acquire_context_before(&provider_owner, body_generation, deadline)
        })
        .await
        .map_err(|_| CognitiveContextError::RetrievalContextUnavailable)?;
    context
        .validate()
        .map_err(|_| CognitiveContextError::RetrievalContextUnavailable)?;
    require_lease_current(lease_expires_unix_ms)?;
    if let Some(authority) = &authority {
        revalidate_authority(authority, store, owner, body_generation, scheduling).await?;
        if context.generation_vector.authority_epoch != authority.authority_epoch {
            return Err(CognitiveContextError::RetrievalContextUnavailable);
        }
    }
    let provider_binding_digest = if let Some(compact) = compact {
        let context = context.clone();
        let owner_for_compact = owner.clone();
        let binding = scheduling
            .executor
            .run_async(scheduling.request, async move {
                crate::cognitive_compact_context::bind_current_compact(
                    &compact,
                    &context,
                    &owner_for_compact,
                    body_generation,
                )
                .await
            })
            .await
            .map_err(CognitiveContextError::ReadUnavailable)?;
        // Preserve the original typed authority rejection priority after the
        // additional Compact await, while retaining the same caller budget.
        if let Some(authority) = &authority {
            revalidate_authority(authority, store, owner, body_generation, scheduling).await?;
        }
        binding.map_err(|_| CognitiveContextError::RetrievalContextUnavailable)?
    } else {
        context.binding_digest()
    };
    // Lifecycle is a freshness binding, never delivery authorization. Preserve
    // legacy payload-only digests; signed/local revision observations also bind
    // their original tuple, including the already authenticated absolute lease.
    let provider_binding_digest =
        if lifecycle_binding == context.binding_digest() && lease_expires_unix_ms.is_none() {
            provider_binding_digest
        } else {
            let mut bytes = b"hepta.agentd.atomic-retrieval-context.v1\0".to_vec();
            bytes.extend_from_slice(provider_binding_digest.as_array());
            bytes.extend_from_slice(lifecycle_binding.as_array());
            match lease_expires_unix_ms {
                Some(expires) => {
                    bytes.push(1);
                    bytes.extend_from_slice(&expires.to_be_bytes());
                }
                None => bytes.push(0),
            }
            Digest32::of_bytes(&bytes)
        };
    let provider_binding_digest = if let Some(source) = request_source {
        let request = revalidate_request_with_execution(source, scheduling).await;
        if let Some(authority) = &authority {
            revalidate_authority(authority, store, owner, body_generation, scheduling).await?;
        }
        let request = request?;
        request
            .require_context(&context)
            .map_err(|_| CognitiveContextError::RetrievalContextUnavailable)?;
        let request_digest = request
            .binding_digest()
            .map_err(|_| CognitiveContextError::RetrievalContextUnavailable)?;
        let mut bytes = b"hepta.agentd.request-bound-retrieval-context.v1\0".to_vec();
        bytes.extend_from_slice(provider_binding_digest.as_array());
        bytes.extend_from_slice(request_digest.as_array());
        Digest32::of_bytes(&bytes)
    } else {
        provider_binding_digest
    };
    scheduling.checkpoint()?;
    require_lease_current(lease_expires_unix_ms)?;
    Ok(LoadedContext {
        context,
        source,
        authority,
        provider_binding_digest,
        lease_expires_unix_ms,
    })
}

pub(super) async fn current_binding(
    current: Option<&Arc<dyn CurrentMemoryRetrievalContext>>,
    store: &CognitiveStore,
    owner: &AgentId,
    body_generation: u64,
) -> Result<RetrievalBinding, CognitiveContextError> {
    let neural = crate::NeuralCognitiveExecutionV1::bounded_read();
    let executor = RetrievalExecutor::new();
    let request = executor.begin_with_execution(RetrievalWorkClass::Delivery, &neural);
    let scheduling = ContextReadExecution {
        neural: &neural,
        executor: &executor,
        request: &request,
    };
    current_binding_with_execution(current, store, owner, body_generation, &scheduling).await
}

pub(super) async fn current_binding_with_execution(
    current: Option<&Arc<dyn CurrentMemoryRetrievalContext>>,
    store: &CognitiveStore,
    owner: &AgentId,
    body_generation: u64,
    scheduling: &ContextReadExecution<'_>,
) -> Result<RetrievalBinding, CognitiveContextError> {
    scheduling.checkpoint()?;
    let Some(current) = current else {
        return Ok(RetrievalBinding::default());
    };
    let loaded = load_with_execution(current, store, owner, body_generation, scheduling).await?;
    if loaded.source == MemoryRetrievalEngramSource::Provider {
        return Ok(RetrievalBinding {
            digest: Some(loaded.binding_digest()),
            owner_engram: None,
        });
    }
    let now_unix_seconds = super::core::now_seconds()?;
    let cut =
        read_owner_cut_with_execution(store, owner, loaded.source, now_unix_seconds, scheduling)
            .await?;
    let authority = loaded.authority.clone();
    let bound = cut.bind(loaded, now_unix_seconds)?;
    if let Some(authority) = &authority {
        revalidate_authority(authority, store, owner, body_generation, scheduling).await?;
    }
    if let Some(source) = current.request_source() {
        let request = revalidate_request_with_execution(source, scheduling).await;
        if let Some(authority) = &authority {
            revalidate_authority(authority, store, owner, body_generation, scheduling).await?;
        }
        request?;
    }
    scheduling.checkpoint()?;
    require_lease_current(bound.lease_expires_unix_ms)?;
    Ok(bound.binding)
}

pub(super) async fn read_owner_cut_with_execution(
    store: &CognitiveStore,
    owner: &AgentId,
    source: MemoryRetrievalEngramSource,
    now_unix_seconds: i64,
    scheduling: &ContextReadExecution<'_>,
) -> Result<OwnerCut, CognitiveContextError> {
    scheduling.checkpoint()?;
    let store = store.clone();
    let owner = owner.clone();
    scheduling
        .executor
        .run_async(scheduling.request, async move {
            read_owner_cut(&store, &owner, source, now_unix_seconds).await
        })
        .await
        .map_err(CognitiveContextError::ReadUnavailable)?
}

async fn revalidate_authority(
    authority: &VerifiedProductionAuthority,
    store: &CognitiveStore,
    owner: &AgentId,
    body_generation: u64,
    scheduling: &ContextReadExecution<'_>,
) -> Result<(), CognitiveContextError> {
    scheduling.checkpoint()?;
    let authority = authority.clone();
    let store = store.clone();
    let owner = owner.clone();
    scheduling
        .executor
        .run_async(scheduling.request, async move {
            authority.revalidate(&store, &owner, body_generation).await
        })
        .await
        .map_err(CognitiveContextError::ReadUnavailable)?
}

async fn revalidate_request_with_execution(
    source: Arc<crate::CurrentMemoryRequestSourceV1>,
    scheduling: &ContextReadExecution<'_>,
) -> Result<crate::MemoryRetrievalRequestV1, CognitiveContextError> {
    scheduling.checkpoint()?;
    scheduling
        .executor
        .run(scheduling.request, RetrievalBlockingKind::Core, move |_| {
            source.read()
        })
        .await
        .map_err(|_| CognitiveContextError::RetrievalContextUnavailable)
}

fn require_lease_current(expires: Option<u64>) -> Result<(), CognitiveContextError> {
    if let Some(expires) = expires {
        let now = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .ok()
            .and_then(|duration| u64::try_from(duration.as_millis()).ok())
            .ok_or(CognitiveContextError::RetrievalContextUnavailable)?;
        if now >= expires {
            return Err(CognitiveContextError::RetrievalContextUnavailable);
        }
    }
    Ok(())
}
