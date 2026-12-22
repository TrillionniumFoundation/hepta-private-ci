use super::*;
use pretty_assertions::assert_eq;
use serde_json::json;

fn capacity_profile() -> Result<NativeGenerationProfileV1> {
    NativeGenerationProfileV1::from_json(&serde_json::to_vec(&json!({
        "schema_version":1,
        "fields":[{"name":"a", "required":true, "minimum_bytes":1, "maximum_bytes":32}],
        "states":[
            {"field_mask":0, "emission":null, "refinements":[
                {"cost_units":1, "utility_charge":0.0, "instruction":"r", "outcomes":[{"probability":1.0, "next_state":1}]}
            ]},
            {"field_mask":1, "emission":{"utility":1.0, "cost_units":1, "instruction":"finalize the requested output"}, "refinements":[]}
        ],
        "initial_state":0, "budget_units":2, "horizon":1,
        "utility":{"kind":"expected_value"}, "maximum_output_bytes":64
    }))?)
}

#[test]
fn prompt_capacity_checks_the_longer_action_escaped_task_and_exact_boundary() -> Result<()> {
    let profile = capacity_profile()?;
    let step = PromptStep {
        session_id: u64::MAX,
        version: u64::MAX,
        state: 1,
        action: GenerationActionV1::Emit,
    };
    // Emit deliberately has a longer envelope than the initial refinement.
    let empty = profile.render_prompt("", step, "")?;
    let maximum = super::super::super::MAX_PROMPT_BYTES;
    let previous_bound = 2 * profile.data.maximum_output_bytes;
    let available = maximum
        .checked_sub(empty.len() + previous_bound)
        .ok_or("fixture envelope exceeds capacity")?;
    let task = format!(
        "{}{}",
        "\n".repeat(available / 2),
        "x".repeat(available % 2)
    );
    let escaped_task_bytes = serde_json::to_string(&task)?.len() - 2;
    assert_eq!(empty.len() + previous_bound + escaped_task_bytes, maximum);
    profile.admit_prompt_capacity(&task, step.session_id)?;
    assert!(
        profile
            .admit_prompt_capacity(&format!("{task}x"), step.session_id)
            .is_err()
    );

    let previous = format!(
        "{}{{\"a\":\"x\"}}",
        "\n".repeat(profile.data.maximum_output_bytes - 9)
    );
    assert_eq!(
        (previous.len(), profile.project_output(&previous)?),
        (profile.data.maximum_output_bytes, 1)
    );
    assert!(profile.render_prompt(&task, step, &previous)?.len() <= maximum);
    Ok(())
}

#[test]
fn accepted_json_whitespace_controls_and_unicode_fit_the_embedding_bound() -> Result<()> {
    let profile = capacity_profile()?;
    let output = format!(
        "\t\n\r {}",
        serde_json::to_string(&json!({"a":"\u{0000}\u{0001}\n\r\t\"\\\u{1f30d}"}))?
    );
    assert_eq!(profile.project_output(&output)?, 1);
    let step = PromptStep {
        session_id: 9,
        version: u64::MAX,
        state: 1,
        action: GenerationActionV1::Emit,
    };
    let empty = profile.render_prompt("task", step, "")?;
    let actual = profile.render_prompt("task", step, &output)?;
    assert!(actual.len() - empty.len() <= 2 * output.len());
    Ok(())
}
