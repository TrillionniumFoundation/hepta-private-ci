//! Explicit research namespace, frozen feature and actual fixed-program entry.
//! Learning/adoption remain separate admitted operations.
#[cfg(unix)]
mod unix {
    use codex_hepta_agentd::{NewResearchLearningNamespaceV1,ResearchLearningNamespaceV1,ResearchLearningNamespacePinV1,ResearchLearningPathsV1,RegisteredSoftwareObserverV1};
    use codex_hepta_agentd::{FrozenFeatureDeviceV1,FrozenSoftwareFeatureProcessV1,FrozenSoftwareFeatureProcessConfigV1,ResearchFeatureCaptureModeV1,SoftwareInferenceRequestV1,capture_research_frozen_features_v1};
    use codex_hepta_agentd::{ResearchReadoutMemoryModeV1,ResearchFrozenProgramTaskV1,ResearchReadoutShadowPlanV1,execute_research_frozen_program_v1,execute_research_frozen_program_shadow_v1};
    use codex_hepta_agentd::{ResearchReadoutSourceSessionPlanV2,execute_research_frozen_program_session_shadow_v2};
    use codex_hepta_agentd::{ResearchFreshReadoutTaskV1,train_research_fresh_readout_v1,train_publish_research_fresh_readout_v1,recover_research_fresh_readout_v1};
    use codex_hepta_agentd::{ResearchToolStateTaskV1,initialize_research_tool_state_v1};
    use codex_hepta_agentd::{ResearchContinuedReadoutTaskV2,continue_publish_research_readout_v2};
    use codex_hepta_agentd::{ResearchToolStateBatchTaskV1,initialize_research_tool_state_batches_v1};
    use codex_hepta_agentd::{ResearchToolStateContinueTaskV1,continue_research_tool_state_v1};
    #[cfg(target_os="linux")]
    use codex_hepta_agentd::{ResearchLearnedDecisionPlanV1,execute_research_learned_program_v1};
    use codex_hepta_agentd::{ResearchRetainedToolTaskV1,execute_research_retained_tool_v1};
    use codex_hepta_contracts::{AuthorityClock,HostAuthorityClockPolicyV1};
    use codex_hepta_types::Digest32;
    use serde::Deserialize;
    use std::fs::{File,OpenOptions};
    use std::io::{Read,Write};
    use std::os::unix::fs::OpenOptionsExt;
    use std::path::{Path,PathBuf};
    use std::time::Duration;
    use std::collections::BTreeMap;
    type Result<T>=std::result::Result<T,Box<dyn std::error::Error+Send+Sync>>;

    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct ClockPolicy { maximum_anchor_age_ms:u64,maximum_wall_clock_skew_ms:u64 }
    impl ClockPolicy {
        fn native(self) -> HostAuthorityClockPolicyV1 {
            HostAuthorityClockPolicyV1 { maximum_anchor_age:Duration::from_millis(self.maximum_anchor_age_ms),maximum_wall_clock_skew:Duration::from_millis(self.maximum_wall_clock_skew_ms) }
        }
    }
    #[derive(Deserialize)]
    #[serde(rename_all="snake_case")]
    enum FeatureDevice { Cpu,Cuda }
    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct FeatureProcess {
        python:PathBuf,project_root:PathBuf,assets:PathBuf,assets_sha256:String,basis:PathBuf,basis_sha256:String,
        source_pins:BTreeMap<PathBuf,String>,device:FeatureDevice,maximum_elapsed_ms:u64,
    }
    impl FeatureProcess {
        fn native(self,mode:ResearchFeatureCaptureModeV1,attempt:&Path) -> Result<FrozenSoftwareFeatureProcessV1> {
            let config=FrozenSoftwareFeatureProcessConfigV1 {
                python:self.python,project_root:self.project_root,assets:self.assets,assets_digest:self.assets_sha256.parse()?,basis:self.basis,basis_digest:self.basis_sha256.parse()?,
                source_pins:self.source_pins.into_iter().map(|(path,sha)|Ok((path,sha.parse()?))).collect::<Result<BTreeMap<_,_>>>()?,
                device:match self.device { FeatureDevice::Cpu=>FrozenFeatureDeviceV1::Cpu,FeatureDevice::Cuda=>FrozenFeatureDeviceV1::Cuda },maximum_elapsed:Duration::from_millis(self.maximum_elapsed_ms),
            };
            match mode { ResearchFeatureCaptureModeV1::Execute=>FrozenSoftwareFeatureProcessV1::new(config),
                ResearchFeatureCaptureModeV1::Recover=>FrozenSoftwareFeatureProcessV1::open_original(config,attempt) }
        }
    }
    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct ProgramTask {
        python:PathBuf,project_root:PathBuf,workload:PathBuf,workload_sha256:String,directory:PathBuf,
        run_id:String,episode_id:String,objective_sha256:String,maximum_actor_elapsed_ms:u64,memory:ResearchReadoutMemoryModeV1,
    }
    impl ProgramTask {
        fn native(self) -> Result<ResearchFrozenProgramTaskV1> {
            Ok(ResearchFrozenProgramTaskV1 {python:self.python,project_root:self.project_root,workload:self.workload,workload_digest:self.workload_sha256.parse()?,
                directory:self.directory,run_id:self.run_id,episode_id:self.episode_id,objective:self.objective_sha256.parse()?,
                maximum_actor_elapsed:Duration::from_millis(self.maximum_actor_elapsed_ms),memory:self.memory})
        }
    }
    #[derive(Deserialize)]
    #[serde(tag="operation",rename_all="snake_case",deny_unknown_fields)]
    enum Request {
        Create { schema:String,data_directory:PathBuf,custody_directory:PathBuf,namespace:String,purpose_sha256:String,objective_sha256:String,
            authority_lifetime_ms:u64,clock_policy:ClockPolicy },
        CreateWithIndependentSelector { schema:String,data_directory:PathBuf,custody_directory:PathBuf,namespace:String,purpose_sha256:String,objective_sha256:String,
            authority_lifetime_ms:u64,clock_policy:ClockPolicy },
        Open { schema:String,data_directory:PathBuf,custody_directory:PathBuf,expected_pin:ResearchLearningNamespacePinV1,clock_policy:ClockPolicy },
        Features { schema:String,data_directory:PathBuf,custody_directory:PathBuf,expected_pin:ResearchLearningNamespacePinV1,clock_policy:ClockPolicy,
            mode:ResearchFeatureCaptureModeV1,process:FeatureProcess,request:SoftwareInferenceRequestV1,attempt:PathBuf },
        Program { schema:String,data_directory:PathBuf,custody_directory:PathBuf,expected_pin:ResearchLearningNamespacePinV1,clock_policy:ClockPolicy,
            process:FeatureProcess,task:ProgramTask },
        ProgramWithCurrentReadoutShadow { schema:String,data_directory:PathBuf,custody_directory:PathBuf,expected_pin:ResearchLearningNamespacePinV1,clock_policy:ClockPolicy,
            process:FeatureProcess,task:ProgramTask,shadow:ResearchReadoutShadowPlanV1 },
        ProgramWithSourceSessionReadoutShadow { schema:String,data_directory:PathBuf,custody_directory:PathBuf,expected_pin:ResearchLearningNamespacePinV1,clock_policy:ClockPolicy,
            process:FeatureProcess,task:ProgramTask,shadow:ResearchReadoutShadowPlanV1,source_session:ResearchReadoutSourceSessionPlanV2 },
        #[cfg(target_os="linux")]
        LearnedResearchProgram { schema:String,data_directory:PathBuf,custody_directory:PathBuf,expected_pin:ResearchLearningNamespacePinV1,clock_policy:ClockPolicy,
            process:FeatureProcess,task:ProgramTask,decision:ResearchLearnedDecisionPlanV1 },
        TrainFreshReadout { schema:String,data_directory:PathBuf,custody_directory:PathBuf,expected_pin:ResearchLearningNamespacePinV1,clock_policy:ClockPolicy,
            task:ResearchFreshReadoutTaskV1 },
        TrainPublishFreshReadout { schema:String,data_directory:PathBuf,custody_directory:PathBuf,expected_pin:ResearchLearningNamespacePinV1,clock_policy:ClockPolicy,
            task:ResearchFreshReadoutTaskV1 },
        ContinuePublishReadout { schema:String,data_directory:PathBuf,custody_directory:PathBuf,expected_pin:ResearchLearningNamespacePinV1,clock_policy:ClockPolicy,
            task:ResearchContinuedReadoutTaskV2 },
        RecoverFreshReadout { schema:String,directory:PathBuf,original_return_sha256:String },
        InitializeToolState { schema:String,data_directory:PathBuf,custody_directory:PathBuf,expected_pin:ResearchLearningNamespacePinV1,clock_policy:ClockPolicy,
            task:ResearchToolStateTaskV1 },
        InitializeToolStateBatches { schema:String,data_directory:PathBuf,custody_directory:PathBuf,expected_pin:ResearchLearningNamespacePinV1,clock_policy:ClockPolicy,
            task:ResearchToolStateBatchTaskV1 },
        ContinueToolState { schema:String,data_directory:PathBuf,custody_directory:PathBuf,expected_pin:ResearchLearningNamespacePinV1,clock_policy:ClockPolicy,
            task:ResearchToolStateContinueTaskV1 },
        RetainedToolHistory { schema:String,data_directory:PathBuf,custody_directory:PathBuf,expected_pin:ResearchLearningNamespacePinV1,clock_policy:ClockPolicy,
            task:ResearchRetainedToolTaskV1 },
    }
    pub(super) fn run() -> Result<()> {
        let args:Vec<_>=std::env::args_os().skip(1).collect();
        if args.len()!=3 { return Err("usage: hepta-learning-research ABS_REQUEST_JSON EXPECTED_REQUEST_SHA256 ABS_NEW_PUBLIC_RECEIPT_JSON".into()); }
        let request_path=PathBuf::from(&args[0]);
        let expected:Digest32=args[1].to_str().ok_or("request SHA must be UTF8")?.parse()?;
        let output=PathBuf::from(&args[2]);
        if !request_path.is_absolute() || !output.is_absolute() || output.parent().is_none() {
            return Err("explicit absolute request and new public receipt paths required".into());
        }
        match std::fs::symlink_metadata(&output) {
            Ok(_)=>return Err("public receipt already exists; reconcile the original command".into()),
            Err(error) if error.kind()==std::io::ErrorKind::NotFound=>{},
            Err(error)=>return Err(error.into()),
        }
        let file=OpenOptions::new().read(true).custom_flags(rustix::fs::OFlags::NOFOLLOW.bits() as i32).open(&request_path)?;
        if !file.metadata()?.is_file() || file.metadata()?.len()>64*1024 { return Err("bounded regular command request required".into()); }
        let mut bytes=Vec::new(); file.take(64*1024+1).read_to_end(&mut bytes)?;
        if bytes.len()>64*1024 || Digest32::of_bytes(&bytes)!=expected { return Err("complete command bytes differ from the host-selected request pin".into()); }
        let (operation,schema,value)=match decode_request(&bytes)? {
            Request::Create { schema,data_directory,custody_directory,namespace,purpose_sha256,objective_sha256,authority_lifetime_ms,clock_policy }=> {
                if schema!="hepta.research-learning-command.v1" { return Err("unknown research command schema".into()); }
                let value=ResearchLearningNamespaceV1::create(NewResearchLearningNamespaceV1 { paths:ResearchLearningPathsV1 { data_directory,custody_directory },namespace,
                    purpose_digest:purpose_sha256.parse()?,objective_digest:objective_sha256.parse()?,authority_lifetime_ms,clock_policy:clock_policy.native() })?;
                ("created",schema,value)
            }
            Request::CreateWithIndependentSelector {schema,data_directory,custody_directory,namespace,purpose_sha256,objective_sha256,authority_lifetime_ms,clock_policy}=> {
                if schema!="hepta.research-learning-selector-command.v2" { return Err("explicit four-role research creation schema required".into()); }
                let value=ResearchLearningNamespaceV1::create_with_independent_selector(NewResearchLearningNamespaceV1 {paths:ResearchLearningPathsV1 {data_directory,custody_directory},namespace,
                    purpose_digest:purpose_sha256.parse()?,objective_digest:objective_sha256.parse()?,authority_lifetime_ms,clock_policy:clock_policy.native()})?;
                value.selector(/*lifetime_ms*/30_000)?;
                ("created_with_independent_selector",schema,value)
            }
            Request::Open { schema,data_directory,custody_directory,expected_pin,clock_policy }=> {
                if schema!="hepta.research-learning-command.v1" { return Err("unknown research command schema".into()); }
                let value=ResearchLearningNamespaceV1::open(ResearchLearningPathsV1 { data_directory,custody_directory },expected_pin,clock_policy.native())?;
                ("opened",schema,value)
            }
            Request::Features { schema,data_directory,custody_directory,expected_pin,clock_policy,mode,process,request,attempt }=> {
                if schema!="hepta.research-frozen-feature-command.v1" { return Err("unknown frozen feature command schema".into()); }
                let namespace=ResearchLearningNamespaceV1::open(ResearchLearningPathsV1 { data_directory,custody_directory },expected_pin,clock_policy.native())?;
                let process=process.native(mode,&attempt)?;
                let captured=capture_research_frozen_features_v1(&namespace,&process,request,&attempt,mode)?;
                let receipt=serde_json::to_vec(&serde_json::json!({"schema":"hepta.research-frozen-feature-command-receipt.v1",
                    "request_sha256":expected.to_string(),"capture":captured.receipt()}))?;
                persist(&output,&receipt)?;
                captured.current_postcheck().map_err(|error|format!("original feature result retained; current postcheck refused: {error}"))?;
                return Ok(());
            }
            Request::Program {schema,data_directory,custody_directory,expected_pin,clock_policy,process,task}=> {
                if schema!="hepta.research-frozen-program-command.v1" { return Err("unknown actual frozen-feature program command schema".into()); }
                let namespace=std::sync::Arc::new(ResearchLearningNamespaceV1::open(ResearchLearningPathsV1 {data_directory,custody_directory},expected_pin,clock_policy.native())?);
                let process=process.native(ResearchFeatureCaptureModeV1::Execute,&task.directory.join("feature-attempt"))?;
                let runtime=tokio::runtime::Builder::new_current_thread().enable_all().build()?;
                let result=runtime.block_on(execute_research_frozen_program_v1(namespace,&process,task.native()?))?;
                persist(&output,&serde_json::to_vec(&serde_json::json!({"schema":"hepta.research-frozen-program-command-receipt.v1",
                    "request_sha256":expected.to_string(),"program":result.receipt()}))?)?;
                result.completion().map_err(|error|format!("actual task originals retained; completion refused: {error}"))?;
                return Ok(());
            }
            Request::TrainFreshReadout {schema,data_directory,custody_directory,expected_pin,clock_policy,task}=> {
                if schema!="hepta.research-fresh-readout-command.v1" {return Err("unknown fresh readout command schema".into());}
                let namespace=ResearchLearningNamespaceV1::open(ResearchLearningPathsV1 {data_directory,custody_directory},expected_pin,clock_policy.native())?;
                let runtime=tokio::runtime::Builder::new_current_thread().enable_all().build()?;
                let captured=runtime.block_on(train_research_fresh_readout_v1(&namespace,task))?;
                persist(&output,&serde_json::to_vec(&serde_json::json!({"schema":"hepta.research-fresh-readout-command-receipt.v1",
                    "request_sha256":expected.to_string(),"fit":captured.receipt()}))?)?;
                captured.completion().map_err(|error|format!("original fit returned; checked completion refused: {error}"))?;
                return Ok(());
            }
            Request::ContinuePublishReadout {schema,data_directory,custody_directory,expected_pin,clock_policy,task}=> {
                if schema!="hepta.research-continued-readout-command.v2" {return Err("explicit complete-parent continuation schema required".into());}
                let namespace=ResearchLearningNamespaceV1::open(ResearchLearningPathsV1 {data_directory,custody_directory},expected_pin,clock_policy.native())?;
                let runtime=tokio::runtime::Builder::new_current_thread().enable_all().build()?;
                let captured=runtime.block_on(continue_publish_research_readout_v2(&namespace,task))?;
                persist(&output,&serde_json::to_vec(&serde_json::json!({"schema":"hepta.research-continued-readout-command-receipt.v2",
                    "request_sha256":expected.to_string(),"continuation":captured.receipt()}))?)?;
                captured.completion().map_err(|error|format!("actual continuation originals retained; completion refused: {error}"))?;
                return Ok(());
            }
            Request::ProgramWithCurrentReadoutShadow {schema,data_directory,custody_directory,expected_pin,clock_policy,process,task,shadow}=> {
                if schema!="hepta.research-frozen-program-command.v1" {return Err("unknown current-readout software shadow command schema".into());}
                let namespace=std::sync::Arc::new(ResearchLearningNamespaceV1::open(ResearchLearningPathsV1 {data_directory,custody_directory},expected_pin,clock_policy.native())?);
                let process=process.native(ResearchFeatureCaptureModeV1::Execute,&task.directory.join("feature-attempt"))?;
                let runtime=tokio::runtime::Builder::new_current_thread().enable_all().build()?;
                let result=runtime.block_on(execute_research_frozen_program_shadow_v1(namespace,&process,task.native()?,shadow))?;
                persist(&output,&serde_json::to_vec(&serde_json::json!({"schema":"hepta.research-frozen-program-command-receipt.v1",
                    "request_sha256":expected.to_string(),"program":result.receipt()}))?)?;
                result.completion().map_err(|error|format!("original next-task shadow/program retained; completion refused: {error}"))?;
                return Ok(());
            }
            Request::ProgramWithSourceSessionReadoutShadow {schema,data_directory,custody_directory,expected_pin,clock_policy,process,task,shadow,source_session}=> {
                if schema!="hepta.research-frozen-program-source-session-command.v2" {return Err("unknown fresh source-session software command schema".into());}
                let namespace=std::sync::Arc::new(ResearchLearningNamespaceV1::open(ResearchLearningPathsV1 {data_directory,custody_directory},expected_pin,clock_policy.native())?);
                let process=process.native(ResearchFeatureCaptureModeV1::Execute,&task.directory.join("feature-attempt"))?;
                let runtime=tokio::runtime::Builder::new_current_thread().enable_all().build()?;
                let result=runtime.block_on(execute_research_frozen_program_session_shadow_v2(namespace,&process,task.native()?,shadow,source_session))?;
                persist(&output,&serde_json::to_vec(&serde_json::json!({"schema":"hepta.research-frozen-program-source-session-command-receipt.v2",
                    "request_sha256":expected.to_string(),"program":result.receipt()}))?)?;
                result.completion().map_err(|error|format!("original source-session/program retained; completion refused: {error}"))?;
                return Ok(());
            }
            Request::InitializeToolState {schema,data_directory,custody_directory,expected_pin,clock_policy,task}=> {
                if schema!="hepta.research-tool-state-initialize-command.v1" {return Err("unknown Tool state initialization command schema".into());}
                let namespace=ResearchLearningNamespaceV1::open(ResearchLearningPathsV1 {data_directory,custody_directory},expected_pin,clock_policy.native())?;
                let runtime=tokio::runtime::Builder::new_current_thread().enable_all().build()?;
                let captured=runtime.block_on(initialize_research_tool_state_v1(&namespace,task))?;
                persist(&output,&serde_json::to_vec(&serde_json::json!({"schema":"hepta.research-tool-state-initialize-command-receipt.v1",
                    "request_sha256":expected.to_string(),"original":captured.receipt()}))?)?;
                captured.completion().map_err(|error|format!("original Tool initialization retained; checked completion refused: {error}"))?;
                return Ok(());
            }
            Request::InitializeToolStateBatches {schema,data_directory,custody_directory,expected_pin,clock_policy,task}=> {
                if schema!="hepta.research-tool-state-batch-initialize-command.v1" {return Err("unknown explicit Tool batch initialization command schema".into());}
                let namespace=ResearchLearningNamespaceV1::open(ResearchLearningPathsV1 {data_directory,custody_directory},expected_pin,clock_policy.native())?;
                let runtime=tokio::runtime::Builder::new_current_thread().enable_all().build()?;
                let captured=runtime.block_on(initialize_research_tool_state_batches_v1(&namespace,task))?;
                persist(&output,&serde_json::to_vec(&serde_json::json!({"schema":"hepta.research-tool-state-batch-initialize-command-receipt.v1",
                    "request_sha256":expected.to_string(),"original":captured.receipt()}))?)?;
                captured.completion().map_err(|error|format!("original Tool batch initialization retained; checked completion refused: {error}"))?;
                return Ok(());
            }
            #[cfg(target_os="linux")]
            Request::LearnedResearchProgram {schema,data_directory,custody_directory,expected_pin,clock_policy,process,task,decision}=> {
                if schema!="hepta.learned-research-program-command.v1" {return Err("explicit bounded uncalibrated learned-program schema required".into());}
                let namespace=std::sync::Arc::new(ResearchLearningNamespaceV1::open(ResearchLearningPathsV1 {data_directory,custody_directory},expected_pin,clock_policy.native())?);
                let process=process.native(ResearchFeatureCaptureModeV1::Execute,&task.directory.join("feature-attempt"))?;
                let runtime=tokio::runtime::Builder::new_current_thread().enable_all().build()?;
                let captured=runtime.block_on(execute_research_learned_program_v1(namespace,&process,task.native()?,decision))?;
                persist(&output,&serde_json::to_vec(&serde_json::json!({"schema":"hepta.learned-research-program-command-receipt.v1",
                    "request_sha256":expected.to_string(),"program":captured.receipt()}))?)?;
                captured.completion().map_err(|error|format!("original learned program retained; completion refused: {error}"))?;return Ok(());
            }
            Request::RetainedToolHistory {schema,data_directory,custody_directory,expected_pin,clock_policy,task}=> {
                if schema!="hepta.research-tool-retention-command.v1" {return Err("explicit Tool retention/read command schema required".into());}
                let namespace=ResearchLearningNamespaceV1::open(ResearchLearningPathsV1 {data_directory,custody_directory},expected_pin,clock_policy.native())?;
                let runtime=tokio::runtime::Builder::new_current_thread().enable_all().build()?;
                let captured=runtime.block_on(execute_research_retained_tool_v1(&namespace,task))?;
                persist(&output,&serde_json::to_vec(&serde_json::json!({"schema":"hepta.research-tool-retention-command-receipt.v1",
                    "request_sha256":expected.to_string(),"original":captured.receipt()}))?)?;
                captured.completion().map_err(|error|format!("original retention/read kept; completion refused: {error}"))?;return Ok(());
            }
            Request::RecoverFreshReadout {schema,directory,original_return_sha256}=> {
                if schema!="hepta.research-fresh-readout-command.v1" {return Err("unknown fresh readout recovery schema".into());}
                let captured=recover_research_fresh_readout_v1(&directory,original_return_sha256.parse()?)?;
                persist(&output,&serde_json::to_vec(&serde_json::json!({"schema":"hepta.research-fresh-readout-recovery-receipt.v1",
                    "request_sha256":expected.to_string(),"original":captured}))?)?;
                return Ok(());
            }
            Request::TrainPublishFreshReadout {schema,data_directory,custody_directory,expected_pin,clock_policy,task}=> {
                if schema!="hepta.research-fresh-readout-command.v1" {return Err("unknown fresh readout publication command schema".into());}
                let namespace=ResearchLearningNamespaceV1::open(ResearchLearningPathsV1 {data_directory,custody_directory},expected_pin,clock_policy.native())?;
                let runtime=tokio::runtime::Builder::new_current_thread().enable_all().build()?;
                let captured=runtime.block_on(train_publish_research_fresh_readout_v1(&namespace,task))?;
                persist(&output,&serde_json::to_vec(&serde_json::json!({"schema":"hepta.research-fresh-readout-command-receipt.v1",
                    "request_sha256":expected.to_string(),"fit":captured.receipt()}))?)?;
                captured.completion().map_err(|error|format!("original fit/publication returned; checked completion refused: {error}"))?;
                return Ok(());
            }
            Request::ContinueToolState {schema,data_directory,custody_directory,expected_pin,clock_policy,task}=> {
                if schema!="hepta.research-tool-state-continue-command.v1" {return Err("unknown Tool state continuation command schema".into());}
                let namespace=ResearchLearningNamespaceV1::open(ResearchLearningPathsV1 {data_directory,custody_directory},expected_pin,clock_policy.native())?;
                let runtime=tokio::runtime::Builder::new_current_thread().enable_all().build()?;
                let captured=runtime.block_on(continue_research_tool_state_v1(&namespace,task))?;
                persist(&output,&serde_json::to_vec(&serde_json::json!({"schema":"hepta.research-tool-state-continue-command-receipt.v1",
                    "request_sha256":expected.to_string(),"original":captured.receipt()}))?)?;
                captured.completion().map_err(|error|format!("original Tool continuation retained; checked completion refused: {error}"))?;
                return Ok(());
            }
        };
        let observer=value.observer(60_000)?.principal();
        let receipt=serde_json::to_vec(&serde_json::json!({"schema":"hepta.research-learning-command-receipt.v1","operation":operation,
            "request_schema":schema,"request_sha256":expected.to_string(),"request_bytes":bytes.len(),"external_pin":value.pin(),
            "actual_learning_trust_sha256":value.learning()?.trust_digest()?.to_string(),"protected_now_unix_ms":value.clock().now_unix_ms()?,
            "actual_observer_principal":observer.principal_id.as_str(),"actual_observer_scope_sha256":observer.scope_digest.to_string(),
            "task_executions":0,"model_updates":0,"independent_science_n":0,"adoption_status":"NO_ADOPTION"}))?;
        persist(&output,&receipt)
    }
    // serde_json/arbitrary_precision represents a decimal through a private
    // map when Serde buffers an internally tagged enum. Decode numeric
    // numeric commands directly from the original JSON into a plain struct.
    // Keep duplicate/unknown-field rejection and the pinned original bytes;
    // a Value round trip could silently collapse duplicate request fields.
    fn decode_request(bytes:&[u8]) -> serde_json::Result<Request> {
        #[derive(Deserialize)]
        struct Operation { operation:String }
        #[derive(Deserialize)]
        #[serde(deny_unknown_fields)]
        struct Training {
            operation:String,schema:String,data_directory:PathBuf,custody_directory:PathBuf,
            expected_pin:ResearchLearningNamespacePinV1,clock_policy:ClockPolicy,
            task:ResearchFreshReadoutTaskV1,
        }
        #[derive(Deserialize)]
        #[serde(deny_unknown_fields)]
        struct Continued {
            operation:String,schema:String,data_directory:PathBuf,custody_directory:PathBuf,
            expected_pin:ResearchLearningNamespacePinV1,clock_policy:ClockPolicy,task:ResearchContinuedReadoutTaskV2,
        }
        let operation=serde_json::from_slice::<Operation>(bytes)?.operation;
        if operation=="continue_publish_readout" {
            let Continued {operation:decoded,schema,data_directory,custody_directory,expected_pin,clock_policy,task}
                =serde_json::from_slice::<Continued>(bytes)?;
            debug_assert_eq!(operation,decoded);
            return Ok(Request::ContinuePublishReadout {schema,data_directory,custody_directory,expected_pin,clock_policy,task});
        }
        if operation!="train_fresh_readout" && operation!="train_publish_fresh_readout" {
            return serde_json::from_slice(bytes);
        }
        let Training {operation,schema,data_directory,custody_directory,expected_pin,clock_policy,task}
            =serde_json::from_slice::<Training>(bytes)?;
        Ok(if operation=="train_fresh_readout" {
            Request::TrainFreshReadout {schema,data_directory,custody_directory,expected_pin,clock_policy,task}
        } else {
            Request::TrainPublishFreshReadout {schema,data_directory,custody_directory,expected_pin,clock_policy,task}
        })
    }

