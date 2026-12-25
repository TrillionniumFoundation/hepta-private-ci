// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Isolated, read-only physical-program qualification. Not a production owner.

use super::*;

pub const PHYSICS_PROFILE: &str = "hepta.fit53-physics-factorial-train64-reader.v1";
const ORIGINAL_SHA: &str =
    "608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937";
const MENU: &str = include_str!(
    "../../../qualification/fit53-fixed-reference-20261204/reader/physics_menu.json"
);

fn physical_scope(original: Value, candidate: Value) -> Result<Program> {
    // Reuse all legacy network/layout validation on the immutable original.
    let baseline = admit(original.clone(), original.clone())?;
    let proposed: Checkpoint =
        serde_json::from_value(candidate.clone()).context("physics candidate checkpoint")?;
    let after = b49::parameters(&proposed.network);
    ensure!(same_words(&baseline.before, &after), "physics changes a protected neural word");
    let mut restored = candidate;
    for field in ["raw", "physical", "generators", "tables"] {
        restored["core"][field] = original["core"][field].clone();
    }
    ensure!(
        serde_json::to_vec(&restored)? == serde_json::to_vec(&original)?,
        "physics changes data outside its four compiled core fields"
    );
    ensure!(
        proposed.core.tables.len() == baseline.model.core.tables.len(),
        "physics transition key count"
    );
    for (a, b) in proposed.core.tables.iter().zip(&baseline.model.core.tables) {
        ensure!(a.dt.to_bits() == b.dt.to_bits() && a.drive == b.drive,
                "physics changes scheduled transition keys");
        ensure!(matrix_ok(&a.matrix, N, N) && a.matrix.iter().flatten().all(|x| *x >= 0.),
                "physics transition shape/finite/nonnegative domain");
    }
    b49::numerical_admission(&proposed)?;
    Ok(Program {
        model: baseline.model,
        candidate: Candidate::Physics(Box::new(proposed)),
        before: baseline.before,
        after,
    })
}

pub fn admit_physics(original_json: &str, candidate_json: &str, arm: &str) -> Result<Program> {
    ensure!(sha(original_json.as_bytes()) == ORIGINAL_SHA,
            "physics requires true trained original bytes");
    let menu: Value = serde_json::from_str(MENU)?;
    ensure!(menu["schema"] == "hepta.fit53.physics-factorial-menu.v1"
            && menu["original_sha256"] == ORIGINAL_SHA
            && menu["environment_reference_sha256"] == super::super::policy_reference::PACKET_SHA256,
            "physics compiled menu contract");
    let candidates = menu["candidates"].as_array().context("physics menu candidates")?;
    ensure!(candidates.len() == 5, "physics finite menu length");
    let found: Vec<_> = candidates.iter().filter(|c| c["arm"] == arm).collect();
    ensure!(found.len() == 1, "physics candidate is absent/duplicated in compiled menu");
    let entry = found[0];
    ensure!(entry["sha256"] == sha(candidate_json.as_bytes())
            && entry["bytes"].as_u64() == Some(candidate_json.len() as u64),
            "physics candidate bytes differ from compiled menu");
    let original: Value = serde_json::from_str(original_json)?;
    let candidate: Value = serde_json::from_str(candidate_json)?;
    let raw: Result<Vec<f64>> = candidate["core"]["raw"].as_array()
        .context("physics eight raw coordinates")?.iter()
        .map(|x| x.as_f64().context("physics raw F64")).collect();
    let raw = raw?;
    ensure!(raw.len() == 8 && raw.iter().all(|x| x.is_finite())
            && entry["raw_f64le_hex"] == words(&raw), "physics raw-word menu binding");
    let program = physical_scope(original, candidate)?;
    ensure!(menu["network_f64le_sha256"] == sha(&program.before.iter()
            .flat_map(|x| x.to_le_bytes()).collect::<Vec<_>>()),
            "physics immutable network-word identity");
    Ok(program)
}

