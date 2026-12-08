//! Persistent Tool-only engineering fixture. Existing historical public bodies
//! enter actual source owners; no tool is called or historical custody invented.
use super::*;
use crate::EventMemoryProcessConfigV1;
use crate::{NewResearchLearningNamespaceV1, ResearchLearningNamespaceV1, ResearchLearningPathsV1};
use crate::authored_tool_state_root::AuthoredToolStateRootV1;
use crate::current_artifact_replay_source::CurrentArtifactReplaySourceV1;
use crate::file_learning_custody::{CapturedToolStateFreezeV1, FileToolStateDatasetRolesV1};
use crate::policy_tool_state_codec::PolicyToolStateIdentityV1;
use crate::policy_tool_state_process::PolicyToolStateProcessConfigV1;
use crate::policy_tool_state_update::with_tool_state_source_v1;
use crate::policy_tool_artifact_lineage::ToolArtifactLineageV1;
use crate::{PolicyEligibleToolExposureV2, PolicyToolStageReadEvidenceV2, PolicyToolStageReadInputsV2};
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_types::{Digest32, StableId};
use serde_json::{Value, json};
use std::cell::RefCell;
use std::collections::BTreeMap;

#[path = "policy_tool_state_native_chain_tests.rs"]
mod chain;

type ImportResult<T> = crate::SemanticPredictionResultV1<T>;
#[path = "imported_count_publisher_tests_support.rs"]
mod publisher;

const PUBLIC: &[u8] = include_bytes!("../tests/fixtures/policy_tool_exposure_v2/public-originals.json");
const AUDIT: &[u8] = include_bytes!("../tests/fixtures/policy_tool_exposure_v2/historical-stage-window-originals.json");
fn native<T>(result: crate::SemanticPredictionResultV1<T>) -> TestResult<T> { result.map_err(|error| error.to_string().into()) }
fn update_budget() -> SharedReplayConsumerBudgetV1 {
    SharedReplayConsumerBudgetV1 { maximum_content_bytes:6*1024*1024, maximum_elapsed_micros:30_000_000 }
}
fn save(root: &Path, name: &str, value: &Value) -> TestResult<()> {
    crate::cell_semantic_process::write_new(&root.join(name), &serde_json::to_vec(value)?)?;
    Ok(())
}

