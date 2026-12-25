//! Internal dispatch preserves Current and explicit Source16d evaluation receipt types.

use codex_hepta_intelligence::CanonicalPortInputV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::evaluation;
use crate::intelligence_evaluation_source16d_v1 as source16d;

pub(super) enum EvaluationInputV1 {
    Current,
    Source16d(Box<source16d::AgentdSignedEvaluationV1>),
    Product(Box<super::product_evaluation::AgentdSignedEvaluationInputV2>),
}

pub(super) enum EvaluationEvidenceV1 {
    Current(Box<evaluation::AgentdSignedEvaluationV1>),
    Source16d(Box<source16d::AgentdSignedEvaluationV1>),
    Product(Box<super::product_evaluation::AgentdSignedEvaluationInputV2>),
}

pub(super) enum EvaluationSessionV1 {
    Current(Box<evaluation::AgentdEvaluationSessionV1>),
    Source16d(Box<source16d::AgentdEvaluationSessionV1>),
    Product(Box<super::product_evaluation::AgentdEvaluationSessionV2>),
}

impl EvaluationSessionV1 {
    pub(super) fn evaluate(
        self,
        input: &CanonicalPortInputV1,
        candidate: &StableId,
        now: u64,
    ) -> Result<Digest32, ()> {
        match self {
            Self::Current(session) => (*session).evaluate(input, candidate, now).map_err(|_| ()),
            Self::Source16d(session) => (*session).evaluate(input, candidate, now).map_err(|_| ()),
            Self::Product(session) => (*session).evaluate(input, candidate, now).map_err(|_| ()),
        }
    }
}
