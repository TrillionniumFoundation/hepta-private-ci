//! Actual signed ingress -> durable publication -> borrowed provider handoff.
//! The observer deliberately stops before constructing the other six owners;
//! this test never supplies a synthetic canonical Ready result.

use std::collections::VecDeque;
use std::sync::Arc;
use std::sync::Mutex;
use std::time::Duration;

use codex_hepta_intelligence::CanonicalIntelligenceError;
use codex_hepta_intelligence::CanonicalIntelligenceSnapshotV1;
use codex_hepta_intelligence::CanonicalSnapshotRequestV1;
use codex_hepta_intelligence::OwnerBindingV1;
use codex_hepta_learning_ledger::RunStartAppendDisposition;
use codex_hepta_learning_ledger::RunStartAppendReceipt;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_objective::ObjectiveAdmissionContextV1;
use codex_hepta_objective::ObjectiveAdmissionProfileV1;
use codex_hepta_objective::ObjectiveSourceEnvelopeV1;
use codex_hepta_objective::decode_admission_profile_json_v1;
use codex_hepta_objective::decode_source_envelope_json_v1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

use super::Fixture;
use super::attach;
use super::digest;
use super::id;
use super::profile_json;
use super::request;
use super::sign_request;
use crate::AgentdAuthenticatedObjectiveHandoffV1;
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceInvocationProviderV1;
use crate::AgentdIntelligenceInvocationV1;
use crate::AgentdIntelligenceProductError;
use crate::AgentdIntelligenceProductRunnerV1;
use crate::AgentdObjectiveInputOwnerV1;
use crate::IntelligenceAuthorityVerifierV1;
use crate::ObjectiveInputCapacityV1;
use crate::authbus_ingress::now_ms;
use crate::intuition_policy_serving::ServingProfile;

const STOP_BEFORE_OTHER_OWNERS: &str = "objective handoff observed; other owners unavailable";

#[path = "intelligence_invocation_deadline_tests.rs"]
mod deadlines;

#[derive(Clone, Debug, Eq, PartialEq)]
struct ObservedHandoff {
    owner: AgentdIdentity,
    record: RunStartRecordV1,
    publication: RunStartAppendReceipt,
    envelope: ObjectiveSourceEnvelopeV1,
    profile: ObjectiveAdmissionProfileV1,
    context: ObjectiveAdmissionContextV1,
}

#[derive(Default)]
struct SourceObserver {
    observations: Mutex<Vec<ObservedHandoff>>,
}

impl AgentdIntelligenceInvocationProviderV1 for SourceObserver {
    fn build(
        &self,
        identity: &AgentdIdentity,
        objective: &AgentdAuthenticatedObjectiveHandoffV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        objective
            .require_exact_inputs(
                identity,
                objective.envelope(),
                objective.profile(),
                objective.context(),
            )
            .expect("the actual owner inputs match");
        assert_eq!(objective.authority(), AuthorityPosture::DENY_ALL);

        // These are full-value checks. Unchanged caller-supplied digests cannot
        // hide a changed envelope field, profile field or current clock.
        let mut envelope = objective.envelope().clone();
        envelope.locale.push_str("-changed");
        assert!(
            objective
                .require_exact_inputs(
                    identity,
                    &envelope,
                    objective.profile(),
                    objective.context()
                )
                .is_err()
        );
        let mut profile = objective.profile().clone();
        profile.maximum_source_age_micros -= 1;
        assert!(
            objective
                .require_exact_inputs(
                    identity,
                    objective.envelope(),
                    &profile,
                    objective.context()
                )
                .is_err()
        );
        let mut context = objective.context().clone();
        context.now_unix_micros += 1;
        assert!(
            objective
                .require_exact_inputs(
                    identity,
                    objective.envelope(),
                    objective.profile(),
                    &context
                )
                .is_err()
        );
        let mut other_owner = identity.clone();
        other_owner.spawn_generation += 1;
        assert!(
            objective
                .require_exact_inputs(
                    &other_owner,
                    objective.envelope(),
                    objective.profile(),
                    objective.context(),
                )
                .is_err()
        );

        self.observations
            .lock()
            .expect("observations")
            .push(ObservedHandoff {
                owner: objective.owner().clone(),
                record: objective.record().clone(),
                publication: objective.publication().clone(),
                envelope: objective.envelope().clone(),
                profile: objective.profile().clone(),
                context: objective.context().clone(),
            });
        Err(AgentdError::Invalid(STOP_BEFORE_OTHER_OWNERS.to_string()))
    }
}

