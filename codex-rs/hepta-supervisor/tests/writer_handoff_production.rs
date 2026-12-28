#![allow(
    clippy::expect_used,
    reason = "integration assertions and fixture setup must fail the test immediately"
)]

use std::fs::File;
use std::fs::OpenOptions;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_control_plane::RuntimeModuleAbiV1;
use codex_hepta_control_plane::RuntimeModulePromotionWitnessV1;
use codex_hepta_control_plane::RuntimeModuleRegistryError;
use codex_hepta_control_plane::RuntimeModuleRegistryV1;
use codex_hepta_control_plane::RuntimeModuleStateClassV1;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::ProductionAuthorityLease;
use codex_hepta_memory::ProductionAuthorityToken;
use codex_hepta_memory::ProductionAuthorityVerifier;
use codex_hepta_memory::ProductionDurableWriter;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_supervisor::DurableWriterHandoffJournalV1;
use codex_hepta_supervisor::WriterHandoffAdvanceV1;
use codex_hepta_supervisor::WriterHandoffPhaseV1;
use codex_hepta_supervisor::WriterHandoffPlanV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use tempfile::TempDir;

struct AllowVerifier;

impl ProductionAuthorityVerifier for AllowVerifier {
    fn verify(
        &self,
        _authority: &ProductionAuthorityLease,
        _expected_agent: &AgentId,
    ) -> Result<(), String> {
        Ok(())
    }
}

fn id(value: &str) -> StableId {
    StableId::new(value).expect("valid stable id")
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn owner() -> AgentId {
    AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2cde").expect("valid owner")
}

fn now_unix_seconds() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .expect("clock after epoch")
        .as_secs()
}

fn authority(agent: AgentId, owner_epoch: u64, label: &str) -> ProductionAuthorityLease {
    ProductionAuthorityLease::from_verified_parts(
        agent,
        Sha256Digest::for_bytes(format!("signed-grant:{label}").as_bytes()),
        /*authority_epoch*/ 9,
        owner_epoch,
        now_unix_seconds() + 3_600,
        ProductionAuthorityToken::from_verified_bytes(
            format!("opaque-supervisor-token:{label}").into_bytes(),
        )
        .expect("authority token"),
    )
    .expect("authority lease")
}

async fn store(temp: &TempDir) -> CognitiveStore {
    let root = temp.path().join("fleet");
    #[cfg(windows)]
    drop(codex_utils_path::open_private_state_directory(&root).expect("private fleet root"));
    std::fs::create_dir_all(&root).expect("fleet root");
    let fleet = HeptaFleetRoot::parse(root.canonicalize().expect("canonical fleet"))
        .expect("typed fleet root");
    CognitiveStore::open(&fleet.layout().agent(&owner()))
        .await
        .expect("cognitive store")
}

fn handoff_file(temp: &TempDir) -> File {
    OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .open(temp.path().join("writer-handoff.log"))
        .expect("handoff journal")
}

fn step(
    phase: WriterHandoffPhaseV1,
    label: &str,
    outbox_watermark: Option<u64>,
) -> WriterHandoffAdvanceV1 {
    WriterHandoffAdvanceV1 {
        phase,
        evidence_digest: digest(label),
        outbox_watermark,
        unknown_effect_count: 0,
    }
}

