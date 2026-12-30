//! Bounded opaque evidence for authority-free TaskFlow waits.

use std::fmt;

use super::TASKFLOW_WAIT_EVIDENCE_MAX_BYTES;
use super::TaskFlowError;
use super::TaskFlowTransition;
use super::invalid;

impl TaskFlowTransition {
    pub(crate) fn validate_wait_evidence(&self) -> Result<(), TaskFlowError> {
        if let Self::WaitWithEvidence { evidence, .. } = self
            && evidence.len() > TASKFLOW_WAIT_EVIDENCE_MAX_BYTES
        {
            return Err(invalid("wait evidence exceeds the bounded byte limit"));
        }
        Ok(())
    }
}

pub(super) fn deserialize_wait_evidence<'de, D>(deserializer: D) -> Result<Vec<u8>, D::Error>
where
    D: serde::Deserializer<'de>,
{
    struct WaitEvidenceVisitor;

    impl<'de> serde::de::Visitor<'de> for WaitEvidenceVisitor {
        type Value = Vec<u8>;

        fn expecting(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
            write!(
                formatter,
                "at most {TASKFLOW_WAIT_EVIDENCE_MAX_BYTES} evidence bytes"
            )
        }

        fn visit_seq<S>(self, mut sequence: S) -> Result<Self::Value, S::Error>
        where
            S: serde::de::SeqAccess<'de>,
        {
            let mut evidence = Vec::with_capacity(
                sequence
                    .size_hint()
                    .unwrap_or(/*default*/ 0)
                    .min(TASKFLOW_WAIT_EVIDENCE_MAX_BYTES),
            );
            while let Some(byte) = sequence.next_element::<u8>()? {
                if evidence.len() == TASKFLOW_WAIT_EVIDENCE_MAX_BYTES {
                    return Err(serde::de::Error::custom(
                        "wait evidence exceeds the bounded byte limit",
                    ));
                }
                evidence.push(byte);
            }
            Ok(evidence)
        }
    }

    deserializer.deserialize_seq(WaitEvidenceVisitor)
}