    #[cfg(test)]
    mod decoding_tests {
        use super::*;
        use pretty_assertions::assert_eq;
        use serde_json::json;

        fn original(operation:&str) -> Vec<u8> {
            serde_json::to_vec(&json!({"operation":operation,"schema":"hepta.research-fresh-readout-command.v1",
                "data_directory":"/synthetic/no-io/data","custody_directory":"/synthetic/no-io/custody",
                "expected_pin":{"schema":"hepta.research-learning-external-pin.v1","namespace":"research:no-io-decoder",
                    "root_public_key":vec![0_u8;32],"identity_sha256":"1".repeat(64),"ledger_binding_sha256":"2".repeat(64),
                    "root_digest":"3".repeat(64),"distribution_digest":"4".repeat(64),"generation":1},
                "clock_policy":{"maximum_anchor_age_ms":900000,"maximum_wall_clock_skew_ms":5000},
                "task":{"directory":"/synthetic/no-io/fit","authored_root":"/synthetic/no-io/root",
                    "authored_root_sha256":"5".repeat(64),"objective_sha256":"6".repeat(64),"snapshot_id":"no-io-dataset",
                    "attempt_id":"no-io-attempt","model_lease_id":"no-io-lease","original_receptions":[],"steps":4,
                    "requested_learning_rate":0.25,"l2":0.01,"maximum_numerical_elapsed_micros":5000000,
                    "model_lease_lifetime_ms":60000,"maximum_source_bytes":1048576,"maximum_source_elapsed_micros":30000000}})).unwrap()
        }

