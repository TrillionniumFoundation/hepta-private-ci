use super::*;
use crate::ExternalFiniteObservationPinsV1;
use crate::ExternalFiniteObservationV1;
use serde_json::Value;

#[path = "imported_count_update_tests.rs"]
mod count_update;
#[path = "imported_count_realm_tests_support.rs"]
mod realm;

fn budget() -> SharedReplayConsumerBudgetV1 {
    SharedReplayConsumerBudgetV1 {
        maximum_content_bytes: 4 * 1024 * 1024,
        maximum_elapsed_micros: 10_000_000,
    }
}

#[tokio::test]
async fn reception_checks_real_observer_and_retains_exact_owner_bytes() -> ImportResult<()> {
    let temp = tempfile::tempdir()?;
    let realm = realm::CountRealm::create(
        &temp.path().join("count-reception"),
        "imported-count:authored-owner-mechanism",
    )
    .await?;
    let raw = serde_json::to_vec(
        &serde_json::json!({"operation_id":Digest32::of_bytes(b"authored-unused-operation").to_string(),
        "prior_snapshot_sha256":Digest32::of_bytes(b"authored-state").to_string(),"protocol_sha256":Digest32::of_bytes(b"authored-protocol").to_string(),
        "reason":"authored owner-boundary record; no historical execution or count update"}),
    )?;
    let original = || ImportedExternalSourceV1::retraction(&raw, Digest32::of_bytes(&raw));
    let before = realm.memory.current_anchor().await?;
    let bad = realm
        .source
        .prepare(StableId::new("wrong-observer-role")?, original()?)
        .await?;
    let evaluator = realm.sign(LearningEvidenceRoleV1::Evaluator, bad.signing_payload())?;
    let bad_dir = realm.root.join("independent-control/imports/bad");
    assert!(realm.source.import(bad, evaluator, &bad_dir).await.is_err());
    assert!(!bad_dir.exists());
    assert_eq!(realm.memory.current_anchor().await?, before);
    let prepared = realm
        .source
        .prepare(StableId::new("actual-native-reception")?, original()?)
        .await?;
    let signed = realm.sign(LearningEvidenceRoleV1::Observer, prepared.signing_payload())?;
    let dir = realm.root.join("independent-control/imports/original");
    let actual = realm.source.import(prepared, signed, &dir).await?;
    actual.journal_postcheck?;
    actual.source_postcheck?;
    let bytes = std::fs::read(dir.join("RECEIVED.json"))?;
    assert_eq!(actual.memory.content.as_bytes(), bytes);
    assert_eq!(actual.body_digest, Digest32::of_bytes(&bytes));
    assert_eq!(
        realm
            .memory
            .read_citation(&realm.access, &actual.source)
            .await?
            .content,
        bytes
    );
    let (mut envelope, receipt, _) = wire::decode(&bytes)?;
    envelope.reception_payload.push(' ');
    assert!(
        realm
            .source
            .authenticate(&envelope, &receipt, realm.clock.now_unix_ms()?)
            .is_err()
    );
    realm.close().await
}