pub fn admit_physics_schedule_pair(worlds: &[(String, String)]) -> Result<()> {
    ensure!(worlds.len() == 2, "physics requires one predefined TRAIN pair");
    let menu: Value = serde_json::from_str(MENU)?;
    let train = menu["train_schedules"].as_array().context("physics TRAIN menu")?;
    ensure!(train.len() == 64, "physics complete TRAIN64 menu");
    let mut positions = Vec::new();
    for (public, pin) in worlds {
        ensure!(sha(public.as_bytes()) == *pin, "physics public bytes differ");
        let found: Vec<_> = train.iter().filter(|item|
            item["sha256"] == *pin && item["bytes"].as_u64() == Some(public.len() as u64)).collect();
        ensure!(found.len() == 1, "physics public schedule outside pinned TRAIN64");
        positions.push(found[0]["ordinal"].as_u64().context("physics TRAIN ordinal")?);
    }
    ensure!(positions[0] % 2 == 0 && positions[1] == positions[0]+1,
            "physics pair differs from fixed TRAIN order");
    Ok(())
}

fn label(result: &mut Value) {
    result["profile"] = json!(PHYSICS_PROFILE);
    result["policy_feature_law"] = json!("source-pinned raw-block physical programs; each actual policy uses its own compiled raw T for mass/bank; 4324 neural words unchanged");
    result["changed_network_words"] = json!(0);
    result["physics_menu_sha256"] = json!(sha(MENU.as_bytes()));
    result["environment_changed_by_candidate"] = json!(false);
    result["production_eligible"] = json!(false);
    result["effect_authorized"] = json!(false);
    result["incumbent_adoption"] = json!(false);
    result["actual_priced_net_claimed"] = json!(false);
    result["net_fields_are_zero_cost_research_arithmetic_only"] = json!(true);
}

pub fn compare_physics(
    program: &Program,
    reference: &ReferenceLaw,
    worlds: &[(String, String)],
    deadline: Instant,
) -> Result<Value> {
    ensure!(matches!(program.candidate, Candidate::Physics(_)), "physics program required");
    admit_physics_schedule_pair(worlds)?;
    let mut result = compare_law(program, worlds, 0., 0., deadline, true, Some(reference))?;
    label(&mut result);
    Ok(result)
}

