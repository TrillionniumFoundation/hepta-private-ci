//! Bounded test-artifact DTOs. They are not new production owner codecs.
use super::*;
use pretty_assertions::assert_eq;
use std::io::Read;
use std::io::Write;

pub(super) fn write_json(path: &Path, value: &Value) {
    let bytes = serde_json::to_vec_pretty(value).expect("evidence JSON");
    assert!(bytes.len() <= 131_072);
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path)
        .expect("new evidence file");
    file.write_all(&bytes).expect("evidence bytes");
    file.write_all(b"\n").expect("newline");
    file.sync_all().expect("evidence fsync");
}

pub(super) fn read_bytes(path: &Path, maximum: u64) -> Vec<u8> {
    let file = std::fs::File::open(path).expect("existing original evidence");
    let mut bytes = Vec::new();
    file.take(maximum + 1)
        .read_to_end(&mut bytes)
        .expect("bounded original bytes");
    assert!(u64::try_from(bytes.len()).expect("length") <= maximum);
    bytes
}

pub(super) fn read_json(path: &Path, maximum: u64) -> Value {
    serde_json::from_slice(&read_bytes(path, maximum)).expect("original JSON")
}

pub(super) fn scope_json(scope: &CellScopeV1) -> Value {
    json!({"agent":scope.agent_id.as_str(), "cell":scope.cell_id.as_str(), "run":scope.run_id.as_str(), "principal":scope.principal_digest.to_string()})
}

fn scope_from_json(value: &Value) -> CellScopeV1 {
    assert_eq!(value.as_object().expect("scope object").len(), 4);
    CellScopeV1 {
        agent_id: id(value["agent"].as_str().expect("agent")),
        cell_id: id(value["cell"].as_str().expect("cell")),
        run_id: id(value["run"].as_str().expect("run")),
        principal_digest: value["principal"]
            .as_str()
            .expect("principal")
            .parse()
            .expect("digest"),
    }
}

pub(super) fn query_json(query: &CellSparseMemReadSetQueryV1) -> Value {
    let s = &query.sparse;
    let m = &query.mem;
    json!({"schema":"hepta.composite.test-query.v1", "header_digest":query.journal_header_digest.to_string(),
        "anchor":{"sequence":query.shared_frame_anchor.sequence, "digest":query.shared_frame_anchor.checkpoint_digest.to_string()},
        "sparse":{"scope":scope_json(&s.scope), "definition":s.definition_digest.to_string(), "frontier":s.source_frontier.to_string(),
            "epoch":s.writer_epoch, "revision":s.revision, "checkpoint":s.checkpoint_digest.to_string(),
            "operation":s.operation_id.as_str(), "request":s.semantic_request_digest.to_string()},
        "mem":{"scope":scope_json(&m.scope), "definition":m.definition_digest.to_string(), "frontier":m.source_frontier.to_string(),
            "epoch":m.writer_epoch, "revision":m.revision, "checkpoint":m.checkpoint_digest.to_string(),
            "operation":m.operation_id.as_str(), "request":m.request_digest.to_string()}})
}

pub(super) fn query_from_json(value: &Value) -> CellSparseMemReadSetQueryV1 {
    assert_eq!(value.as_object().expect("query object").len(), 5);
    assert_eq!(value["schema"], "hepta.composite.test-query.v1");
    let s = &value["sparse"];
    let m = &value["mem"];
    assert_eq!(s.as_object().expect("Sparse key").len(), 8);
    assert_eq!(m.as_object().expect("MEM key").len(), 8);
    assert_eq!(value["anchor"].as_object().expect("anchor").len(), 2);
    let digest_field = |v: &Value, name: &str| {
        v[name]
            .as_str()
            .expect("digest field")
            .parse::<Digest32>()
            .expect("digest")
    };
    CellSparseMemReadSetQueryV1 {
        journal_header_digest: digest_field(value, "header_digest"),
        shared_frame_anchor: JournalAnchor {
            sequence: value["anchor"]["sequence"].as_u64().expect("sequence"),
            checkpoint_digest: digest_field(&value["anchor"], "digest"),
        },
        sparse: CellSparseCurrentCommitKeyV1 {
            scope: scope_from_json(&s["scope"]),
            definition_digest: digest_field(s, "definition"),
            source_frontier: digest_field(s, "frontier"),
            writer_epoch: s["epoch"].as_u64().expect("epoch"),
            revision: s["revision"].as_u64().expect("revision"),
            checkpoint_digest: digest_field(s, "checkpoint"),
            operation_id: id(s["operation"].as_str().expect("operation")),
            semantic_request_digest: digest_field(s, "request"),
        },
        mem: CellMemCurrentCommitKeyV1 {
            scope: scope_from_json(&m["scope"]),
            definition_digest: digest_field(m, "definition"),
            source_frontier: digest_field(m, "frontier"),
            writer_epoch: m["epoch"].as_u64().expect("epoch"),
            revision: m["revision"].as_u64().expect("revision"),
            checkpoint_digest: digest_field(m, "checkpoint"),
            operation_id: id(m["operation"].as_str().expect("operation")),
            request_digest: digest_field(m, "request"),
        },
    }
}

