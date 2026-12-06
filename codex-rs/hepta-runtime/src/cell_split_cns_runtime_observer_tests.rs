#[test]
fn orphan_control_cns_read_only_requires_real_original_begin() {
    let signer = SigningKey::from_bytes(&[42; 32]);
    let (runtime, plan, _binding, _intent, mut port) = fixture(false, true, signer.clone(), signer);
    let before = runtime.topology_snapshot().expect("serving predecessor");
    let root = tempfile::Builder::new()
        .tempdir_in(
            std::env::temp_dir()
                .canonicalize()
                .expect("canonical temp root"),
        )
        .expect("private orphan audit root");
    std::fs::set_permissions(root.path(), std::fs::Permissions::from_mode(0o700))
        .expect("private Control root");
    let wal = root.path().join("no-original-begin.wal");
    let (parent, child) = orphan_control_snapshots(&plan);
    let control = NduPublicationOwnerV1::open_production(&wal, parent.clone(), Digest32::ZERO)
        .expect("original fsynced Control G");
    drop(control);

    let original_wal = std::fs::read(&wal).expect("original immutable WAL");
    let result =
        port.inspect_orphan_control_and_signed_cns_v1(&wal, &parent, &child, Digest32::ZERO);
    assert!(
        result
            .expect_err("no orphan B means no CNS evidence can qualify")
            .contains("original Control orphan Begin unavailable")
    );
    assert!(port.witness.signed_history.is_none());
    assert_eq!(
        port.witness.original_commit_reads, 0,
        "missing original Control B must deny before remote CNS commit RPC",
    );
    assert_eq!(
        port.witness.live_route_reads, 0,
        "missing original B cannot trigger even a signed serving route RPC",
    );
    assert_eq!(std::fs::read(&wal).unwrap(), original_wal);
    assert_eq!(runtime.topology_snapshot().unwrap(), before);
}

#[test]
fn orphan_control_cns_read_only_rejects_unfrozen_successor_before_any_rpc() {
    let signer = SigningKey::from_bytes(&[42; 32]);
    let (runtime, plan, _binding, _intent, mut port) = fixture(false, true, signer.clone(), signer);
    let before = runtime.topology_snapshot().expect("serving predecessor");
    let (parent, mut child) = orphan_control_snapshots(&plan);
    // This is not the canonical generation from the selected Split plan.
    child.generation = Generation::new(plan.child_generation + 1).expect("invalid child");
    let result = port.inspect_orphan_control_and_signed_cns_v1(
        std::path::Path::new("/nonexistent/never-open-original-control.wal"),
        &parent,
        &child,
        Digest32::ZERO,
    );
    assert_eq!(
        result.expect_err("unfrozen child cannot identify original Control B"),
        "orphan Control lineage is not bound to frozen split"
    );
    assert!(port.witness.signed_history.is_none());
    assert_eq!(
        port.witness.original_commit_reads, 0,
        "wrong NDU child must deny before querying durable CNS owner",
    );
    assert_eq!(
        port.witness.live_route_reads, 0,
        "wrong NDU child must deny before external signed route reads",
    );
    assert_eq!(runtime.topology_snapshot().unwrap(), before);
}

