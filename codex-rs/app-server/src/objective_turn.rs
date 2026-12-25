//! Narrow embedding-owned access to this App Server's real ThreadManager.
//! It grants no provider, content, learning or durable write authority.

use std::fmt;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::Weak;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

use codex_core::CodexThread;
use codex_core::ThreadManager;
use codex_extension_api::EphemeralModelInputContributor;
use codex_extension_api::ModelProviderPolicyError;
use codex_extension_api::ObjectiveMemoryInputHostV1;
use codex_extension_api::ObjectiveMemoryInputOwnerV1;
use codex_extension_api::ObjectiveMemoryInputSourceFactoryV1;
use codex_protocol::ThreadId;
use codex_protocol::error::CodexErr;
use codex_protocol::turn_input::StartIfIdleSubmission;
use codex_protocol::turn_input::TurnInputRequest;

#[path = "objective_turn_guards.rs"]
mod guards;

struct OwnerState {
    memory: ObjectiveMemoryInputHostV1,
    runtime: Mutex<Weak<RuntimeBinding>>,
}

/// The trusted embedding retains this route owner. It does not retain a Core
/// thread or Agentd writer, create a thread, or choose a target from a run ID.
pub struct AppServerObjectiveTurnOwnerV1(Arc<OwnerState>);

impl AppServerObjectiveTurnOwnerV1 {
    pub fn new(memory: ObjectiveMemoryInputHostV1) -> Result<Self, ModelProviderPolicyError> {
        memory.require_available()?;
        Ok(Self(Arc::new(OwnerState {
            memory,
            runtime: Mutex::new(Weak::new()),
        })))
    }

    pub fn host(&self) -> AppServerObjectiveTurnHostV1 {
        AppServerObjectiveTurnHostV1(Arc::downgrade(&self.0))
    }

    pub fn memory_input_host(&self) -> ObjectiveMemoryInputHostV1 {
        self.0.memory.clone()
    }

    /// Resolve an explicit existing thread through the actual runtime manager.
    /// The returned scope keeps only weak references and its observed cwd.
    pub async fn thread(
        &self,
        thread_id: ThreadId,
    ) -> Result<AppServerObjectiveThreadV1, ModelProviderPolicyError> {
        let runtime = self
            .0
            .runtime
            .lock()
            .map_err(|_| unavailable("runtime route poisoned"))?
            .upgrade()
            .ok_or_else(|| unavailable("actual App Server runtime is not bound"))?;
        runtime.require_live()?;
        let manager = runtime
            .manager
            .upgrade()
            .ok_or_else(|| unavailable("actual ThreadManager retired"))?;
        let thread = manager.get_thread(thread_id).await.map_err(core_error)?;
        let cwd = thread.config_snapshot().await.cwd().as_path().to_path_buf();
        if !cwd.is_absolute() || thread.thread_extension_data().level_id() != thread_id.to_string()
        {
            return Err(unavailable("actual thread identity or workspace differs"));
        }
        runtime.require_live()?;
        Ok(AppServerObjectiveThreadV1 {
            scope: Scope {
                runtime: Arc::downgrade(&runtime),
                thread: Arc::downgrade(&thread),
                thread_id,
                cwd,
            },
        })
    }
}

/// Weak startup capability. Only the actual MessageProcessor composition binds
/// it to its private ThreadManager and identical installed Memory host.
#[derive(Clone)]
pub struct AppServerObjectiveTurnHostV1(Weak<OwnerState>);

impl fmt::Debug for AppServerObjectiveTurnHostV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("AppServerObjectiveTurnHostV1")
            .finish_non_exhaustive()
    }
}

impl PartialEq for AppServerObjectiveTurnHostV1 {
    fn eq(&self, other: &Self) -> bool {
        Weak::ptr_eq(&self.0, &other.0)
    }
}
impl Eq for AppServerObjectiveTurnHostV1 {}

impl AppServerObjectiveTurnHostV1 {
    pub(crate) fn original_memory_input_host(
        &self,
    ) -> Result<ObjectiveMemoryInputHostV1, ModelProviderPolicyError> {
        let owner = self
            .0
            .upgrade()
            .ok_or_else(|| unavailable("original Objective turn route retired"))?;
        owner.memory.require_available()?;
        Ok(owner.memory.clone())
    }

