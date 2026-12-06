
/// An original CNS commit must be authenticated before any remote high-water
/// request. The test port has no signer and deliberately cannot produce a
/// positive proof, so this fixture cannot mint mutation or Observer authority.
struct JoinedControlObserverProbe {
    calls: usize,
}

impl CellSplitIndependentControlObserverV1 for JoinedControlObserverProbe {
    type Error = &'static str;

    fn read_signed_highwater(
        &mut self,
        _split_id: &str,
        _scope_id: &str,
        _challenge_nonce: &str,
    ) -> Result<CellSplitSignedControlHighwaterV1, Self::Error> {
        self.calls += 1;
        Err("untrusted Observer must never be queried before original CNS proof")
    }
}

#[test]
fn joined_cns_control_observer_denies_missing_original_commit_before_remote_rpc() {
    let runtime_signer = SigningKey::from_bytes(&[42; 32]);
    let (runtime, plan, _binding, _intent, mut port) =
        fixture(false, false, runtime_signer.clone(), runtime_signer);
    let root = tempfile::tempdir().expect("private original Control WAL root");
    std::fs::set_permissions(root.path(), std::fs::Permissions::from_mode(0o700))
        .expect("Control root must stay private");
    let path = root.path().join("joined-original.wal");
    let control = NduPublicationOwnerV1::open_production(
        &path,
        independent_control_snapshot(&plan),
        Digest32::of_bytes(b"joined-original-checkpoint"),
    )
    .expect("real original Control WAL writer");
    let state_before = runtime.topology_snapshot().expect("original serving route");
    let original_bytes = std::fs::read(&path).expect("fsynced original Control history");
    let before = control.read_original_local_frontier_v1().unwrap();
    let mut observer = JoinedControlObserverProbe { calls: 0 };
    let pinned = SigningKey::from_bytes(&[77; 32]).verifying_key();
    let denial = port
        .verify_original_cns_control_independent_highwater_join_v1(
            &control,
            &mut observer,
            &pinned,
            "separate-control-observer",
        )
        .expect_err("original CNS runtime commit must exist before remote Observer");
    assert!(denial.contains("original durable effect receipt is missing"));
    assert_eq!(
        observer.calls, 0,
        "never query remote on missing original effect"
    );
    assert_eq!(std::fs::read(&path).unwrap(), original_bytes);
    assert_eq!(control.read_original_local_frontier_v1().unwrap(), before);
    assert_eq!(runtime.topology_snapshot().unwrap(), state_before);
}

#[test]
fn joined_cns_control_observer_denies_missing_original_wal_before_remote_rpc() {
    let runtime_signer = SigningKey::from_bytes(&[42; 32]);
    let (_runtime, plan, _binding, _intent, mut port) =
        fixture(false, false, runtime_signer.clone(), runtime_signer);
    let root = tempfile::tempdir().expect("private original Control root");
    std::fs::set_permissions(root.path(), std::fs::Permissions::from_mode(0o700))
        .expect("Control root must stay private");
    let path = root.path().join("missing-original.wal");
    let control = NduPublicationOwnerV1::open_production(
        &path,
        independent_control_snapshot(&plan),
        Digest32::of_bytes(b"joined-missing-checkpoint"),
    )
    .expect("real fsynced Control root");
    assert!(control.read_original_local_frontier_v1().is_ok());
    std::fs::remove_file(&path).expect("simulate lost original WAL inode path");
    let mut observer = JoinedControlObserverProbe { calls: 0 };
    let pinned = SigningKey::from_bytes(&[77; 32]).verifying_key();
    let denial = port
        .verify_original_cns_control_independent_highwater_join_v1(
            &control,
            &mut observer,
            &pinned,
            "separate-control-observer",
        )
        .expect_err("a missing original WAL must deny before any remote claim");
    assert!(denial.contains("original Control WAL unavailable before join"));
    assert_eq!(observer.calls, 0);
    assert!(control.read_original_local_frontier_v1().is_err());
    assert!(
        !path.exists(),
        "read-only verification must not rebootstrap WAL"
    );
}

#[test]
fn signed_fresh_readback_is_checked_against_actual_runtime_host() {
    let key = SigningKey::from_bytes(&[42; 32]);
    let (runtime, plan, binding, intent, mut port) = fixture(false, true, key.clone(), key);
    let challenge = "bb".repeat(32);
    let original = runtime.topology_snapshot().expect("original CNS");
    let live = port
        .inspect_live(&binding.cns_id, &plan.scope_digest, &challenge)
        .expect("real host challenge");
    assert_eq!(live.route_digest, original.hierarchy_digest().to_string());
    port.verify_live(&live).expect("signed current runtime");
    let mut tampered = live.clone();
    tampered.artifact_digest = "ff".repeat(32);
    assert!(port.verify_live(&tampered).is_err());
    assert!(port.publish_once(&plan, &binding, &intent).is_err());
    assert_eq!(
        runtime
            .topology_snapshot()
            .expect("no authorized transition"),
        original,
    );
    assert!(
        port.read_original_commit(&intent.idempotency_key)
            .unwrap()
            .is_none()
    );
}

