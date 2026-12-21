//! Trusted host bridge delegates only to the privately constructed real source.
use super::*;
use authority_fixture::ControlledQualificationAuthority;
use codex_hepta_contracts::AuthorityClock;
use temporal_fixture::TemporalCase;

pub(super) struct Adapter<'a> {
    model: &'a mut PublishedTemporalActionHeadV1,
    journal: &'a mut TemporalCreditJournalV1<FileAnchorWitnessStore>,
    bundles: &'a CellParameterBundleOwnerV1,
    parent: &'a mut RevalidatingCandidate,
    authorization: &'a mut ControlledQualificationAuthority,
}

fn admission(value: &TemporalActionConsumptionAdmissionV1) -> CellHeadShadowAdmissionV1 {
    CellHeadShadowAdmissionV1 {
        artifact_digest: value.artifact_digest,
        binding_digest: value.binding_digest,
        request_digest: value.request_digest,
        source_use_digest: value.source_use_digest,
        registry_head_digest: value.registry_head_digest,
        registry_witness_digest: value.registry_witness_digest,
        artifact_owner_trust_digest: value.artifact_owner_trust_digest,
    }
}

impl CurrentCellHeadPolicySourceV1 for Adapter<'_> {
    fn artifact_id(&self) -> &StableId {
        self.model.artifact_id()
    }
    fn binding(&self) -> &CellActionHeadBindingV1 {
        self.model.binding()
    }
    fn source_use_digest(&self) -> Digest32 {
        self.model.source_use_digest()
    }
    fn check_current(
        &mut self,
        owner: &LearningArtifactOwnerService,
        clock: &dyn AuthorityClock,
    ) -> CellHeadColdStartResultV1<()> {
        self.model.check_current(
            self.journal,
            &mut TemporalActionPublicationSourceV1 {
                bundles: self.bundles,
                loaded_parent: self.parent,
                authorization: self.authorization,
            },
            owner,
            || Ok(clock.now_unix_ms()? / 1000),
        )
    }
    fn execute_current(
        &mut self,
        owner: &LearningArtifactOwnerService,
        clock: &dyn AuthorityClock,
        request: &CellActionHeadRequestV1,
        persist: impl FnOnce(&CellHeadShadowAdmissionV1) -> CellHeadColdStartResultV1<()>,
    ) -> CellHeadColdStartResultV1<CellHeadCurrentSourceAttemptV1> {
        let value = self.model.execute_current(
            self.journal,
            &mut TemporalActionPublicationSourceV1 {
                bundles: self.bundles,
                loaded_parent: self.parent,
                authorization: self.authorization,
            },
            owner,
            || Ok(clock.now_unix_ms()? / 1000),
            request,
            |value| persist(&admission(value)),
        )?;
        Ok(CellHeadCurrentSourceAttemptV1 {
            admission: admission(&value.admission),
            numerical: value.numerical,
            source_postcheck: value.source_postcheck.map(|_| ()).map_err(Into::into),
            artifact_postcheck: value.artifact_postcheck.map(|_| ()),
            elapsed_nanos: value.elapsed_nanos,
            authority: value.authority,
        })
    }
}

impl TemporalCase {
    pub fn with_source<T>(
        &mut self,
        run: impl FnOnce(&mut Adapter<'_>, &LearningArtifactOwnerService) -> PipelineResult<T>,
    ) -> PipelineResult<T> {
        run(
            &mut Adapter {
                model: &mut self.model,
                journal: &mut self.journal,
                bundles: &self.fixture.bundles,
                parent: &mut self.parent,
                authorization: &mut self.authority,
            },
            &self.owner,
        )
    }
}
