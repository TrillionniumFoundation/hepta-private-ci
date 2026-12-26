#![cfg(unix)]
//! Actual native producer, publication CLI, and independent cold parent processes.
//! Six synthetic provider observations, one fit; no adoption or independent utility.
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
use tokio::process::Command;
use tokio::time::timeout;
#[path = "support/operator_artifact_cli_fixture.rs"]
mod cli_fixture;
#[path = "support/operator_training_fixture.rs"]
mod fixture;
#[path = "../src/operator_action_sample.rs"]
mod operator_action_sample;
#[path = "../src/operator_artifact_owner.rs"]
mod operator_artifact_owner;
#[path = "../src/operator_artifact_record.rs"]
mod operator_artifact_record;
#[path = "../src/operator_original_training.rs"]
mod operator_original_training;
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
use operator_original_training::OriginalOperatorTrainingV1;
use operator_private_storage::PrivateOperatorDirectoryV1;
use operator_runtime_config::OperatorConfigV1;
use operator_runtime_owners::reopen_operator_clock;

async fn call(
    executable: &Path,
    root: &Path,
    flag: &str,
    name: &str,
    request: &Value,
    expected: bool,
) -> OperatorResult<Value> {
    let path = root.join(format!("request-{name}.json"));
    fixture::persist(&path, &serde_json::to_vec(request)?)?;
    let output = invoke(executable, flag, &path).await?;
    fixture::persist(&root.join(format!("{name}.stdout")), &output.stdout)?;
    fixture::persist(&root.join(format!("{name}.stderr")), &output.stderr)?;
    assert_eq!(output.status.success(), expected, "CLI case {name}");
    if expected {
        return Ok(serde_json::from_slice(&output.stdout)?);
    }
    let result =
        Path::new(request["output_root"].as_str().ok_or("output root")?).join("result.json");
    if result.exists() {
        Ok(serde_json::from_slice::<Value>(&fs::read(result)?)?["result"].clone())
    } else {
        Ok(json!({"status":"refused before output creation"}))
    }
}
fn parent_command(base: &Value, published: &Value, root: &Path, name: &str) -> Value {
    json!({"schema":"hepta.operator.read-current-parent.v1",
        "original_run_root":base["original_run_root"],"output_root":root.join(format!("parent-{name}")),
        "expected_original_config_sha256":base["expected_original_config_sha256"],
        "expected_candidate_sha256":base["expected_candidate_sha256"],
        "expected_publication_record_sha256":published["publication_record_sha256"],
        "required_current_head":published["required_current_head"],
        "selected_artifact_id":published["selected_artifact_id"],"selected_cell_id":published["selected_cell_id"],
        "selected_generation":published["selected_generation"],
        "successor_work_sha256":Digest32::of_bytes(b"frozen-artifact-cold-parent-regression-work-v1").to_string()})
}
async fn read_parent(
    executable: &Path,
    root: &Path,
    base: &Value,
    published: &Value,
    name: &str,
    expected: bool,
) -> OperatorResult<Value> {
    let request = parent_command(base, published, root, name);
    call(
        executable,
        root,
        "--read-current-parent",
        name,
        &request,
        expected,
    )
    .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn native_publication_survives_cli_exit_and_refuses_missing_and_withdrawn_owners()
-> OperatorResult<()> {
    let temporary = fixture::private_tempdir()?;
    fs::set_permissions(temporary.path(), fs::Permissions::from_mode(0o700))?;
    let runtime = temporary.path().canonicalize()?;
    let root = if let Some(path) = std::env::var_os("HEPTA_OPERATOR_ARTIFACT_TEST_ROOT") {
        let path = PathBuf::from(path);
        fixture::private_directory(&path)?;
        path.canonicalize()?
    } else {
        runtime.clone()
    };
    let utilities = [-7, -3, 3, 7, -5, 5];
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
    let result:OperatorResult<()>=async {
        let health=AgentdClient::new(host.control_socket().into(),host.agent_id().clone(),1)?.health().await?;
        let executable=binary("hepta-operator-self-imitation")?;
        let config=configuration(&host,&health,&root,"artifact-cold",&utilities)?;
        let config_bytes=serde_json::to_vec(&config)?;
        let config_path=root.join("original-native-config.json");fixture::persist(&config_path,&config_bytes)?;
        let first=invoke(&executable,"--config",&config_path).await?;
        fixture::persist(&root.join("native-training.stdout"),&first.stdout)?;
        fixture::persist(&root.join("native-training.stderr"),&first.stderr)?;
        assert!(first.status.success(),"original native fit");assert_eq!(calls.requests().len(),6);
        let data=PathBuf::from(config["run_root"].as_str().ok_or("data")?);
        let custody=PathBuf::from(config["custody_root"].as_str().ok_or("custody")?);
        let candidate=fs::read(data.join("candidate-artifact.json"))?;
        let candidate_digest=Digest32::of_bytes(&candidate);
        let config_digest=Digest32::of_bytes(&config_bytes);
        let original_journal=fs::read(data.join("training.journal"))?;
        let original_witness=fs::read(custody.join("training.witness"))?;
        let original_registry=fs::read(data.join("registry-state/authority-leases.json"))?;
        let source_request=json!({"schema":"hepta.operator.current-source-restore.v1","original_run_root":data,
            "output_root":root.join("source-check"),"expected_original_config_sha256":config_digest.to_string(),
            "expected_candidate_sha256":candidate_digest.to_string()});
        let source=call(&executable,&root,"--verify-current-source","source-before-publication",&source_request,true).await?;
        assert_eq!(source["current_parent_artifact_verified"],false);
        let base=json!({"schema":"hepta.operator.publish-completed-artifact.v1","original_run_root":data,
            "output_root":root.join("publication"),
            "expected_original_config_sha256":config_digest.to_string(),"expected_candidate_sha256":candidate_digest.to_string(),
            "training_code_sha256":Digest32::of_bytes(&fs::read(&executable)?).to_string(),
            "runtime_tuple_sha256":Digest32::of_bytes(b"actual-mac-native-app-server-synthetic-qualification-v1").to_string(),
            "device_profile_sha256":Digest32::of_bytes(b"same-user-host-declared-aarch64-no-attestation-v1").to_string()});
        let published=call(&executable,&root,"--publish-completed-artifact","publish",&base,true).await?;
        assert_eq!(published["actual_publications"],2);assert_eq!(published["training_calls"],0);
        assert_eq!(published["candidate_adopted"],false);assert_eq!(published["warm_parent"]["current_parent_artifact_verified"],true);
        let record_path=data.join("original-publication.json");let record_original=fs::read(&record_path)?;
        let authority_original=fs::read(custody.join("artifact-custody/original-authority.json"))?;
        let floor_path=custody.join("artifact-custody/current-floor/authority-frontier.v1");
        let floor_original=fs::read(&floor_path)?;
        // Independent new CLI processes: none retain a Published value or issuer key.
        for name in ["cold-first","cold-second"] {
            let current=read_parent(&executable,&root,&base,&published,name,true).await?;
            assert_eq!(current["observed_parent"]["parent_sha256"],candidate_digest.to_string());
            assert_eq!(current["observed_parent"]["generation"],2);
            assert_eq!(current["publication_requests_during_read"],0);assert_eq!(current["terminal_publish_replays"],0);
            assert_eq!(current["original_grants_renewed"],false);assert_eq!(current["candidate_adopted"],false);
        }
        for (name,field,value) in [
            ("wrong-current-pin","required_current_head",json!(Digest32::of_bytes(b"wrong-current").to_string())),
            ("wrong-publication-pin","expected_publication_record_sha256",json!(Digest32::of_bytes(b"wrong-record").to_string())),
            ("wrong-selected-generation","selected_generation",json!(3)),
        ] {
            let mut request=parent_command(&base,&published,&root,name);request[field]=value;
            call(&executable,&root,"--read-current-parent",name,&request,false).await?;
        }
        // A changed descriptor is still merely data even when its new hash is selected.
        let mut forged:Value=serde_json::from_slice(&record_original)?;
        let signature=forged["head"]["signature"].as_array_mut().ok_or("signature")?;
        let old=signature[0].as_u64().ok_or("signature byte")?;signature[0]=json!(old^1);
        let forged_bytes=serde_json::to_vec(&forged)?;fs::write(&record_path,&forged_bytes)?;
        let mut request=parent_command(&base,&published,&root,"wrong-original-signature");
        request["expected_publication_record_sha256"]=json!(Digest32::of_bytes(&forged_bytes).to_string());
        let refusal=call(&executable,&root,"--read-current-parent","wrong-original-signature",&request,false).await;
        fs::write(&record_path,&record_original)?;refusal?;
        for (name,path) in [
            ("missing-artifact-floor",floor_path.clone()),
            ("missing-original-writer-fence",data.join("artifact-store/writer/owner.lock")),
            ("missing-original-memory-cut",custody.join("memory-cut/authority-frontier.v1")),
        ] {
            let withheld=root.join(format!("withheld-{name}"));fs::rename(&path,&withheld)?;
            let refused=read_parent(&executable,&root,&base,&published,name,false).await;
            let recreated=path.exists();fs::rename(&withheld,&path)?;refused?;
            assert!(!recreated,"cold path must not initialize absent original file {name}");
        }
        let transactions=data.join("artifact-store/transactions");
        let acknowledgements=fs::read_dir(&transactions)?.collect::<Result<Vec<_>,_>>()?.into_iter()
            .filter(|e|e.file_name().to_string_lossy().ends_with("-4.checkpoint"))
            .filter_map(|e|fs::read_to_string(e.path()).ok().filter(|s|s.contains("operator-original-trained-publication")).map(|_|e.path()))
            .collect::<Vec<_>>();
        assert_eq!(acknowledgements.len(),1,"one actual candidate ACK");
        let ack=&acknowledgements[0];let withheld=root.join("withheld-original-candidate-ack");
        fs::rename(ack,&withheld)?;
        let refused=read_parent(&executable,&root,&base,&published,"missing-original-ack",false).await;
        let recreated=ack.exists();fs::rename(&withheld,ack)?;refused?;
        assert!(!recreated,"no implicit ACK completion/republication");
        read_parent(&executable,&root,&base,&published,"cold-after-refusals",true).await?;
        assert_eq!(fs::read(&floor_path)?,floor_original,"read-only parent operations do not advance Artifact frontier");
        assert_eq!(fs::read(&record_path)?,record_original);
        assert_eq!(fs::read(custody.join("artifact-custody/original-authority.json"))?,authority_original);
        // Use the actual same-user withdrawal owner and independent current floor.
        {
            let decoded:OperatorConfigV1=serde_json::from_slice(&config_bytes)?;
            let actual_data=PrivateOperatorDirectoryV1::open_existing(&data)?;
            let actual_custody=PrivateOperatorDirectoryV1::open_existing(&custody)?;
            let clock=reopen_operator_clock(&decoded,&actual_custody)?;
            let mut owner=OperatorArtifactOwnerV1::reopen(&actual_data,&actual_custody,config_digest,clock.now_unix_ms()?/1000)?;
            owner.withdraw_dataset(config_digest,clock.now_unix_ms()?/1000)?;
        }
        let withdrawal=read_parent(&executable,&root,&base,&published,"ancestor-withdrawn",false).await?;
        assert_eq!(withdrawal["error"],"Artifact manifest: WithdrawnDataset");
        // Original source revocation is independently authoritative on the next cold process.
        {
            let decoded:OperatorConfigV1=serde_json::from_slice(&config_bytes)?;
            let actual_data=PrivateOperatorDirectoryV1::open_existing(&data)?;
            let actual_custody=PrivateOperatorDirectoryV1::open_existing(&custody)?;
            let training=OriginalOperatorTrainingV1::open(&decoded,&config_bytes,&actual_data,&actual_custody,candidate_digest).await?;
            let uses=training.owners.memory.read_current_replay_uses(&training.owners.consumer,&training.target,&training.policy_ids).await?;
            training.owners.memory.revoke_shared_experience(&training.owners.access,&uses[0]).await?;
            training.owners.close().await;
        }
        let revoked=read_parent(&executable,&root,&base,&published,"source-revoked",false).await?;
        assert_eq!(revoked["error"],"cognitive scope denied: shared use unavailable");
        assert_eq!(fs::read(data.join("training.journal"))?,original_journal);
        assert_eq!(fs::read(custody.join("training.witness"))?,original_witness);
        assert_eq!(fs::read(data.join("registry-state/authority-leases.json"))?,original_registry);
        assert_eq!(fs::read(&record_path)?,record_original,"withdrawal does not rewrite historical signature");
        assert_eq!(calls.requests().len(),6,"publication/restoration makes no provider request");
        fixture::persist(&root.join("summary.json"),&serde_json::to_vec(&json!({
            "status":"passed","provider_calls":6,"authorized_native_fits":1,"actual_artifact_publications":2,
            "warm_parent_successes":1,"independent_cold_parent_successes":3,"source_only_cli_successes":1,
            "pin_refusals":3,"signature_refusals":1,"missing_original_files_refusals":3,"missing_original_ack_refusals":1,
            "actual_ancestor_withdrawal_refusals":1,"actual_source_revocation_refusals":1,
            "old_published_value_retained_by_cold_process":false,"cold_signatures_reissued":false,"cold_source_model_grants_renewed":false,
            "historical_journal_witness_source_registry_unchanged":true,"source_now_revoked":true,"ancestor_now_withdrawn":true,
            "automatic_retry":false,"candidate_adopted":false,"independent_usefulness":false,"pouw":false
        }))?)?;
        Ok(())
    }.await;
    host.shutdown().await;
    result
}
