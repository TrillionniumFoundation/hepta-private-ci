//! Failure-only observations of this synthetic, owned hosted fixture.
//! Never retries a write, opens the original database in SQLite, migrates it,
//! or treats a current owner statement as proof that a write did not commit.
use std::io::Read;
use std::path::Path;
use std::time::Duration;

use anyhow::Context;
use codex_hepta_agentd::AgentdError;
use codex_hepta_contracts::Sha256Digest;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use serde_json::Value;
use serde_json::json;

use crate::owner_fixture::OwnerFixture;
use crate::support::fleet::AgentFixture;
use crate::support::fleet::FleetHarness;

fn emit(stage: &str, observation: Value) {
    println!(
        "{}",
        json!({
            "profile": "hepta.dev-native-memory.failure-observation.v1",
            "stage": stage,
            "observation": observation,
            "write_retry_count": 0,
            "recovery_or_training_authority": false,
        })
    );
}

fn error_observation(error: impl std::fmt::Display) -> Value {
    let message = error.to_string();
    let mut end = message.len().min(2_048);
    while !message.is_char_boundary(end) {
        end -= 1;
    }
    json!({
        "status": "ERROR",
        "message_prefix": &message[..end],
        "message_bytes": message.len(),
        "message_sha256": Sha256Digest::for_bytes(message.as_bytes()),
        "message_complete": end == message.len(),
    })
}

pub(crate) async fn retain(
    fleet: &mut FleetHarness,
    agent: &AgentFixture,
    owner: &mut OwnerFixture,
    results: [&Result<Value, AgentdError>; 2],
    inputs: [&str; 2],
) {
    let attempts = results
        .iter()
        .zip(inputs)
        .map(|(result, input)| {
            let observed = match result {
                Ok(value) => json!({"status": "RESPONSE_RECEIVED", "response": value}),
                Err(error) => error_observation(error),
            };
            json!({
                "input_json": input,
                "input_sha256": Sha256Digest::for_bytes(input.as_bytes()),
                "result": observed,
            })
        })
        .collect::<Vec<_>>();
    emit(
        "both_original_results",
        json!({
            "attempts": attempts,
            "commit_disposition": "UNKNOWN",
            "inputs_are_explicitly_synthetic": true,
        }),
    );
    match owner.current().await {
        Ok(head) => emit(
            "owner_before_agent_stop",
            json!({
                "signed_reply_verified_head": head,
                "raw_signed_reply_retained": false,
            }),
        ),
        Err(error) => emit("owner_before_agent_stop", error_observation(error)),
    }
    let stopped = match crate::stop_agent(fleet, agent) {
        Ok(()) => {
            emit("agent_stop", json!({"status": "CONFIRMED_STOPPED"}));
            true
        }
        Err(error) => {
            emit("agent_stop", error_observation(error));
            false
        }
    };
    if stopped {
        match tokio::time::timeout(
            Duration::from_secs(/*secs*/ 3),
            observe_memory_copies(agent.layout.cognitive_root()),
        )
        .await
        {
            Ok(Ok(observed)) => emit("memory_copies", observed),
            Ok(Err(error)) => emit("memory_copies", error_observation(error)),
            Err(error) => emit("memory_copies", error_observation(error)),
        }
    } else {
        emit(
            "memory_copies",
            json!({"status": "NOT_READ", "reason": "agent stop unconfirmed"}),
        );
    }
    match owner.current().await {
        Ok(head) => emit(
            "owner_after_agent_stop",
            json!({
                "signed_reply_verified_head": head,
                "raw_signed_reply_retained": false,
            }),
        ),
        Err(error) => emit("owner_after_agent_stop", error_observation(error)),
    }
    match owner.stop() {
        Ok(()) => emit(
            "owner_cleanup",
            json!({"status": "ORIGINAL_STOP_CHECKS_PASSED"}),
        ),
        Err(error) => emit("owner_cleanup", error_observation(error)),
    }
}

