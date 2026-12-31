//! Actual SQLite rows compare the checked ordinal adapter with SQLx's named getter.

use pretty_assertions::assert_eq;
use sqlx::Column;
use sqlx::Connection;
use sqlx::SqliteConnection;

use super::*;

const VALUES: [&str; 13] = [
    "7",
    "'owner'",
    "11",
    "13",
    "17",
    "'fence'",
    "'{}'",
    "'previous'",
    "'event'",
    "'lease'",
    "'head'",
    "'compact-previous'",
    "'compact-event'",
];

const NAMES: [&str; 13] = [
    "sequence",
    "owner_agent_id",
    "authority_epoch",
    "owner_epoch",
    "generation",
    "fencing_token",
    "event_json",
    "previous_sha256",
    "event_sha256",
    "lease_id",
    "lease_head_sha256",
    "compact_previous_sha256",
    "compact_event_binding_sha256",
];

#[derive(Debug, PartialEq, Eq)]
struct Decoded<'row> {
    sequence: i64,
    owner_agent_id: &'row str,
    authority_epoch: Option<i64>,
    owner_epoch: Option<i64>,
    generation: i64,
    fencing_token: &'row str,
    event_json: &'row str,
    previous_sha256: &'row str,
    event_sha256: &'row str,
    lease_id: Option<String>,
    lease_head_sha256: Option<String>,
    compact_previous_sha256: Option<String>,
    compact_event_binding_sha256: Option<String>,
}

fn named(row: &SqliteRow) -> Result<Decoded<'_>, Error> {
    Ok(Decoded {
        sequence: row.try_get("sequence")?,
        owner_agent_id: row.try_get("owner_agent_id")?,
        authority_epoch: row.try_get("authority_epoch")?,
        owner_epoch: row.try_get("owner_epoch")?,
        generation: row.try_get("generation")?,
        fencing_token: row.try_get("fencing_token")?,
        event_json: row.try_get("event_json")?,
        previous_sha256: row.try_get("previous_sha256")?,
        event_sha256: row.try_get("event_sha256")?,
        lease_id: row.try_get("lease_id")?,
        lease_head_sha256: row.try_get("lease_head_sha256")?,
        compact_previous_sha256: row.try_get("compact_previous_sha256")?,
        compact_event_binding_sha256: row.try_get("compact_event_binding_sha256")?,
    })
}

fn ordinal(row: &SqliteRow) -> Result<Decoded<'_>, Error> {
    Ok(Decoded {
        sequence: try_get(row, /*index*/ 0, "sequence")?,
        owner_agent_id: try_get(row, /*index*/ 1, "owner_agent_id")?,
        authority_epoch: try_get(row, /*index*/ 2, "authority_epoch")?,
        owner_epoch: try_get(row, /*index*/ 3, "owner_epoch")?,
        generation: try_get(row, /*index*/ 4, "generation")?,
        fencing_token: try_get(row, /*index*/ 5, "fencing_token")?,
        event_json: try_get(row, /*index*/ 6, "event_json")?,
        previous_sha256: try_get(row, /*index*/ 7, "previous_sha256")?,
        event_sha256: try_get(row, /*index*/ 8, "event_sha256")?,
        lease_id: try_get(row, /*index*/ 9, "lease_id")?,
        lease_head_sha256: try_get(row, /*index*/ 10, "lease_head_sha256")?,
        compact_previous_sha256: try_get(row, /*index*/ 11, "compact_previous_sha256")?,
        compact_event_binding_sha256: try_get(
            row,
            /*index*/ 12,
            "compact_event_binding_sha256",
        )?,
    })
}

async fn actual_row(connection: &mut SqliteConnection, values: &[&str; 13]) -> SqliteRow {
    // Both the SQL fragments and aliases are test-owned, never external input.
    let projection = values
        .iter()
        .zip(NAMES)
        .map(|(value, name)| format!("{value} AS {name}"))
        .collect::<Vec<_>>()
        .join(", ");
    let query = format!("SELECT {projection}");
    let row = sqlx::query(sqlx::AssertSqlSafe(query))
        .fetch_one(connection)
        .await
        .expect("actual SQLite row");
    let names: Vec<_> = row.columns().iter().map(Column::name).collect();
    assert_eq!(names, NAMES);
    row
}