pub fn replay_physics(
    program: &Program,
    reference: &ReferenceLaw,
    public_json: &str,
    expected_public_sha256: &str,
    deadline: Instant,
) -> Result<Value> {
    ensure!(public_json.len() <= 16*1024 && sha(public_json.as_bytes()) == expected_public_sha256,
            "physics public schedule identity");
    let candidate = match &program.candidate {
        Candidate::Physics(model) => model,
        _ => bail!("physics program required"),
    };
    let public: Public = serde_json::from_str(public_json)?;
    let (nodes, law) = nodes(program, public.clone(), deadline, b49::MAX_WORLD_STATES,
                             true, Some(reference), AuditRetention::Omit)?;
    let graph_sha = reference_graph_sha256(&nodes)?;
    let mut baseline = Engine::new(program.model.clone(), public.clone(), deadline)?;
    let mut proposed = Engine::new((**candidate).clone(), public.clone(), deadline)?;
    let rows: Result<Vec<_>> = nodes.into_iter().enumerate().map(|(index,node)| {
        let before = baseline.encode_prediction(&node.state)?;
        let after = proposed.encode_prediction(&node.state)?;
        ensure!(same_words(&scores(&before), &node.before_scores)
                && same_words(&scores(&after), &node.after_scores),
                "physics exported feature scores differ from native graph node");
        ensure!(same_words(&before.public_features, &after.public_features),
                "physics changes public feature words");
        let key = b49::full_key(&node.state)?;
        let mut branches = Vec::new();
        for (action, edges) in node.edges.iter().enumerate() {
            for edge in edges {
                branches.push(json!({"action":action+1,"next_native_state_index":edge.next,
                    "normalized_probability_f64_le_hex":words(&[edge.mass.lo,edge.mass.hi]),
                    "fee_f64_le_hex":words(&[edge.fee])}));
            }
        }
        Ok(json!({"state":node.state,"native_state_index":index,
            "state_key_hex":hex(&key),"state_sha256":sha(&key),"legal":legal(&public,&node.state),
            "baseline_scores_f64_le_hex":words(&node.before_scores),
            "candidate_scores_f64_le_hex":words(&node.after_scores),
            "baseline_action":node.before_action,"candidate_action":node.after_action,
            "baseline_policy_endpoint_f64_le_hex":words(&[node.endpoint]),
            "candidate_policy_endpoint_f64_le_hex":words(&[after.bank[7]]),
            "reference_endpoint_f64_le_hex":words(&[node.endpoint_band.lo,node.endpoint_band.hi]),
            "branches":branches,
            "feature_public_f64_le_hex":words(&before.public_features),
            "feature_mass_f64_le_hex":words(&before.mass),
            "feature_bank_f64_le_hex":words(&before.bank),
            "feature_hidden_f64_le_hex":words(&before.hidden),
            "feature_out_f64_le_hex":words(&before.out),
            "candidate_mass_f64_le_hex":words(&after.mass),
            "candidate_bank_f64_le_hex":words(&after.bank),
            "candidate_hidden_f64_le_hex":words(&after.hidden),
            "candidate_out_f64_le_hex":words(&after.out),
            "feature_scores_bit_identical_to_native_node":true,
            "candidate_feature_scores_bit_identical_to_native_node":true}))
    }).collect();
    let mut result = json!({"world_id":public.id,"public_sha256":expected_public_sha256,
        "environment_graph_sha256":graph_sha,"evaluated_law":law,"rows":rows?});
    label(&mut result);
    Ok(result)
}

#[cfg(test)]
mod tests {
    use super::*;
    const ORIGINAL: &str = include_str!("../../../qualification/fit53-fixed-reference-20261204/reader/physics_inputs/original.json");
    const RESET: &str = include_str!("../../../qualification/fit53-fixed-reference-20261204/reader/physics_inputs/LR.json");

    #[test]
    fn physics_fixed_menu_accepts_original_and_reset() {
        admit_physics(ORIGINAL, ORIGINAL, "original").unwrap();
        let program = admit_physics(ORIGINAL, RESET, "LR").unwrap();
        assert!(same_words(&program.before, &program.after));
    }

    #[test]
    fn legacy_network_admission_still_rejects_physical_edit() {
        assert!(admit(serde_json::from_str(ORIGINAL).unwrap(), serde_json::from_str(RESET).unwrap()).is_err());
    }

    #[test]
    fn physics_scope_rejects_neural_confusion_and_other_field_mutations() {
        let original: Value = serde_json::from_str(ORIGINAL).unwrap();
        for field in ["network", "confusion", "coordinates", "target"] {
            let mut mutated: Value = serde_json::from_str(RESET).unwrap();
            match field {
                "network" => mutated[field]["b1"][0] = json!(0.123456789),
                "confusion" => mutated[field][0][0] = json!(0.123456789),
                "coordinates" => mutated[field][0] = json!(0.123456789),
                _ => mutated[field] = json!("arbitrary"),
            }
            assert!(physical_scope(original.clone(), mutated).is_err());
        }
    }

    #[test]
    fn physics_menu_rejects_wrong_arm_and_modified_table() {
        assert!(admit_physics(ORIGINAL, RESET, "LL").is_err());
        assert!(admit_physics(ORIGINAL, RESET, "missing").is_err());
        let mut changed: Value = serde_json::from_str(RESET).unwrap();
        changed["core"]["tables"][0]["matrix"][0][0] = json!(0.25);
        assert!(admit_physics(ORIGINAL, &serde_json::to_string(&changed).unwrap(), "LR").is_err());
    }
}