    pub(crate) fn bind(
        &self,
        manager: Weak<ThreadManager>,
        installed: Option<&ObjectiveMemoryInputHostV1>,
        enforcing_provider_governance: bool,
    ) -> Result<RuntimeLease, ModelProviderPolicyError> {
        let owner = self
            .0
            .upgrade()
            .ok_or_else(|| unavailable("original Objective turn route retired"))?;
        owner.memory.require_available()?;
        if installed != Some(&owner.memory)
            || !enforcing_provider_governance
            || manager.upgrade().is_none()
        {
            return Err(unavailable(
                "actual runtime must install the same Memory host and original enforcing provider governance",
            ));
        }
        let mut slot = owner
            .runtime
            .lock()
            .map_err(|_| unavailable("runtime route poisoned"))?;
        if slot
            .upgrade()
            .is_some_and(|previous| previous.live.load(Ordering::SeqCst))
        {
            return Err(unavailable(
                "original Objective turn route is already bound to a live runtime",
            ));
        }
        let runtime = Arc::new(RuntimeBinding {
            owner: self.0.clone(),
            manager,
            live: AtomicBool::new(true),
        });
        *slot = Arc::downgrade(&runtime);
        Ok(RuntimeLease(runtime))
    }
}

pub(crate) struct RuntimeLease(Arc<RuntimeBinding>);

impl Drop for RuntimeLease {
    fn drop(&mut self) {
        self.0.live.store(false, Ordering::SeqCst);
    }
}

struct RuntimeBinding {
    owner: Weak<OwnerState>,
    manager: Weak<ThreadManager>,
    live: AtomicBool,
}

impl RuntimeBinding {
    fn require_live(&self) -> Result<(), ModelProviderPolicyError> {
        if !self.live.load(Ordering::SeqCst) || self.manager.upgrade().is_none() {
            return Err(unavailable("original App Server runtime retired"));
        }
        let owner = self
            .owner
            .upgrade()
            .ok_or_else(|| unavailable("original Objective turn route retired"))?;
        owner.memory.require_available()?;
        let current = owner
            .runtime
            .lock()
            .map_err(|_| unavailable("runtime route poisoned"))?
            .upgrade()
            .ok_or_else(|| unavailable("actual runtime binding missing"))?;
        if !std::ptr::eq(self, current.as_ref()) {
            return Err(unavailable("actual runtime binding changed"));
        }
        Ok(())
    }
}

#[derive(Clone)]
struct Scope {
    runtime: Weak<RuntimeBinding>,
    thread: Weak<CodexThread>,
    thread_id: ThreadId,
    cwd: PathBuf,
}

impl Scope {
    fn require_live(&self) -> Result<(), ModelProviderPolicyError> {
        let runtime = self
            .runtime
            .upgrade()
            .ok_or_else(|| unavailable("original App Server runtime retired"))?;
        runtime.require_live()?;
        let thread = self
            .thread
            .upgrade()
            .ok_or_else(|| unavailable("original Core thread retired"))?;
        if thread.thread_extension_data().level_id() != self.thread_id.to_string() {
            return Err(unavailable("original Core thread identity changed"));
        }
        let manager = runtime
            .manager
            .upgrade()
            .ok_or_else(|| unavailable("actual ThreadManager retired"))?;
        // The inner Memory gate may await while the manager removes this
        // runtime. Check its real registry again without introducing another
        // await after Memory's final source/CURRENT observation.
        manager
            .require_current_thread(self.thread_id, &thread)
            .map_err(core_error)
    }

    async fn current_thread(&self) -> Result<Arc<CodexThread>, ModelProviderPolicyError> {
        self.require_live()?;
        let runtime = self
            .runtime
            .upgrade()
            .ok_or_else(|| unavailable("original runtime retired"))?;
        let manager = runtime
            .manager
            .upgrade()
            .ok_or_else(|| unavailable("actual ThreadManager retired"))?;
        let actual = manager
            .get_thread(self.thread_id)
            .await
            .map_err(core_error)?;
        let retained = self
            .thread
            .upgrade()
            .ok_or_else(|| unavailable("original Core thread retired"))?;
        if !Arc::ptr_eq(&actual, &retained)
            || actual.config_snapshot().await.cwd().as_path() != self.cwd.as_path()
        {
            return Err(unavailable("actual loaded thread or workspace changed"));
        }
        self.require_live()?;
        Ok(actual)
    }
}