#[test]
fn orphan_control_cns_read_only_rejects_revision_race_inside_signed_route_rpc() {
    let signer = SigningKey::from_bytes(&[42; 32]);
    let (runtime, plan, binding, intent, mut port) =
        fixture(false, true, signer.clone(), signer.clone());
    let before = runtime
        .topology_snapshot()
        .expect("original serving runtime");
    // SYNTHETIC historical signed CNS proof: no real Control B/C, cutover,
    // Final-use grant, or independent production signer is exercised here.
    let mut historical = CellSplitCnsRuntimeCommitV1 {
        idempotency_key: intent.idempotency_key.clone(),
        cns_id: binding.cns_id.clone(),
        predecessor_route_digest: binding.predecessor_route_digest.clone(),
        successor_route_digest: binding.successor_route_digest.clone(),
        predecessor_generation: plan.parent_generation,
        successor_generation: plan.child_generation,
        authority_epoch: binding.authority_epoch,
        committed_sequence: 11,
        original_runtime_receipt_bytes: Vec::new(),
        original_runtime_signature_bytes: Vec::new(),
    };
    let bytes = CellSplitCnsRuntimeAttestationV1::for_commit(&plan, &historical)
        .canonical_bytes()
        .expect("test-only CNS attestation");
    historical.original_runtime_signature_bytes = signer.sign(&bytes).to_bytes().to_vec();
    historical.original_runtime_receipt_bytes = bytes;
    port.witness.signed_history = Some(historical.clone());
    port.witness.durable_sequence = 11;

    let stable = port
        .signed_route_with_current_original_commit(&historical)
        .expect("test-only signed parent route with stable CNS revision");
    assert_eq!(stable.generation, plan.parent_generation);
    assert_eq!(port.witness.durable_sequence, 11);
    let original_reads = port.witness.original_commit_reads;
    // A new CNS durable revision during the RPC does not have to change
    // route generation, artifact, signature validity or route digest.
    port.witness.advance_durable_sequence_on_signed_route = true;
    let error = port
        .signed_route_with_current_original_commit(&historical)
        .expect_err("post-route revision must invalidate old original receipt");
    assert!(
        error.contains("current durable frontier"),
        "original CNS revision changed but the read-only join accepted it: {error}"
    );
    assert_eq!(port.witness.durable_sequence, 12);
    assert!(port.witness.original_commit_reads > original_reads);
    assert_eq!(runtime.topology_snapshot().unwrap(), before);
}

#[test]
fn direct_original_cns_receipt_refuses_replay_after_durable_frontier_advance() {
    let signer = SigningKey::from_bytes(&[42; 32]);
    let (runtime, plan, binding, intent, mut port) =
        fixture(false, true, signer.clone(), signer.clone());
    let before = runtime
        .topology_snapshot()
        .expect("original serving runtime");
    // A synthetic historically signed record exercises verification ONLY;
    // this fixture never runs a physical cutover or creates Control Commit.
    let mut historical = CellSplitCnsRuntimeCommitV1 {
        idempotency_key: intent.idempotency_key.clone(),
        cns_id: binding.cns_id.clone(),
        predecessor_route_digest: binding.predecessor_route_digest.clone(),
        successor_route_digest: binding.successor_route_digest.clone(),
        predecessor_generation: plan.parent_generation,
        successor_generation: plan.child_generation,
        authority_epoch: binding.authority_epoch,
        committed_sequence: 11,
        original_runtime_receipt_bytes: Vec::new(),
        original_runtime_signature_bytes: Vec::new(),
    };
    let bytes = CellSplitCnsRuntimeAttestationV1::for_commit(&plan, &historical)
        .canonical_bytes()
        .expect("canonical historical attestation");
    historical.original_runtime_signature_bytes = signer.sign(&bytes).to_bytes().to_vec();
    historical.original_runtime_receipt_bytes = bytes;
    port.witness.signed_history = Some(historical.clone());

    port.witness.durable_sequence = 12;
    assert!(
        port.verify_original_commit(&historical).is_err(),
        "a newer original CNS revision must fence even a valid old signature"
    );
    port.witness.durable_sequence = 11;
    assert!(
        port.verify_original_commit(&historical).is_ok(),
        "same original revision authenticates the historical record only"
    );
    port.witness.advance_durable_sequence_after_read = true;
    assert!(
        port.verify_original_commit(&historical).is_err(),
        "CNS frontier drift between readbacks must fence stale original proof"
    );
    assert_eq!(
        runtime.topology_snapshot().expect("unchanged serving host"),
        before
    );
}

