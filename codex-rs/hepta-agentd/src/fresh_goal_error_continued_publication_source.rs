//! Publication source gate with the real learning writer held. Artifact
//! mutation is separate and must use the same actual owner immediately after
//! this fresh source gate and its bounded immutable Artifact-time checks.
use super::*;
use crate::research_learning_namespace::ResearchReadoutArtifactOwnerV1;

pub(crate) struct ContinuedPublicationSourceGateV2<'a> {current:&'a dyn Fn()->Result<u64>}
impl ContinuedPublicationSourceGateV2<'_> {
    pub(crate) fn current_time(&self) -> Result<u64> {(self.current)()}
}
impl ContinuedReadoutLiveV2<'_, '_, '_, '_, '_> {
    /// Full preparation check while the actual mutable publisher is already
    /// borrowed. Never reacquire that RefCell via a descriptive parent handle.
    pub(crate) fn check_current_for_owner(&self,owner:&ResearchReadoutArtifactOwnerV1<'_>) -> Result<()> {
        let prepared=&self.sources.recorded.prepared;let session=&prepared.parent.session;
        self.entry().check_current()?;
        session.prepared.parent.current_description_for_owner(owner)?;
        prepared.dataset.owner.learning.try_with_writer(|writer| -> Result<()> {
            let now=prepared.dataset.owner.clock.now_unix_ms()?;
            writer.read_dataset_records(&prepared.dataset.frozen,now)?;
            session.prepared.check_native_current(writer,now)?;
            let fresh=self.entry().final_current_unix_milliseconds()?.0;
            prepared.dataset.evaluator.revalidate_current(&writer.verifier(),fresh)?;
            for proof in &prepared.dataset.proofs {proof.current(writer,fresh)?;}
            session.recheck_native_issued_time(writer,fresh)?;prepared.recheck_window(fresh)?;
            session.prepared.parent.recheck_observed_time_for_owner(owner,fresh)
        })?
    }
    /// The caller has already performed full actual Artifact/namespace/floor
    /// I/O and complete-ancestor checks. This callback must call current_time,
    /// then pure time/binding comparisons, then only the concrete Artifact
    /// service mutation. Do not call namespace.current (same writer) here.
    pub(crate) fn with_publication_source<T>(&self,consume:impl FnOnce(&ContinuedPublicationSourceGateV2<'_>)->T) -> Result<T> {
        let prepared=&self.sources.recorded.prepared;let dataset=prepared.dataset;let session=&prepared.parent.session;
        self.entry().check_current()?;
        let (receipt,evidence,_)=freeze_wire::decode(&dataset.original_freeze)?;
        if receipt!=dataset.frozen {return Err("new publication freeze differs from original".into());}
        dataset.owner.learning.try_with_writer(|writer| -> Result<T> {
            let now=dataset.owner.clock.now_unix_ms()?;
            let verified=writer.verify_recorded_dataset_freeze_v1(&dataset.frozen,&evidence,now)?;
            let new_cut=verified.current_source_cut_v1(writer,now)?;
            let old_cut=session.prepared.provenance.freeze.current_source_cut_v1(writer,now)?;
            let current=|| -> Result<u64> {
                dataset.owner.learning.require_current_owner_roots()?;
                let fresh=self.entry().final_current_unix_milliseconds()?.0;
                new_cut.recheck_current_time(fresh)?;old_cut.recheck_current_time(fresh)?;
                dataset.evaluator.revalidate_current(&writer.verifier(),fresh)?;
                for proof in &dataset.proofs {proof.current(writer,fresh)?;}
                session.recheck_native_issued_time(writer,fresh)?;prepared.recheck_window(fresh)?;Ok(fresh)
            };
            Ok(consume(&ContinuedPublicationSourceGateV2 {current:&current}))
        })?
    }
    pub(crate) fn recheck_parent_time_for_owner(&self,owner:&ResearchReadoutArtifactOwnerV1<'_>,now:u64) -> Result<()> {
        self.sources.recorded.prepared.parent.session.prepared.parent.recheck_observed_time_for_owner(owner,now)
    }
}
