use super::*;
use serde_json::Value;

pub(super) fn attempt_inputs(plan: &RawObject, attempt: &RawObject) -> Result<Vec<Vec<i64>>> {
    let protocol = plan.object("protocol")?;
    let slot = attempt.object("slot")?;
    slot.fields("event id program")?;
    let slots: Vec<Value> = serde_json::from_str(protocol.raw("slots")?)?;
    if !slots.contains(&serde_json::from_str(attempt.raw("slot")?)?)
        || protocol.object("programs")?.raw(&slot.text("program")?)? != attempt.raw("public")?
        || plan.object("events")?.raw(&slot.text("event")?)? != attempt.raw("event")?
    {
        return Err("unregistered original DEV slot/program/event".into());
    }
    let event = attempt.object("event")?;
    let test = event.object("test_protocol")?;
    if event.text("schema")? != "hepta.source-memory-finite-event.v3"
        || event.text("event")? != "finite_test_failure"
        || test.count("planned_check_count")? != 4
        || test.object("aggregation")?.text("target")? != "any_failure"
        || test.object("stopping")?.text("rule")? != "fixed_count"
    {
        return Err("unsupported external finite event".into());
    }
    let law = protocol.object("events")?.text(&slot.text("event")?)?;
    if test.object("joint_sampling")?.text("law")? != law {
        return Err("joint law differs".into());
    }
    for key in ["sampler", "checker"] {
        let implementation = test.object(key)?;
        if implementation.digest("source_manifest_sha256")? != plan.hash("sources")?
            || implementation.digest("runtime_semantics_sha256")? != plan.hash("runtime")?
        {
            return Err("event implementation epoch differs".into());
        }
    }
    let checker = test.object("checker")?;
    if checker.digest("public_specification_sha256")?
        != attempt.object("public")?.hash("specification")?
        || test.object("marginal")?.digest("descriptor_sha256")? != protocol.hash("population")?
        || checker.text("value_comparison")? != "exact_builtin_type_and_value_v1"
        || checker.text("exception")? != "failure"
        || checker.text("timeout")? != "unknown"
        || checker.text("transport")? != "unknown"
    {
        return Err("declared event checker/population differs".into());
    }
    let raw: Vec<u8> = serde_json::from_str(attempt.raw("random_bytes")?)?;
    if raw.len() > 1024 {
        return Err("random transcript bound".into());
    }
    let mut bytes = raw.into_iter();
    let mut choose = |size: usize| -> Result<usize> {
        for _ in 0..256 {
            let value = usize::from(bytes.next().ok_or("random transcript exhausted")?);
            if value < 256 - 256 % size {
                return Ok(value % size);
            }
        }
        Err("random rejection bound".into())
    };
    let indices = match law.as_str() {
        "one_draw_repeated" => vec![choose(4)?; 4],
        "iid_with_replacement" => (0..4).map(|_| choose(4)).collect::<Result<Vec<_>>>()?,
        "uniform_without_replacement" => {
            let mut remaining = vec![0, 1, 2, 3];
            (0..4)
                .map(|_| Ok(remaining.remove(choose(remaining.len())?)))
                .collect::<Result<Vec<_>>>()?
        }
        _ => return Err("unregistered external joint law".into()),
    };
    if bytes.next().is_some()
        || indices != serde_json::from_str::<Vec<usize>>(attempt.raw("population_indices")?)?
    {
        return Err("unused draw bytes or changed original indices".into());
    }
    let population: Vec<i64> = serde_json::from_str(protocol.object("population")?.raw("values")?)?;
    let inputs: Vec<Vec<i64>> = serde_json::from_str(attempt.raw("inputs")?)?;
    if population.len() != 4
        || inputs
            != indices
                .iter()
                .map(|i| vec![population[*i]])
                .collect::<Vec<_>>()
    {
        return Err("original typed inputs differ".into());
    }
    Ok(inputs)
}

pub(super) fn child_result(
    plan: &RawObject,
    attempt: &RawObject,
    execution: &RawObject,
    inputs: &[Vec<i64>],
    operation: Digest32,
) -> Result<(bool, String)> {
    execution.require_literal("actual_child_created", "true")?;
    execution.require_literal("returncode", "0")?;
    if execution.text("status")? != "RETURNED" {
        return Err("incomplete external child".into());
    }
    let stdout = execution.text("stdout")?;
    let child = RawObject::parse(stdout.as_bytes())?;
    if child.text("schema")? != "hepta.event-memory-execution-child.v1"
        || child.text("status")? != "EXECUTED"
        || child.digest("attempt_sha256")? != operation
        || child.digest("plan_sha256")? != attempt.digest("plan_sha256")?
        || child.digest("source_manifest_sha256")? != plan.hash("sources")?
        || child.digest("runtime_semantics_sha256")? != plan.hash("runtime")?
        || child.count("pid")? != execution.count("child_pid")?
        || execution.count("child_pid")? == execution.count("parent_pid")?
        || child.count("solve_attempts")? != 4
        || !child.text("candidate_stdout")?.is_empty()
    {
        return Err("external child identity/count/check bytes differ".into());
    }
    child.require_literal("native_authority", "false")?;
    if child.text("adoption_status")? != "NO_ADOPTION" {
        return Err("external child authority upgrade".into());
    }
    let rows: Vec<RawObject> = serde_json::from_str(child.raw("checks")?)?;
    if rows.len() != 4 {
        return Err("complete four-check suite required".into());
    }
    let parameters = plan.object("protocol")?.object("parameters")?;
    let integer = |key| -> Result<i64> { Ok(serde_json::from_str(parameters.raw(key)?)?) };
    let (a, b, lo, hi) = (integer("a")?, integer("b")?, integer("lo")?, integer("hi")?);
    if lo > hi {
        return Err("reference interval".into());
    }
    let mut failed = false;
    let mut returned = 0;
    for (row, input) in rows.iter().zip(inputs) {
        if row.digest("input_sha256")? != Digest32::of_bytes(&serde_json::to_vec(input)?) {
            return Err("check input order differs".into());
        }
        match row.text("kind")?.as_str() {
            "returned" => {
                row.fields("kind input_sha256 actual expected")?;
                let expected = (i128::from(a) * i128::from(input[0]) + i128::from(b))
                    .clamp(i128::from(lo), i128::from(hi));
                let actual = row.object("actual")?;
                let declared = row.object("expected")?;
                actual.fields("type value")?;
                declared.fields("type value")?;
                if actual.text("type")? != "int"
                    || declared.text("type")? != "int"
                    || serde_json::from_str::<i64>(declared.raw("value")?)?
                        != i64::try_from(expected)?
                {
                    return Err("exact typed public-reference output differs".into());
                }
                failed |=
                    i128::from(serde_json::from_str::<i64>(actual.raw("value")?)?) != expected;
                returned += 1;
            }
            "exception" => {
                row.fields("kind input_sha256 exception_type")?;
                if row.text("exception_type")?.is_empty() {
                    return Err("missing exception kind".into());
                }
                failed = true;
            }
            _ => return Err("unregistered external check kind".into()),
        }
    }
    if child.count("solve_returns")? != returned {
        return Err("original return count differs".into());
    }
    Ok((failed, child.raw("checks")?.to_owned()))
}
