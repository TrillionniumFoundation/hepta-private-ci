use pretty_assertions::assert_eq;
use serde_json::json;

use crate::trajectory_head::tests::Fixture;
use crate::trajectory_head::tests::Q;
use crate::trajectory_head::tests::digest;
use crate::trajectory_head::tests::fixture;
use crate::trajectory_head::tests::must;
use crate::*;

pub(crate) fn mcp_fixture(tag: &str, x: i64) -> (Fixture, String, String) {
    let mut value = fixture(tag, x, "right");
    value.source.namespace_digest = digest("fixture:mcp-capture-owner");
    value.source.schema_digest = digest("fixture:mcp-2026-07-28");
    value.source.host_version_digest = digest("mcp-client.fixture.1");
    value.map.source_schema_digest = value.source.schema_digest;
    let request = json!({
        "jsonrpc": "2.0", "id": 7, "method": "tools/call",
        "params": { "name": "right", "arguments": {},
            "_meta": {
                "io.modelcontextprotocol/protocolVersion": "2026-07-28",
                "io.modelcontextprotocol/clientInfo": { "name": "fixture", "version": "mcp-client.fixture.1" },
                "io.modelcontextprotocol/clientCapabilities": {}
            }
        }
    }).to_string();
    let response = r#"{"jsonrpc":"2.0","id":7,"result":{"resultType":"complete","content":[{"type":"text","text":"observed"}],"isError":false}}"#.to_owned();
    repin(&mut value, &request, &response);
    (value, request, response)
}

fn repin(value: &mut Fixture, request: &str, response: &str) {
    value.projection.source_record_digest =
        must(trajectory_mcp_exchange_digest_v1(request, response));
}

#[test]
fn trajectory_head_mcp_and_native_preserve_two_declared_sources_in_real_statistics() {
    let native = fixture("native", Q, "left");
    let (mcp, request, response) = mcp_fixture("mcp", Q);
    let a = native.sample();
    let b = must(TrajectoryHeadSampleV1::from_mcp(
        &mcp.observed(),
        &request,
        &response,
    ));
    let joined = must(TrajectoryHeadBatchV1::from_samples(
        &native.contract,
        &[a.clone(), b.clone()],
    ));
    let native_batch = must(TrajectoryHeadBatchV1::from_samples(&native.contract, &[a]));
    let mcp_batch = must(TrajectoryHeadBatchV1::from_samples(&mcp.contract, &[b]));
    assert_eq!(
        must(
            native_batch
                .statistics()
                .merge_exact(mcp_batch.statistics())
        ),
        *joined.statistics()
    );
    assert_eq!(joined.statistics().gram_q48(), &[2_i128 * (1 << 48); 4]);
    assert_ne!(
        joined.provenance()[0].source.teacher_id,
        joined.provenance()[1].source.teacher_id
    );
    assert_ne!(
        joined.provenance()[0].source.schema_digest,
        joined.provenance()[1].source.schema_digest
    );
}

#[test]
fn trajectory_head_mcp_rpc_tool_incomplete_and_missing_result_are_not_success() {
    let (mut value, request, _) = mcp_fixture("errors", Q);
    for (response, expected) in [
        (
            r#"{"jsonrpc":"2.0","id":7,"error":{"code":-32602,"message":"invalid arguments"}}"#,
            TrajectoryHeadErrorV1::RpcError,
        ),
        (
            r#"{"jsonrpc":"2.0","id":7,"result":{"resultType":"complete","content":[],"isError":true}}"#,
            TrajectoryHeadErrorV1::ToolError,
        ),
        (
            r#"{"jsonrpc":"2.0","id":7,"result":{"resultType":"input_required","content":[]}}"#,
            TrajectoryHeadErrorV1::IncompleteResult,
        ),
        (
            r#"{"jsonrpc":"2.0","id":7,"result":{"resultType":"unknown_extension","content":[]}}"#,
            TrajectoryHeadErrorV1::InvalidWire,
        ),
        (
            r#"{"jsonrpc":"2.0","id":7,"result":{"content":[]}}"#,
            TrajectoryHeadErrorV1::InvalidWire,
        ),
        (
            r#"{"jsonrpc":"2.0","id":7,"result":{"resultType":"complete"}}"#,
            TrajectoryHeadErrorV1::InvalidWire,
        ),
        (
            r#"{"jsonrpc":"2.0","id":7,"result":{"resultType":"complete","content":[{}]}}"#,
            TrajectoryHeadErrorV1::InvalidWire,
        ),
    ] {
        repin(&mut value, &request, response);
        assert_eq!(
            TrajectoryHeadSampleV1::from_mcp(&value.observed(), &request, response),
            Err(expected)
        );
    }
}

