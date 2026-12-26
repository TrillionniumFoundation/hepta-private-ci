#![cfg(unix)]
//! Separate native processes: live origin issuance, real old expiry and cold
//! ParentUse recovery. Synthetic source choices; no fresh fit after expiry here.
use pretty_assertions::assert_eq;
use codex_hepta_agentd::AgentdClient;
use codex_hepta_agentd::descriptive_calibrated_request_bytes_v1;
use codex_hepta_agentd::test_support::CognitiveTestHost;
use codex_hepta_contracts::AgentId;
use codex_hepta_types::Digest32;
use core_test_support::responses;
use serde_json::Value;
use serde_json::json;
use std::fs;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::time::Duration;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;
use tokio::process::Command;
use tokio::time::timeout;

#[path = "support/operator_artifact_cli_fixture.rs"]
mod cli_fixture;
#[path = "support/operator_parent_use_cli_fixture.rs"]
mod derived;
#[path = "support/operator_training_fixture.rs"]
mod fixture;
#[path = "../src/operator_action_sample.rs"]
mod operator_action_sample;
#[path = "../src/operator_artifact_owner.rs"]
mod operator_artifact_owner;
#[path = "../src/operator_artifact_record.rs"]
mod operator_artifact_record;
#[path = "../src/operator_private_storage.rs"]
mod operator_private_storage;
#[path = "../src/operator_runtime_config.rs"]
mod operator_runtime_config;
#[path = "../src/operator_runtime_owners.rs"]
mod operator_runtime_owners;
use cli_fixture::binary;
use cli_fixture::configuration;
use cli_fixture::invoke;
use operator_action_sample::OperatorResult;
use operator_artifact_owner::OperatorArtifactOwnerV1;
use operator_private_storage::PrivateOperatorDirectoryV1;
use operator_runtime_config::OperatorConfigV1;
use operator_runtime_owners::reopen_operator_clock;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn expired_replay_restores_actual_parent_in_new_process_without_resigning()
-> OperatorResult<()> {
    let temporary = fixture::private_tempdir()?;
    fs::set_permissions(temporary.path(), fs::Permissions::from_mode(0o700))?;
    let runtime = temporary.path().canonicalize()?;
    let root = if let Some(path) = std::env::var_os("HEPTA_OPERATOR_PARENT_USE_TEST_ROOT") {
        let path = PathBuf::from(path);
        fixture::private_directory(&path)?;
        path.canonicalize()?
    } else {
        runtime.clone()
    };
    let utilities = [-7, -3, 3, 7, -5, 5];
    fixture::persist(
        &root.join("frozen-native-inputs.json"),
        &serde_json::to_vec(&json!({
            "utilities":utilities,"last_is_retention":true,"synthetic_authored_choices":true,
            "source_lifetime_seconds":30,"fresh_fit_after_expiry":false
        }))?,
    )?;
    let provider = responses::start_mock_server().await;
    let calls = responses::mount_sse_sequence(
        &provider,
        utilities
            .iter()
            .enumerate()
            .map(|(index, value)| {
                fixture::response(
                    index,
                    if *value < 0 {
                        "{\"action_id\":\"route:b\"}"
                    } else {
                        "{\"action_id\":\"route:a\"}"
                    },
                )
            })
            .collect(),
    )
    .await;
    let host = CognitiveTestHost::start(
        runtime.join("h"),
        AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2f45")?,
        fixture::MODEL,
        &format!("{}/v1", provider.uri()),
        &binary("codex")?,
    )
    .await?;
    let result: OperatorResult<()> = async {
        let executable=binary("hepta-operator-self-imitation")?;
        let health=AgentdClient::new(host.control_socket().into(),host.agent_id().clone(),1)?.health().await?;
        let mut config=configuration(&host,&health,&root,"parent-use-cold",&utilities)?;
        config["source_lifetime_seconds"]=json!(30);
        // Initial grant windows can only be shortened, never widened past 300 s.
        let mut invalid=config.clone();invalid["source_lifetime_seconds"]=json!(301);
        derived::call(&executable,&root,"--validate-config","invalid-source-window",&invalid,false).await?;
        assert_eq!(calls.requests().len(),0);
        let bytes=serde_json::to_vec(&config)?;
        let path=root.join("original-config.json");fixture::persist(&path,&bytes)?;
        let trained=invoke(&executable,"--config",&path).await?;
        fixture::persist(&root.join("original-training.stdout"),&trained.stdout)?;
        fixture::persist(&root.join("original-training.stderr"),&trained.stderr)?;
        assert!(trained.status.success());assert_eq!(calls.requests().len(),6);
        let data=PathBuf::from(config["run_root"].as_str().ok_or("data")?);
        let custody=PathBuf::from(config["custody_root"].as_str().ok_or("custody")?);
        let candidate=fs::read(data.join("candidate-artifact.json"))?;
        let journal=fs::read(data.join("training.journal"))?;
        let witness=fs::read(custody.join("training.witness"))?;
        let source_before_issuance=fs::read(data.join("registry-state/authority-leases.json"))?;
        let publication=derived::publication(&config,&bytes,&candidate,&root,&executable)?;
        let published=derived::call(&executable,&root,"--publish-completed-artifact","publication",&publication,true).await?;
        assert_eq!(published["actual_publications"],2);
        let parent=derived::parent(&publication,&published,&root,"issue");
        let issue=json!({"schema":"hepta.operator.issue-derived-parent-use.v1","parent":parent,
            "lease_id":"operator-parent-use-cold","lease_revision":1,"valid_for_ms":120_000});
        let issued=derived::call(&executable,&root,"--issue-derived-parent-use","issue",&issue,true).await?;
        assert_eq!(issued["original_grants_renewed"],false);
        let source_after_issuance=fs::read(data.join("registry-state/authority-leases.json"))?;
        assert_ne!(source_before_issuance,source_after_issuance,"actual separately issued source purpose");
        let origin=fs::read(data.join("derived-parent-origin.json"))?;
        let source_boundary:Value=serde_json::from_slice(&fs::read(root.join("out-issue/live-origin-boundary.json"))?)?;
        let expires=source_boundary["source_expiries_unix_seconds"].as_array().ok_or("expiries")?
            .iter().map(|v|v.as_u64().ok_or("expiry")).collect::<Result<Vec<_>,_>>()?
            .into_iter().max().ok_or("no sources")?;
        let now=SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis() as u64;
        if now<expires*1000 { tokio::time::sleep(Duration::from_millis(expires*1000-now+30)).await; }
        let observed=SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis() as u64;
        assert!(observed>=expires*1000);
        fixture::persist(&root.join("actual-source-expiry.json"),
            &serde_json::to_vec(&json!({"source_expires_at_ms":expires*1000,"observed_at_ms":observed,
                "source_and_memory_window_expired":true,"source_lifetime_seconds":30}))?)?;
        let expired=derived::parent(&publication,&published,&root,"expired-replay");
        let refusal=derived::call(&executable,&root,"--read-current-parent","expired-replay",&expired,false).await?;
        assert_eq!(refusal["error"],"cognitive scope denied: shared use unavailable");
        let read=json!({"schema":"hepta.operator.read-derived-parent.v1",
            "parent":derived::parent(&publication,&published,&root,"cold-first"),
            "lease_id":issue["lease_id"],"lease_revision":1,"expected_origin_sha256":issued["origin_sha256"]});
        for name in ["cold-first","cold-second"] {
            let result=derived::read(&executable,&root,&read,name,true).await?;
            assert_eq!(result["observed_parent"]["parent_sha256"],Digest32::of_bytes(&candidate).to_string());
            assert_eq!(result["observed_parent"]["generation"],2);
            assert_eq!(result["publication_requests_during_read"],0);
            assert_eq!(result["old_shared_experience_use_reconstructed"],false);
        }
        for (name,field) in [("wrong-work","successor_work_sha256"),("wrong-current","required_current_head")] {
            let mut wrong=derived::read_request(&read,&root,name);wrong["parent"][field]=json!(Digest32::of_bytes(name.as_bytes()).to_string());
            derived::call(&executable,&root,"--read-derived-parent",name,&wrong,false).await?;
            assert!(!root.join(format!("out-{name}/derived-parent-admission.json")).exists());
        }
        let mut missing=derived::read_request(&read,&root,"missing-lease");missing["lease_id"]=json!("absent-original-source-parentuse");
        derived::call(&executable,&root,"--read-derived-parent","missing-lease",&missing,false).await?;
        assert!(!root.join("out-missing-lease/derived-parent-admission.json").exists());
        let mut forged:Value=serde_json::from_slice(&origin)?;
        let first=forged["publication"]["artifact_digest"][0].as_u64().ok_or("origin digest")?;
        forged["publication"]["artifact_digest"][0]=json!(first^1);
        let forged_bytes=serde_json::to_vec(&forged)?;fs::write(data.join("derived-parent-origin.json"),&forged_bytes)?;
        let mut forged_read=derived::read_request(&read,&root,"forged-origin");
        forged_read["expected_origin_sha256"]=json!(Digest32::of_bytes(&forged_bytes).to_string());
        let refused=derived::call(&executable,&root,"--read-derived-parent","forged-origin",&forged_read,false).await;
        fs::write(data.join("derived-parent-origin.json"),&origin)?;refused?;
        assert!(!root.join("out-forged-origin/derived-parent-admission.json").exists());
        for (name,path) in [
            ("missing-memory-floor",custody.join("memory-cut/authority-frontier.v1")),
            ("missing-artifact-floor",custody.join("artifact-custody/current-floor/authority-frontier.v1")),
            ("missing-origin",data.join("derived-parent-origin.json")),
        ] {
            let withheld=root.join(format!("withheld-{name}"));fs::rename(&path,&withheld)?;
            let result=derived::read(&executable,&root,&read,name,false).await;
            let recreated=path.exists();fs::rename(&withheld,&path)?;result?;assert!(!recreated);
        }
        let key=custody.join("artifact-custody/writer-key.bytes");
        let withheld=root.join("withheld-writer-key");fs::rename(&key,&withheld)?;
        let result=derived::read(&executable,&root,&read,"cold-without-key",true).await;
        let recreated=key.exists();fs::rename(&withheld,&key)?;result?;assert!(!recreated);
        let acknowledgements=fs::read_dir(data.join("artifact-store/transactions"))?.collect::<Result<Vec<_>,_>>()?.into_iter()
            .filter(|e|e.file_name().to_string_lossy().ends_with("-4.checkpoint"))
            .filter_map(|e|fs::read_to_string(e.path()).ok().filter(|s|s.contains("operator-original-trained-publication")).map(|_|e.path()))
            .collect::<Vec<_>>();
        assert_eq!(acknowledgements.len(),1);
        let ack=&acknowledgements[0];let withheld=root.join("withheld-original-ack");fs::rename(ack,&withheld)?;
        let refused=derived::read(&executable,&root,&read,"missing-ack",false).await;
        let recreated=ack.exists();fs::rename(&withheld,ack)?;refused?;assert!(!recreated);
        derived::read(&executable,&root,&read,"cold-after-refusals",true).await?;
        assert_eq!(fs::read(data.join("training.journal"))?,journal);
        assert_eq!(fs::read(custody.join("training.witness"))?,witness);
        assert_eq!(fs::read(data.join("registry-state/authority-leases.json"))?,source_after_issuance);
        // Independent lineage remains otherwise usable; withdrawal alone blocks cold read.
        {
            let decoded:OperatorConfigV1=serde_json::from_value(config.clone())?;
            let original_data=PrivateOperatorDirectoryV1::open_existing(&data)?;
            let original_custody=PrivateOperatorDirectoryV1::open_existing(&custody)?;
            let clock=reopen_operator_clock(&decoded,&original_custody)?;
            let mut owner=OperatorArtifactOwnerV1::reopen(
                &original_data,&original_custody,Digest32::of_bytes(&bytes),clock.now_unix_ms()?/1000)?;
            owner.withdraw_dataset(Digest32::of_bytes(&bytes),clock.now_unix_ms()?/1000)?;
        }
        let refused=derived::read(&executable,&root,&read,"ancestor-withdrawn",false).await?;
        assert_eq!(refused["error"],"Artifact manifest: WithdrawnDataset");
        assert_eq!(calls.requests().len(),6);
        fixture::persist(&root.join("summary.json"),&serde_json::to_vec(&json!({
            "status":"passed","synthetic_native_observations":6,"authorized_fits":1,"actual_artifact_publications":2,
            "original_source_and_memory_expired":true,"actual_new_parent_use_issued":true,
            "full_process_cold_parent_successes_after_expiry":4,"old_published_value_retained_by_test_or_cold_process":false,
            "cold_without_issuer_key":true,"cold_republication":false,"source_or_model_grants_renewed":false,
            "old_shared_experience_use_reconstructed":false,"new_initial_source_window_explicitly_shortened":true,
            "actual_ancestor_withdrawal_independent_clean_lineage":true,
            "fresh_model_update_after_expiry":false,"artifact_writer_or_manifest_renewal":false,
            "memory_recovery_owner_renewal":false,"new_fit_after_expiry":false,"same_authenticated_agent":true,
            "candidate_adopted":false,"evaluation":false,"independent_usefulness":false,"pouw":false
        }))?)?;
        Ok(())
    }.await;
    host.shutdown().await;
    result
}
