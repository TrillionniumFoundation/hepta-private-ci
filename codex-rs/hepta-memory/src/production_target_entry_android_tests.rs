//! Concrete Android entry is paired with the complete Product Android module.

use super::*;
use base64::Engine;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;
use std::collections::BTreeMap;
use std::collections::VecDeque;
use std::sync::Arc;
use std::sync::Mutex;

use crate::ANDROID_SET_TEXT_TOPIC_V1;
use crate::OriginalAndroidTextDevice;
use crate::android_text_operation_intent;
use crate::production_android_wire::AndroidSetTextV1;

type TestResult = Result<(), Box<dyn std::error::Error>>;

fn fixture() -> (AndroidSetTextV1, String, Value) {
    let golden: Value =
        serde_json::from_str(include_str!("../tests/fixtures/android-bound-text-v1.json"))
            .expect("wire fixture");
    let raw = golden["request_utf8"]
        .as_str()
        .expect("fixture request")
        .to_string();
    (
        AndroidSetTextV1::from_json(&raw).expect("valid fixture"),
        raw,
        golden,
    )
}

fn request(raw: String) -> Result<ProductionDispatchRequest, String> {
    let intent = android_text_operation_intent(
        &raw,
        StableId::new("fixture-original-subject").map_err(|e| e.to_string())?,
        Generation::new(1).map_err(|e| e.to_string())?,
    )?;
    Ok(ProductionDispatchRequest {
        schema_version: crate::PRODUCTION_DURABLE_WRITER_SCHEMA_VERSION,
        namespace: crate::PRODUCTION_DURABLE_WRITER_NAMESPACE.to_string(),
        lease_id: "fixture-original-source".to_string(),
        occurrence_key: intent.operation_id().to_string(),
        topic: ANDROID_SET_TEXT_TOPIC_V1.to_string(),
        payload_sha256: Sha256Digest::for_bytes(raw.as_bytes()),
        payload_json: raw,
        idempotency_key: intent.operation_id().to_string(),
        operation_scope_sha256: Sha256Digest::parse(intent.scope_digest().to_string())?,
        operation_subject_id: intent.subject_id().to_string(),
        operation_destination_id: intent.destination_id().to_string(),
        operation_semantic_sha256: Sha256Digest::parse(intent.semantic_digest().to_string())?,
        operation_policy_generation: 1,
        expected_predecessor_sha256: None,
        operation_digest: Sha256Digest::for_bytes(b"fixture-only-final-use"),
    })
}

fn replies(payload: &AndroidSetTextV1, digest: &Sha256Digest) -> (Value, Value) {
    let common = json!({
        "ok":true,"organ_protocol":"pocket4-bound-text-v1","receiver_generation":payload.observation.generation,
        "operation_id":payload.operation_id,"payload_sha256":digest,"causal_receipt_persisted":false,
        "business_success_verified":false,"automatic_retry":false,"accessibility_mode":"none",
        "restored_flags":1,"touch_exploration_after":false,"accessibility_mode_restoration_verified":true
    });
    let mut apply = common.clone();
    for (key, value) in json!({"performed":"set-text","characters":payload.value.chars().count(),"readback_verified":true,
        "password":false,"action_submitted":true,"receiver_preconditions_checked":true,"postcondition_observed":true,
        "independent_readback_required":true,"receiver_action_observed_elapsed_ms":1500}).as_object().expect("apply fields") {
        apply[key] = value.clone();
    }
    let mut observation = serde_json::to_value(&payload.observation).expect("observation fixture");
    observation["observed_elapsed_ms"] = json!(1600);
    observation["target"]["prior_text_sha256"] =
        json!(Sha256Digest::for_bytes(payload.value.as_bytes()));
    let mut node = observation["target"].clone();
    node.as_object_mut().expect("node").remove("node_sha256");
    // The wire protocol hashes lexicographically ordered node fields. Cargo
    // and Bazel may unify different serde_json/preserve_order features.
    let canonical_node: BTreeMap<_, _> = node.as_object().expect("node").iter().collect();
    observation["target"]["node_sha256"] = json!(Sha256Digest::for_bytes(
        &serde_json::to_vec(&canonical_node).expect("canonical node")
    ));
    let mut readback = common;
    for (key, value) in json!({"observation":observation,"destination_id":payload.destination_id,"action_submitted":false,
        "independent_readback":true,"state_matches_requested_value":true,"terminal_outcome":"unproven"}).as_object().expect("read fields") {
        readback[key] = value.clone();
    }
    (apply, readback)
}