#[tokio::test]
async fn recovered_handoff_physically_fences_old_writer_before_successor_admission() {
    let temp = TempDir::new().expect("temp");
    let store = store(&temp).await;
    let owner = store.owner_agent_id().clone();
    let lease_id = "production:handoff:memory";
    let old_authority = authority(owner.clone(), /*owner_epoch*/ 4, "old");
    let old = ProductionDurableWriter::open(
        store.clone(),
        old_authority,
        &AllowVerifier,
        lease_id,
        /*generation*/ 1,
    )
    .await
    .expect("old writer");

    old.admit("occurrence:before-handoff", "memory.write", "payload-v1")
        .await
        .expect("old writer admission");
    old.rollback_occurrence("occurrence:before-handoff", "handoff-drain")
        .await
        .expect("drain old occurrence");

    let plan = WriterHandoffPlanV1 {
        operation_id: id("handoff.memory.production.v1"),
        domain_id: id("memory.cognitive"),
        source_writer: id("memory.writer.old"),
        target_writer: id("memory.writer.new"),
        old_generation: Generation::new(/*value*/ 1).expect("old generation"),
        new_generation: Generation::new(/*value*/ 2).expect("new generation"),
        authority_epoch: 9,
        migration_plan_digest: digest("migration-plan"),
        schema_digest: digest("schema"),
        rollback_predecessor_digest: digest("rollback-predecessor"),
    };
    let mut journal =
        DurableWriterHandoffJournalV1::create(handoff_file(&temp), plan).expect("create journal");
    journal
        .advance(step(
            WriterHandoffPhaseV1::AdmissionStopped,
            "admission-stopped",
            /*outbox_watermark*/ None,
        ))
        .expect("stop admission");
    journal
        .advance(step(WriterHandoffPhaseV1::Drained, "drained", Some(1)))
        .expect("record drain");

    old.release().await.expect("physically release old lease");
    journal
        .advance(step(
            WriterHandoffPhaseV1::OldWriterFenced,
            "old-writer-fenced",
            /*outbox_watermark*/ None,
        ))
        .expect("record old fence");

    let stale_old = old
        .admit("occurrence:stale-old", "memory.write", "must-not-commit")
        .await;
    assert!(
        stale_old.is_err(),
        "released predecessor handle must be rejected by the durable lease fence"
    );
    drop(old);
    let acknowledged = journal.checkpoint().clone();
    drop(journal);

    let mut recovered =
        DurableWriterHandoffJournalV1::recover_at_least(handoff_file(&temp), &acknowledged)
            .expect("recover handoff after old fence");
    assert_eq!(
        recovered.checkpoint().phase,
        WriterHandoffPhaseV1::OldWriterFenced
    );
    assert!(!recovered.checkpoint().old_writer_valid());
    assert!(!recovered.checkpoint().new_writer_admission_open());

    recovered
        .advance(step(
            WriterHandoffPhaseV1::Snapshotted,
            "snapshot",
            /*outbox_watermark*/ None,
        ))
        .expect("snapshot");
    recovered
        .advance(step(
            WriterHandoffPhaseV1::Migrated,
            "migrated",
            /*outbox_watermark*/ None,
        ))
        .expect("migrate");
    recovered
        .advance(step(
            WriterHandoffPhaseV1::Validated,
            "validated",
            /*outbox_watermark*/ None,
        ))
        .expect("validate");

    let successor = ProductionDurableWriter::open(
        store,
        authority(owner, /*owner_epoch*/ 5, "successor"),
        &AllowVerifier,
        lease_id,
        /*generation*/ 2,
    )
    .await
    .expect("successor writer after durable predecessor release");
    recovered
        .advance(step(
            WriterHandoffPhaseV1::NewWriterFenced,
            "new-writer-fenced",
            /*outbox_watermark*/ None,
        ))
        .expect("record successor fence");
    assert!(!recovered.checkpoint().new_writer_admission_open());

    recovered
        .advance(step(
            WriterHandoffPhaseV1::RoutePublished,
            "route-published",
            /*outbox_watermark*/ None,
        ))
        .expect("publish route");
    assert!(recovered.checkpoint().new_writer_admission_open());
    successor
        .admit("occurrence:after-handoff", "memory.write", "payload-v2")
        .await
        .expect("successor admission after route publication");
    let acknowledged_successor = successor
        .status("occurrence:after-handoff")
        .await
        .expect("acknowledged successor state");
    // The registry owns routing, not this database. Even authentic regression
    // evidence cannot prove that predecessor code can read successor state or
    // that the current writer has stopped. Keep its ordinary rollback shortcut
    // closed while actual successor acknowledgements remain under this fence.
    // This registry is an independent trusted-host fixture with its own module
    // and content identities. The handoff receipt is an opaque trusted witness
    // here; this does not validate its correspondence to those registry IDs.
    // The original distinct-writer handoff above remains unchanged. This check
    // only denies an unqualified stateful rollback and observes that its real
    // successor admission remains retained, not end-to-end module selection.
    let mut registry = RuntimeModuleRegistryV1::new();
    let mut abi = RuntimeModuleAbiV1 {
        module_id: id("memory.writer"),
        owner_id: id("memory.owner"),
        generation: Generation::new(1).expect("generation"),
        implementation_digest: digest("predecessor-code"),
        candidate_artifact_digest: digest("predecessor-code"),
        predecessor_generation: None,
        rollback_predecessor_digest: Digest32::ZERO,
        state_class: RuntimeModuleStateClassV1::Stateful,
        dependencies: Vec::new(),
        input_ports: Vec::new(),
        output_ports: Vec::new(),
        authoritative_domains: [id("memory.cognitive")].into_iter().collect(),
        effect_scope: Default::default(),
    };
    registry.register_candidate(abi.clone()).expect("old ABI");
    registry
        .activate_bootstrap(&abi.module_id, abi.generation)
        .expect("old route");
    abi.predecessor_generation = Some(abi.generation);
    abi.rollback_predecessor_digest = abi.implementation_digest;
    abi.generation = Generation::new(2).expect("generation");
    abi.implementation_digest = digest("successor-code");
    abi.candidate_artifact_digest = digest("successor-code");
    registry
        .register_candidate(abi.clone())
        .expect("successor ABI");
    registry
        .enter_shadow(&abi.module_id, abi.generation)
        .expect("shadow");
    registry
        .enter_canary(&abi.module_id, abi.generation)
        .expect("canary");
    registry
        .promote_after_handoff(
            &abi.module_id,
            abi.generation,
            RuntimeModulePromotionWitnessV1 {
                selection_digest: digest("fixture-selected-successor"),
                canary_digest: digest("fixture-canary"),
                handoff_digest: recovered.checkpoint().receipt_digest,
            },
        )
        .expect("successor route");
    let predecessor_generation = abi.predecessor_generation.expect("retained predecessor");
    let rollback_generation = Generation::new(/*value*/ 3).expect("generation");
    // Compare every public payload for this fixture plus the dispatch snapshot.
    // This is an in-memory observation, not a durable recovery checkpoint.
    let before = (
        registry.snapshot(),
        registry.active_generation(&abi.module_id),
        registry
            .record(&abi.module_id, predecessor_generation)
            .cloned(),
        registry.record(&abi.module_id, abi.generation).cloned(),
        registry
            .record(&abi.module_id, rollback_generation)
            .cloned(),
    );
    assert_eq!(
        registry.rollback_active_to_predecessor_content(
            &abi.module_id,
            abi.generation,
            rollback_generation,
            digest("regression-without-domain-compatibility"),
        ),
        Err(RuntimeModuleRegistryError::MissingWriterHandoff)
    );
    assert_eq!(
        (
            registry.snapshot(),
            registry.active_generation(&abi.module_id),
            registry
                .record(&abi.module_id, predecessor_generation)
                .cloned(),
            registry.record(&abi.module_id, abi.generation).cloned(),
            registry
                .record(&abi.module_id, rollback_generation)
                .cloned(),
        ),
        before
    );
    assert_eq!(
        successor
            .status("occurrence:after-handoff")
            .await
            .expect("retained acknowledgement"),
        acknowledged_successor
    );
    // A failed rollback must not reserve the next generation either.
    let mut next = abi.clone();
    next.predecessor_generation = Some(abi.generation);
    next.rollback_predecessor_digest = abi.implementation_digest;
    next.generation = rollback_generation;
    next.implementation_digest = digest("future-code");
    next.candidate_artifact_digest = next.implementation_digest;
    registry
        .register_candidate(next)
        .expect("rejected rollback leaves the next generation available");
    assert_eq!(
        registry.active_generation(&abi.module_id),
        Some(abi.generation)
    );
    recovered
        .advance(step(
            WriterHandoffPhaseV1::Retired,
            "retired",
            /*outbox_watermark*/ None,
        ))
        .expect("retire old writer");
}