#[tokio::test]
async fn signed_objective_handoff_keeps_exact_inputs_retry_and_pre_owner_rejection() {
    let fixture = Fixture::with_profile(ServingProfile::Development).await;
    let identity = fixture.state.identity();
    let owner = Arc::new(
        AgentdObjectiveInputOwnerV1::new(
            identity.agent_id.clone(),
            identity.spawn_generation,
            ObjectiveInputCapacityV1 {
                maximum_records: 8,
                maximum_objective_bytes: 1_048_576,
            },
        )
        .unwrap(),
    );
    let observer = Arc::new(SourceObserver::default());
    // No authority file is fabricated. The observer must return before the
    // runner accesses it or invokes any of the remaining owner algorithms.
    let unavailable_authority = identity
        .home_root
        .join("unconfigured-intelligence-authority.json");
    let runner = AgentdIntelligenceProductRunnerV1::new(
        unavailable_authority.clone(),
        IntelligenceAuthorityVerifierV1 {
            signer_id: "unconfigured.intelligence.owner".to_string(),
            verifying_key: fixture.key.verifying_key().to_bytes(),
        },
    )
    .unwrap();
    assert!(
        fixture
            .state
            .intelligence_product
            .set(Arc::new(runner))
            .is_ok()
    );
    assert!(
        fixture
            .state
            .intelligence_invocation
            .set(observer.clone())
            .is_ok()
    );
    let (client, cancellation, task) = attach(&fixture, Arc::clone(&owner)).await;
    let valid = request(&fixture, 1, &["read"]);
    let expected_envelope =
        decode_source_envelope_json_v1(valid.body.source_envelope_json.as_bytes()).unwrap();
    let expected_profile = decode_admission_profile_json_v1(&profile_json()).unwrap();

    let first_start = now_ms().unwrap() * 1_000;
    let error = client
        .objective_start(valid.clone())
        .await
        .expect_err("other owners unavailable");
    let first_end = now_ms().unwrap() * 1_000;
    assert!(error.to_string().contains(STOP_BEFORE_OTHER_OWNERS));
    let first = observer.observations.lock().unwrap()[0].clone();
    let durable = owner.get(&id(&valid.body.run_id)).unwrap().unwrap();
    assert_eq!(&first.owner, identity);
    assert_eq!(first.envelope, expected_envelope);
    assert_eq!(first.profile, expected_profile);
    assert_eq!(&first.record, durable.record());
    assert_eq!(first.publication.record_digest, durable.record_digest());
    assert_eq!(first.publication.chain_digest, durable.chain_digest());
    assert_eq!(
        first.publication.disposition,
        RunStartAppendDisposition::Appended
    );
    assert!((first_start..=first_end).contains(&first.context.now_unix_micros));
    assert_ne!(
        first.context.now_unix_micros,
        first.record.admission.observed_at_unix_micros
    );

    tokio::time::sleep(Duration::from_millis(2)).await;
    let retry_start = now_ms().unwrap() * 1_000;
    let error = client
        .objective_start(valid.clone())
        .await
        .expect_err("still no other owners");
    let retry_end = now_ms().unwrap() * 1_000;
    assert!(error.to_string().contains(STOP_BEFORE_OTHER_OWNERS));
    let retry = observer.observations.lock().unwrap()[1].clone();
    assert_eq!(retry.record, first.record);
    assert_eq!(retry.envelope, first.envelope);
    assert_eq!(retry.profile, first.profile);
    let mut expected_publication = first.publication.clone();
    expected_publication.disposition = RunStartAppendDisposition::IdempotentReplay;
    assert_eq!(retry.publication, expected_publication);
    assert!((retry_start..=retry_end).contains(&retry.context.now_unix_micros));
    assert!(retry.context.now_unix_micros > first.context.now_unix_micros);
    let mut expected_context = first.context.clone();
    expected_context.now_unix_micros = retry.context.now_unix_micros;
    assert_eq!(retry.context, expected_context);

    let mut changed_replay = valid;
    changed_replay.body.runtime_body_digest = digest("changed authenticated replay").to_string();
    sign_request(&fixture, &mut changed_replay);
    assert!(client.objective_start(changed_replay).await.is_err());
    let mut unsigned = request(&fixture, 2, &["read"]);
    unsigned.body.runtime_body_digest = digest("unsigned changed body").to_string();
    assert!(client.objective_start(unsigned).await.is_err());
    let mut wrong_generation = request(&fixture, 3, &["read"]);
    wrong_generation.body.spawn_generation += 1;
    sign_request(&fixture, &mut wrong_generation);
    assert!(client.objective_start(wrong_generation).await.is_err());
    let mut expired = request(&fixture, 4, &["read"]);
    expired.expires_at_ms = now_ms().unwrap().saturating_sub(1);
    sign_request(&fixture, &mut expired);
    assert!(client.objective_start(expired).await.is_err());
    fixture.trust(/*revoked*/ true);
    assert!(
        client
            .objective_start(request(&fixture, 5, &["read"]))
            .await
            .is_err()
    );
    assert_eq!(observer.observations.lock().unwrap().len(), 2);
    assert_eq!(owner.get(&id("run.capture.1")).unwrap(), Some(durable));
    let run_state = fixture.state.run_state_snapshot("run.capture.1").unwrap();
    assert_eq!(run_state.active_run_count, 0);
    assert!(!unavailable_authority.exists());
    cancellation.cancel();
    task.await.unwrap().unwrap();
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum ReturnedObjectiveInputs {
    Envelope,
    Profile,
    Context,
    Exact,
}

struct ReturningInvocationProvider {
    pending: Mutex<
        VecDeque<(
            ReturnedObjectiveInputs,
            AgentdIntelligenceInvocationV1,
            Vec<OwnerBindingV1>,
        )>,
    >,
    returned: Mutex<Vec<ReturnedObjectiveInputs>>,
}

impl AgentdIntelligenceInvocationProviderV1 for ReturningInvocationProvider {
    fn build(
        &self,
        _identity: &AgentdIdentity,
        objective: &AgentdAuthenticatedObjectiveHandoffV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        let (replacement, mut invocation, owners) = self
            .pending
            .lock()
            .expect("pending fixture invocations")
            .pop_front()
            .expect("one fixture for each signed request");
        let durable = &objective.record().snapshot;
        let generation = Generation::new(durable.generation).expect("real Running generation");
        invocation.request.run_id = durable.run_id.clone();
        invocation.request.snapshot =
            CanonicalIntelligenceSnapshotV1::admit(CanonicalSnapshotRequestV1 {
                objective_digest: durable.objective_digest,
                authority_epoch: durable.authority_epoch,
                body_generation: generation,
                configuration_digest: invocation.request.snapshot.configuration_digest(),
                revocation_frontier_digest: invocation
                    .request
                    .snapshot
                    .revocation_frontier_digest(),
                owner_bindings: owners,
            })
            .expect("the existing complete fixture owner set");
        invocation.request.legal_candidates.state_digest = durable.objective_digest;

        let inputs = &mut invocation.inputs;
        inputs.objective_envelope = objective.envelope().clone();
        inputs.objective_profile = objective.profile().clone();
        inputs.objective_context = objective.context().clone();

        // Keep the runner's pre-owner generation and candidate-coverage guards
        // consistent. Later owner inputs remain test fixtures and are never
        // exercised: even Exact must stop at the missing authority file.
        inputs.utility_contributions.objective_digest = durable.objective_digest;
        inputs.utility_contributions.generation = generation;
        for contribution in &mut inputs.utility_contributions.contributions {
            contribution.objective_digest = durable.objective_digest;
            contribution.generation = generation;
        }
        match replacement {
            ReturnedObjectiveInputs::Envelope => {
                inputs.objective_envelope.locale.push_str("-changed");
            }
            ReturnedObjectiveInputs::Profile => {
                inputs.objective_profile.maximum_source_age_micros -= 1;
            }
            ReturnedObjectiveInputs::Context => {
                inputs.objective_context.now_unix_micros += 1;
            }
            ReturnedObjectiveInputs::Exact => {}
        }

        // Do not call require_exact_inputs or validate_handoff here. Only the
        // actual state boundary may reject these successfully returned inputs.
        self.returned
            .lock()
            .expect("returned fixture invocations")
            .push(replacement);
        Ok(invocation)
    }
}

#[tokio::test]
async fn signed_state_rejects_substituted_objective_inputs_before_owner_work() {
    let fixture = Fixture::with_profile(ServingProfile::Development).await;
    let identity = fixture.state.identity();
    let owner = Arc::new(
        AgentdObjectiveInputOwnerV1::new(
            identity.agent_id.clone(),
            identity.spawn_generation,
            ObjectiveInputCapacityV1 {
                maximum_records: 8,
                maximum_objective_bytes: 1_048_576,
            },
        )
        .unwrap(),
    );
    let cases = [
        ReturnedObjectiveInputs::Envelope,
        ReturnedObjectiveInputs::Profile,
        ReturnedObjectiveInputs::Context,
        ReturnedObjectiveInputs::Exact,
    ];
    // Construct the existing pure owner fixtures outside the signed request
    // path. They contain no signed evaluator or currentness authority file.
    let pending = cases
        .into_iter()
        .map(|replacement| {
            let (invocation, owners) =
                crate::intelligence_product::objective_handoff_invocation_fixture();
            (replacement, invocation, owners)
        })
        .collect();
    let provider = Arc::new(ReturningInvocationProvider {
        pending: Mutex::new(pending),
        returned: Mutex::new(Vec::new()),
    });
    let unavailable_authority = identity
        .home_root
        .join("unconfigured-intelligence-authority.json");
    assert!(!unavailable_authority.exists());
    let runner = AgentdIntelligenceProductRunnerV1::new(
        unavailable_authority.clone(),
        IntelligenceAuthorityVerifierV1 {
            signer_id: "unconfigured.intelligence.owner".to_string(),
            verifying_key: fixture.key.verifying_key().to_bytes(),
        },
    )
    .unwrap();
    assert!(
        fixture
            .state
            .intelligence_product
            .set(Arc::new(runner))
            .is_ok()
    );
    assert!(
        fixture
            .state
            .intelligence_invocation
            .set(provider.clone())
            .is_ok()
    );
    let (client, cancellation, task) = attach(&fixture, Arc::clone(&owner)).await;

    for (index, replacement) in cases.into_iter().enumerate() {
        let sequence = u64::try_from(index + 1).unwrap();
        let signed = request(&fixture, sequence, &["read"]);
        let run_id = id(&signed.body.run_id);
        let error = client.objective_start(signed).await.unwrap_err();
        let actual_message = match error {
            AgentdError::Protocol(message) => message,
            other => panic!("unexpected control error for {replacement:?}: {other:?}"),
        };
        let source_error = match replacement {
            ReturnedObjectiveInputs::Exact => AgentdError::Protocol(format!(
                "canonical intelligence preparation failed: {}",
                AgentdIntelligenceProductError::Canonical(
                    CanonicalIntelligenceError::FreshnessUnavailable(id("objective.compiler")),
                )
            )),
            _ => AgentdError::Invalid(
                "authenticated objective handoff: canonical invocation substituted objective inputs"
                    .to_string(),
            ),
        };
        assert_eq!(
            actual_message,
            format!("agentd rejected request (request_rejected): {source_error}"),
            "actual state boundary for {replacement:?}"
        );
        assert_eq!(provider.returned.lock().unwrap().len(), index + 1);
        let observed = owner
            .get(&run_id)
            .unwrap()
            .expect("the signed source was durably published before provider invocation");
        assert_eq!(observed.record().snapshot.run_id, run_id);
        {
            let run_state = fixture.state.run_state_snapshot(run_id.as_str()).unwrap();
            assert_eq!(run_state.active_run_count, 0);
            assert!(!run_state.contains_run);
        }
        assert!(!unavailable_authority.exists());
    }
    assert_eq!(
        provider.returned.lock().unwrap().as_slice(),
        cases.as_slice()
    );
    assert!(provider.pending.lock().unwrap().is_empty());
    cancellation.cancel();
    task.await.unwrap().unwrap();
}
