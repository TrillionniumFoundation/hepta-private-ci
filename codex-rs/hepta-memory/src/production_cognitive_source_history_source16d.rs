//! Explicit read-only Source16d row observation.
//!
//! The original protocol reports a missing source row as NotApplied. This
//! historical result is not a current destination terminal proof and does not
//! implement or convert into the current reconciliation outcome. Current
//! dispatch and observe_terminal retain their durable-proof rules unchanged.

use super::*;

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CognitiveSourceHistoryObservationSource16dV1 {
    Applied { receipt: String },
    NotApplied,
    Quarantined { reason: String },
    Unavailable { reason: String },
}

impl CognitiveSourceOutboxTarget {
    /// Read the original Source16d row classification without writing a terminal
    /// proof or changing an operation's status. In this domain NotApplied means
    /// only that the source row was absent at this observation; it does not
    /// exclude a concurrent or later effect. Use observe_terminal for the
    /// current dispatcher contract.
    pub async fn observe_source16d_v1_history(
        &self,
        request: &ProductionDispatchRequest,
    ) -> CognitiveSourceHistoryObservationSource16dV1 {
        let (draft, _expected_predecessor) = match self.decode_request(request) {
            Ok(value) => value,
            Err(reason) => {
                return CognitiveSourceHistoryObservationSource16dV1::Quarantined { reason };
            }
        };
        if let Err(error) = self.store.authorize(&self.access, &draft.scope) {
            return CognitiveSourceHistoryObservationSource16dV1::Quarantined {
                reason: error.to_string(),
            };
        }
        let source_id = SourceEventId::for_event(
            self.store.owner_agent_id(),
            &draft.scope,
            draft.kind,
            &draft.event_key,
        );
        match self.exact_count(&draft, &source_id).await {
            Ok(1) => {
                return CognitiveSourceHistoryObservationSource16dV1::Applied {
                    receipt: Self::receipt(&SourceRevisionId::new(source_id)),
                };
            }
            Ok(_) => {}
            Err(error) => {
                return CognitiveSourceHistoryObservationSource16dV1::Unavailable {
                    reason: error.to_string(),
                };
            }
        }

        let same_identity: Result<i64, sqlx::Error> = sqlx::query_scalar(
            "SELECT COUNT(*) FROM source_ledger WHERE source_id = ? AND source_revision = 1",
        )
        .bind(source_id.as_str())
        .fetch_one(&self.store.pool)
        .await;
        match same_identity {
            Ok(0) => CognitiveSourceHistoryObservationSource16dV1::NotApplied,
            Ok(_) => CognitiveSourceHistoryObservationSource16dV1::Quarantined {
                reason: "destination source identity exists with different semantics".to_string(),
            },
            Err(error) => CognitiveSourceHistoryObservationSource16dV1::Unavailable {
                reason: error.to_string(),
            },
        }
    }
}
