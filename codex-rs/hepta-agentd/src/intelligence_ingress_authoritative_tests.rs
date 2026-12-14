use std::fmt::Debug;
use std::sync::Arc;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_intelligence::CanonicalBudgetV1;
use codex_hepta_intelligence::CanonicalIntelligenceRunRequestV1;
use codex_hepta_intelligence::CanonicalIntelligenceSnapshotV1;
use codex_hepta_intelligence::CanonicalSnapshotRequestV1;
use codex_hepta_intelligence::LegalActionCandidateSetRequestV1;
use codex_hepta_intelligence::LegalActionCandidateV1;
use codex_hepta_intelligence::OwnerBindingV1;
use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use super::AgentdIntelligenceInvocationV1;
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceInvocationProviderV1;

type FixtureResult<T> = Result<T, Box<dyn std::error::Error>>;

struct Fixture {
    _temp: tempfile::TempDir,
    identity: AgentdIdentity,
    record: RunStartRecordV1,
    request: CanonicalIntelligenceRunRequestV1,
}

fn fixture_value<T, E: Debug>(value: Result<T, E>) -> FixtureResult<T> {
    value.map_err(|error| std::io::Error::other(format!("{error:?}")).into())
}

fn fixture() -> FixtureResult<Fixture> {
    let temp = tempfile::tempdir()?;
    let root = temp.path().canonicalize()?;
    let fleet_root = root.join("fleet");
    let fleet = fixture_value(HeptaFleetRoot::parse(fleet_root.clone()))?;
    let agent_id = fixture_value(AgentId::parse("00000000-0000-4000-8000-000000000032"))?;
    let layout = fleet.layout().agent(&agent_id);
    let identity = AgentdIdentity {
        agent_id,
        spawn_generation: 2,
        home_root: layout.home_root().to_owned(),
        run_root: layout.run_root().to_owned(),
        fleet_root,
        workspace: root.join("work"),
        control_socket: root.join("control.sock"),
        app_server_socket: root.join("app.sock"),
        resources: ResourceBudget::local_default(),
        layout,
    };
    let mut record = crate::objective_runtime::test_run_start_record(
        "run.owner.binding",
        /*sequence*/ 1,
        RunStartObjectiveDispositionV1::Compiled,
    );
    record.snapshot.fence_digest =
        crate::state::objective_run_fence(&identity, record.snapshot.generation).parse()?;
    let owner_bindings = [
        "objective.compiler",
        "utility.ndu",
        "neuron.runtime",
        "prompt.optimizer",
        "intuition.policy",
        "context.compiler",
        "learning.eval",
    ]
    .into_iter()
    .enumerate()
    .map(|(index, owner)| -> FixtureResult<OwnerBindingV1> {
        Ok(OwnerBindingV1 {
            owner_id: fixture_value(StableId::new(owner))?,
            generation: fixture_value(Generation::new(index as u64 + 1))?,
            implementation_digest: Digest32::of_bytes(format!("{owner}:impl").as_bytes()),
            key_digest: Digest32::of_bytes(format!("{owner}:key").as_bytes()),
            key_epoch: index as u64 + 1,
        })
    })
    .collect::<FixtureResult<Vec<_>>>()?;
    let snapshot = fixture_value(CanonicalIntelligenceSnapshotV1::admit(
        CanonicalSnapshotRequestV1 {
            objective_digest: record.snapshot.objective_digest,
            authority_epoch: record.snapshot.authority_epoch,
            body_generation: fixture_value(Generation::new(record.snapshot.generation))?,
            configuration_digest: AgentdIntelligenceInvocationV1::configuration_digest(&record),
            revocation_frontier_digest: Digest32::of_bytes(b"fixture-revocation-frontier"),
            owner_bindings,
        },
    ))?;
    let request = CanonicalIntelligenceRunRequestV1 {
        run_id: record.snapshot.run_id.clone(),
        snapshot,
        legal_candidates: LegalActionCandidateSetRequestV1 {
            candidate_set_id: fixture_value(StableId::new("candidate-set.owner.binding"))?,
            state_digest: record.snapshot.objective_digest,
            generator_id: fixture_value(StableId::new("intelligence.control"))?,
            grammar_digest: Digest32::of_bytes(b"fixture-legal-grammar"),
            candidates: vec![LegalActionCandidateV1 {
                candidate_id: fixture_value(StableId::new("action.read"))?,
                support_digest: Digest32::of_bytes(b"fixture-action-support"),
            }],
            support_floor_ppm: 1,
        },
        budget: CanonicalBudgetV1 {
            total_micros: 70_000_000,
            objective_micros: 10_000_000,
            utility_micros: 10_000_000,
            neural_micros: 10_000_000,
            prompt_micros: 10_000_000,
            intuition_micros: 10_000_000,
            context_micros: 10_000_000,
            evaluation_micros: 10_000_000,
        },
    };
    Ok(Fixture {
        _temp: temp,
        identity,
        record,
        request,
    })
}

