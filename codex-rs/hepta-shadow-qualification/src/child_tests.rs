use std::path::Path;
use std::time::Duration;

use tokio::io::AsyncWriteExt;
use tokio::io::BufReader;

use super::child::MAX_PROTOCOL_LINE_BYTES;
use super::child::capture_stderr;
use super::child::persist_inbound;
use super::child::read_protocol_line;
use crate::QualificationError;
use crate::Surface;
use crate::durable::create_private_directory;

#[test]
fn persists_inbound_wire_before_rejecting_invalid_json() -> Result<(), QualificationError> {
    let temp = tempfile::tempdir()?;
    let root = private_child(temp.path(), "protocol")?;
    assert!(persist_inbound(&root, Surface::AppServer, 1, b"not-json\n").is_err());
    assert!(root.join("app_server-inbound-000001.raw.jsonl").is_file());
    assert!(
        root.join("app_server-inbound-000001.receipt.json")
            .is_file()
    );
    Ok(())
}

#[tokio::test]
async fn drains_and_bounds_stderr_while_hashing_the_full_stream() -> Result<(), QualificationError>
{
    let temp = tempfile::tempdir()?;
    let root = private_child(temp.path(), "protocol")?;
    let path = root.join("stderr.log");
    let (mut writer, reader) = tokio::io::duplex(2 * 1024 * 1024);
    let payload = vec![b'x'; 1024 * 1024 + 17];
    let write_task = tokio::spawn(async move {
        writer.write_all(&payload).await?;
        writer.shutdown().await
    });
    let outcome = capture_stderr(reader, path.clone()).await?;
    write_task
        .await
        .map_err(|error| QualificationError::State(error.to_string()))??;
    assert_eq!(outcome.size_bytes, 1024 * 1024 + 17);
    assert!(outcome.truncated);
    assert_eq!(std::fs::metadata(path)?.len(), 1024 * 1024);
    assert_eq!(outcome.sha256.len(), 64);
    Ok(())
}

fn private_child(parent: &Path, name: &str) -> Result<std::path::PathBuf, QualificationError> {
    let child = parent.join(name);
    create_private_directory(&child)?;
    Ok(child)
}

#[tokio::test]
async fn stdout_oversize_prefix_returns_without_newline_or_eof() -> Result<(), QualificationError> {
    let temp = tempfile::tempdir()?;
    let root = private_child(temp.path(), "protocol")?;
    let limit = MAX_PROTOCOL_LINE_BYTES + 1;
    let (mut writer, reader) = tokio::io::duplex(limit);
    writer.write_all(&vec![b'x'; limit]).await?;
    let mut reader = BufReader::new(reader);
    let wire = tokio::time::timeout(
        Duration::from_secs(/*secs*/ 5),
        read_protocol_line(&mut reader),
    )
    .await
    .map_err(|error| QualificationError::State(error.to_string()))??;
    // The writer is still open: completion cannot depend on EOF or a newline.
    assert_eq!(wire.len(), limit);
    assert!(matches!(
        persist_inbound(&root, Surface::AppServer, /*sequence*/ 1, &wire),
        Err(QualificationError::Invalid(_))
    ));
    let raw = std::fs::read(root.join("app_server-inbound-000001.raw.jsonl"))?;
    assert_eq!(raw, wire);
    let receipt: serde_json::Value = serde_json::from_slice(&std::fs::read(
        root.join("app_server-inbound-000001.receipt.json"),
    )?)
    .map_err(|error| QualificationError::Serialization(error.to_string()))?;
    assert_eq!(receipt["bounded_prefix"]["full_message_claimed"], false);
    assert_eq!(receipt["bounded_prefix"]["retained_prefix_bytes"], limit);
    writer.shutdown().await?;
    Ok(())
}

