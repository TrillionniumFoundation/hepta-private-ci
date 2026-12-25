//! Differential public-codec checks. They perform no model inference and make
//! no claim about a teacher, observed outcomes, or semantic backend readiness.

use super::*;
use pretty_assertions::assert_eq;
use std::io::Write;
use std::process::Command;
use std::process::Stdio;

fn public_pair() -> SoftwareInferenceRequestV1 {
    SoftwareInferenceRequestV1 {
        schema: "hepta.software-inference-request.v1".into(),
        request_id: "unicode-source-protocol".into(),
        candidates: [
            SoftwarePublicCandidateV1 {
                candidate_id: "program.left".into(),
                view: SoftwarePublicViewV1 {
                    schema: "hepta.software-view.v1".into(),
                    context: "text".into(),
                    specification: "返回原字符串；🧠\tquote:\" reverse-solidus:\\".into(),
                    source: "def solve(value):\n    return value  # \u{007f}\u{0008}\u{000c}\r"
                        .into(),
                },
            },
            SoftwarePublicCandidateV1 {
                candidate_id: "program.right".into(),
                view: SoftwarePublicViewV1 {
                    schema: "hepta.software-view.v1".into(),
                    context: "text".into(),
                    specification: "返回原字符串；🧠\tquote:\" reverse-solidus:\\".into(),
                    source: "def solve(value):\n    return value[::-1]".into(),
                },
            },
        ],
    }
}

#[test]
fn semantic_public_request_matches_actual_python_canonical_unicode_bytes()
-> SemanticPredictionResultV1<()> {
    let request = public_pair();
    let mut child = Command::new("python3")
        .args(["-I", "-S", "-c", "import json,sys;sys.stdout.buffer.write(json.dumps(json.load(sys.stdin),sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode())"])
        .stdin(Stdio::piped()).stdout(Stdio::piped()).spawn()?;
    child
        .stdin
        .take()
        .ok_or("Python stdin unavailable")?
        .write_all(&serde_json::to_vec(&request)?)?;
    let actual = child.wait_with_output()?;
    assert!(actual.status.success());
    assert_eq!(request.canonical_bytes()?, actual.stdout);
    Ok(())
}

#[test]
fn semantic_public_request_refuses_future_outcome_fields_and_task_substitution()
-> SemanticPredictionResultV1<()> {
    let request = public_pair();
    let mut leaked = serde_json::to_value(&request)?;
    leaked["candidates"][0]["view"]["goal_error"] = false.into();
    assert!(serde_json::from_value::<SoftwareInferenceRequestV1>(leaked).is_err());
    let mut changed = request;
    changed.candidates[1]
        .view
        .specification
        .push_str(" changed target");
    assert!(changed.canonical_bytes().is_err());
    Ok(())
}
