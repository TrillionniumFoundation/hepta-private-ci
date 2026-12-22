//! C7.4: real completed candidates, actual g3 service and original nine files.
use super::*;
use codex_hepta_agentd::RestoredSharedRidgeReadoutV4;
use codex_hepta_agentd::RidgeReadoutG4FittedCandidateV1;
use codex_hepta_agentd::RidgeReadoutPublicationErrorV4;
use codex_hepta_agentd::RidgeReadoutRestoreFilesV4;
use codex_hepta_agentd::SharedRidgeReadoutBuildOutcomeV4;
use codex_hepta_agentd::SharedRidgeReadoutCandidateV4;
use codex_hepta_agentd::SharedRidgeReadoutRestoreIdentityV4;
use codex_hepta_agentd::decode_shared_ridge_readout_restore_v4;
use codex_hepta_agentd::read_shared_ridge_readout_restore_v4;
use codex_hepta_agentd::write_shared_ridge_readout_restore_v4;

// Tie the result only to the actual Ledger, so mutating the separate Artifact
// owner does not require borrowing the entire fixture for the runtime lifetime.
async fn registered<'a>(s: &Setup, ledger: &'a LedgerWriter, slot: RidgeReadoutSlotV1) -> RegisteredRidgeReadoutOwnerV1<'a> {
    let mut owner = s.r.host.register_ridge_readout_owner_v1(slot, ledger,
        native::selector(&s.r.publication.config.trust, native::selector_key()), &s.r.owner, 50).await.unwrap();
    adopt(&s.r, &s.files, &s.identity, &s.publish, &mut owner).await;
    owner
}
async fn fitted(
    s: &Setup, owner: &mut RegisteredRidgeReadoutOwnerV1<'_>, tag: &str,
) -> (RidgeReadoutG4FittedCandidateV1, SharedExperienceUseV1) {
    let (input, source, _) = prepared(s, owner).await;
    let version = owner.version().unwrap();
    let computed = owner.prepare_detached_readout_g4_fit_v1(
        &version, id(tag), input, &s.r.owner, budget(), 50,
    ).await.unwrap().compute().await.unwrap();
    (owner.complete_detached_readout_g4_fit_v1(&version, computed, &s.r.owner, 50).await.unwrap(), source)
}
fn request4(r: &Ready, candidate: &SharedRidgeReadoutCandidateV4) -> LearningArtifactPublishRequestV1 {
    let pin = candidate.pin();
    let mut manifest = pin.predecessor_manifest.manifest.clone();
    manifest.artifact_id = pin.operation_id.clone();
    manifest.generation = Generation::new(4).unwrap();
    manifest.provenance_mode = ProvenanceModeV1::DatasetDerived;
    manifest.source_dataset_digests = pin.source_dataset_digests().unwrap();
    manifest.lineage_digests = pin.lineage_digests().unwrap();
    manifest.predecessor_ids = vec![pin.predecessor_manifest.manifest.artifact_id.clone()];
    manifest.rollback_predecessor = Some(pin.predecessor_manifest.manifest.artifact_id.clone());
    manifest.bytes_digest = pin.head_digest;
    manifest.encoded_size_bytes = candidate.payload().len() as u64;
    manifest.compatibility_digest = pin.compatibility_digest().unwrap();
    manifest.schema_profile_digest = pin.schema_profile_digest();
    manifest.normalization_digest = pin.provenance.normalization_digest;
    manifest.training_code_digest = digest("fixed-anchor-readout-test-code-v4");
    r.publication.parameter_request(&r.owner, manifest, candidate.payload().to_vec(), 4)
}
fn files4(s: &Setup, request: &LearningArtifactPublishRequestV1) -> RidgeReadoutRestoreFilesV4 {
    let (candidate_snapshot, candidate_payload) = saved::owner_files(&s.r.publication.config.root, &s.r.owner, request);
    RidgeReadoutRestoreFilesV4 {
        ancestor_g3: saved::files(s.files.root.path(), &s.r.publication.config.root, &s.r.owner, &s.r.request, &s.publish),
        candidate_restore: File::open(s.files.root.path().join("g4.restore")).unwrap(),
        candidate_snapshot, candidate_payload,
    }
}
fn save4(s: &Setup, candidate: &SharedRidgeReadoutCandidateV4, request: &LearningArtifactPublishRequestV1) -> SharedRidgeReadoutRestoreIdentityV4 {
    saved::staged(&s.files.root.path().join("g4.restore"), |file| {
        write_shared_ridge_readout_restore_v4(file, candidate, request, &s.identity).unwrap()
    })
}
async fn load4(s: &Setup, request: &LearningArtifactPublishRequestV1, identity: &SharedRidgeReadoutRestoreIdentityV4)
    -> Result<RestoredSharedRidgeReadoutV4, RidgeReadoutPublicationErrorV4>
{
    s.r.host.load_readout_from_restore_v4(files4(s, request), identity, &s.r.experiment.owner, &s.r.owner, 50).await
}