#[test]
fn trajectory_head_mcp_rejects_ambiguous_ids_duplicate_controls_and_missing_metadata() {
    let (mut value, request, response) = mcp_fixture("wire", Q);
    let wrong_id = response.replace("\"id\":7", "\"id\":\"7\"");
    repin(&mut value, &request, &wrong_id);
    assert_eq!(
        TrajectoryHeadSampleV1::from_mcp(&value.observed(), &request, &wrong_id),
        Err(TrajectoryHeadErrorV1::InvalidWire)
    );
    for response in [
        r#"{"jsonrpc":"2.0","id":7,"result":{"resultType":"complete","content":[],"isError":false,"isError":true}}"#,
        r#"{"jsonrpc":"2.0","id":7,"result":{"resultType":"complete","content":[]},"error":null}"#,
        r#"{"jsonrpc":"2.0","id":7,"result":{"resultType":"complete","content":[],"isError":"false"}}"#,
    ] {
        repin(&mut value, &request, response);
        assert_eq!(
            TrajectoryHeadSampleV1::from_mcp(&value.observed(), &request, response),
            Err(TrajectoryHeadErrorV1::InvalidWire)
        );
    }
    let missing = r#"{"jsonrpc":"2.0","id":7,"method":"tools/call","params":{"name":"right","arguments":{}}}"#;
    repin(&mut value, missing, &response);
    assert_eq!(
        TrajectoryHeadSampleV1::from_mcp(&value.observed(), missing, &response),
        Err(TrajectoryHeadErrorV1::InvalidWire)
    );
}

#[test]
fn trajectory_head_mcp_reserialization_is_not_a_second_occurrence() {
    let (mut value, request, response) = mcp_fixture("duplicates", Q);
    let original = must(TrajectoryHeadSampleV1::from_mcp(
        &value.observed(),
        &request,
        &response,
    ));
    let reformatted = format!("  {request}\n");
    repin(&mut value, &reformatted, &response);
    let changed = must(TrajectoryHeadSampleV1::from_mcp(
        &value.observed(),
        &reformatted,
        &response,
    ));
    assert_eq!(
        original.provenance().sample_id,
        changed.provenance().sample_id
    );
    assert_ne!(
        original.provenance().source_record_digest,
        changed.provenance().source_record_digest
    );
    assert_eq!(
        TrajectoryHeadBatchV1::from_samples(&value.contract, &[original, changed]),
        Err(TrajectoryHeadErrorV1::Statistics(
            HeadLearningErrorV1::DuplicateSample
        ))
    );
}

#[test]
fn trajectory_head_mcp_pins_host_projection_exact_tool_and_wire_capacity() {
    let (mut value, request, response) = mcp_fixture("pins", Q);
    value.projection.source_record_digest = digest("stale");
    assert_eq!(
        TrajectoryHeadSampleV1::from_mcp(&value.observed(), &request, &response),
        Err(TrajectoryHeadErrorV1::ProjectionMismatch)
    );
    repin(&mut value, &request, &response);
    value.source.host_version_digest = digest("different-client-version");
    assert_eq!(
        TrajectoryHeadSampleV1::from_mcp(&value.observed(), &request, &response),
        Err(TrajectoryHeadErrorV1::SourceBindingMismatch)
    );
    value.source.host_version_digest = digest("mcp-client.fixture.1");
    let unknown_tool = request.replace("\"right\"", "\"unknown-tool\"");
    repin(&mut value, &unknown_tool, &response);
    assert_eq!(
        TrajectoryHeadSampleV1::from_mcp(&value.observed(), &unknown_tool, &response),
        Err(TrajectoryHeadErrorV1::UnknownAction)
    );
    assert_eq!(
        trajectory_mcp_exchange_digest_v1(&" ".repeat(64 * 1024 + 1), &response),
        Err(TrajectoryHeadErrorV1::Capacity)
    );
}
