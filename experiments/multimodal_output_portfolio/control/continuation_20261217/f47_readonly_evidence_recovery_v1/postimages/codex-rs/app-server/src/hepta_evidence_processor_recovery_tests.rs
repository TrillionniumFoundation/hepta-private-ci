use codex_app_server_protocol::HEPTA_EVIDENCE_SUMMARY_SCHEMA_VERSION;
use codex_app_server_protocol::HEPTA_HISTORICAL_EVIDENCE_SCHEMA_VERSION;
use codex_app_server_protocol::HeptaEvidenceSummaryReadParams;
use codex_app_server_protocol::HeptaEvidenceSummaryReadResponse;
use codex_app_server_protocol::HeptaGovernanceEvidenceSummary;
use codex_app_server_protocol::HeptaHistoricalEvidenceFamily;
use codex_app_server_protocol::HeptaHistoricalEvidenceReadParams;
use codex_app_server_protocol::HeptaHistoricalEvidenceReadResponse;
use codex_app_server_protocol::HeptaProviderEvidenceSummary;
use codex_hepta_evidence::EVIDENCE_DATABASE_LINEAGE;
use codex_hepta_evidence::HeptaEvidenceStore;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;

use super::HeptaEvidenceRequestProcessor;
use crate::error_code::INTERNAL_ERROR_CODE;

#[tokio::test]
async fn readonly_evidence_recovers_after_owner_creates_store() {
    let temp = tempfile::TempDir::new().expect("temporary state home");
    let sqlite = codex_state::SqliteConfig::new_for_testing(
        AbsolutePathBuf::try_from(temp.path().to_path_buf()).expect("absolute state home"),
    );
    let state_db = codex_state::StateRuntime::init(sqlite, "test-provider".to_string())
        .await
        .expect("initialize state runtime");
    let evidence_path = temp.path().join(EVIDENCE_DATABASE_LINEAGE);
    let processor =
        HeptaEvidenceRequestProcessor::new(/*enabled*/ true, Some(state_db.clone()));
    let historical_params = HeptaHistoricalEvidenceReadParams {
        family: HeptaHistoricalEvidenceFamily::ProviderAttempt,
        record_id: format!("provider-attempt:v1:{}", "a".repeat(64)),
    };

    assert!(!evidence_path.exists());
    let summary_error = processor
        .summary_read(HeptaEvidenceSummaryReadParams {})
        .await
        .expect_err("the reader must not create a missing evidence store");
    assert_eq!(summary_error.code, INTERNAL_ERROR_CODE);
    assert!(!evidence_path.exists());

    let historical_error = processor
        .historical_read(historical_params.clone())
        .await
        .expect_err("a subsequent historical read must still fail while the store is absent");
    assert_eq!(historical_error.code, INTERNAL_ERROR_CODE);
    assert!(!evidence_path.exists());

    let owner_store = HeptaEvidenceStore::open(state_db.sqlite())
        .await
        .expect("the explicit owner creates the evidence store");
    assert!(evidence_path.exists());

    let expected_summary = HeptaEvidenceSummaryReadResponse {
        schema_version: HEPTA_EVIDENCE_SUMMARY_SCHEMA_VERSION,
        governance: HeptaGovernanceEvidenceSummary {
            decisions: 0,
            receipts: 0,
            pending_actions: 0,
        },
        provider: HeptaProviderEvidenceSummary {
            intents: 0,
            receipts: 0,
            pending_attempts: 0,
            indeterminate_attempts: 0,
        },
    };
    let summary = processor
        .summary_read(HeptaEvidenceSummaryReadParams {})
        .await
        .expect("the same processor recovers after owner creation");
    assert_eq!(summary, expected_summary);

    let historical = processor
        .historical_read(historical_params)
        .await
        .expect("the recovered processor can read a valid historical selector");
    assert_eq!(
        historical,
        HeptaHistoricalEvidenceReadResponse {
            schema_version: HEPTA_HISTORICAL_EVIDENCE_SCHEMA_VERSION,
            record: None,
        }
    );

    let repeated_summary = processor
        .summary_read(HeptaEvidenceSummaryReadParams {})
        .await
        .expect("subsequent reads remain available on the same processor");
    assert_eq!(repeated_summary, expected_summary);

    drop(processor);
    owner_store.close().await;
    state_db.close().await;
}