#[tokio::test]
async fn g4_publication_preserves_actual_g3_service_and_accepts_two_inference_tails() {
    let mut s = Setup::new().await;
    let slot = s.slot.take().unwrap();
    let mut owner = registered(&s, &s.r.experiment.owner, slot).await;
    let g3 = owner.version().unwrap();
    let (fit, _) = fitted(&s, &mut owner, "g4-real-publication").await;
    assert!(fit.has_action_change());
    let expected_head = fit.numerical().head().clone();
    owner.execute_v1(&g3, id("g4-before-build-tail"), id("g4-before-build-query"), &[0, 0, 0], &s.r.owner, 50).await.unwrap();
    let SharedRidgeReadoutBuildOutcomeV4::Candidate(mut candidate) = owner.build_descendant_readout_artifact_v4(
        &g3, fit, &s.r.owner, 50,
    ).await.unwrap() else { panic!("real changed g4 required"); };
    assert_eq!(candidate.pin().head_digest, expected_head.head_digest());
    assert_eq!(candidate.pin().predecessor_head.head_digest(), g3.head_digest());
    assert_eq!(candidate.pin().predecessor_pin, read_shared_ridge_readout_restore_v3(
        File::open(s.files.root.path().join("g3.restore")).unwrap(), &s.identity,
    ).unwrap().pin);
    let request = request4(&s.r, &candidate);
    let identity = save4(&s, &candidate, &request);
    let bytes = fs::read(s.files.root.path().join("g4.restore")).unwrap();
    assert!(decode_shared_ridge_readout_restore_v3(&bytes).is_err());
    assert!(decode_shared_ridge_readout_restore_v4(&fs::read(s.files.root.path().join("g3.restore")).unwrap()).is_err());
    owner.execute_v1(&g3, id("g4-before-publish-tail"), id("g4-before-publish-query"), &[0, 0, 0], &s.r.owner, 50).await.unwrap();
    let history = owner.history();
    let receipt = owner.publish_descendant_readout_artifact_v4(&g3, &mut candidate, &mut s.r.owner, request.clone()).await.unwrap();
    assert_eq!(owner.version().unwrap(), g3);
    assert_eq!(owner.history(), history);
    assert_eq!(candidate.publication_history(&s.r.owner, &request).unwrap(), Some(receipt));
    assert_eq!(s.r.owner.registry().records().len(), 4);
    let still_g3 = owner.execute_v1(&g3, id("g3-after-g4-publish"), id("g3-after-g4-query"), &[0, 0, 0], &s.r.owner, 50).await.unwrap();
    assert_eq!(still_g3.output.head_digest, g3.head_digest());
    let mut restored = load4(&s, &request, &identity).await.unwrap();
    let output = restored.host.predict_descendant_readout_candidate_v4(
        &mut restored.candidate, &s.r.experiment.owner, &s.r.owner, id("g4-candidate-query"), &[0, 0, 0], 50,
    ).await.unwrap();
    assert_eq!(output.head_digest, expected_head.head_digest());
    assert_eq!(restored.candidate.manifest().unwrap(), &request.admission.validated_manifest);
    assert_eq!(owner.version().unwrap(), g3, "candidate prediction is not runtime adoption");
    let raw = read_shared_ridge_readout_restore_v4(File::open(s.files.root.path().join("g4.restore")).unwrap(), &identity).unwrap();
    let (_, mut payload) = saved::owner_files(&s.r.publication.config.root, &s.r.owner, &request);
    let rebuilt = raw.publication_request(&mut payload).unwrap();
    assert_eq!((&rebuilt.operation_id, &rebuilt.admission, &rebuilt.payload, &rebuilt.signed_current_head,
        rebuilt.expected_registry_predecessor_head, rebuilt.now),
        (&request.operation_id, &request.admission, &request.payload, &request.signed_current_head,
        request.expected_registry_predecessor_head, request.now));
}

