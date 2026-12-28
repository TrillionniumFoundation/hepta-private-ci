use pretty_assertions::assert_eq;

use super::CellDefinitionV2;
use super::CellStepReceiptV1;
use super::Digest32;
use super::RoleQualificationArtifactReceiptV1;
use super::RoleQualificationErrorV1;
use super::RoleQualificationFaultKindV1;
use super::RoleQualificationFaultReceiptV1;
use super::RoleQualificationHarnessV1;
use super::RoleQualificationOwnerErrorV1;
use super::RoleQualificationOwnerV1;
use super::tests::FixtureOwner;
use super::tests::definition;
use super::tests::digest;
use super::tests::metric_receipt;
use super::tests::profile;

pub(super) struct StatefulOwner {
    inner: FixtureOwner,
    current_state: Digest32,
    pub(super) calls: [usize; 3],
}

impl StatefulOwner {
    pub(super) fn new(definition: CellDefinitionV2) -> Self {
        Self {
            inner: FixtureOwner { definition },
            current_state: digest(/*seed*/ 70),
            calls: [0; 3],
        }
    }
}

impl RoleQualificationOwnerV1 for StatefulOwner {
    fn definition(&self) -> &CellDefinitionV2 {
        self.inner.definition()
    }

    fn reload_artifact(
        &mut self,
    ) -> Result<RoleQualificationArtifactReceiptV1, RoleQualificationOwnerErrorV1> {
        self.calls[0] += 1;
        self.inner.reload_artifact()
    }

    fn step(
        &mut self,
        frontier: Digest32,
    ) -> Result<CellStepReceiptV1, RoleQualificationOwnerErrorV1> {
        self.calls[1] += 1;
        let mut step = self.inner.step(frontier)?;
        step.state_predecessor_digest = self.current_state;
        self.current_state = Digest32::of_parts(&[
            b"qualification-test-state.v1",
            self.current_state.as_array(),
            &self.calls[1].to_be_bytes(),
        ]);
        step.state_successor_digest = self.current_state;
        Ok(step)
    }

    fn exercise_fault(
        &mut self,
        kind: RoleQualificationFaultKindV1,
    ) -> Result<RoleQualificationFaultReceiptV1, RoleQualificationOwnerErrorV1> {
        self.calls[2] += 1;
        self.inner.exercise_fault(kind)
    }
}

#[test]
fn harness_rejects_unbound_objectives_and_metric_profiles() {
    let mut other_objective = profile();
    other_objective.objective_digest = digest(/*seed*/ 90);
    assert_eq!(
        RoleQualificationHarnessV1::new(definition(), other_objective).err(),
        Some(RoleQualificationErrorV1::Binding("metric objective"))
    );
    let mut other_capability = definition();
    other_capability.capability_profile.objective_digest = digest(/*seed*/ 90);
    assert_eq!(
        RoleQualificationHarnessV1::new(other_capability, profile()).err(),
        Some(RoleQualificationErrorV1::Binding("metric objective"))
    );
    let mut other_profile = profile();
    other_profile.future_window_digest = digest(/*seed*/ 91);
    assert_eq!(
        RoleQualificationHarnessV1::new(definition(), other_profile).err(),
        Some(RoleQualificationErrorV1::Binding("metric profile"))
    );
}

#[test]
fn public_binding_drift_fails_before_any_owner_call() {
    let definition = definition();
    let mut harness =
        RoleQualificationHarnessV1::new(definition.clone(), profile()).expect("harness");
    let mut owner = StatefulOwner::new(definition.clone());
    harness.metric_profile.future_window_digest = digest(/*seed*/ 91);
    let result = harness.qualify(
        &mut owner,
        digest(/*seed*/ 50),
        &metric_receipt(&definition),
        RoleQualificationFaultKindV1::CheckpointRestart,
        digest(/*seed*/ 51),
    );
    assert_eq!(
        result,
        Err(RoleQualificationErrorV1::Binding("metric profile"))
    );
    assert_eq!(owner.calls, [0, 0, 0]);
}

#[test]
fn pure_evidence_digest_revalidates_the_harness_bindings() {
    let definition = definition();
    let mut harness =
        RoleQualificationHarnessV1::new(definition.clone(), profile()).expect("harness");
    let mut owner = StatefulOwner::new(definition.clone());
    let artifact = owner.reload_artifact().expect("artifact");
    let step = owner.step(digest(/*seed*/ 50)).expect("step");
    let fault = owner
        .exercise_fault(RoleQualificationFaultKindV1::CheckpointRestart)
        .expect("fault");
    harness.metric_profile.objective_digest = digest(/*seed*/ 90);
    assert_eq!(
        harness.evidence_bundle_digest(&artifact, &step, &metric_receipt(&definition), &fault),
        Err(RoleQualificationErrorV1::Binding("metric objective"))
    );
    assert_eq!(owner.calls, [1, 1, 1]);
}
