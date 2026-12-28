//! Real Fleet, Memory, selected policy and writer fixtures; no arm or model execution.
use std::io::Write;
use std::path::PathBuf;
use std::sync::Arc;
use std::time::Instant;

use codex_hepta_contracts::AgentId;
use codex_hepta_memory::*;
use serde_json::json;
use tokio::task::JoinHandle;

use super::super::support::Fixture;
use super::super::support::WitnessMode;
use super::super::support::id;
use super::pair::TestResult;
use crate::AgentdDirectPairMemoryHostV1;
use crate::AgentdDirectPairTaskRequestV1;
use crate::AgentdIntuitionPolicyOwnerV1;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;

#[derive(Clone, Copy)]
pub enum Selection {
    Configured,
    Absent,
}
#[derive(Clone, Copy)]
pub enum Consumer {
    Actual,
    ForeignAgent,
    ForeignWorkspace,
}
pub enum EndRuntime {
    Cancel,
    AbortOwnedTask,
}

pub struct Trace {
    id: &'static str,
    directory: Option<PathBuf>,
    sequence: u32,
    start: Instant,
    complete: bool,
    pub root: Option<tempfile::TempDir>,
}
impl Trace {
    pub fn begin(id: &'static str) -> TestResult<Self> {
        let directory =
            std::env::var_os("HEPTA_DIRECT_PAIR_OWNER_EVIDENCE_ROOT").map(PathBuf::from);
        let directory = match directory {
            Some(root) => {
                if !root.is_absolute() {
                    return Err("absolute owner evidence root required".into());
                }
                let path = root.join(id);
                std::fs::create_dir(&path)?;
                Some(path)
            }
            None => None,
        };
        let mut root = match &directory {
            Some(path) => tempfile::Builder::new()
                .prefix("actual-owner-")
                .tempdir_in(path)?,
            None => tempfile::tempdir()?,
        };
        if directory.is_some() {
            root.disable_cleanup(/*disable_cleanup*/ true);
        }
        let mut trace = Self {
            id,
            directory,
            sequence: 0,
            start: Instant::now(),
            complete: false,
            root: Some(root),
        };
        trace.record(
            "started",
            json!({
                "actual_owner_root": trace.root.as_ref().expect("root").path(),
                "fixture_credentials": true, "model_or_arm_execution": false,
                "test_executable": std::env::current_exe()?, "test_process_id": std::process::id(),
                "retention_requested": trace.directory.is_some(),
                "clock": "Agentd signed evidence milliseconds; Memory/outcome seconds",
            }),
        )?;
        Ok(trace)
    }
    pub fn record(&mut self, phase: &str, details: serde_json::Value) -> TestResult<()> {
        let value = json!({"control": self.id, "sequence": self.sequence, "phase": phase,
            "elapsed_wall_ns": self.start.elapsed().as_nanos().to_string(), "details": details});
        let mut bytes = serde_json::to_vec(&value)?;
        bytes.push(b'\n');
        if let Some(directory) = &self.directory {
            let path = directory.join(format!("{:04}.json", self.sequence));
            let mut file = std::fs::OpenOptions::new()
                .write(true)
                .create_new(true)
                .open(path)?;
            file.write_all(&bytes)?;
            file.sync_all()?;
        }
        writeln!(
            std::io::stderr().lock(),
            "HEPTA_DIRECT_PAIR_OWNER_V1 {value}"
        )?;
        self.sequence = self.sequence.checked_add(1).ok_or("trace count overflow")?;
        Ok(())
    }
    pub fn finish(&mut self) -> TestResult<()> {
        self.record(
            "complete",
            json!({"production_reward_authorized":false,
            "full_lifecycle_net_utility_established":false,
            "per_control_cpu_not_measured":true,
            "actual_cost_owner":"whole scoped command receipt",
            "added_unit_control_arm_execution":"none; pending validation records only"}),
        )?;
        self.complete = true;
        Ok(())
    }
}
impl Drop for Trace {
    fn drop(&mut self) {
        if !self.complete {
            // Never append to an uncertain earlier file; stderr is best effort.
            let _ = writeln!(
                std::io::stderr().lock(),
                "HEPTA_DIRECT_PAIR_OWNER_INCOMPLETE_V1 {}",
                json!({"control":self.id,"next_sequence":self.sequence,
                "elapsed_wall_ns":self.start.elapsed().as_nanos().to_string(),
                "complete":false,"original_files_retained_if_requested":self.directory.is_some()})
            );
        }
    }
}