#[tokio::test]
async fn g4_no_change_public_builder_returns_all_new_members_for_fifth_row_retry() {
    let mut s = zero_residual_setup().await;
    let slot = s.slot.take().unwrap();
    let mut owner = registered(&s, &s.r.experiment.owner, slot).await;
    let version = owner.version().unwrap();
    let registration = owner.registration_identity().clone();
    let (fit, _) = fitted(&s, &mut owner, "g4-public-no-change").await;
    assert!(!fit.has_action_change());
    let snapshot_digest = fit.numerical().numeric_snapshot_digest();
    let history = owner.history();
    let SharedRidgeReadoutBuildOutcomeV4::NoParameterChange(fit) = owner.build_descendant_readout_artifact_v4(
        &version, fit, &s.r.owner, 50,
    ).await.unwrap() else { panic!("no extra generation for unchanged actions"); };
    let pending = fit.into_fixed_anchor_state().unwrap();
    let snapshot = pending.snapshot().unwrap().clone();
    assert_eq!(snapshot.members.len(), 4);
    assert_eq!(snapshot.statistics.snapshot_binding().unwrap().0, snapshot_digest);
    assert_eq!(owner.history(), history);
    assert_eq!(s.r.owner.registry().records().len(), 3);
    drop(owner);
    let mut body = serde_json::from_str(s.original4.memory().content.as_str()).unwrap();
    s.r.append_equal_decision("g4-public-fifth", &mut body);
    let (original5, _) = s.r.wrapper("g4-public-original-five", &body).await;
    let dataset5 = freeze(&s.r.experiment.owner, "g4-public-dataset-five");
    let mut owner = reopen(&s, &registration).await;
    let current = owner.version().unwrap();
    let target = owner.ridge_g4_target_v1(&current, &s.r.owner, 50).await.unwrap();
    let source5 = grant_g4(&s.r, &original5, &target).await;
    let input = owner.prepare_ridge_g4_sources_v1(&current, &target, RidgeG4InputOriginV1::Pending(Box::new(pending)),
        &[s.r.batch(&original5, dataset5.clone())], &[s.r.batch(&source5, dataset5)], &s.r.owner, 50).await.unwrap();
    assert_eq!(input.summary().member_count, 5);
    assert!(snapshot.members.iter().all(|m| input.snapshot().unwrap().members.contains(m)));
    let next = owner.prepare_detached_readout_g4_fit_v1(&current, id("g4-public-fifth-fit"), input, &s.r.owner, budget(), 50)
        .await.unwrap().compute().await.unwrap();
    let fit = owner.complete_detached_readout_g4_fit_v1(&current, next, &s.r.owner, 50).await.unwrap();
    assert!(fit.has_action_change());
    let SharedRidgeReadoutBuildOutcomeV4::Candidate(candidate) = owner.build_descendant_readout_artifact_v4(&current, fit, &s.r.owner, 50).await.unwrap()
        else { panic!("fifth admitted row must remain useful to the next fit"); };
    assert_eq!(candidate.into_fixed_anchor_state().unwrap().snapshot().unwrap().members.len(), 5);
    assert_eq!(owner.version().unwrap(), current);
    assert_eq!(s.r.owner.registry().records().len(), 3);
}

#[path = "shared_ridge_g4_publication_failures.rs"]
mod publication_failures;
#[path = "shared_ridge_g4_publication_process.rs"]
mod publication_process;

#[path = "shared_ridge_g4_publication_cancellation.rs"]
mod publication_cancellation;

#[path = "shared_ridge_g4_adoption.rs"]
mod native_g4;