/// An explicit, already-loaded thread observed from the actual runtime manager.
/// This is not serializable and cannot survive its original runtime owner.
pub struct AppServerObjectiveThreadV1 {
    scope: Scope,
}

impl AppServerObjectiveThreadV1 {
    pub fn thread_id(&self) -> ThreadId {
        self.scope.thread_id
    }
    pub fn cwd(&self) -> &Path {
        &self.scope.cwd
    }

    /// Explicit host configuration for the actual loaded Core thread. No
    /// alternate client/owner is created and no provider request is issued.
    pub async fn select_generation(
        &self,
        selection: codex_extension_api::HostedGenerationSelectionV1,
    ) -> Result<codex_extension_api::HostedGenerationSelectionObservationV1, ModelProviderPolicyError>
    {
        let thread = self.scope.current_thread().await?;
        let observed = thread.select_generation(selection)?;
        self.scope.require_live()?;
        observed.revalidate()?;
        Ok(observed)
    }

    /// Read only this original runtime's already selected generation binding.
    pub async fn generation_selection(
        &self,
    ) -> Result<codex_extension_api::HostedGenerationSelectionObservationV1, ModelProviderPolicyError>
    {
        let thread = self.scope.current_thread().await?;
        let observed = thread.generation_selection()?;
        self.scope.require_live()?;
        observed.revalidate()?;
        Ok(observed)
    }

    /// Explicitly retire the original thread selection; currentness reads never
    /// call this writer. A concurrent retirement cannot be undone by this scope.
    pub async fn retire_generation_selection(&self) -> Result<(), ModelProviderPolicyError> {
        let thread = self.scope.current_thread().await?;
        thread.retire_generation_selection()?;
        self.scope.require_live()
    }

    /// Consume the same original ordered Core admission used by App Server.
    /// Started proves exact user-input admission, never external delivery.
    pub async fn start_memory_turn_if_idle(
        &self,
        request: TurnInputRequest,
        owner: &ObjectiveMemoryInputOwnerV1,
        source: Arc<dyn ObjectiveMemoryInputSourceFactoryV1>,
    ) -> Result<StartIfIdleSubmission, ModelProviderPolicyError> {
        let runtime = self
            .scope
            .runtime
            .upgrade()
            .ok_or_else(|| unavailable("original runtime retired"))?;
        let original = runtime
            .owner
            .upgrade()
            .ok_or_else(|| unavailable("original turn route retired"))?;
        if owner.host() != original.memory {
            return Err(unavailable(
                "submission has a different Objective Memory owner",
            ));
        }
        let thread = self.scope.current_thread().await?;
        let source = Arc::new(ScopedFactory {
            scope: self.scope.clone(),
            source,
        });
        thread
            .start_objective_memory_turn_if_idle(request, owner, source)
            .await
            .map_err(|error| core_error(CodexErr::from(error)))
    }
}

struct ScopedFactory {
    scope: Scope,
    source: Arc<dyn ObjectiveMemoryInputSourceFactoryV1>,
}

impl ObjectiveMemoryInputSourceFactoryV1 for ScopedFactory {
    fn source_for_turn(
        &self,
        thread: &str,
        turn: &str,
    ) -> Result<Arc<dyn EphemeralModelInputContributor>, ModelProviderPolicyError> {
        self.scope.require_live()?;
        if thread != self.scope.thread_id.to_string() {
            return Err(unavailable("Core allocated a different actual thread"));
        }
        let source = self.source.source_for_turn(thread, turn)?;
        self.scope.require_live()?;
        Ok(Arc::new(guards::ScopedSource {
            scope: self.scope.clone(),
            source,
        }))
    }
}

fn unavailable(detail: &'static str) -> ModelProviderPolicyError {
    ModelProviderPolicyError::new("app_server_objective_turn_unavailable", detail)
}

fn core_error(error: CodexErr) -> ModelProviderPolicyError {
    ModelProviderPolicyError::new("app_server_objective_turn_rejected", error.to_string())
}

#[cfg(test)]
#[path = "objective_turn_tests.rs"]
mod tests;