pub struct Setup {
    pub fixture: Fixture,
    pub source: SharedExperienceUseV1,
    pub trace: Trace,
    pub retained_identity:
        crate::shared_terminal_runtime::direct_pair_lifetime_test_support::RuntimeIdentityRetention,
    task: Option<JoinHandle<Result<(), crate::AgentdError>>>,
}
impl Setup {
    pub async fn new(id: &'static str, selection: Selection) -> TestResult<Self> {
        let mut trace = Trace::begin(id)?;
        trace.record(
            "fixture-request",
            json!({"native_owner":"real isolated Fleet/Memory/LedgerWriter"}),
        )?;
        let mut fixture = Fixture::with_root(
            WitnessMode::Writable,
            /*capacity*/ 2,
            trace.root.take().ok_or("fixture root missing")?,
        )
        .await;
        if matches!(selection, Selection::Configured) {
            let selected = AgentdIntuitionPolicyOwnerV1::new(Arc::clone(
                fixture
                    .state
                    .intuition_policy
                    .get()
                    .ok_or("product host missing")?,
            ))?;
            fixture
                .state
                .intuition_policy_owner
                .set(Arc::new(selected))
                .map_err(|_| "selection already installed")?;
        }
        fixture.state.mark_app_server_ready()?;
        trace.record(
            "fixture-return",
            json!({"agent":fixture.identity.agent_id.as_str(),
            "generation":fixture.identity.spawn_generation,
            "selection_configured":matches!(selection,Selection::Configured)}),
        )?;
        let source = add_source(&fixture, &mut trace, "primary", Consumer::Actual).await?;
        let retained_identity = crate::shared_terminal_runtime::direct_pair_lifetime_test_support::retain_actual_namespace(
            fixture.owner.as_ref().ok_or("actual runtime owner missing")?,
        );
        let task = Some(fixture.start());
        Ok(Self {
            fixture,
            source,
            trace,
            retained_identity,
            task,
        })
    }
    pub async fn open(&mut self) -> TestResult<AgentdDirectPairMemoryHostV1> {
        self.trace.record(
            "open-host-request",
            json!({"source":self.source.source_support_digest().as_str()}),
        )?;
        let reply = self
            .fixture
            .handle
            .call(Request::OpenDirectPair {
                tasks: vec![AgentdDirectPairTaskRequestV1 {
                    task_id: id("owner-task"),
                    policy_id: self.source.policy_id().clone(),
                }],
            })
            .await?;
        let Reply::DirectPairHost(host) = reply else {
            return Err("actual direct-pair host absent".into());
        };
        self.trace.record(
            "open-host-return",
            json!({"source_binding":host.source_use_binding().to_string()}),
        )?;
        Ok(*host)
    }
    pub async fn end_runtime(&mut self, ending: EndRuntime) -> TestResult<()> {
        let task = self.task.take().ok_or("runtime already ended")?;
        match ending {
            EndRuntime::Cancel => {
                self.fixture.cancellation.cancel();
                task.await??;
                self.trace
                    .record("runtime-stopped", json!({"actual_join":"normal"}))?;
            }
            EndRuntime::AbortOwnedTask => {
                task.abort();
                let error = task
                    .await
                    .expect_err("owned task must acknowledge cancellation");
                if !error.is_cancelled() {
                    return Err(error.into());
                }
                self.trace.record(
                    "runtime-stopped",
                    json!({"actual_join":"cancelled",
                    "original_join_error":error.to_string()}),
                )?;
            }
        }
        Ok(())
    }
    pub async fn stop(&mut self) -> TestResult<()> {
        if self.task.is_some() {
            self.end_runtime(EndRuntime::Cancel).await?;
        }
        self.trace.finish()
    }
}
impl Drop for Setup {
    fn drop(&mut self) {
        self.fixture.cancellation.cancel();
    }
}

pub async fn add_source(
    fixture: &Fixture,
    trace: &mut Trace,
    name: &str,
    target: Consumer,
) -> TestResult<SharedExperienceUseV1> {
    let owner = CognitiveAccess::agent_private(fixture.source.owner_agent_id().clone());
    let now_ms = crate::authbus_ingress::now_ms()?;
    let seconds = i64::try_from(now_ms / 1_000)?;
    let content = format!("explicit synthetic owner-control source {name}");
    trace.record(
        "source-request",
        json!({"name":name,"observed_unix_seconds":seconds,
        "content_sha256":codex_hepta_types::Digest32::of_bytes(content.as_bytes()).to_string()}),
    )?;
    let citation = fixture
        .source
        .append_source(
            &owner,
            &SourceDraft {
                scope: CognitiveScope::AgentPrivate,
                kind: LedgerSourceKind::ExplicitMemoryDirective,
                event_key: format!("owner-control-source:{name}"),
                content: content.as_bytes().to_vec(),
                observed_at_unix_seconds: seconds,
            },
        )
        .await?;
    let memory = fixture
        .source
        .remember_memory(
            &owner,
            &MemoryDraft {
                stable_key: format!("owner-control-memory:{name}"),
                revision: MemoryRevisionDraft {
                    scope: CognitiveScope::AgentPrivate,
                    content,
                    verification: MemoryVerification::Verified,
                    lifecycle: MemoryLifecycleState::Active,
                    valid_from_unix_seconds: seconds,
                    valid_to_unix_seconds: None,
                    citations: vec![citation],
                },
            },
        )
        .await?;
    let agent = match target {
        Consumer::ForeignAgent => AgentId::parse("00000000-0000-4000-8000-000000000099")?,
        Consumer::Actual | Consumer::ForeignWorkspace => fixture.identity.agent_id.clone(),
    };
    let workspace = match target {
        Consumer::ForeignWorkspace => codex_hepta_memory::workspace_binding_digest(
            &fixture.identity.workspace.join("not-this-workspace"),
        ),
        Consumer::Actual | Consumer::ForeignAgent => {
            codex_hepta_memory::workspace_binding_digest(&fixture.identity.workspace)
        }
    };
    let grant = SharedExperienceGrantV1 {
        memory_id: memory.id.memory_id,
        memory_revision: memory.id.revision,
        consumer: FederationConsumerAccess::new(agent.clone(), workspace),
        purpose: SharedExperiencePurposeV1::Replay {
            parameter_scope: "native.terminal".into(),
            artifact_consumer: agent,
        },
        expires_at_unix_seconds: seconds + 3_600,
    };
    let receipt = fixture
        .source
        .grant_shared_experience(&owner, &grant, /*expected_revision*/ 0)
        .await?;
    trace.record(
        "source-return",
        json!({"name":name,"policy":receipt.policy_id().as_str(),
        "revision":receipt.policy_revision(),"source":receipt.source_support_digest().as_str(),
        "expires_at_unix_seconds":receipt.expires_at_unix_seconds()}),
    )?;
    Ok(receipt)
}