        #[test]
        fn original_training_decimal_commands_decode_without_tagged_float_buffering() -> Result<()> {
            for operation in ["train_fresh_readout","train_publish_fresh_readout"] {
                let bytes=original(operation);
                for raw in [bytes.clone(),String::from_utf8(bytes)?.replace("0.25","2.5e-1").replace("0.01","1e-2").into_bytes()] {
                    let task=match decode_request(&raw)? {
                        Request::TrainFreshReadout {task,..} if operation=="train_fresh_readout"=>task,
                        Request::TrainPublishFreshReadout {task,..} if operation=="train_publish_fresh_readout"=>task,
                        _=>return Err("decoded the wrong original command".into()),
                    };
                    assert_eq!(task.requested_learning_rate.to_bits(),0.25_f64.to_bits());
                    assert_eq!(task.l2.to_bits(),0.01_f64.to_bits());
                    assert_eq!(task.steps,4);
                }
            }
            Ok(())
        }

        #[test]
        fn numeric_command_decoder_retains_duplicate_unknown_and_type_refusals() -> Result<()> {
            let original=String::from_utf8(original("train_publish_fresh_readout"))?;
            let bad=[
                original.replacen("{","{\"unexpected\":true,",1),
                original.replacen("{","{\"operation\":\"train_publish_fresh_readout\",",1),
                original.replace("\"l2\":0.01","\"l2\":0.01,\"l2\":0.02"),
                original.replace("\"l2\":0.01","\"l2\":\"0.01\""),
                original.replace("\"l2\":0.01","\"l2\":{\"$serde_json::private::Number\":\"0.01\"}"),
                original.replace("\"l2\":0.01","\"l2\":1e999"),
                original.replace("\"steps\":4","\"steps\":4,\"caller_override\":true"),
            ];
            for bytes in bad {assert!(decode_request(bytes.as_bytes()).is_err());}
            Ok(())
        }

