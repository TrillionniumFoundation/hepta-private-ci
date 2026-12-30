use crate::hnmf::AssetExtentV1;
use crate::hnmf::AssetManifestV1;
use crate::hnmf::HnmfContractError;
use crate::hnmf::ModalitySpanRefV1;
use crate::hnmf::validate_span_against_manifest_v1;
use crate::hnmf_learning::ForgetPropagationReceiptV1;
use crate::hnmf_learning::PlasticityBatchV1;
use crate::hnmf_learning::RecallPacketV1;
use crate::hnmf_learning::TopologyProposalV1;
use crate::strict::ValidateStrictV1;
use crate::wire::CognitiveContractV1;
use crate::wire::decode_wire_v1;

#[derive(serde::Deserialize)]
struct NegativeVectors {
    cases: Vec<NegativeVector>,
}

#[derive(serde::Deserialize)]
#[serde(rename_all = "camelCase")]
struct NegativeVector {
    name: String,
    expected_error_contains: String,
    wire: String,
}

fn assert_negative<T: CognitiveContractV1>(
    name: &str,
    validate: impl FnOnce(&T) -> Result<(), HnmfContractError>,
) {
    let vectors: NegativeVectors =
        serde_json::from_str(NEGATIVE_VECTORS).expect("original negative-vector corpus");
    let vector = vectors
        .cases
        .into_iter()
        .find(|vector| vector.name == name)
        .expect("original named negative vector");
    // These historical bytes remain readable by the compatibility wire API.
    // Contextual rejection is an explicit admission policy.
    let value = decode_wire_v1::<T>(vector.wire.as_bytes()).expect("legacy wire compatibility");
    let error = validate(&value).expect_err("explicit validation must reject the negative vector");
    let actual = format!("{error:?}");
    assert!(
        actual.contains(&vector.expected_error_contains),
        "{}: expected {}, got {actual}",
        vector.name,
        vector.expected_error_contains
    );
}

#[test]
fn duplicate_selected_event_logical_identity() {
    assert_negative::<RecallPacketV1>(
        "duplicate-selected-event-logical-identity",
        ValidateStrictV1::validate_strict_v1,
    );
}

#[test]
fn duplicate_active_node_logical_identity() {
    assert_negative::<RecallPacketV1>(
        "duplicate-active-node-logical-identity",
        ValidateStrictV1::validate_strict_v1,
    );
}

#[test]
fn conflicting_weight_proposal_logical_identity() {
    assert_negative::<PlasticityBatchV1>(
        "conflicting-weight-proposal-logical-identity",
        ValidateStrictV1::validate_strict_v1,
    );
}

#[test]
fn conflicting_threshold_proposal_logical_identity() {
    assert_negative::<PlasticityBatchV1>(
        "conflicting-threshold-proposal-logical-identity",
        ValidateStrictV1::validate_strict_v1,
    );
}

#[test]
fn duplicate_topology_node_logical_identity() {
    assert_negative::<TopologyProposalV1>(
        "duplicate-topology-node-logical-identity",
        ValidateStrictV1::validate_strict_v1,
    );
}

#[test]
fn invalid_json_pointer_escape() {
    assert_negative::<ModalitySpanRefV1>("invalid-json-pointer-escape", |span| {
        let manifest = AssetManifestV1 {
            asset_sha256: span.asset_sha256,
            modality: span.modality,
            extent: AssetExtentV1::StructuredData,
            preprocessor_manifest_sha256: span.preprocessor_manifest_sha256,
        };
        validate_span_against_manifest_v1(&manifest, span)
    });
}

#[test]
fn retired_synapse_self_loop() {
    assert_negative::<ForgetPropagationReceiptV1>(
        "retired-synapse-self-loop",
        ValidateStrictV1::validate_strict_v1,
    );
}

