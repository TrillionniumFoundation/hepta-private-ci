use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde_json::json;
use serde_json::Value;
use std::io::Read;
use std::io::Write;

mod subject;

fn digest(label: &str) -> Digest32 {
    if label == "ZERO" {
        Digest32::ZERO
    } else {
        Digest32::of_bytes(label.as_bytes())
    }
}

fn item(value: &Value) -> subject::ContextItem {
    let name = value["id"].as_str().unwrap();
    subject::ContextItem {
        item_id: StableId::new(name).unwrap(),
        role: match value["role"].as_u64().unwrap() {
            0 => subject::ContextRole::TrustedInstruction,
            1 => subject::ContextRole::UntrustedEvidence,
            _ => panic!("typed consumer cases have only real roles"),
        },
        content_digest: digest(value.get("content").and_then(Value::as_str).unwrap_or(name)),
        source_digest: digest(
            value
                .get("source")
                .and_then(Value::as_str)
                .unwrap_or("source"),
        ),
        token_count: value["tokens"].as_u64().unwrap(),
        contains_secret: value
            .get("secret")
            .and_then(Value::as_bool)
            .unwrap_or(false),
    }
}

fn request(value: &Value) -> subject::CompilationRequest {
    subject::CompilationRequest {
        compilation_id: StableId::new(
            value
                .get("compilation_id")
                .and_then(Value::as_str)
                .unwrap_or("compile:v1-oracle"),
        )
        .unwrap(),
        run_snapshot_digest: digest(
            value
                .get("snapshot")
                .and_then(Value::as_str)
                .unwrap_or("snapshot"),
        ),
        objective_digest: digest(
            value
                .get("objective")
                .and_then(Value::as_str)
                .unwrap_or("objective"),
        ),
        token_budget: value["budget"].as_u64().unwrap(),
        items: value["items"]
            .as_array()
            .unwrap()
            .iter()
            .map(item)
            .collect(),
    }
}

fn requirements(
    value: &Value,
    request: &subject::CompilationRequest,
) -> subject::CompilationRequirementsV1 {
    subject::CompilationRequirementsV1 {
        run_snapshot_digest: value
            .get("requirements_snapshot")
            .and_then(Value::as_str)
            .map(digest)
            .unwrap_or(request.run_snapshot_digest),
        objective_digest: value
            .get("requirements_objective")
            .and_then(Value::as_str)
            .map(digest)
            .unwrap_or(request.objective_digest),
        mandatory_groups: value["groups"]
            .as_array()
            .unwrap()
            .iter()
            .map(|group| subject::MandatoryContextGroup {
                group_id: StableId::new(group["id"].as_str().unwrap()).unwrap(),
                items: group["items"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .map(item)
                    .collect(),
            })
            .collect(),
    }
}

fn receipt(value: subject::ContextCompilationReceipt) -> Value {
    json!({
        "compilation_id": value.compilation_id.as_str(),
        "trusted_instruction_ids": value.trusted_instruction_ids.iter().map(StableId::as_str).collect::<Vec<_>>(),
        "untrusted_evidence_ids": value.untrusted_evidence_ids.iter().map(StableId::as_str).collect::<Vec<_>>(),
        "omitted_ids": value.omitted_ids.iter().map(StableId::as_str).collect::<Vec<_>>(),
        "used_tokens": value.used_tokens,
        "context_digest": value.context_digest.to_string(),
        "authority": format!("{:?}", value.authority),
    })
}

fn result(value: Result<subject::ContextCompilationReceipt, subject::Error>) -> Value {
    match value {
        Ok(value) => json!({"receipt":receipt(value)}),
        Err(error) => json!({"error":format!("{error:?}")}),
    }
}

fn candidate_result(
    value: Result<subject::CandidateBoundContextCompilationReceipt, subject::Error>,
) -> Value {
    match value {
        Ok(value) => json!({
            "receipt":receipt(value.compilation),
            "caller_candidate_count":value.caller_candidate_count,
            "caller_candidate_set_digest":value.caller_candidate_set_digest.to_string(),
            "binding_digest":value.binding_digest.to_string(),
            "authority":format!("{:?}",value.authority),
        }),
        Err(error) => json!({"error":format!("{error:?}")}),
    }
}

fn evaluate(case: &Value) -> Value {
    let request = request(case);
    match case["mode"].as_str().unwrap() {
        "compile" => result(subject::compile(request)),
        "requirements" => {
            let requirements = requirements(case, &request);
            result(subject::compile_with_requirements(request, requirements))
        }
        "candidate" => candidate_result(subject::compile_candidate_bound(request)),
        "candidate-requirements" => {
            let requirements = requirements(case, &request);
            candidate_result(subject::compile_candidate_bound_with_requirements(
                request,
                requirements,
            ))
        }
        _ => panic!("unknown consumer case"),
    }
}

fn main() {
    let mut raw = Vec::new();
    std::io::stdin().read_to_end(&mut raw).unwrap();
    let cases: Vec<Value> = serde_json::from_slice(&raw).unwrap();
    let output = cases.iter().map(evaluate).collect::<Vec<_>>();
    std::io::stdout()
        .write_all(&serde_json::to_vec(&output).unwrap())
        .unwrap();
}
