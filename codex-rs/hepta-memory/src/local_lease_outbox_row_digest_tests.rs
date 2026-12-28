use crate::cognitive_test_support::sqlite_connection_for_testing;
use codex_hepta_contracts::Sha256Digest;
use pretty_assertions::assert_eq;
use sqlx::Connection;
use sqlx::Row;
use sqlx::sqlite::SqliteRow;

use super::super::LocalLeaseOutboxError;
use super::super::corrupt;
use super::super::digest_from_row;
use super::checked_digest_from_row;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

#[tokio::test]
async fn canonical_digest_comparison_keeps_the_exact_sqlite_value() -> TestResult {
    let mut connection = sqlite_connection_for_testing().await?;
    for byte in u8::MIN..=u8::MAX {
        let expected = Sha256Digest::for_bytes(&[byte; 32]);
        let row = sqlx::query("SELECT ? AS digest")
            .bind(expected.as_str())
            .fetch_one(&mut connection)
            .await?;
        assert_eq!(
            checked_digest_from_row(&row, "digest", expected.clone(), "digest mismatch")?,
            expected,
        );
    }
    connection.close().await?;
    Ok(())
}

#[tokio::test]
async fn digest_comparison_preserves_original_sqlite_and_format_errors() -> TestResult {
    let mut connection = sqlite_connection_for_testing().await?;
    let recomputed = Sha256Digest::for_bytes(b"complete-history-record");
    let legacy = |row: &SqliteRow| -> Result<Sha256Digest, LocalLeaseOutboxError> {
        let stored = digest_from_row(row, "digest")?;
        if stored != recomputed {
            return Err(corrupt("digest mismatch"));
        }
        Ok(stored)
    };
    let candidates = [
        recomputed.as_str().to_string(),
        Sha256Digest::for_bytes(b"different-record")
            .as_str()
            .to_string(),
        String::new(),
        "0".repeat(/*n*/ 63),
        "0".repeat(/*n*/ 65),
        "A".repeat(/*n*/ 64),
        "g".repeat(/*n*/ 64),
        "é".repeat(/*n*/ 32),
        "\0".repeat(/*n*/ 64),
    ];
    for candidate in candidates {
        let legacy_row = sqlx::query("SELECT ? AS digest")
            .bind(&candidate)
            .fetch_one(&mut connection)
            .await?;
        let expected = legacy(&legacy_row)
            .map(|digest| digest.as_str().to_string())
            .map_err(|error| error.to_string());
        let row = sqlx::query("SELECT ? AS digest")
            .bind(candidate)
            .fetch_one(&mut connection)
            .await?;
        let actual = checked_digest_from_row(&row, "digest", recomputed.clone(), "digest mismatch")
            .map(|digest| digest.as_str().to_string())
            .map_err(|error| error.to_string());
        assert_eq!(actual, expected);
    }
    for query in [
        "SELECT NULL AS digest",
        "SELECT 7 AS digest",
        "SELECT 1.25 AS digest",
        "SELECT x'616263' AS digest",
        "SELECT CAST(x'80' AS TEXT) AS digest",
        "SELECT 'missing' AS another_column",
    ] {
        let legacy_row = sqlx::query(query).fetch_one(&mut connection).await?;
        let expected = legacy(&legacy_row)
            .map(|digest| digest.as_str().to_string())
            .map_err(|error| error.to_string());
        let row = sqlx::query(query).fetch_one(&mut connection).await?;
        let actual = checked_digest_from_row(&row, "digest", recomputed.clone(), "digest mismatch")
            .map(|digest| digest.as_str().to_string())
            .map_err(|error| error.to_string());
        assert_eq!(actual, expected);
    }
    connection.close().await?;
    Ok(())
}

