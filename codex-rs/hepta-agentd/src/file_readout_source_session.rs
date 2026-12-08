//! Concrete current Evaluator custody for a distinct bounded source session.
//! The caller cannot provide arbitrary payloads or extend old signature TTLs.
use super::*;
use crate::registered_software_outcome::fresh::{PreparedReadoutSourceSessionV2,SignedReadoutSourceSessionV2};

pub(crate) struct FileReadoutSourceSessionEvaluatorV2 {custody:FileLearningCustodyV1}
pub(crate) struct ReadoutSourceSessionSignatureAttemptV2<'a,'namespace> {
    pub(crate) original:SignedLearningEvidenceV1,
    pub(crate) original_archive:Result<()>,
    pub(crate) admission:Result<SignedReadoutSourceSessionV2<'a,'namespace>>,
    pub(crate) elapsed_nanos:u128,
}
impl FileReadoutSourceSessionEvaluatorV2 {
    pub(crate) fn open(config:FileLearningSignerConfigV1,learning:Arc<IntuitionPolicyLearningSink>,
        clock:Arc<HostAnchoredAuthorityClockV1>) -> Result<Self> {
        Ok(Self {custody:FileLearningCustodyV1::open(config,Role::Evaluator,learning,clock)?})
    }
    pub(crate) fn authorize<'a,'namespace>(&self,prepared:PreparedReadoutSourceSessionV2<'a,'namespace>)
        -> Result<ReadoutSourceSessionSignatureAttemptV2<'a,'namespace>> {
        let started=std::time::Instant::now();
        prepared.require_signer_owner(&self.custody.learning,self.custody.clock.clone())?;
        prepared.check_parent_current()?;
        let payload=prepared.payload().to_vec();
        // Artifact checks must remain outside this same original writer lock.
        // The native proof check uses the already-held writer and real clock.
        let captured=self.custody.sign_captured(&payload,|writer|prepared.check_native_current(writer,self.custody.current(writer)?))?;
        let original=captured.original;
        // No later error is returned through the outer Result: the signature
        // has happened and must remain visible even if custody or time fails.
        let original_archive=prepared.record_signature_return(&original,&captured.current);
        let admission=(|| -> Result<_> {
            captured.current?;
            if let Err(error)=&original_archive {return Err(format!("new source-session signature archive failed: {error}").into());}
            prepared.check_parent_current()?;
            let admitted=self.custody.learning.try_with_writer(|writer|prepared.admit(original.clone(),writer,self.custody.current(writer)?))??;
            admitted.check_current()?;Ok(admitted)
        })();
        Ok(ReadoutSourceSessionSignatureAttemptV2 {original,original_archive,admission,elapsed_nanos:started.elapsed().as_nanos()})
    }
}