pub(super) fn input_json(input: &CanonicalPortInputV1) -> Value {
    json!({"run":input.run_id.as_str(), "snapshot":input.snapshot_digest.to_string(), "objective":input.objective_digest.to_string(),
        "candidates":input.candidate_set_digest.to_string(), "ndu":input.predecessor_digest.to_string(), "budget_micros":input.budget_micros})
}

fn mem_snapshot_json(snapshot: &CellMemSnapshotV1) -> Value {
    json!({"scope":scope_json(&snapshot.scope), "definition":snapshot.definition_digest.to_string(), "frontier":snapshot.source_frontier.to_string(),
        "epoch":snapshot.writer_epoch, "revision":snapshot.revision, "checkpoint":snapshot.checkpoint.digest().to_string(), "bytes":snapshot.checkpoint.encode().as_slice()})
}

pub(super) fn observed_json(result: &ObservedCompositeRun) -> Value {
    let completed = result.result.as_ref().expect("successful consumer");
    let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = &completed.outcome else {
        panic!("actual Ready")
    };
    let AdvisoryDecisionV1::Selected {
        candidate_id,
        propensity,
    } = &prepared.envelope.decision.decision
    else {
        panic!("actual selection")
    };
    let readset = &result.readsets[0];
    let s = &readset.sparse.receipt;
    let m = &readset.mem.receipt;
    let cost = &s.cost;
    json!({"selected":candidate_id.as_str(), "propensity_q32":propensity.raw(),
        "state_digest":completed.policy.request.state_digest.to_string(), "feature_digest":completed.policy.product.scoring.feature_snapshot_digest.to_string(),
        "query":query_json(&support::query(&readset.sparse,&readset.mem)), "logical_material_bytes":readset.logical_material_bytes(),
        "sparse_activation_q24":readset.sparse.activation_q24().expect("activation"),
        "sparse_receipt":{"operation":s.operation_id.as_str(), "scope":scope_json(&s.scope),
            "digests":([s.operation_digest,s.semantic_request_digest,s.bundle_digest,s.source_frontier,s.checkpoint_before,s.checkpoint_after,s.model_output_digest].iter().map(ToString::to_string).collect::<Vec<_>>()),
            "drive_q24":s.representation.drive_q24, "prediction_q24":s.representation.prediction_q24,
            "policy":s.policy.iter().map(|p|json!({"id":p.candidate_id.as_str(), "allowed":p.allowed, "probability_ppm":p.probability_ppm})).collect::<Vec<_>>(),
            "selected":s.selected_candidate.as_str(), "confidence_ppm":s.confidence_ppm, "ood_ppm":s.ood_ppm, "deadline_exceeded":s.deadline_exceeded,
            "cost":[cost.model_latency_micros,cost.queue_age_micros,cost.resident_bytes,cost.transient_allocation_bytes,cost.checkpoint_bytes,
                u64::try_from(cost.consumed_input_bytes).expect("cost"),u64::try_from(cost.truncated_input_bytes).expect("cost")], "authority_grants_any":s.authority.grants_any()},
        "mem_current":mem_snapshot_json(&readset.mem.partition_snapshot),
        "mem_receipt":{"operation":m.operation_id.as_str(), "operation_digest":m.operation_digest.to_string(),
            "before":mem_snapshot_json(&m.before), "after":mem_snapshot_json(&m.after), "native_calls":m.native_calls, "dispatch_wall_nanos":m.dispatch_wall_nanos},
        "scores":completed.policy.request.candidates.iter().map(|c|json!({"id":c.candidate_id.as_str(), "confidence_q32":c.calibrated_confidence.raw(), "assignment_q32":c.assignment_probability.raw()})).collect::<Vec<_>>(),
        "context_digest":prepared.envelope.context_receipt_digest.to_string(), "evaluation_digest":prepared.envelope.evaluation_receipt_digest.to_string(),
        "profile_debug":format!("{:?}",completed.policy.product.profile), "full_readset_debug":format!("{readset:?}"),
        "evaluator_observed":result.observed.iter().map(|b|json!({"run":b.run_id.as_str(), "objective":b.objective_digest.to_string(), "snapshot":b.snapshot_digest.to_string(),
            "candidates":b.candidate_set_digest.to_string(), "context":b.context_receipt_digest.to_string(), "selected":b.selected_candidate_id.as_str()})).collect::<Vec<_>>(),
        "fixture_product_signature":completed.policy.product.runtime_evidence.signature.as_slice(),
        "qualification_scope":"functional composition; explicit fixture scorer; no V3 learned/product qualification"})
}