#[tokio::test]
async fn recovered_same_module_handoff_retains_successor_ack_after_rejected_rollback() {
    let temp = TempDir::new().expect("temp");
    let store = store(&temp).await;
    let owner = store.owner_agent_id().clone();
    let lease_id = "production:handoff:memory";
    let old_authority = authority(owner.clone(), /*owner_epoch*/ 4, "old");
    let old = ProductionDurableWriter::open(
        store.clone(),
        old_authority,
        &AllowVerifier,
        lease_id,
        /*generation*/ 1,
    )
    .await
    .expect("old writer");

    old.admit("occurrence:before-handoff", "memory.write", "payload-v1")
        .await
        .expect("old writer admission");
    old.rollback_occurrence("occurrence:before-handoff", "handoff-drain")
        .await
        .expect("drain old occurrence");

    let plan = WriterHandoffPlanV1 {
        operation_id: id("handoff.memory.production.v1"),
        domain_id: id("memory.cognitive"),
        source_writer: id("memory.writer"),
        target_writer: id("memory.writer"),
        old_generation: Generation::new(/*value*/ 1).expect("old generation"),
        new_generation: Generation::new(/*value*/ 2).expect("new generation"),
        authority_epoch: 9,
        migration_plan_digest: digest("migration-plan"),
        schema_digest: digest("schema"),
        rollback_predecessor_digest: digest("predecessor-code"),
    };
    let mut journal =
        DurableWriterHandoffJournalV1::create(handoff_file(&temp), plan).expect("create journal");
    journal
        .advance(step(
            WriterHandoffPhaseV1::AdmissionStopped,
            "admission-stopped",
            /*outbox_watermark*/ None,
        ))
        .expect("stop admission");
    journal
        .advance(step(WriterHandoffPhaseV1::Drained, "drained", Some(1)))
        .expect("record drain");

    old.release().await.expect("physically release old lease");
    journal
        .advance(step(
            WriterHandoffPhaseV1::OldWriterFenced,
            "old-writer-fenced",
            /*outbox_watermark*/ None,
        ))
        .expect("record old fence");

    let stale_old = old
        .admit("occurrence:stale-old", "memory.write", "must-not-commit")
        .await;
    assert!(
        stale_old.is_err(),
        "released predecessor handle must be rejected by the durable lease fence"
    );
    drop(old);
    let acknowledged = journal.checkpoint().clone();
    drop(journal);

    let mut recovered =
        DurableWriterHandoffJournalV1::recover_at_least(handoff_file(&temp), &acknowledged)
            .expect("recover handoff after old fence");
    assert_eq!(
        recovered.checkpoint().phase,
        WriterHandoffPhaseV1::OldWriterFenced
    );
    assert!(!recovered.checkpoint().old_writer_valid());
    assert!(!recovered.checkpoint().new_writer_admission_open());

    recovered
        .advance(step(
            WriterHandoffPhaseV1::Snapshotted,
            "snapshot",
            /*outbox_watermark*/ None,
        ))
        .expect("snapshot");
    recovered
        .advance(step(
            WriterHandoffPhaseV1::Migrated,
            "migrated",
            /*outbox_watermark*/ None,
        ))
        .expect("migrate");
    recovered
        .advance(step(
            WriterHandoffPhaseV1::Validated,
            "validated",
            /*outbox_watermark*/ None,
        ))
        .expect("validate");

    let successor = ProductionDurableWriter::open(
        store,
        authority(owner, /*owner_epoch*/ 5, "successor"),
        &AllowVerifier,
        lease_id,
        /*generation*/ 2,
    )
    .await
    .expect("successor writer after durable predecessor release");
    recovered
        .advance(step(
            WriterHandoffPhaseV1::NewWriterFenced,
            "new-writer-fenced",
            /*outbox_watermark*/ None,
        ))
        .expect("record successor fence");
    assert!(!recovered.checkpoint().new_writer_admission_open());

    recovered
        .advance(step(
            WriterHandoffPhaseV1::RoutePublished,
            "route-published",
            /*outbox_watermark*/ None,
        ))
        .expect("publish route");
    assert!(recovered.checkpoint().new_writer_admission_open());
    successor
        .admit("occurrence:after-handoff", "memory.write", "payload-v2")
        .await
        .expect("successor admission after route publication");
    let acknowledged_successor = successor
        .status("occurrence:after-handoff")
        .await
        .expect("acknowledged successor state");
    // The registry owns routing, not this database. Even authentic regression
    // evidence cannot prove that predecessor code can read successor state or
    // that the current writer has stopped. Keep its ordinary rollback shortcut
    // closed while actual successor acknowledgements remain under this fence.
    // The registry fixture is a direct trusted-host boundary check, not an
    // end-to-end independently authenticated module-selection execution.
    let mut registry = RuntimeModuleRegistryV1::new();
    let mut abi = RuntimeModuleAbiV1 {
        module_id: id("memory.writer"),
        owner_id: id("memory.owner"),
        generation: Generation::new(1).expect("generation"),
        implementation_digest: digest("predecessor-code"),
        candidate_artifact_digest: digest("predecessor-code"),
        predecessor_generation: None,
        rollback_predecessor_digest: Digest32::ZERO,
        state_class: RuntimeModuleStateClassV1::Stateful,
        dependencies: Vec::new(),
        input_ports: Vec::new(),
        output_ports: Vec::new(),
        authoritative_domains: [id("memory.cognitive")].into_iter().collect(),
        effect_scope: Default::default(),
    };
    registry.register_candidate(abi.clone()).expect("old ABI");
    registry
        .activate_bootstrap(&abi.module_id, abi.generation)
        .expect("old route");
    abi.predecessor_generation = Some(abi.generation);
    abi.rollback_predecessor_digest = abi.implementation_digest;
    abi.generation = Generation::new(2).expect("generation");
    abi.implementation_digest = digest("successor-code");
    abi.candidate_artifact_digest = digest("successor-code");
    registry
        .register_candidate(abi.clone())
        .expect("successor ABI");
    registry
        .enter_shadow(&abi.module_id, abi.generation)
        .expect("shadow");
    registry
        .enter_canary(&abi.module_id, abi.generation)
        .expect("canary");
    registry
        .promote_after_handoff(
            &abi.module_id,
            abi.generation,
            RuntimeModulePromotionWitnessV1 {
                selection_digest: digest("fixture-selected-successor"),
                canary_digest: digest("fixture-canary"),
                handoff_digest: recovered.checkpoint().receipt_digest,
            },
        )
        .expect("successor route");
    let predecessor_generation = abi.predecessor_generation.expect("retained predecessor");
    let rollback_generation = Generation::new(/*value*/ 3).expect("generation");
    // Compare every public payload for this fixture plus the dispatch snapshot.
    // This is an in-memory observation, not a durable recovery checkpoint.
    let before = (
        registry.snapshot(),
        registry.active_generation(&abi.module_id),
        registry
            .record(&abi.module_id, predecessor_generation)
            .cloned(),
        registry.record(&abi.module_id, abi.generation).cloned(),
        registry
            .record(&abi.module_id, rollback_generation)
            .cloned(),
    );
    assert_eq!(
        registry.rollback_active_to_predecessor_content(
            &abi.module_id,
            abi.generation,
            rollback_generation,
            digest("regression-without-domain-compatibility"),
        ),
        Err(RuntimeModuleRegistryError::MissingWriterHandoff)
    );
    assert_eq!(
        (
            registry.snapshot(),
            registry.active_generation(&abi.module_id),
            registry
                .record(&abi.module_id, predecessor_generation)
                .cloned(),
            registry.record(&abi.module_id, abi.generation).cloned(),
            registry
                .record(&abi.module_id, rollback_generation)
                .cloned(),
        ),
        before
    );
    assert_eq!(
        successor
            .status("occurrence:after-handoff")
            .await
            .expect("retained acknowledgement"),
        acknowledged_successor
    );
    recovered
        .advance(step(
            WriterHandoffPhaseV1::Retired,
            "retired",
            /*outbox_watermark*/ None,
        ))
        .expect("retire old writer");
}