#[test]
fn independent_control_observer_uses_fresh_signed_original_highwater_without_mutation() {
    let runtime_signer = SigningKey::from_bytes(&[42; 32]);
    let (_runtime, plan, _binding, _intent, mut port) =
        fixture(false, true, runtime_signer.clone(), runtime_signer.clone());
    let root = tempfile::tempdir().expect("private Control test directory");
    std::fs::set_permissions(root.path(), std::fs::Permissions::from_mode(0o700))
        .expect("private test Control root");
    let path = root.path().join("original-control.wal");
    let snapshot = independent_control_snapshot(&plan);
    let checkpoint = Digest32::of_bytes(b"initial-verified-model-checkpoint");
    let control = NduPublicationOwnerV1::open_production(&path, snapshot.clone(), checkpoint)
        .expect("actual original signed Control journal");
    let original_wal = std::fs::read(&path).expect("fsynced original WAL");
    let signed_owner = SigningKey::from_bytes(&[77; 32]);
    let observer_key = signed_owner.verifying_key();
    let mut observer = IndependentControlWitnessFixture {
        stored: control
            .read_original_local_frontier_v1()
            .expect("real original WAL replay"),
        signer: signed_owner,
        plan_digest: plan.digest().unwrap(),
        observer_id: "separate-control-observer".into(),
        fault: IndependentControlWitnessFault::None,
    };
    assert_eq!(
        port.verify_independent_control_highwater_v1(
            &control,
            &mut observer,
            &observer_key,
            "separate-control-observer",
        ),
        Ok(()),
        "matching independent signed high-water qualifies read-only evidence"
    );
    assert_eq!(std::fs::read(&path).unwrap(), original_wal);

    // Two independently fsynced Control frontiers may carry the SAME NDU
    // snapshot while model checkpoint CAS advances the original WAL.
    control
        .compare_and_publish_checkpoint(
            &snapshot,
            Digest32::of_bytes(b"fresh-read"),
            Digest32::of_bytes(b"verified-tick"),
            checkpoint,
            Digest32::of_bytes(b"new-checkpoint"),
        )
        .expect("real original journal commit");
    assert!(
        port.verify_independent_control_highwater_v1(
            &control,
            &mut observer,
            &observer_key,
            "separate-control-observer",
        )
        .is_err(),
        "an old signed high-water must not bless newer/rolled-back Control state"
    );
    assert!(
        control.current().is_ok(),
        "Observer denial cannot mutate Control"
    );
}

#[test]
fn independent_control_observer_rejects_replayed_nonce_wrong_scope_or_forged_signer() {
    let runtime_signer = SigningKey::from_bytes(&[42; 32]);
    let (_runtime, plan, _binding, _intent, mut port) =
        fixture(false, true, runtime_signer.clone(), runtime_signer.clone());
    let root = tempfile::tempdir().expect("private Control test directory");
    std::fs::set_permissions(root.path(), std::fs::Permissions::from_mode(0o700))
        .expect("private Control fixture");
    let path = root.path().join("observer-negative.wal");
    let control = NduPublicationOwnerV1::open_production(
        &path,
        independent_control_snapshot(&plan),
        Digest32::of_bytes(b"verified-checkpoint"),
    )
    .expect("original Control fixture");
    let observer_signer = SigningKey::from_bytes(&[77; 32]);
    let pin = observer_signer.verifying_key();
    let mut observer = IndependentControlWitnessFixture {
        stored: control.read_original_local_frontier_v1().unwrap(),
        signer: observer_signer,
        plan_digest: plan.digest().unwrap(),
        observer_id: "separate-control-observer".into(),
        fault: IndependentControlWitnessFault::None,
    };
    assert!(
        port.verify_independent_control_highwater_v1(
            &control,
            &mut observer,
            &runtime_signer.verifying_key(),
            "separate-control-observer"
        )
        .is_err(),
        "CNS signer must never double as independent Observer"
    );
    assert!(
        port.verify_independent_control_highwater_v1(
            &control,
            &mut observer,
            &SigningKey::from_bytes(&[99; 32]).verifying_key(),
            "separate-control-observer"
        )
        .is_err(),
        "untrusted signer must never qualify original Control WAL"
    );
    for fault in [
        IndependentControlWitnessFault::ReplayedChallenge,
        IndependentControlWitnessFault::WrongStoredSequence,
        IndependentControlWitnessFault::WrongScope,
        IndependentControlWitnessFault::WrongPlan,
        IndependentControlWitnessFault::CorruptedSignature,
    ] {
        observer.fault = fault;
        assert!(
            port.verify_independent_control_highwater_v1(
                &control,
                &mut observer,
                &pin,
                "separate-control-observer"
            )
            .is_err(),
            "signed but stale, replayed or malformed external high-water denied"
        );
    }
    assert!(control.current().is_ok());
}
