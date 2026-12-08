//! Read the five actual external DEV suites; never rerun their 20 calls.
use super::*;
use serde_json::Value;
use std::path::PathBuf;

#[test]
#[ignore = "requires exact retained five-suite external DEV originals"]
fn read_actual_five_suites_and_rehashed_false_reference() -> Result<()> {
    let root = PathBuf::from(std::env::var("HEPTA_EVENT_DEV_ORIGINALS")?);
    let index = std::fs::read(
        root.parent()
            .ok_or("original parent")?
            .join("READONLY-INDEX.json"),
    )?;
    assert_eq!(
        Digest32::of_bytes(&index).to_string(),
        "b61379b59eb6ee6f9a1142a121b62a457ed2bc8be4aebc4317e4f47a0bd66d1c"
    );
    let index: Value = serde_json::from_slice(&index)?;
    let read = |name: &str| -> Result<(Vec<u8>, Digest32)> {
        let bytes = std::fs::read(root.join(name))?;
        let pin = index["originals"][name]["sha256"]
            .as_str()
            .ok_or("index pin")?
            .parse()?;
        assert_eq!(Digest32::of_bytes(&bytes), pin);
        Ok((bytes, pin))
    };
    let (plan, plan_pin) = read("PLAN.json")?;
    let protocol = std::fs::read(
        root.parent()
            .ok_or("original protocol parent")?
            .join("PROTOCOL.json"),
    )?;
    assert_eq!(Digest32::of_bytes(&protocol).to_string(), PROTOCOL_FILE_SHA);
    let original_protocol: Value = serde_json::from_slice(&protocol)?;
    let plan_value: Value = serde_json::from_slice(&plan)?;
    assert_eq!(original_protocol, plan_value["protocol"]);
    assert_eq!(
        RawObject::parse(&plan)?.hash("protocol")?.to_string(),
        PROTOCOL_CONTENT_SHA
    );
    for (slot, expected) in [
        ("R_A1", false),
        ("M_A1", true),
        ("M_A2", false),
        ("M_B1", false),
        ("M_C1", true),
    ] {
        let (attempt, attempt_pin) = read(&format!("{slot}-ATTEMPT.json"))?;
        let (execution, execution_pin) = read(&format!("{slot}-EXECUTION.json"))?;
        let (observation, observation_pin) = read(&format!("{slot}-OBSERVATION.json"))?;
        let pins = ExternalFiniteObservationPinsV1 {
            plan: plan_pin,
            attempt: attempt_pin,
            execution: execution_pin,
            observation: observation_pin,
        };
        let source = ExternalFiniteObservationV1::from_original_bytes(
            &plan,
            &attempt,
            &execution,
            &observation,
            pins,
        )?;
        assert_eq!(
            source.result(),
            if expected {
                ExternalFiniteSuiteResultV1::Failure
            } else {
                ExternalFiniteSuiteResultV1::NoObservedFailure
            }
        );
        let memory: Value = serde_json::from_str(&source.memory_body()?)?;
        assert_eq!(memory["native_execution_custody"], false);
        assert_eq!(
            memory["original_execution"]
                .as_str()
                .ok_or("full execution")?
                .as_bytes(),
            execution
        );
        // Rehash every altered file and its references. The typed independent
        // reference must still reject the false expected value.
        let mut e: Value = serde_json::from_slice(&execution)?;
        let mut child: Value = serde_json::from_str(e["stdout"].as_str().ok_or("stdout")?)?;
        child["checks"][0]["expected"]["value"] = serde_json::json!(987654321);
        e["stdout"] = serde_json::json!(serde_json::to_string(&child)? + "\n");
        let e = serde_json::to_vec(&e)?;
        let mut o: Value = serde_json::from_slice(&observation)?;
        o["receipt"]["checks"] = child["checks"].clone();
        o["receipt"]["origin"]["execution_receipt_sha256"] =
            serde_json::json!(Digest32::of_bytes(&e).to_string());
        o["receipt_content_sha256"] =
            serde_json::json!(Digest32::of_bytes(&serde_json::to_vec(&o["receipt"])?).to_string());
        let o = serde_json::to_vec(&o)?;
        let altered = ExternalFiniteObservationPinsV1 {
            execution: Digest32::of_bytes(&e),
            observation: Digest32::of_bytes(&o),
            ..pins
        };
        assert!(
            ExternalFiniteObservationV1::from_original_bytes(&plan, &attempt, &e, &o, altered)
                .is_err()
        );
        // A genuine unresolved transport preserves UNKNOWN even if the
        // original program happened to return successfully in another record.
        let mut e: Value = serde_json::from_slice(&execution)?;
        e["status"] = serde_json::json!("TIMED_OUT");
        e["returncode"] = Value::Null;
        e["stdout"] = serde_json::json!("");
        let e = serde_json::to_vec(&e)?;
        let mut o: Value = serde_json::from_slice(&observation)?;
        o["receipt"]["checks"] = serde_json::json!([]);
        o["receipt"]["origin"]["execution_receipt_sha256"] =
            serde_json::json!(Digest32::of_bytes(&e).to_string());
        o["receipt_content_sha256"] =
            serde_json::json!(Digest32::of_bytes(&serde_json::to_vec(&o["receipt"])?).to_string());
        o["admitted_complete_child"] = serde_json::json!(false);
        o["reported_solve_attempts"] = Value::Null;
        o["unknown_reason"] = serde_json::json!("no complete independent child return");
        let unknown = serde_json::to_vec(&o)?;
        let pins = ExternalFiniteObservationPinsV1 {
            execution: Digest32::of_bytes(&e),
            observation: Digest32::of_bytes(&unknown),
            ..pins
        };
        assert_eq!(
            ExternalFiniteObservationV1::from_original_bytes(&plan, &attempt, &e, &unknown, pins)?
                .result(),
            ExternalFiniteSuiteResultV1::Unknown
        );
        o["reported_solve_attempts"] = serde_json::json!(0);
        let false_zero = serde_json::to_vec(&o)?;
        assert!(
            ExternalFiniteObservationV1::from_original_bytes(
                &plan,
                &attempt,
                &e,
                &false_zero,
                ExternalFiniteObservationPinsV1 {
                    observation: Digest32::of_bytes(&false_zero),
                    ..pins
                }
            )
            .is_err()
        );
    }
    Ok(())
}
