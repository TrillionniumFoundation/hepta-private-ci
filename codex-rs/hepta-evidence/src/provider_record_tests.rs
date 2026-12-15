use super::*;

#[tokio::test]
async fn unexpected_provider_column_types_are_corrupt() -> Result<(), Box<dyn std::error::Error>> {
    let pool = codex_state::SqliteConfig::open_durable_evidence_url("sqlite::memory:").await?;
    let row = sqlx::query("SELECT 'ordinary' AS expected_text, 1 AS unexpected_type")
        .fetch_one(&pool)
        .await?;

    assert_eq!(
        read_provider_column::<String>(&row, "expected_text")?,
        "ordinary",
    );
    assert!(matches!(
        read_provider_column::<String>(&row, "unexpected_type"),
        Err(EvidenceError::Corrupt(_)),
    ));
    Ok(())
}