struct Device {
    replies: Mutex<VecDeque<Result<Vec<u8>, String>>>,
    calls: Mutex<Vec<(String, Vec<u8>)>>,
}

impl Device {
    fn new(replies: Vec<Result<Vec<u8>, String>>) -> Self {
        Self {
            replies: Mutex::new(replies.into()),
            calls: Mutex::new(Vec::new()),
        }
    }

    fn exchange(&self, mode: &str, raw: &[u8]) -> Result<Vec<u8>, String> {
        self.calls
            .lock()
            .expect("calls")
            .push((mode.to_string(), raw.to_vec()));
        self.replies
            .lock()
            .expect("replies")
            .pop_front()
            .unwrap_or_else(|| Err("no fixture reply".to_string()))
    }
}

impl OriginalAndroidTextDevice for Device {
    fn apply(&self, raw: &[u8]) -> Result<Vec<u8>, String> {
        self.exchange("apply", raw)
    }
    fn readback(&self, raw: &[u8]) -> Result<Vec<u8>, String> {
        self.exchange("readback", raw)
    }
    fn invalidate(&self) {
        self.calls
            .lock()
            .expect("calls")
            .push(("invalidate".to_string(), Vec::new()));
    }
}

struct UnsupportedWrapper<'a>(&'a ProductionAndroidTextTarget);

impl ProductionOutboxTarget for UnsupportedWrapper<'_> {
    fn dispatch<'a>(&'a self, _: ProductionDispatchRequest) -> ProductionDispatchFuture<'a> {
        panic!("unsupported wrapper must never enter its arbitrary dispatch")
    }
}

impl FinalUseProductionOutboxTarget for UnsupportedWrapper<'_> {
    fn destination_id(&self) -> &str {
        self.0.destination_id()
    }
}

struct DelegatingWrapper<'a>(&'a ProductionAndroidTextTarget);

impl ProductionOutboxTarget for DelegatingWrapper<'_> {
    fn dispatch<'a>(&'a self, _: ProductionDispatchRequest) -> ProductionDispatchFuture<'a> {
        panic!("protected entry must call the retained concrete Android target")
    }
}

impl FinalUseProductionOutboxTarget for DelegatingWrapper<'_> {
    fn destination_id(&self) -> &str {
        self.0.destination_id()
    }

    fn protected_entry(&self) -> ProductionTargetEntry<'_> {
        self.0.protected_entry()
    }
}

#[tokio::test]
async fn android_entry_accepts_only_exact_destination_topic_and_closed_concrete_kind() -> TestResult
{
    let temp = tempfile::TempDir::new()?;
    crate::cognitive_test_support::create_private_fleet_root(&temp.path().join("fleet"))?;
    let owner = crate::cognitive_test_support::agent_id(91);
    let layout = crate::cognitive_test_support::layout(&temp, &owner);
    let store = CognitiveStore::open(&layout).await?;
    let (payload, _, _) = fixture();
    let device = Arc::new(Device::new(Vec::new()));
    let target = ProductionAndroidTextTarget::new(&payload.observation, device.clone())?;
    let entry = target.protected_entry();
    entry.require_compatible(&store, target.destination_id(), ANDROID_SET_TEXT_TOPIC_V1)?;
    for (destination, topic) in [
        (
            format!("{}-changed", target.destination_id()),
            ANDROID_SET_TEXT_TOPIC_V1,
        ),
        (
            target.destination_id().to_string(),
            "hepta.android.set-text.v2",
        ),
    ] {
        assert!(matches!(
            entry.require_compatible(&store, &destination, topic),
            Err(ProductionWriterError::Invalid(_))
        ));
    }
    let unsupported = UnsupportedWrapper(&target);
    let entry = unsupported.protected_entry();
    assert!(matches!(
        entry.require_compatible(&store, target.destination_id(), ANDROID_SET_TEXT_TOPIC_V1),
        Err(ProductionWriterError::Invalid(_))
    ));
    let (_, raw, _) = fixture();
    assert!(matches!(
        entry.dispatch_sync(request(raw)?),
        Err(ProductionWriterError::Invalid(_))
    ));
    assert!(device.calls.lock().expect("calls").is_empty());
    store.close().await;
    Ok(())
}