fn unexpected_owner<T>(_: &AgentdIdentity, _: &RunStartRecordV1) -> Result<T, AgentdError> {
    panic!("a refused request must stop before contacting another owner");
}

fn refusing_provider(
    request: CanonicalIntelligenceRunRequestV1,
) -> Arc<dyn AgentdIntelligenceInvocationProviderV1> {
    AgentdIntelligenceInvocationV1::authoritative_provider(
        move |_, _| Ok(request.clone()),
        unexpected_owner,
        unexpected_owner,
        unexpected_owner,
        unexpected_owner,
        unexpected_owner,
        unexpected_owner,
        unexpected_owner,
    )
}

#[test]
fn unavailable_request_owner_does_not_contact_other_owners() -> FixtureResult<()> {
    let f = fixture()?;
    let provider = AgentdIntelligenceInvocationV1::authoritative_provider(
        |_, _| {
            Err(AgentdError::Invalid(
                "request owner unavailable".to_string(),
            ))
        },
        unexpected_owner,
        unexpected_owner,
        unexpected_owner,
        unexpected_owner,
        unexpected_owner,
        unexpected_owner,
        unexpected_owner,
    );
    assert!(matches!(
        provider.build(&f.identity, &f.record),
        Err(AgentdError::Invalid(reason)) if reason == "request owner unavailable"
    ));
    Ok(())
}

#[test]
fn mismatched_request_identity_does_not_contact_other_owners() -> FixtureResult<()> {
    let mut f = fixture()?;
    f.request.run_id = fixture_value(StableId::new("run.owner.other"))?;
    let provider = refusing_provider(f.request);
    assert!(matches!(
        provider.build(&f.identity, &f.record),
        Err(AgentdError::Invalid(reason))
            if reason == "canonical intelligence invocation does not match the durable RunStart identity"
    ));
    Ok(())
}

#[test]
fn changed_record_configuration_does_not_contact_other_owners() -> FixtureResult<()> {
    let mut f = fixture()?;
    f.record.snapshot.model_tuple_digest = Digest32::of_bytes(b"different-recorded-model");
    let provider = refusing_provider(f.request);
    assert!(matches!(
        provider.build(&f.identity, &f.record),
        Err(AgentdError::Invalid(reason))
            if reason == "canonical intelligence configuration does not match the durable RunStart"
    ));
    Ok(())
}

#[test]
fn matching_request_and_configuration_reach_the_objective_owner() -> FixtureResult<()> {
    let f = fixture()?;
    let provider = AgentdIntelligenceInvocationV1::authoritative_provider(
        move |_, _| Ok(f.request.clone()),
        |_, _| Err(AgentdError::Invalid("objective owner reached".to_string())),
        unexpected_owner,
        unexpected_owner,
        unexpected_owner,
        unexpected_owner,
        unexpected_owner,
        unexpected_owner,
    );
    assert!(matches!(
        provider.build(&f.identity, &f.record),
        Err(AgentdError::Invalid(reason)) if reason == "objective owner reached"
    ));
    Ok(())
}