#[tokio::test]
async fn stdout_maximum_line_preserves_following_frames_and_clean_eof()
-> Result<(), QualificationError> {
    let temp = tempfile::tempdir()?;
    let root = private_child(temp.path(), "protocol")?;
    let mut first = Vec::with_capacity(MAX_PROTOCOL_LINE_BYTES);
    first.push(b'"');
    first.extend(std::iter::repeat_n(b'x', MAX_PROTOCOL_LINE_BYTES - 3));
    first.extend_from_slice(b"\"\n");
    let second = b"{\"id\":2}\n";
    let mut input = first.clone();
    input.extend_from_slice(second);
    let mut reader = BufReader::new(input.as_slice());
    let first_wire = read_protocol_line(&mut reader).await?;
    assert_eq!(first_wire, first);
    let value = persist_inbound(&root, Surface::AppServer, /*sequence*/ 1, &first_wire)?;
    assert_eq!(
        value.as_str().map(str::len),
        Some(MAX_PROTOCOL_LINE_BYTES - 3)
    );
    let second_wire = read_protocol_line(&mut reader).await?;
    assert_eq!(second_wire, second);
    let value = persist_inbound(&root, Surface::AppServer, /*sequence*/ 2, &second_wire)?;
    assert_eq!(value["id"], 2);
    assert!(read_protocol_line(&mut reader).await?.is_empty());
    let receipt: serde_json::Value = serde_json::from_slice(&std::fs::read(
        root.join("app_server-inbound-000001.receipt.json"),
    )?)
    .map_err(|error| QualificationError::Serialization(error.to_string()))?;
    assert!(receipt.get("bounded_prefix").is_none());
    let expected = serde_json::json!({
        "authority": false,
        "direction": "inbound_post_receive",
        "enforce": false,
        "outbound": false,
        "promotion": false,
        "raw_sha256": crate::digest::sha256(&first),
        "raw_size_bytes": first.len(),
        "schema": "hepta_shadow_qualification_protocol_artifact_v2",
        "schema_version": 2,
        "sequence": 1,
        "surface": "app_server",
    });
    assert_eq!(
        std::fs::read(root.join("app_server-inbound-000001.receipt.json"))?,
        crate::request::canonical_json(&expected)?
    );
    assert_eq!(
        std::fs::read(root.join("app_server-inbound-000002.raw.jsonl"))?,
        second
    );
    Ok(())
}

#[tokio::test]
async fn stdout_unterminated_eof_retains_observed_bytes_then_rejects()
-> Result<(), QualificationError> {
    let temp = tempfile::tempdir()?;
    let root = private_child(temp.path(), "protocol")?;
    let bytes = b"{\"id\":1}";
    let mut reader = BufReader::new(bytes.as_slice());
    let wire = read_protocol_line(&mut reader).await?;
    assert_eq!(wire, bytes);
    assert!(matches!(
        persist_inbound(&root, Surface::AppServer, /*sequence*/ 1, &wire),
        Err(QualificationError::Invalid(_))
    ));
    assert_eq!(
        std::fs::read(root.join("app_server-inbound-000001.raw.jsonl"))?,
        bytes
    );
    assert!(read_protocol_line(&mut reader).await?.is_empty());
    Ok(())
}

#[test]
fn direct_oversize_persistence_keeps_only_the_marked_prefix() -> Result<(), QualificationError> {
    let temp = tempfile::tempdir()?;
    let root = private_child(temp.path(), "protocol")?;
    let wire = vec![b'x'; 2 * MAX_PROTOCOL_LINE_BYTES];
    assert!(matches!(
        persist_inbound(&root, Surface::AppServer, /*sequence*/ 1, &wire),
        Err(QualificationError::Invalid(_))
    ));
    let raw = std::fs::read(root.join("app_server-inbound-000001.raw.jsonl"))?;
    assert_eq!(raw, wire[..MAX_PROTOCOL_LINE_BYTES + 1]);
    let receipt: serde_json::Value = serde_json::from_slice(&std::fs::read(
        root.join("app_server-inbound-000001.receipt.json"),
    )?)
    .map_err(|error| QualificationError::Serialization(error.to_string()))?;
    assert_eq!(receipt["raw_size_bytes"], MAX_PROTOCOL_LINE_BYTES + 1);
    assert_eq!(receipt["bounded_prefix"]["full_message_claimed"], false);
    Ok(())
}