#[derive(Debug, PartialEq, Eq)]
struct Failure {
    index: String,
    sqlx_display: String,
    sqlx_debug: String,
    source_chain: Vec<String>,
    store_display: String,
    executor_display: String,
}

fn failure(error: Error) -> Failure {
    let Error::ColumnDecode { ref index, .. } = error else {
        panic!("fixed projection must report its typed column error: {error:?}");
    };
    let mut source_chain = Vec::new();
    let mut source = std::error::Error::source(&error);
    while let Some(current) = source {
        source_chain.push(current.to_string());
        source = current.source();
    }
    let store = crate::cognitive_store::unavailable(&error);
    let store_display = store.to_string();
    let executor = crate::LocalCompactExecutorError::from(store);
    Failure {
        index: index.clone(),
        sqlx_display: error.to_string(),
        sqlx_debug: format!("{error:?}"),
        source_chain,
        store_display,
        executor_display: executor.to_string(),
    }
}

#[tokio::test]
async fn fixed_columns_preserve_original_values_nulls_and_borrowed_text() {
    let options = ":memory:".parse().expect("SQLite options");
    let mut connection = codex_state::open_test_fixture_connection(&options)
        .await
        .expect("SQLite");
    let mut extremes = VALUES;
    extremes[0] = "-9223372036854775808";
    extremes[2] = "9223372036854775807";
    extremes[3] = "NULL";
    extremes[4] = "9223372036854775807";
    extremes[5] = "'fence' || char(0) || 'tail'";
    extremes[6] = "'multibyte-' || char(955) || char(128578)";
    extremes[9] = "NULL";
    for values in [VALUES, ["NULL"; 13], extremes] {
        let row = actual_row(&mut connection, &values).await;
        assert_eq!(ordinal(&row).expect("ordinal"), named(&row).expect("named"));
    }
    connection.close().await.expect("explicit SQLite close");
}

#[tokio::test]
async fn fixed_columns_preserve_type_utf8_and_nested_error_text() {
    let options = ":memory:".parse().expect("SQLite options");
    let mut connection = codex_state::open_test_fixture_connection(&options)
        .await
        .expect("SQLite");
    for index in 0..NAMES.len() {
        let mut values = VALUES;
        values[index] = "X'80'";
        let row = actual_row(&mut connection, &values).await;
        let original = failure(named(&row).expect_err("named type mismatch"));
        let current = failure(ordinal(&row).expect_err("checked ordinal type mismatch"));
        assert_eq!(current, original);
        assert_eq!(current.index, format!("{:?}", NAMES[index]));
    }
    for index in [1, 5, 6, 7, 8, 9, 10, 11, 12] {
        let mut values = VALUES;
        values[index] = "CAST(X'80' AS TEXT)";
        let row = actual_row(&mut connection, &values).await;
        assert_eq!(
            failure(ordinal(&row).expect_err("ordinal invalid UTF-8")),
            failure(named(&row).expect_err("named invalid UTF-8"))
        );
    }
    connection.close().await.expect("explicit SQLite close");
}

#[tokio::test]
async fn fixed_columns_preserve_first_failure_in_original_getter_order() {
    let options = ":memory:".parse().expect("SQLite options");
    let mut connection = codex_state::open_test_fixture_connection(&options)
        .await
        .expect("SQLite");
    for first in 0..NAMES.len() {
        for second in first + 1..NAMES.len() {
            let mut values = VALUES;
            values[first] = "X'80'";
            values[second] = "X'80'";
            let row = actual_row(&mut connection, &values).await;
            let current = failure(ordinal(&row).expect_err("ordinal first failure"));
            let original = failure(named(&row).expect_err("named first failure"));
            assert_eq!(current, original);
            assert_eq!(current.index, format!("{:?}", NAMES[first]));
        }
    }
    connection.close().await.expect("explicit SQLite close");
}
