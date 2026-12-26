#![cfg(unix)]
//! Two actual native batches and a gen2 -> gen3 CLI continuation under original owners.
//! Synthetic authored choices; no user-transfer, independent utility, adoption or PoUW claim.
use pretty_assertions::assert_eq;
use codex_hepta_agentd::AgentdClient;
use codex_hepta_agentd::descriptive_calibrated_request_bytes_v1;
use codex_hepta_agentd::test_support::CognitiveTestHost;
use codex_hepta_contracts::AgentId;
use codex_hepta_neuron::CellHeadSourceSetTrainingColdRouteV1;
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
#[path = "support/operator_continuation_fixture.rs"]
mod continuation;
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

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn fresh_native_batch_publishes_gen3_and_cold_cli_requires_both_original_owners()
-> OperatorResult<()> {
    let temporary = fixture::private_tempdir()?;
    fs::set_permissions(temporary.path(), fs::Permissions::from_mode(0o700))?;
    let runtime = temporary.path().canonicalize()?;
    let root = if let Some(path) = std::env::var_os("HEPTA_OPERATOR_CONTINUATION_TEST_ROOT") {
        let path = PathBuf::from(path);
        fixture::private_directory(&path)?;
        path.canonicalize()?
    } else {
        runtime.clone()
    };
    let first_utilities = [-7, -3, 3, 7, -5, 5];
    // Fresh training inputs; the last original retention input stays frozen.
    let second_utilities = [-6, -2, 2, 6, -4, 5];
    fixture::persist(
        &root.join("frozen-native-batches.json"),
        &serde_json::to_vec(&json!({
            "first":first_utilities,"second":second_utilities,"last_in_each_is_retention":true,
            "synthetic_authored_choices":true,"no_independent_usefulness":true
        }))?,
    )?;
    let provider = responses::start_mock_server().await;
    let calls = responses::mount_sse_sequence(
        &provider,
        first_utilities
            .iter()
            .chain(&second_utilities)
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
        let executable=binary("hepta-operator-self-imitation")?;
        let code=Digest32::of_bytes(&fs::read(&executable)?);
        let health=AgentdClient::new(host.control_socket().into(),host.agent_id().clone(),1)?.health().await?;
        let first=configuration(&host,&health,&root,"continued-first",&first_utilities)?;
        let first_bytes=serde_json::to_vec(&first)?;
        let first_path=root.join("first-config.json");fixture::persist(&first_path,&first_bytes)?;
        let first_output=invoke(&executable,"--config",&first_path).await?;
        fixture::persist(&root.join("first-training.stdout"),&first_output.stdout)?;
        fixture::persist(&root.join("first-training.stderr"),&first_output.stderr)?;
        assert!(first_output.status.success(),"original gen2 fit");assert_eq!(calls.requests().len(),6);
        let old_data=PathBuf::from(first["run_root"].as_str().ok_or("old data")?);
        let old_custody=PathBuf::from(first["custody_root"].as_str().ok_or("old custody")?);
        let gen2=fs::read(old_data.join("candidate-artifact.json"))?;
        let original_journal=fs::read(old_data.join("training.journal"))?;
        let original_witness=fs::read(old_custody.join("training.witness"))?;
        let original_source_registry=fs::read(old_data.join("registry-state/authority-leases.json"))?;
        let base=continuation::publication(&first,&first_bytes,&gen2,&root,"first-publication",code);
        let published=continuation::call(&executable,&root,"--publish-completed-artifact","publish-gen2",&base,true).await?;
        let parent=continuation::selection(&base,&published);
        let old_record=fs::read(old_data.join("original-publication.json"))?;
        let original_authority=fs::read(old_custody.join("artifact-custody/original-authority.json"))?;
        let original_floor=fs::read(old_custody.join("artifact-custody/current-floor/authority-frontier.v1"))?;
        let mut second=configuration(&host,&health,&root,"continued-second",&second_utilities)?;
        second["cell_id"]=first["cell_id"].clone();
        for (index,value) in second_utilities.iter().enumerate() {
            second["tasks"][index]["request_canonical_json"]=json!(String::from_utf8(descriptive_calibrated_request_bytes_v1(
                &fixture::request(100+index,*value)?)?)?);
        }
        let second_bytes=serde_json::to_vec(&second)?;
        let second_path=root.join("second-config.json");fixture::persist(&second_path,&second_bytes)?;
        let train=json!({"schema":"hepta.operator.continue-current-cell.v1","fresh_config_path":second_path,
            "expected_fresh_config_sha256":Digest32::of_bytes(&second_bytes).to_string(),"parent":parent});
        // Caller cannot supply the producer identity, even with a plausible original value.
        let mut forged=train.clone();forged["producer_id"]=json!("operator-training:caller-selected");
        continuation::call(&executable,&root,"--continue-current-cell","caller-producer",&forged,false).await?;
        assert_eq!(calls.requests().len(),6);
        let trained=continuation::call(&executable,&root,"--continue-current-cell","fresh-native-fit",&train,true).await?;
        assert_eq!(trained["candidate"]["generation"],3);assert_eq!(trained["candidate_adopted"],false);
        assert_eq!(calls.requests().len(),12,"exact two real local native batches");
        let fresh_data=PathBuf::from(second["run_root"].as_str().ok_or("fresh data")?);
        let fresh_custody=PathBuf::from(second["custody_root"].as_str().ok_or("fresh custody")?);
        let gen3=fs::read(fresh_data.join("candidate-artifact.json"))?;
        assert_ne!(gen2,gen3);assert_eq!(fs::read(fresh_data.join("parent-artifact.json"))?,gen2);
        let old_route=CellHeadSourceSetTrainingColdRouteV1::from_bytes(&fs::read(old_data.join("original-route.json"))?)?;
        let new_route=CellHeadSourceSetTrainingColdRouteV1::from_bytes(&fs::read(fresh_data.join("original-route.json"))?)?;
        assert_eq!(old_route.owners.training_owner_id,new_route.owners.training_owner_id);
        assert_ne!(old_route.owners.update_owner_id,new_route.owners.update_owner_id);
        assert_ne!(old_route.owners.update_authorization_id,new_route.owners.update_authorization_id);
        assert_ne!(old_route.owners.sources,new_route.owners.sources);
        assert_eq!(fs::read(old_data.join("training.journal"))?,original_journal);
        assert_eq!(fs::read(old_data.join("registry-state/authority-leases.json"))?,original_source_registry);
        let fresh_journal=fs::read(fresh_data.join("training.journal"))?;
        let fresh_witness=fs::read(fresh_custody.join("training.witness"))?;
        let fresh_registry=fs::read(fresh_data.join("registry-state/authority-leases.json"))?;
        let mut current=continuation::publication(&second,&second_bytes,&gen3,&root,"continued-publication",code);
        let schema="hepta.operator.publish-continued-artifact.v1";current["schema"]=json!(schema);
        let request=json!({"schema":schema,"current":current,"parent":parent});
        let continued=continuation::call(&executable,&root,"--publish-continued-artifact","publish-gen3",&request,true).await?;
        assert_eq!(continued["selected_generation"],3);assert_eq!(continued["actual_new_publications"],1);
        assert_eq!(continued["original_writer_renewed"],false);
        assert_eq!(continued["warm_parent"]["current_parent_artifact_verified"],true);
        assert_eq!(fs::read(old_custody.join("artifact-custody/original-authority.json"))?,original_authority);
        assert_ne!(fs::read(old_custody.join("artifact-custody/current-floor/authority-frontier.v1"))?,original_floor);
        assert!(!fresh_data.join("artifact-store").exists(),"same actual Artifact owner");
        let continued_record=fs::read(fresh_data.join("original-publication.json"))?;
        let new_floor=fs::read(old_custody.join("artifact-custody/current-floor/authority-frontier.v1"))?;
        for name in ["cold-first","cold-second"] {
            let read=continuation::read(&executable,&root,&current,&continued,&parent,name,true).await?;
            assert_eq!(read["observed_parent"]["parent_sha256"],Digest32::of_bytes(&gen3).to_string());
            assert_eq!(read["observed_parent"]["generation"],3);assert_eq!(read["publication_requests_during_read"],0);
            assert_eq!(read["original_grants_renewed"],false);assert_eq!(read["original_writer_renewed"],false);
        }
        let mut stale=continuation::cold(&current,&continued,&parent,&root,"stale-current");
        stale["current"]["required_current_head"]=published["required_current_head"].clone();
        stale["parent"]["required_current_head"]=published["required_current_head"].clone();
        continuation::call(&executable,&root,"--read-continued-parent","stale-current",&stale,false).await?;
        for (name,path) in [
            ("missing-original-memory",old_custody.join("memory-cut/authority-frontier.v1")),
            ("missing-fresh-memory",fresh_custody.join("memory-cut/authority-frontier.v1")),
            ("missing-artifact-floor",old_custody.join("artifact-custody/current-floor/authority-frontier.v1")),
        ] {
            let withheld=root.join(format!("withheld-{name}"));fs::rename(&path,&withheld)?;
            let result=continuation::read(&executable,&root,&current,&continued,&parent,name,false).await;
            let recreated=path.exists();fs::rename(&withheld,&path)?;result?;assert!(!recreated);
        }
        // An independent cold read does not need or reconstruct a signing key.
        let key=old_custody.join("artifact-custody/writer-key.bytes");
        let withheld=root.join("withheld-original-writer-key");fs::rename(&key,&withheld)?;
        let result=continuation::read(&executable,&root,&current,&continued,&parent,"cold-without-signing-key",true).await;
        let recreated=key.exists();fs::rename(&withheld,&key)?;result?;assert!(!recreated);
        let checkpoints=fs::read_dir(old_data.join("artifact-store/transactions"))?.collect::<Result<Vec<_>,_>>()?.into_iter()
            .filter(|e|e.file_name().to_string_lossy().ends_with("-4.checkpoint"))
            .filter_map(|e|fs::read_to_string(e.path()).ok().filter(|s|s.contains("operator-continued-publication:")).map(|_|e.path()))
            .collect::<Vec<_>>();
        assert_eq!(checkpoints.len(),1);
        let ack=&checkpoints[0];let withheld=root.join("withheld-gen3-ack");fs::rename(ack,&withheld)?;
        let refused=continuation::read(&executable,&root,&current,&continued,&parent,"missing-gen3-ack",false).await;
        let recreated=ack.exists();fs::rename(&withheld,ack)?;let refused=refused?;assert!(!recreated);
        // The original-gen2 check sees the same owner pending at gen3 CURRENT
        // and refuses RecoveryRequired before reaching the selected gen3 ACK.
        assert_eq!(refused["error"],format!(
            "Artifact owner: RecoveryRequired(StableId(BoundedText(\"operator-continued-publication:{}\")))",
            Digest32::of_bytes(&second_bytes)));
        continuation::read(&executable,&root,&current,&continued,&parent,"cold-after-refusals",true).await?;
        assert_eq!(fs::read(old_custody.join("artifact-custody/current-floor/authority-frontier.v1"))?,new_floor);
        // Real ancestor withdrawal before any grant revocation must block gen3.
        {
            let decoded:OperatorConfigV1=serde_json::from_value(first.clone())?;
            let data=PrivateOperatorDirectoryV1::open_existing(&old_data)?;
            let custody=PrivateOperatorDirectoryV1::open_existing(&old_custody)?;
            let clock=reopen_operator_clock(&decoded,&custody)?;
            let mut owner=OperatorArtifactOwnerV1::reopen(&data,&custody,Digest32::of_bytes(&first_bytes),clock.now_unix_ms()?/1000)?;
            owner.withdraw_dataset(Digest32::of_bytes(&first_bytes),clock.now_unix_ms()?/1000)?;
        }
        let refusal=continuation::read(&executable,&root,&current,&continued,&parent,"ancestor-withdrawn",false).await?;
        assert_eq!(refusal["error"],"Artifact manifest: WithdrawnDataset");
        // These subsequent source refusals are explicitly sequenced after the
        // ancestor refusal; they are not independent clean-lineage experiments.
        continuation::revoke(&second,&second_bytes,Digest32::of_bytes(&gen3)).await?;
        let fresh_refusal=continuation::read(&executable,&root,&current,&continued,&parent,"fresh-source-revoked",false).await?;
        assert_eq!(fresh_refusal["error"],"cognitive scope denied: shared use unavailable");
        continuation::revoke(&first,&first_bytes,Digest32::of_bytes(&gen2)).await?;
        let old_refusal=continuation::read(&executable,&root,&current,&continued,&parent,"original-source-revoked",false).await?;
        assert_eq!(old_refusal["error"],"cognitive scope denied: shared use unavailable");
        for (path,bytes) in [
            (old_data.join("training.journal"),original_journal),(old_custody.join("training.witness"),original_witness),
            (old_data.join("registry-state/authority-leases.json"),original_source_registry),
            (old_data.join("original-publication.json"),old_record),(fresh_data.join("training.journal"),fresh_journal),
            (fresh_custody.join("training.witness"),fresh_witness),(fresh_data.join("registry-state/authority-leases.json"),fresh_registry),
            (fresh_data.join("original-publication.json"),continued_record),
            (old_custody.join("artifact-custody/original-authority.json"),original_authority)
        ] {assert_eq!(fs::read(path)?,bytes);}
        assert_eq!(calls.requests().len(),12);
        fixture::persist(&root.join("summary.json"),&serde_json::to_vec(&json!({
            "status":"passed","synthetic_native_observations":12,"authorized_fits":2,"actual_artifact_publications":3,
            "same_original_artifact_owner":true,"same_actual_producer":true,"distinct_model_update_owners_and_authorizations":true,
            "independent_gen3_cold_process_successes":4,"actual_ancestor_withdrawal_refusals":1,
            "source_revocations_sequenced_after_ancestor_withdrawal":true,"current_cold_source_refusals":2,
            "original_journals_witnesses_and_grant_registries_unchanged":true,
            "original_grants_renewed":false,"original_writer_renewed":false,"cold_without_signing_key":true,
            "same_agent_two_databases":true,"automatic_retry":false,"candidate_adopted":false,"independent_usefulness":false,"pouw":false
        }))?)?;Ok(())
    }.await;
    host.shutdown().await;
    result
}