// All files belong to the test's new directory and its Agentd has stopped.
// Copy sidecars along with each database. SQLite may create or update sidecars
// only in the disposable copy. These observations do not compute a full cut.
async fn observe_memory_copies(root: &Path) -> anyhow::Result<Value> {
    const MAX_FILE_BYTES: u64 = 16 * 1024 * 1024;
    let directory = tempfile::tempdir()?;
    let config =
        SqliteConfig::from_sqlite_home(AbsolutePathBuf::from_absolute_path(directory.path())?);
    let mut entries = std::fs::read_dir(root)?
        .take(33)
        .collect::<Result<Vec<_>, _>>()?;
    anyhow::ensure!(entries.len() <= 32, "diagnostic source file bound");
    entries.sort_by_key(std::fs::DirEntry::file_name);
    let mut files = Vec::new();
    let mut databases = Vec::new();
    let mut total = 0_u64;
    for entry in entries {
        let name = entry.file_name();
        let name = name.to_str().context("diagnostic file name")?;
        anyhow::ensure!(
            entry.file_type()?.is_file(),
            "diagnostic source is not a regular file"
        );
        let file = std::fs::File::open(entry.path())?;
        let before = file.metadata()?;
        let mut bytes = Vec::new();
        (&file).take(MAX_FILE_BYTES + 1).read_to_end(&mut bytes)?;
        let after = file.metadata()?;
        total += u64::try_from(bytes.len())?;
        anyhow::ensure!(
            u64::try_from(bytes.len())? <= MAX_FILE_BYTES
                && total <= 32 * 1024 * 1024
                && before.len() == after.len()
                && before.modified()? == after.modified()?
                && after.len() == u64::try_from(bytes.len())?,
            "diagnostic source changed or exceeded its bound"
        );
        anyhow::ensure!(
            name != ".cognitive-active-v1" || bytes.len() <= 256,
            "diagnostic active pointer bound"
        );
        std::fs::write(directory.path().join(name), &bytes)?;
        files.push(json!({
            "name": name,
            "bytes": bytes.len(),
            "sha256": Sha256Digest::for_bytes(&bytes),
            "active_pointer_bytes": if name == ".cognitive-active-v1" { Some(&bytes) } else { None },
        }));
        if name.ends_with(".sqlite3") {
            databases.push(name.to_string());
        }
    }
    emit(
        "memory_source_files",
        json!({
            "files": files,
            "source_database_bytes_retained": false,
            "source_database_opened_in_sqlite": false,
        }),
    );
    anyhow::ensure!(
        !databases.is_empty() && databases.len() <= 4,
        "diagnostic database bound"
    );
    let mut observed = Vec::new();
    for name in databases {
        emit(
            "memory_copy_database_open",
            json!({"database": name, "status": "INTENT"}),
        );
        let database = config
            .open_read_only_pool(&directory.path().join(&name))
            .await?;
        let result = async {
            let counts: (i64, i64, i64, i64) = sqlx::query_as(
                "SELECT (SELECT COUNT(*) FROM source_ledger),
                        (SELECT COUNT(*) FROM memory_revisions),
                        (SELECT COUNT(*) FROM kg_nodes),
                        (SELECT COUNT(*) FROM kg_edges)",
            )
            .fetch_one(&database)
            .await?;
            let rows: Vec<(String, i64, String, String)> = sqlx::query_as(
                "SELECT memory_id, revision, content_sha256, verification
                 FROM memory_revisions ORDER BY memory_id, revision LIMIT 3",
            )
            .fetch_all(&database)
            .await?;
            Ok::<_, anyhow::Error>(json!({
                "database": name,
                "source_memory_node_edge_counts": counts,
                "first_three_memory_id_revision_sha256_verification_rows": rows,
                "complete_memory_rows": counts.1 <= 3,
                "full_canonical_cut_computed": false,
            }))
        }
        .await;
        match &result {
            Ok(value) => emit("memory_copy_database_result", value.clone()),
            Err(error) => emit(
                "memory_copy_database_result",
                json!({
                    "database": name, "error": error_observation(error),
                }),
            ),
        }
        database.close().await;
        emit(
            "memory_copy_database_close",
            json!({"database": name, "status": "CLOSED"}),
        );
        observed.push(result?);
    }
    Ok(json!({
        "status": "READ_ONLY_COPY_OBSERVATIONS",
        "databases": observed,
        "source_files_migrated_or_repaired": false,
        "commit_disposition_not_inferred_from_errors": true,
    }))
}
