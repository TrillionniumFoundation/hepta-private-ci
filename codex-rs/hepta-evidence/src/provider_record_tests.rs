use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn unexpected_provider_column_types_are_corrupt() {
    let pool = codex_state::SqliteConfig::open_durable_evidence_url("sqlite::memory:")
        .await
        .expect("fixture database");
    let row = sqlx::query("SELECT 'ordinary' AS expected_text, 1 AS unexpected_type")
        .fetch_one(&pool)
        .await
        .expect("fixture row");

    assert_eq!(
        read_provider_column::<String>(&row, "expected_text").expect("ordinary text"),
        "ordinary",
    );
    assert!(matches!(
        read_provider_column::<String>(&row, "unexpected_type"),
        Err(EvidenceError::Corrupt(_)),
    ));
}