        #[test]
        fn retained_tool_commands_keep_distinct_actions_and_refuse_caller_authority_fields() -> Result<()> {
            let mut value:serde_json::Value=serde_json::from_slice(&original("train_fresh_readout"))?;
            value["operation"]=json!("retained_tool_history");value["schema"]=json!("hepta.research-tool-retention-command.v1");
            let actions=[json!({"action":"retain","retention_key":"frozen-originals","sources":[{"policy_id":"7".repeat(64),"revision":1}],
                    "retain_until_unix_seconds":1796759999_i64}),
                json!({"action":"read","retention_key":"frozen-originals","request_key":"new-short-read","lifetime_ms":20000})];
            for action in actions {
                value["task"]=json!({"operation_id":"explicit-retention-command","host_config":{"path":"/synthetic/no-io/host.json","sha256":"8".repeat(64)},"request":action});
                let raw=serde_json::to_vec(&value)?;
                assert!(matches!(decode_request(&raw)?,Request::RetainedToolHistory {..}));
                let text=String::from_utf8(raw)?;
                for bad in [text.replacen("\"action\":","\"caller_current\":true,\"action\":",1),
                    text.replacen("\"retention_key\":","\"retention_key\":\"duplicate\",\"retention_key\":",1)] {
                    assert!(decode_request(bad.as_bytes()).is_err());
                }
            }Ok(())
        }
    }

    #[cfg(test)]
    #[path="hepta_learning_research_continued_tests.rs"]
    mod continued_decoding_tests;
    #[cfg(all(test,target_os="linux"))]
    #[path="hepta_learning_research_learned_tests.rs"]
    mod learned_decoding_tests;

    fn persist(output:&Path,receipt:&[u8]) -> Result<()> {
        let mut file=OpenOptions::new().write(true).create_new(true).mode(0o600).custom_flags(rustix::fs::OFlags::NOFOLLOW.bits() as i32).open(output)?;
        file.write_all(receipt)?; file.sync_all()?; File::open(output.parent().ok_or("receipt parent absent")?)?.sync_all()?;
        println!("{}",std::str::from_utf8(receipt)?);
        Ok(())
    }
}

#[cfg(unix)]
fn main() -> anyhow::Result<()> { unix::run().map_err(|error|anyhow::anyhow!("{error}")) }
#[cfg(not(unix))]
fn main() -> anyhow::Result<()> { anyhow::bail!("this research custody profile requires a Unix host") }