#[tokio::test]
async fn android_concrete_entry_finishes_apply_and_independent_read_before_poll() -> TestResult {
    for delegated in [false, true] {
        let (payload, raw, _) = fixture();
        let request = request(raw.clone())?;
        let (apply, readback) = replies(&payload, &request.payload_sha256);
        let device = Arc::new(Device::new(vec![
            Ok(serde_json::to_vec(&apply)?),
            Ok(serde_json::to_vec(&readback)?),
        ]));
        let target = ProductionAndroidTextTarget::new(&payload.observation, device.clone())?;
        let wrapper = DelegatingWrapper(&target);
        let entry = if delegated {
            wrapper.protected_entry()
        } else {
            target.protected_entry()
        };
        let future = entry.dispatch_sync(request)?;
        let calls = device.calls.lock().expect("calls").clone();
        assert_eq!(
            calls
                .iter()
                .map(|(mode, _)| mode.as_str())
                .collect::<Vec<_>>(),
            vec!["apply", "readback"]
        );
        for ((_, bytes), op) in calls.iter().zip(["organ-set-text", "organ-readback"]) {
            let message: Value = serde_json::from_slice(bytes)?;
            assert_eq!(message["op"], op);
            assert_eq!(
                base64::engine::general_purpose::STANDARD
                    .decode(message["payload_base64"].as_str().ok_or("payload")?)?,
                raw.as_bytes()
            );
        }
        assert!(matches!(
            future.await,
            ProductionTargetOutcome::Committed { .. }
        ));
        assert_eq!(device.calls.lock().expect("calls").len(), 2);
    }
    Ok(())
}

#[tokio::test]
async fn android_concrete_decode_refusal_proves_no_device_entry() -> TestResult {
    let (payload, raw, _) = fixture();
    let original = request(raw)?;
    for change in 0..6 {
        let device = Arc::new(Device::new(Vec::new()));
        let target = ProductionAndroidTextTarget::new(&payload.observation, device.clone())?;
        let mut altered = original.clone();
        match change {
            0 => altered.idempotency_key.push_str("-new"),
            1 => altered.operation_semantic_sha256 = Sha256Digest::for_bytes(b"different"),
            2 => {
                altered.expected_predecessor_sha256 = Some(Sha256Digest::for_bytes(b"unearned-CAS"))
            }
            3 => altered.payload_json = altered.payload_json.replace("mnt:[11]", "mnt:[99]"),
            4 => altered.topic = "hepta.android.set-text.v2".into(),
            5 => altered.operation_destination_id.push_str("-changed"),
            _ => unreachable!(),
        }
        assert!(matches!(
            target.protected_entry().dispatch_sync(altered.clone()),
            Err(ProductionWriterError::ConsumerEntryRejected(_))
        ));
        assert!(matches!(
            target.dispatch(altered).await,
            ProductionTargetOutcome::Rejected { .. }
        ));
        assert!(device.calls.lock().expect("calls").is_empty());
    }
    Ok(())
}

#[tokio::test]
async fn android_concrete_entry_lost_ack_stays_indeterminate_and_does_not_replay() -> TestResult {
    let (payload, raw, _) = fixture();
    let request = request(raw)?;
    let (_, readback) = replies(&payload, &request.payload_sha256);
    let device = Arc::new(Device::new(vec![
        Err("lost original response".to_string()),
        Ok(serde_json::to_vec(&readback)?),
    ]));
    let target = ProductionAndroidTextTarget::new(&payload.observation, device.clone())?;
    let future = target.protected_entry().dispatch_sync(request.clone())?;
    assert_eq!(
        device
            .calls
            .lock()
            .expect("calls")
            .iter()
            .map(|(mode, _)| mode.clone())
            .collect::<Vec<_>>(),
        vec!["apply", "invalidate"]
    );
    assert!(matches!(
        future.await,
        ProductionTargetOutcome::Indeterminate { .. }
    ));
    assert!(matches!(
        target.observe_terminal(&request).await,
        ProductionTerminalObservation::Indeterminate { .. }
    ));
    assert_eq!(
        device
            .calls
            .lock()
            .expect("calls")
            .iter()
            .map(|(mode, _)| mode.clone())
            .collect::<Vec<_>>(),
        vec!["apply", "invalidate", "readback"]
    );
    Ok(())
}