#[test]
fn stale_nonce_and_wrong_runtime_signer_fail_before_any_cutover() {
    let trusted = SigningKey::from_bytes(&[43; 32]);
    let (_, plan, binding, _, mut stale) = fixture(true, false, trusted.clone(), trusted.clone());
    assert!(
        stale
            .inspect_live(&binding.cns_id, &plan.scope_digest, &"cd".repeat(32))
            .is_err()
    );
    let (_, plan, binding, _, mut forged) =
        fixture(false, false, trusted, SigningKey::from_bytes(&[44; 32]));
    assert!(
        forged
            .inspect_live(&binding.cns_id, &plan.scope_digest, &"ab".repeat(32))
            .is_err()
    );
}

#[test]
fn preflight_pass_without_signed_successor_cannot_mutate_real_runtime() {
    let key = SigningKey::from_bytes(&[45; 32]);
    let (runtime, plan, binding, intent, mut port) = fixture(false, false, key.clone(), key);
    let before = runtime.topology_snapshot().expect("serving CNS");
    port.verify_preconditions(&plan, &intent)
        .expect("preflight allowed");
    assert!(
        port.publish_once(&plan, &binding, &intent).is_err(),
        "missing independently signed final-use grant must stop cutover",
    );
    assert_eq!(
        runtime
            .topology_snapshot()
            .expect("still serving predecessor"),
        before,
    );
    assert!(
        port.read_original_commit(&intent.idempotency_key)
            .unwrap()
            .is_none()
    );
}

#[test]
fn signed_live_route_and_positive_preflight_cannot_bypass_unbound_control_cutover_owner() {
    let key = SigningKey::from_bytes(&[52; 32]);
    let (runtime, plan, binding, intent, mut port) = fixture(false, false, key.clone(), key);
    let before = runtime
        .topology_snapshot()
        .expect("actual live predecessor");
    let route = port
        .inspect_live(&binding.cns_id, &plan.scope_digest, &"ab".repeat(32))
        .expect("signed route is independently observable");
    port.verify_live(&route).expect("valid signed read");
    port.verify_preconditions(&plan, &intent)
        .expect("separate preliminary admission");
    let denial = port
        .publish_once(&plan, &binding, &intent)
        .expect_err("no independent same-owner Control cutover transaction");
    assert!(
        denial.contains("no shared durable Control/Neuron cutover transaction"),
        "a good signature or preflight must not enable physical CNS dispatch"
    );
    assert_eq!(
        runtime.topology_snapshot().expect("serving state"),
        before,
        "no irreversible topology mutation may occur"
    );
    assert!(
        port.read_original_commit(&intent.idempotency_key)
            .expect("read-only original commit")
            .is_none()
    );
}

#[test]
#[allow(deprecated)]
fn signed_cns_and_control_commit_join_cannot_accept_opaque_wal_without_original_owner() {
    use codex_hepta_types::Digest32;
    use codex_hepta_types::Generation;
    use codex_hepta_types::NduSnapshotRefV1;
    use codex_hepta_types::StableId;

    let signer = SigningKey::from_bytes(&[57; 32]);
    let (runtime, _plan, _binding, _intent, mut port) =
        fixture(false, false, signer.clone(), signer);
    let before = runtime.topology_snapshot().expect("serving predecessor");

    let root = tempfile::tempdir().expect("independent Control state");
    std::fs::set_permissions(root.path(), std::fs::Permissions::from_mode(0o700))
        .expect("private Control directory");
    let frozen = NduSnapshotRefV1 {
        scope_id: StableId::new("scope-cns-control").expect("scope"),
        owner_id: StableId::new("ndu-owner").expect("owner"),
        generation: Generation::new(1).expect("generation"),
        route_fence: 1,
        revocation_epoch: 1,
        policy_digest: Digest32::of_bytes(b"policy"),
        snapshot_digest: Digest32::of_bytes(b"snapshot"),
        projection_head_digest: Digest32::of_bytes(b"projection"),
    };
    let path = root.path().join("control-ledger.wal");
    let control = NduPublicationOwnerV1::open_production(&path, frozen.clone(), Digest32::ZERO)
        .expect("durable Control owner");
    assert!(
        port.verify_original_cns_control_commit_v1(&control)
            .expect_err("no independently signed CNS receipt")
            .contains("original durable effect receipt is missing")
    );

    // The public Control interface must not accept a caller-controlled
    // callback that can manufacture unsigned CNS success. The legacy direct
    // route writer remains denied without a signed original-owner adapter.
    let mut next = frozen.clone();
    next.route_fence += 1;
    assert_eq!(
        control.publish_cutover(
            &frozen,
            Digest32::ZERO,
            next,
            Digest32::of_bytes(b"fixture-migrated"),
        ),
        Err(codex_hepta_control_plane::NduPublicationErrorV1::Unsupported)
    );
    assert_eq!(
        control
            .last_cns_original_receipt_binding()
            .expect("read-only Control frontier"),
        None
    );
    assert_eq!(
        control.verify_original_cns_receipt_binding(&[0x6f; 96]),
        Err(codex_hepta_control_plane::NduPublicationErrorV1::Stale)
    );
    assert!(
        port.verify_original_cns_control_commit_v1(&control)
            .expect_err("unsigned Control bytes cannot mint an original CNS effect")
            .contains("original durable effect receipt is missing")
    );
    assert_eq!(
        runtime
            .topology_snapshot()
            .expect("unchanged serving predecessor"),
        before
    );
}