// Original seven wire vectors and their diagnostic expectations, byte for byte.
// The tests bind them to explicit validators instead of changing legacy Wire V1.
const NEGATIVE_VECTORS: &str = r###"{
  "schema": "hepta.cognitive-types.negative-vectors.v1",
  "schemaVersion": 1,
  "cases": [
    {
      "name": "duplicate-selected-event-logical-identity",
      "contract": "RecallPacketV1",
      "reason": "same eventId and revision bind two digests",
      "expectedErrorContains": "DuplicateIdentity(\"selectedEvents\")",
      "wire": "{\"contract\":\"RecallPacketV1\",\"payload\":{\"abstain\":null,\"activationPaths\":[],\"activeNodes\":[{\"activationPpm\":800000,\"nodeId\":\"node:1\",\"population\":\"semantic_concept\"}],\"confidencePpm\":800000,\"contradictions\":[],\"coveragePpm\":900000,\"cueDigest\":\"5555555555555555555555555555555555555555555555555555555555555555\",\"engramSnapshotDigest\":\"7777777777777777777777777777777777777777777777777777777777777777\",\"eventSnapshotDigest\":\"6666666666666666666666666666666666666666666666666666666666666666\",\"oodPpm\":100000,\"resourceReceipt\":{\"activeNodeCount\":1,\"candidateEventCount\":2,\"nodeCount\":1,\"settlingSteps\":1,\"synapseCount\":0},\"selectedEvents\":[{\"eventDigest\":\"8888888888888888888888888888888888888888888888888888888888888888\",\"eventId\":\"event:1\",\"revision\":1},{\"eventDigest\":\"9999999999999999999999999999999999999999999999999999999999999999\",\"eventId\":\"event:1\",\"revision\":1}]},\"schema\":\"hepta.hnmf.recall-packet.v1\",\"schemaVersion\":1}"
    },
    {
      "name": "duplicate-active-node-logical-identity",
      "contract": "RecallPacketV1",
      "reason": "same nodeId binds two activations",
      "expectedErrorContains": "DuplicateIdentity(\"activeNodes\")",
      "wire": "{\"contract\":\"RecallPacketV1\",\"payload\":{\"abstain\":null,\"activationPaths\":[],\"activeNodes\":[{\"activationPpm\":800000,\"nodeId\":\"node:1\",\"population\":\"semantic_concept\"},{\"activationPpm\":800001,\"nodeId\":\"node:1\",\"population\":\"semantic_concept\"}],\"confidencePpm\":800000,\"contradictions\":[],\"coveragePpm\":900000,\"cueDigest\":\"5555555555555555555555555555555555555555555555555555555555555555\",\"engramSnapshotDigest\":\"7777777777777777777777777777777777777777777777777777777777777777\",\"eventSnapshotDigest\":\"6666666666666666666666666666666666666666666666666666666666666666\",\"oodPpm\":100000,\"resourceReceipt\":{\"activeNodeCount\":2,\"candidateEventCount\":1,\"nodeCount\":2,\"settlingSteps\":1,\"synapseCount\":0},\"selectedEvents\":[{\"eventDigest\":\"8888888888888888888888888888888888888888888888888888888888888888\",\"eventId\":\"event:1\",\"revision\":1}]},\"schema\":\"hepta.hnmf.recall-packet.v1\",\"schemaVersion\":1}"
    },
    {
      "name": "conflicting-weight-proposal-logical-identity",
      "contract": "PlasticityBatchV1",
      "reason": "same synapse key has two proposed successors",
      "expectedErrorContains": "DuplicateIdentity(\"weightProposals\")",
      "wire": "{\"contract\":\"PlasticityBatchV1\",\"payload\":{\"currentSnapshotImmutable\":true,\"nextGeneration\":2,\"outcomeSignalDigest\":\"cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc\",\"predecessorGeneration\":1,\"productionActivationAllowed\":false,\"thresholdProposals\":[{\"deltaPpm\":-31250,\"newThresholdQ16\":-2048,\"nodeId\":\"node:1\",\"oldThresholdQ16\":0}],\"weightProposals\":[{\"deltaPpm\":15625,\"newWeightQ16\":1024,\"oldWeightQ16\":0,\"relation\":\"associative\",\"sourceNodeId\":\"node:1\",\"targetNodeId\":\"node:2\"},{\"deltaPpm\":31250,\"newWeightQ16\":2048,\"oldWeightQ16\":0,\"relation\":\"associative\",\"sourceNodeId\":\"node:1\",\"targetNodeId\":\"node:2\"}]},\"schema\":\"hepta.hnmf.plasticity-batch.v1\",\"schemaVersion\":1}"
    },
    {
      "name": "conflicting-threshold-proposal-logical-identity",
      "contract": "PlasticityBatchV1",
      "reason": "same nodeId has two proposed thresholds",
      "expectedErrorContains": "DuplicateIdentity(\"thresholdProposals\")",
      "wire": "{\"contract\":\"PlasticityBatchV1\",\"payload\":{\"currentSnapshotImmutable\":true,\"nextGeneration\":2,\"outcomeSignalDigest\":\"cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc\",\"predecessorGeneration\":1,\"productionActivationAllowed\":false,\"thresholdProposals\":[{\"deltaPpm\":-31250,\"newThresholdQ16\":-2048,\"nodeId\":\"node:1\",\"oldThresholdQ16\":0},{\"deltaPpm\":-15625,\"newThresholdQ16\":-1024,\"nodeId\":\"node:1\",\"oldThresholdQ16\":0}],\"weightProposals\":[{\"deltaPpm\":31250,\"newWeightQ16\":2048,\"oldWeightQ16\":0,\"relation\":\"associative\",\"sourceNodeId\":\"node:1\",\"targetNodeId\":\"node:2\"}]},\"schema\":\"hepta.hnmf.plasticity-batch.v1\",\"schemaVersion\":1}"
    },
    {
      "name": "duplicate-topology-node-logical-identity",
      "contract": "TopologyProposalV1",
      "reason": "same nodeId has two topology definitions",
      "expectedErrorContains": "DuplicateIdentity(\"topologyNodes\")",
      "wire": "{\"contract\":\"TopologyProposalV1\",\"payload\":{\"compatibilityPlanDigest\":\"eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee\",\"lesionPlanDigest\":\"1111111111111111111111111111111111111111111111111111111111111111\",\"operation\":\"add\",\"predecessorTopologyDigest\":\"dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd\",\"proposalId\":\"topology-proposal:1\",\"resourceDelta\":{\"edgeDelta\":0,\"nodeDelta\":2,\"residentBytesUpperBoundDelta\":4096},\"rollbackPlanDigest\":\"2222222222222222222222222222222222222222222222222222222222222222\",\"securityReviewDigest\":\"ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff\",\"state\":\"qualification_required\",\"typedNodesEdges\":{\"edges\":[],\"nodes\":[{\"label\":\"new-node\",\"nodeId\":\"node:3\",\"population\":\"meta_memory\"},{\"label\":\"new-node-z\",\"nodeId\":\"node:3\",\"population\":\"meta_memory\"}]}},\"schema\":\"hepta.hnmf.topology-proposal.v1\",\"schemaVersion\":1}"
    },
    {
      "name": "invalid-json-pointer-escape",
      "contract": "ModalitySpanRefV1",
      "reason": "RFC 6901 permits only ~0 and ~1 escapes",
      "expectedErrorContains": "Invalid(\"JSON pointer escape\")",
      "wire": "{\"contract\":\"ModalitySpanRefV1\",\"payload\":{\"assetSha256\":\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\"featureBlobSha256\":null,\"modality\":\"structured_data\",\"preprocessorManifestSha256\":\"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\"privacyClass\":\"agent_private\",\"range\":{\"kind\":\"json_pointer\",\"pointer\":\"/a~2\"},\"redactionMaskSha256\":null,\"spanId\":\"span:1\",\"symbolicProjectionSha256\":null,\"uncertaintyPpm\":10000},\"schema\":\"hepta.hnmf.modality-span-ref.v1\",\"schemaVersion\":1}"
    },
    {
      "name": "retired-synapse-self-loop",
      "contract": "ForgetPropagationReceiptV1",
      "reason": "retired references obey the same no-self-loop identity invariant",
      "expectedErrorContains": "Invalid(\"retired synapse self-loop\")",
      "wire": "{\"contract\":\"ForgetPropagationReceiptV1\",\"payload\":{\"artifactRevocationRequired\":true,\"eventId\":\"event:1\",\"nextGeneration\":2,\"predecessorGeneration\":1,\"projectionRebuildRequired\":true,\"retiredNodeIds\":[\"node:1\"],\"retiredSynapses\":[{\"relation\":\"associative\",\"sourceNodeId\":\"node:1\",\"targetNodeId\":\"node:1\"}]},\"schema\":\"hepta.hnmf.forget-propagation-receipt.v1\",\"schemaVersion\":1}"
    }
  ]
}
"###;