#[tokio::test]
#[ignore = "imports retained external DEV files into fresh actual owners; executes no original candidate or child"]
async fn actual_six_sources_enter_native_memory_and_independent_imported_dataset()
-> ImportResult<()> {
    let originals = PathBuf::from(std::env::var("HEPTA_EVENT_DEV_ORIGINALS")?);
    let identity_bytes = std::fs::read(std::env::var("HEPTA_COUNT_CHILD_IDENTITY")?)?;
    assert_eq!(
        Digest32::of_bytes(&identity_bytes).to_string(),
        "fcb8ca3dca50008c5368121191b38e1bf7d54c1a66f5f1cc0388c1148b58a9ba"
    );
    let identity: Value = serde_json::from_slice(&identity_bytes)?;
    let mode = ImportedCountModeV1::Identity;
    let scope = imported_count_parameter_scope_v1(&identity, mode)?;
    let realm = realm::CountRealm::create(
        &PathBuf::from(std::env::var("HEPTA_IMPORTED_COUNT_REALM")?),
        &scope,
    )
    .await?;
    let index_bytes = std::fs::read(
        originals
            .parent()
            .ok_or("original index parent")?
            .join("READONLY-INDEX.json"),
    )?;
    assert_eq!(
        Digest32::of_bytes(&index_bytes).to_string(),
        "b61379b59eb6ee6f9a1142a121b62a457ed2bc8be4aebc4317e4f47a0bd66d1c"
    );
    let index: Value = serde_json::from_slice(&index_bytes)?;
    let read = |name: &str| -> ImportResult<(Vec<u8>, Digest32)> {
        let bytes = std::fs::read(originals.join(name))?;
        let pin: Digest32 = index["originals"][name]["sha256"]
            .as_str()
            .ok_or("original exact pin")?
            .parse()?;
        assert_eq!(Digest32::of_bytes(&bytes), pin);
        Ok((bytes, pin))
    };
    let (plan, plan_pin) = read("PLAN.json")?;
    let mut inputs = Vec::new();
    for name in ["R_A1", "M_A1", "M_A2", "M_B1", "M_C1"] {
        let (a, ap) = read(&format!("{name}-ATTEMPT.json"))?;
        let (e, ep) = read(&format!("{name}-EXECUTION.json"))?;
        let (o, op) = read(&format!("{name}-OBSERVATION.json"))?;
        inputs.push((
            name,
            ImportedExternalSourceV1::observation(
                &ExternalFiniteObservationV1::from_original_bytes(
                    &plan,
                    &a,
                    &e,
                    &o,
                    ExternalFiniteObservationPinsV1 {
                        plan: plan_pin,
                        attempt: ap,
                        execution: ep,
                        observation: op,
                    },
                )?,
            )?,
        ));
    }
    let (withdrawal, pin) = read("M_A1-WITHDRAWAL.json")?;
    inputs.push((
        "M_A1-retraction",
        ImportedExternalSourceV1::retraction(&withdrawal, pin)?,
    ));
    let mut uses = Vec::new();
    let mut order = Vec::new();
    for (name, source) in inputs {
        let prepared = realm
            .source
            .prepare(StableId::new(format!("count-import:{name}"))?, source)
            .await?;
        let signed = realm.sign(LearningEvidenceRoleV1::Observer, prepared.signing_payload())?;
        let receipt = realm
            .source
            .import(
                prepared,
                signed,
                &realm.root.join("independent-control/imports").join(name),
            )
            .await?;
        receipt.journal_postcheck?;
        receipt.source_postcheck?;
        order.push(receipt.memory.id.memory_id.as_str().to_owned());
        uses.push(
            realm
                .memory
                .grant_shared_experience(
                    &realm.access,
                    &SharedExperienceGrantV1 {
                        memory_id: receipt.memory.id.memory_id,
                        memory_revision: receipt.memory.id.revision,
                        consumer: realm.consumer.clone(),
                        purpose: realm.purpose.clone(),
                        expires_at_unix_seconds: (realm.clock.now_unix_ms()? / 1000) as i64 + 120,
                    },
                    0,
                )
                .await?,
        );
    }
    let started = std::time::Instant::now();
    let proposal = realm
        .source
        .preview_dataset(
            StableId::new("count-dev-imported-dataset")?,
            realm.consumer.clone(),
            realm.purpose.clone(),
            uses.clone(),
            budget(),
        )
        .await;
    crate::cell_semantic_process::write_new(
        &realm.root.join("DATASET-PREVIEW-COST.json"),
        &serde_json::to_vec(&serde_json::json!({
        "elapsed_nanos":started.elapsed().as_nanos(),"result":proposal.as_ref().map(|_| "OK").map_err(ToString::to_string),"budget_micros":budget().maximum_elapsed_micros}))?,
    )?;
    let proposal = proposal?;
    let signed = realm.sign(
        LearningEvidenceRoleV1::Evaluator,
        proposal.signing_payload(),
    )?;
    let started = std::time::Instant::now();
    let dataset = realm.source.admit_dataset(proposal, signed, budget()).await;
    crate::cell_semantic_process::write_new(
        &realm.root.join("DATASET-ADMISSION-COST.json"),
        &serde_json::to_vec(&serde_json::json!({
        "elapsed_nanos":started.elapsed().as_nanos(),"result":dataset.as_ref().map(|_| "OK").map_err(ToString::to_string),"budget_micros":budget().maximum_elapsed_micros}))?,
    )?;
    let dataset = dataset?;
    crate::cell_semantic_process::write_new(
        &realm.root.join("DATASET.json"),
        &dataset.original_descriptor()?,
    )?;
    let result = realm
        .source
        .with_current_dataset(&dataset, budget(), |entry| {
            entry.initial_count_request(
                StableId::new("count-native-preview")?,
                &identity,
                mode,
                &order,
            )
        })
        .await?;
    crate::cell_semantic_process::write_new(
        &realm.root.join("LIVE-REQUEST-SCOPE-COST.json"),
        &serde_json::to_vec(&result.cost)?,
    )?;
    result.provenance_postcheck?;
    result.memory_postcheck?;
    let request = result.outcome?;
    assert_eq!(request.dataset_digest(), dataset.digest());
    assert_eq!(request.parameter_scope(), scope);
    crate::cell_semantic_process::write_new(
        &realm.root.join("REQUEST-PREVIEW.json"),
        request.bytes(),
    )?;
    realm
        .memory
        .revoke_shared_experience(&realm.access, &uses[1])
        .await?;
    assert!(
        realm
            .source
            .with_current_dataset(&dataset, budget(), |_| panic!("revoked source entered"))
            .await
            .is_err()
    );
    println!(
        "native_received_sources=6 original_suites=5 original_solve_calls=20 new_candidate_calls=0 new_count_children=0 independent_science_n=0 native_dataset_v3=false adoption=NO_ADOPTION"
    );
    File::open(&realm.root)?.sync_all()?;
    realm.close().await
}
