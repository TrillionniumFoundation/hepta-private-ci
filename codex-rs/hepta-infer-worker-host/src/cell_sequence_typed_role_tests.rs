use super::*;
use codex_hepta_neuron::CellFamilyV1;
use codex_hepta_neuron::CellRoleKernelV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::CellCapabilityProfileV1;
use codex_hepta_types::CellDefinitionV2;
use codex_hepta_types::CellPersistenceClassV1;
use codex_hepta_types::CellRoleMetricProfileV1;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellUpdateModeV1;

type RoleSpec = CellJournalPartitionV1<CellRoleKernelV1<SparseConfig>>;

fn role_spec(
    reader: &CellSequenceTypedReaderV1<'_>,
    legacy: &CellSequenceReaderV1<'_>,
    slot: usize,
    family: CellFamilyV1,
    role: CellRoleV1,
) -> issuer::Result<RoleSpec> {
    let scope = typed_scope(&format!("role-{slot}"));
    let mut base = definition(legacy);
    base.cell_id = scope.cell_id.clone();
    base.runtime = profile_runtime(reader.profile(), 1, base.native.digest()?);
    let profile = CellRoleMetricProfileV1::standard_for_role(
        role, d("objective"), d("unchanged baseline"), d("comparison"), d("future window"),
    );
    let capability = CellCapabilityProfileV1 {
        role,
        observation_schema_digest: d("observations"),
        output_schema_digest: d("output"),
        state_schema_digest: base.state_schema_digest,
        input_port_digest: d("input port"),
        output_port_digest: d("output port"),
        termination_port_digest: d("terminal port"),
        owner_module: id("fixture-proposer"),
        persistence_class: CellPersistenceClassV1::Checkpointed,
        update_mode: CellUpdateModeV1::OutcomeProposal,
        fallback_role: None,
        objective_digest: profile.objective_digest,
        resource_budget_digest: d("declared budget"),
        evaluation_profile_digest: profile.content_digest()?,
        authority: AuthorityPosture::DENY_ALL,
    };
    let descriptor = CellDefinitionV2 {
        cell_id: base.cell_id.clone(),
        generation: base.runtime.generation,
        scope_digest: scope.digest(),
        lineage_digest: d("fixture lineage"),
        role,
        owner_module: capability.owner_module.clone(),
        capability_profile: capability,
        parameter_bundle_digest: base.bundle_digest,
        state_schema_digest: base.state_schema_digest,
        port_abi_digest: d("port abi"),
        objective_digest: profile.objective_digest,
        fallback_role: None,
        evidence_owner: id("independent-fixture-observer"),
        authority: AuthorityPosture::DENY_ALL,
    };
    Ok(CellJournalPartitionV1 {
        definition: base.bind_role(family, &scope, descriptor, profile)?,
        scope,
        source_frontier: d("source-frontier"),
        writer_epoch: 1,
    })
}

#[tokio::test]
async fn seven_role_families_use_the_real_typed_reader_and_keep_original_partition_retry()
    -> issuer::Result<()>
{
    let expiry = unix_ms()? + 600_000;
    let base = admitted_provider(1, vec![Q, 0, 0, Q], expiry);
    let reader = CellSequenceTypedReaderV1::global(&base, 5, 0, d("source-frontier"))?;
    let legacy = CellSequenceReaderV1::bind(
        &base, CellSequenceReadoutV1::new(5, 0)?, d("source-frontier"),
    )?;
    let pairs = [
        (CellFamilyV1::Perception, CellRoleV1::Representation),
        (CellFamilyV1::Memory, CellRoleV1::MemoryRead),
        (CellFamilyV1::Prediction, CellRoleV1::Predictor),
        (CellFamilyV1::Control, CellRoleV1::Decision),
        (CellFamilyV1::Action, CellRoleV1::ActionProposal),
        (CellFamilyV1::Verification, CellRoleV1::Evaluator),
        (CellFamilyV1::Learning, CellRoleV1::Plasticity),
    ];
    let table = pairs.iter().enumerate().map(|(i, &(family, role))|
        role_spec(&reader, &legacy, i, family, role)
    ).collect::<issuer::Result<Vec<_>>>()?;
    let files = PopulationFiles::new()?;
    let mut run = files.open(table.clone())?;
    let mut original = None;
    for (spec, &(family, role)) in table.iter().zip(&pairs) {
        assert_eq!(run.role_for(&spec.scope)?, Some((family, role)));
        let input = typed_input(&reader, spec, "original", 10);
        let (host, receipt) = execute_global(&mut run, &reader, input.clone(), 1, expiry).await?;
        assert_eq!(receipt.representation.drive_q24, vec![10_485_760, 0, 0, 0, 0]);
        assert_eq!(receipt.representation.prediction_q24, vec![0; 5]);
        assert!(!receipt.authority.grants_any());
        assert_eq!(run.snapshot(&spec.scope)?.revision, 1);
        if original.is_none() {
            original = Some((host, input, receipt));
        }
    }
    // This establishes shared mechanism/role binding, not seven learned
    // algorithms or any outcome/role-metric qualification.
    let retained = files.bytes()?;
    drop(run);
    let mut run = files.open(table)?;
    let (host, input, receipt) = original.expect("first real role receipt");
    let numerical = original_bytes(&host)?;
    fs::remove_file(host.root.path().join("feature.sock"))?;
    let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
    let caller = typed_host(authorizer, &host, 1)?;
    let control = host.control();
    assert_eq!(caller.recover_typed_cell_step(
        &mut run, &reader, &host.context, &control, input,
        || panic!("original role retry after other partitions needs no new clock"),
    )?, receipt);
    assert!(tokio::time::timeout(Duration::from_millis(50), listener.accept()).await.is_err());
    assert_eq!(files.bytes()?, retained);
    assert_eq!(original_bytes(&host)?, numerical);
    Ok(())
}
