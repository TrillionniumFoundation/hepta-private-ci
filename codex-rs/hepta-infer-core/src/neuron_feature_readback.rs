//! Readback for both retained feature-journal APIs. Query type selects the
//! original record family without converting history or issuing authority.
use super::DurableInferenceControl;
use super::Error;
use super::feature_request;
use super::neuron;
use crate::NeuronFeatureRequestV1;

mod sealed {
    pub trait Sealed {}
    impl Sealed for &str {}
    impl Sealed for &String {}
    impl Sealed for &crate::NeuronFeatureRequestV1 {}
}

/// A supported readback key for one existing feature-journal API.
/// String keys select the owner-bound Neuron record; a complete request retains
/// the current canonical typed observation and exact request check. The older
/// ordinary-dispatch profile has its explicit dispatch-record readback method.
/// Implementations are sealed so lookup keeps the journal's writer fencing.
pub trait NeuronFeatureRecordQuery: sealed::Sealed {
    type Record;
    #[doc(hidden)]
    fn lookup(self, control: &DurableInferenceControl) -> Result<Option<&Self::Record>, Error>;
}

impl NeuronFeatureRecordQuery for &str {
    type Record = neuron::NeuronFeatureRecordV1;
    fn lookup(self, control: &DurableInferenceControl) -> Result<Option<&Self::Record>, Error> {
        control.neuron_feature_record_by_id(self)
    }
}

impl NeuronFeatureRecordQuery for &String {
    type Record = neuron::NeuronFeatureRecordV1;
    fn lookup(self, control: &DurableInferenceControl) -> Result<Option<&Self::Record>, Error> {
        control.neuron_feature_record_by_id(self)
    }
}

impl NeuronFeatureRecordQuery for &NeuronFeatureRequestV1 {
    type Record = feature_request::NeuronFeatureJournalRecordV1;
    fn lookup(self, control: &DurableInferenceControl) -> Result<Option<&Self::Record>, Error> {
        control.neuron_feature_request_record(self)
    }
}

impl DurableInferenceControl {
    /// Read retained typed history without renewing a reservation or permission
    /// to dispatch. A poisoned owner returns an error for either query form.
    pub fn neuron_feature_record<Q: NeuronFeatureRecordQuery>(
        &self,
        query: Q,
    ) -> Result<Option<&Q::Record>, Error> {
        query.lookup(self)
    }
}