#[test]
fn typed_cell_split_cutover_rejects_generic_non_split_mutations() {
    use codex_hepta_plasticity::TopologyCandidateKindV2;
    use codex_hepta_plasticity::TopologyCandidateV2;
    use codex_hepta_plasticity::TopologyChangeV2;
    use codex_hepta_plasticity::TopologyOperationV2;
    use codex_hepta_types::Digest32;
    use codex_hepta_types::StableId;

    let evidence = Digest32::of_bytes(b"typed-cell-split-evidence");
    let split_change = TopologyChangeV2 {
        module_id: StableId::new("organ.cell.split").expect("organ"),
        operation: TopologyOperationV2::Split,
        predecessor_digest: Some(evidence),
        candidate_digest: Some(evidence),
        capability_typing_digest: evidence,
        compatibility_plan_digest: evidence,
        lesion_ablation_digest: evidence,
        resource_review_digest: evidence,
        security_review_digest: evidence,
        migration_digest: evidence,
        rollback_digest: evidence,
        writer_handoff_digest: evidence,
        evidence_digest: evidence,
    };
    let typed = TopologyCandidateV2 {
        candidate_id: StableId::new("candidate.split").expect("candidate"),
        kind: TopologyCandidateKindV2::Update,
        changes: vec![split_change.clone()],
    };
    assert!(is_typed_cell_split_candidate_v1(&typed));

    let mut replacement = typed.clone();
    replacement.changes[0].operation = TopologyOperationV2::Replace;
    assert!(!is_typed_cell_split_candidate_v1(&replacement));

    let mut rewire = typed.clone();
    rewire.changes[0].operation = TopologyOperationV2::Rewire;
    assert!(!is_typed_cell_split_candidate_v1(&rewire));

    let mut no_change = typed.clone();
    no_change.kind = TopologyCandidateKindV2::NoChange;
    assert!(!is_typed_cell_split_candidate_v1(&no_change));

    let mut multiple = typed;
    multiple.changes.push(split_change);
    assert!(!is_typed_cell_split_candidate_v1(&multiple));
}

#[test]
fn valid_signed_live_route_cannot_bypass_missing_same_owner_control_prepare() {
    let key = SigningKey::from_bytes(&[52; 32]);
    let (runtime, plan, binding, intent, mut port) = fixture(false, false, key.clone(), key);
    let before = runtime.topology_snapshot().expect("actual predecessor");
    let signed = port
        .inspect_live(&binding.cns_id, &plan.scope_digest, &"ab".repeat(32))
        .expect("genuine signed current route");
    port.verify_live(&signed).expect("valid original signature");
    port.verify_preconditions(&plan, &intent)
        .expect("positive independent preflight");
    let denied = port
        .publish_once(&plan, &binding, &intent)
        .expect_err("Control did not durably prepare same-owner cutover");
    assert!(denied.contains("no shared durable Control/Neuron cutover transaction"));
    assert_eq!(
        runtime
            .topology_snapshot()
            .expect("unchanged serving route"),
        before,
        "a signed live readback cannot replace a Control transaction"
    );
    assert!(
        port.read_original_commit(&intent.idempotency_key)
            .expect("read original durable commit")
            .is_none(),
        "denied physical cutover cannot mint a positive commit receipt"
    );
}