#[tokio::test]
async fn owner_comparison_preserves_sqlite_and_canonical_identity_errors() -> TestResult {
    let mut connection = sqlite_connection_for_testing().await?;
    let expected = codex_hepta_contracts::AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2d53")?;
    for stored in [
        expected.as_str(),
        "018f4f72-5f8f-7cc1-8f55-df9fb3aa2d54",
        "",
        "018F4F72-5F8F-7CC1-8F55-DF9FB3AA2D53",
        "018f4f72-5f8f-0cc1-8f55-df9fb3aa2d53",
        "018f4f72-5f8f-9cc1-8f55-df9fb3aa2d53",
        "018f4f72-5f8f-7cc1-7f55-df9fb3aa2d53",
        "018f4f72_5f8f-7cc1-8f55-df9fb3aa2d53",
        "018f4f72-5f8f-7cc1-8f55-df9fb3aa2d5\0",
    ] {
        let row = sqlx::query("SELECT ? AS owner")
            .bind(stored)
            .fetch_one(&mut connection)
            .await?;
        let original = super::super::parse_agent(&row, "owner").map_err(|error| error.to_string());
        let actual = super::agent_from_row_with_expected(&row, "owner", &expected)
            .map_err(|error| error.to_string());
        assert_eq!(actual, original);
    }
    for query in [
        "SELECT NULL AS owner",
        "SELECT 7 AS owner",
        "SELECT 1.25 AS owner",
        "SELECT x'616263' AS owner",
        "SELECT CAST(x'80' AS TEXT) AS owner",
        "SELECT 'missing' AS another_column",
    ] {
        let row = sqlx::query(query).fetch_one(&mut connection).await?;
        let original = super::super::parse_agent(&row, "owner").map_err(|error| error.to_string());
        let actual = super::agent_from_row_with_expected(&row, "owner", &expected)
            .map_err(|error| error.to_string());
        assert_eq!(actual, original);
    }
    connection.close().await?;
    Ok(())
}

#[tokio::test]
async fn resolved_columns_preserve_sqlite_types_borrows_and_named_errors() -> TestResult {
    let mut connection = sqlite_connection_for_testing().await?;
    for query in [
        "SELECT 'exact original value' AS value",
        "SELECT '' AS value",
        "SELECT NULL AS value",
        "SELECT 7 AS value",
        "SELECT -7 AS value",
        "SELECT 9223372036854775807 AS value",
        "SELECT 1.25 AS value",
        "SELECT x'616263' AS value",
        "SELECT CAST(x'80' AS TEXT) AS value",
    ] {
        let original = sqlx::query(query).fetch_one(&mut connection).await?;
        let rows = sqlx::query(query).fetch_all(&mut connection).await?;
        let [value] = super::resolve_columns(&rows, ["value"]);
        let row = &rows[0];
        assert_eq!(
            row.try_get::<String, _>(value)
                .map_err(|error| error.to_string()),
            original
                .try_get::<String, _>("value")
                .map_err(|error| error.to_string()),
            "{query}",
        );
        assert_eq!(
            row.try_get::<&str, _>(value)
                .map_err(|error| error.to_string()),
            original
                .try_get::<&str, _>("value")
                .map_err(|error| error.to_string()),
            "{query}",
        );
        // The preceding borrowed decode is deliberately retained: SQLx 0.9
        // refuses incompatible later decoding of a borrowed SQLite value.
        assert_eq!(
            row.try_get::<i64, _>(value)
                .map_err(|error| error.to_string()),
            original
                .try_get::<i64, _>("value")
                .map_err(|error| error.to_string()),
            "{query}",
        );
        assert_eq!(
            row.try_get::<f64, _>(value)
                .map_err(|error| error.to_string()),
            original
                .try_get::<f64, _>("value")
                .map_err(|error| error.to_string()),
            "{query}",
        );
    }
    connection.close().await?;
    Ok(())
}

#[tokio::test]
async fn resolved_columns_use_the_original_name_for_another_projection() -> TestResult {
    let mut connection = sqlite_connection_for_testing().await?;
    let first = sqlx::query("SELECT 'original' AS value, 7 AS sequence")
        .fetch_all(&mut connection)
        .await?;
    let [value, sequence] = super::resolve_columns(&first, ["value", "sequence"]);
    let [absent] = super::resolve_columns(&first, ["absent"]);
    assert_eq!(
        first[0]
            .try_get::<String, _>(absent)
            .map_err(|error| error.to_string()),
        first[0]
            .try_get::<String, _>("absent")
            .map_err(|error| error.to_string()),
    );
    let reordered = sqlx::query("SELECT 9 AS sequence, 'successor' AS value")
        .fetch_one(&mut connection)
        .await?;
    assert_eq!(reordered.try_get::<String, _>(value)?, "successor");
    assert_eq!(reordered.try_get::<i64, _>(sequence)?, 9);
    let missing = sqlx::query("SELECT 'other column' AS different")
        .fetch_one(&mut connection)
        .await?;
    assert_eq!(
        missing
            .try_get::<String, _>(value)
            .map_err(|error| error.to_string()),
        missing
            .try_get::<String, _>("value")
            .map_err(|error| error.to_string()),
    );
    let empty = sqlx::query("SELECT 'unused' AS value WHERE 0")
        .fetch_all(&mut connection)
        .await?;
    let [unresolved] = super::resolve_columns(&empty, ["value"]);
    assert_eq!(reordered.try_get::<String, _>(unresolved)?, "successor");
    connection.close().await?;
    Ok(())
}