struct ToolFixture {
    context: Context,
    memory: HostCurrentCutMemoryV1,
    namespace: ResearchLearningNamespaceV1,
    config: PolicyToolStateProcessConfigV1,
    identity: PolicyToolStateIdentityV1,
    authored: AuthoredToolStateRootV1,
    roles: Arc<FileToolStateDatasetRolesV1>,
    uses: Vec<SharedExperienceUseV1>,
    grant: SharedExperienceGrantV1,
    windows: Vec<PolicyToolStageReadEvidenceV2>,
}
impl ToolFixture {
    async fn create() -> TestResult<Self> {
        let bytes = std::fs::read(std::env::var("HEPTA_TOOL_STATE_NATIVE_CONFIG")?)?;
        let cfg = native(crate::source_memory_raw::RawObject::parse(&bytes))?;
        native(cfg.fields("schema python python_sha256 project_root source_pins runtime_sha256 maximum_elapsed_seconds identity"))?;
        if native(cfg.text("schema"))? != "hepta.tool-state-native-host-config.v1" { return Err("explicit Tool host profile required".into()); }
        let pins: BTreeMap<PathBuf, String> = serde_json::from_str(native(cfg.raw("source_pins"))?)?;
        let config = native(PolicyToolStateProcessConfigV1::new(EventMemoryProcessConfigV1 {
            python:native(cfg.text("python"))?.into(), python_sha256:native(cfg.digest("python_sha256"))?,
            project_root:native(cfg.text("project_root"))?.into(),
            source_pins:pins.into_iter().map(|(path,hash)| Ok((path,hash.parse()?))).collect::<TestResult<_>>()?,
            runtime_sha256:native(cfg.digest("runtime_sha256"))?, maximum_elapsed:Duration::from_secs(native(cfg.count("maximum_elapsed_seconds"))?),
        }))?;
        let identity = native(PolicyToolStateIdentityV1::from_process(&config, serde_json::from_str(native(cfg.raw("identity"))?)?))?;
        let authored = native(AuthoredToolStateRootV1::initialize(&identity))?;
        let context = Context::persistent(&PathBuf::from(std::env::var("HEPTA_TOOL_STATE_NATIVE_REALM")?), identity.parameter_scope())?;
        crate::cell_semantic_process::write_new(&context.root.join("NATIVE-HOST-CONFIG.json"), &bytes)?;
        crate::cell_semantic_process::write_new(&context.root.join("AUTHORED-TOOL-ROOT.json"), authored.payload())?;
        let namespace = native(ResearchLearningNamespaceV1::create(NewResearchLearningNamespaceV1 {
            paths:ResearchLearningPathsV1 { data_directory:context.root.join("learning-data"), custody_directory:context.root.join("learning-custody") },
            namespace:"research:conditional-tool-native-mechanism".into(),
            purpose_digest:Digest32::of_bytes(b"current historical public Tool source reception and conditional state freeze"),
            objective_digest:Digest32::of_bytes(b"hepta.conditional-state-function-constraint.v1"), authority_lifetime_ms:300_000,
            clock_policy:HostAuthorityClockPolicyV1 { maximum_anchor_age:Duration::from_secs(300), maximum_wall_clock_skew:Duration::from_secs(5) },
        }))?;
        let roles = native(namespace.tool_state_roles(60_000))?;
        save(&context.root, "ORIGINAL-NAMESPACE-PIN.json", &serde_json::to_value(namespace.pin())?)?;
        let memory = context.initialize().await?;
        let public: Value = serde_json::from_slice(PUBLIC)?;
        let audit: Value = serde_json::from_slice(AUDIT)?;
        let now = i64::try_from(context.clock.now_unix_ms()? / 1000)?;
        let mut uses = Vec::new(); let mut last = None; let mut parsed = Vec::new();
        for (index, row) in public["entries"].as_array().ok_or("all original public bodies")?.iter().enumerate() {
            let body = row["body_utf8"].as_str().ok_or("original body bytes")?;
            parsed.push(native(PolicyEligibleToolExposureV2::from_original_bytes(body.as_bytes(), Digest32::of_bytes(body.as_bytes())))?);
            let key = format!("historical-public-tool-{index}");
            let citation = memory.append_source(&context.access(), &SourceDraft { content:body.as_bytes().to_vec(), ..context.source(&key)? }).await?;
            let item = memory.create_memory(&context.access(), &MemoryDraft { stable_key:key,
                revision:MemoryRevisionDraft { scope:CognitiveScope::AgentPrivate, content:body.into(), verification:MemoryVerification::Verified,
                    lifecycle:MemoryLifecycleState::Active, valid_from_unix_seconds:now, valid_to_unix_seconds:Some(now+90), citations:vec![citation] } }).await?;
            let grant = SharedExperienceGrantV1 { memory_id:item.id.memory_id, memory_revision:item.id.revision,
                consumer:FederationConsumerAccess::new(context.layout.agent_id().clone(), context.scope.consumer_workspace_sha256.clone()),
                purpose:SharedExperiencePurposeV1::Replay { parameter_scope:identity.parameter_scope().into(), artifact_consumer:context.layout.agent_id().clone() },
                expires_at_unix_seconds:now+90 };
            uses.push(memory.grant_shared_experience(&context.access(), &grant, /*expected_revision*/0).await?); last = Some(grant);
        }
        let mut windows = Vec::new();
        for (start, offset) in [(4,0),(9,3)] {
            let attempts: [&[u8];3] = std::array::from_fn(|i| audit["loop_attempts"][offset+i]["utf8"].as_str().unwrap().as_bytes());
            windows.push(native(PolicyToolStageReadEvidenceV2::from_historical_originals(PolicyToolStageReadInputsV2 {
                sources:[&parsed[start], &parsed[start+1], &parsed[start+2]], attempts, attempt_sha256:attempts.map(Digest32::of_bytes),
                expected_plan_sha256:"afc1b8b40af4902945938fc8b851f4f10622ea8b638a5913f4a54b7aee7a7f21".parse()?,
            }))?);
        }
        save(&context.root, "ORIGINAL-SOURCES.json", &json!({"public_capsule_utf8":std::str::from_utf8(PUBLIC)?,
            "historical_owner_capsule_utf8":std::str::from_utf8(AUDIT)?,"actual_current_uses":uses.iter().map(|usage| json!({
                "memory":usage.memory(),"owner":usage.owner_id().as_str(),"policy_id":usage.policy_id().as_str(),"policy_revision":usage.policy_revision(),
                "consumer":usage.consumer().agent_id().as_str(),"consumer_workspace":usage.consumer().workspace_sha256().as_str(),
                "parameter_scope":identity.parameter_scope(),"expires_at_unix_seconds":usage.expires_at_unix_seconds()})).collect::<Vec<_>>(),
            "new_tool_calls":0,"independent_science_n":0,"historical_native_custody":false}))?;
        Ok(Self { context, memory, namespace, config, identity, authored, roles, uses,
            grant:last.ok_or("actual public Replay grants absent")?, windows })
    }

    async fn freeze(&self, source: &mut CurrentArtifactReplaySourceV1, lineage: &ToolArtifactLineageV1,
        owner: &RefCell<LearningArtifactOwnerService>, label: &str) -> TestResult<CapturedToolStateFreezeV1> {
        let windows = self.windows.iter().collect::<Vec<_>>();
        let outer = self.memory.with_current_replay_sources_v1(&self.grant.consumer, &self.grant.purpose, &self.uses, update_budget(), |live| {
            with_tool_state_source_v1(live, source, lineage, owner.into(), self.identity.parameter_scope(), &windows, |entry| self.roles.freeze(entry, &self.identity))
        }).await?;
        let source = native(outer.outcome)?;
        save(&self.context.root, &format!("{label}-FREEZE.json"), source.outcome.report())?;
        outer.source_postcheck?; native(source.dataset_postcheck)?; native(source.artifact_postcheck)?;
        native(source.outcome.checked())?;
        Ok(source.outcome)
    }
}
