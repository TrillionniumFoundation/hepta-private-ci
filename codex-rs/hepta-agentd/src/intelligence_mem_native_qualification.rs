//! Explicit real-HIA vertical qualification, separately invoked from normal tests.
use super::*;
use serde_json::Value;
use serde_json::json;
use std::fs::OpenOptions;
use std::io::Write;
use std::path::PathBuf;

const LIBRARY_SHA: &str = "22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8";
const BRIDGE_SHA: &str = "7f7e756e5c84702ea96a10aef6588ed1b8e3712b1f37b873c7a2cc3df5cebf38";

#[path = "intelligence_mem_native_port_fixture.rs"]
mod native_port;
use native_port::NativeMemPort;

fn write_json(path: &Path, value: &Value) {
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path)
        .expect("new evidence file");
    file.write_all(&serde_json::to_vec_pretty(value).expect("evidence json"))
        .expect("evidence bytes");
    file.write_all(b"\n").expect("evidence newline");
    file.sync_all().expect("evidence fsync");
}

fn observed_json(result: &ObservedMemRun) -> Value {
    let completed = result.result.as_ref().expect("successful consumer");
    let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = &completed.outcome else {
        panic!("actual ready result");
    };
    let AdvisoryDecisionV1::Selected {
        candidate_id,
        propensity,
    } = &prepared.envelope.decision.decision
    else {
        panic!("actual selected result");
    };
    let checkpoint = &result.checkpoints[0];
    let registers = checkpoint
        .partition_snapshot
        .checkpoint
        .registers()
        .expect("actual registers");
    json!({
        "selected": candidate_id.as_str(), "propensity_q32": propensity.raw(),
        "state_digest": completed.policy.request.state_digest.to_string(),
        "feature_digest": completed.policy.product.scoring.feature_snapshot_digest.to_string(),
        "checkpoint_bytes": checkpoint.partition_snapshot.checkpoint.encode().as_slice(),
        "registers": registers.iter().map(|r| json!({"generation": r.generation, "memory_epoch": r.memory_epoch,
            "revision": r.revision, "request_sequence": r.request_sequence, "present": r.present, "value_q24": r.value_q24})).collect::<Vec<_>>(),
        "scores": completed.policy.request.candidates.iter().map(|c| json!({"id":c.candidate_id.as_str(), "confidence_q32":c.calibrated_confidence.raw(), "assignment_q32":c.assignment_probability.raw()})).collect::<Vec<_>>(),
        "operation_id": checkpoint.receipt.operation_id.as_str(), "operation_digest": checkpoint.receipt.operation_digest.to_string(),
        "receipt_native_calls": checkpoint.receipt.native_calls, "dispatch_wall_nanos": checkpoint.receipt.dispatch_wall_nanos,
        "shared_anchor_sequence": checkpoint.shared_frame_anchor.sequence,
        "shared_anchor_digest": checkpoint.shared_frame_anchor.checkpoint_digest.to_string(),
        "header_digest": checkpoint.journal_header_digest.to_string(),
        "context_digest": prepared.envelope.context_receipt_digest.to_string(),
        "evaluation_digest": prepared.envelope.evaluation_receipt_digest.to_string(),
        "profile_debug": format!("{:?}", completed.policy.product.profile),
        "evaluator_observed": result.observed.iter().map(|b| json!({"run":b.run_id.as_str(), "objective":b.objective_digest.to_string(),
            "snapshot":b.snapshot_digest.to_string(), "candidate_set":b.candidate_set_digest.to_string(),
            "context":b.context_receipt_digest.to_string(), "selected":b.selected_candidate_id.as_str()})).collect::<Vec<_>>(),
        "scorer_product_qualification": "unqualified fixture; no V3 admission claimed"
    })
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
#[ignore = "requires explicit frozen HIA library/bridge and a new evidence root"]
async fn real_hia_mem_result_drives_canonical_agentd_selection_and_selected_evaluation() {
    let root = PathBuf::from(
        std::env::var_os("HEPTA_MEM_AGENTD_QUALIFICATION_ROOT")
            .expect("explicit new evidence root"),
    );
    let bridge =
        PathBuf::from(std::env::var_os("HEPTA_MEM_AGENTD_BRIDGE").expect("explicit frozen bridge"));
    let library = PathBuf::from(
        std::env::var_os("HEPTA_MEM_AGENTD_LIBRARY").expect("explicit frozen HIA library"),
    );
    assert!(root.is_absolute());
    {
        use std::os::unix::fs::DirBuilderExt;
        std::fs::DirBuilder::new()
            .mode(0o700)
            .create(&root)
            .expect("evidence root must be new");
    }
    let mut cases = Vec::new();
    for (name, values, selected) in [
        ("case_a", [MEM_Q24 / 2, MEM_Q24], "action.read"),
        ("case_b", [0, MEM_Q24 / 2], "action.read.alternate"),
    ] {
        let path = root.join(name);
        {
            use std::os::unix::fs::DirBuilderExt;
            std::fs::DirBuilder::new()
                .mode(0o700)
                .create(&path)
                .expect("new case");
        }
        let mut native = NativeMemPort::new(&bridge, &library, &path.join("NATIVE.jsonl"))
            .expect("frozen native identity");
        let value = two_actions();
        let input = canonical_input(&value);
        let template_digest = codex_hepta_intuition::canonical_calibrated_request_digest_v1(
            &value.inputs.intuition_request,
        )
        .expect("original template");
        let started = Instant::now();
        let retained = retain(&path, &value, values, &mut native);
        assert_eq!(native.calls, 9);
        assert_eq!((native.attempts, native.known_not_started), (9, 0));
        let material = std::fs::read(path.join("mem.result")).expect("sealed original material");
        let before = owner_bytes(&path);
        write_json(
            &path.join("PRODUCER.json"),
            &json!({
                "case":name, "source": "actual frozen HIA f0 via original Python bridge",
                "library_sha256":LIBRARY_SHA, "bridge_sha256":BRIDGE_SHA,
                "values_q24":values, "operation_id":retained.input.operation_id.as_str(),
                "operation_digest":retained.input.digest().to_string(),
                "original_snapshot_bytes":retained.input.snapshot.checkpoint.encode().as_slice(),
                "definition_digest":retained.operation.definition_digest.to_string(),
                "source_frontier":retained.operation.source_frontier.to_string(),
                "clock_epoch":retained.operation.clock_epoch.to_string(), "deadline_micros":retained.operation.deadline_micros,
                "template_digest":template_digest.to_string(),
                "input":{"run":input.run_id.as_str(), "snapshot":input.snapshot_digest.to_string(), "objective":input.objective_digest.to_string(),
                    "candidates":input.candidate_set_digest.to_string(), "ndu":input.predecessor_digest.to_string()},
                "result_sha256":Digest32::of_bytes(&material).to_string(), "result_bytes":material.len(),
                "journal_before_consumer_sha256":Digest32::of_bytes(&before.0).to_string(),
                "witness_before_consumer_sha256":Digest32::of_bytes(&before.1).to_string(),
                "native_calls":native.calls, "native_ns":native.native_ns,
                "transport_attempts":native.attempts, "confirmed_f0_calls":native.calls,
                "known_not_started":native.known_not_started, "unknown_f0_attempts":native.attempts - native.calls - native.known_not_started,
            }),
        );
        let clock = move || crate::AgentdMemClockSampleV1 {
            epoch: digest("retained-mem-clock"),
            micros: u64::try_from(started.elapsed().as_micros()).expect("clock bound"),
        };
        let first = consume(value, &path, &retained, ReturnMode::Exact, clock).await;
        assert_ready(&first, values, selected);
        let committed = owner_bytes(&path);
        let duplicate = consume(two_actions(), &path, &retained, ReturnMode::Exact, clock).await;
        assert_ready(&duplicate, values, selected);
        assert_eq!(first.checkpoints, duplicate.checkpoints);
        assert_eq!(owner_bytes(&path), committed);
        let mut refusals = Vec::new();
        if name == "case_b" {
            for (label, mode) in [
                ("wrong_candidate", ReturnMode::WrongCandidate),
                ("old_context", ReturnMode::OldContext),
                ("provider_failure", ReturnMode::Rejected),
            ] {
                let rejected = consume(two_actions(), &path, &retained, mode, clock).await;
                assert_eq!(rejected.checkpoints.len(), 1);
                assert!(matches!(
                    rejected.result,
                    Err(AgentdIntelligenceProductError::Canonical(_))
                ));
                assert_eq!(rejected.observed.len(), 1);
                assert_eq!(rejected.observed[0].selected_candidate_id, id(selected));
                assert_eq!(owner_bytes(&path), committed);
                refusals.push(label);
            }
        }
        assert_eq!(native.calls, 9);
        assert_eq!((native.attempts, native.known_not_started), (9, 0));
        let record = json!({"case":name, "values_q24":values, "native_calls":native.calls, "native_ns":native.native_ns,
            "transport_attempts":native.attempts, "confirmed_f0_calls":native.calls,
            "known_not_started":native.known_not_started, "unknown_f0_attempts":native.attempts - native.calls - native.known_not_started,
            "consumer_native_calls":0, "first":observed_json(&first), "duplicate":observed_json(&duplicate),
            "refused_selected_evaluations":refusals, "journal_sha256":Digest32::of_bytes(&committed.0).to_string(),
            "witness_sha256":Digest32::of_bytes(&committed.1).to_string()});
        drop(native);
        write_json(&path.join("CONSUMER.json"), &record);
        cases.push(record);
    }
    write_json(
        &root.join("RESULT.json"),
        &json!({"schema":"hepta.mem-agentd.native-qualification.v2", "status":"PASS",
        "cases":cases, "actual_f0_calls":18, "consumer_f0_calls":0,
        "scope":"functional current-result consumption and actual policy selection; fixture scorer/evaluator trust; no deployment/learning/RSI claim"}),
    );
    std::fs::File::open(&root)
        .expect("evidence directory")
        .sync_all()
        .expect("directory fsync");
}
