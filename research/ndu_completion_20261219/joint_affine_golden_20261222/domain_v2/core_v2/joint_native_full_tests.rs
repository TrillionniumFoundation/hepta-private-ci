use crate::policy;
use crate::task;

#[test]
fn numpy_and_torch_golden_conditional_states_match_all_three_rust_families() {
    let directory = std::path::PathBuf::from(std::env::var("HEPTA_JOINT_GOLDEN_DIR").unwrap());
    let golden: serde_json::Value =
        serde_json::from_slice(&std::fs::read(directory.join("states.json")).unwrap()).unwrap();
    let public: task::Public = serde_json::from_value(golden["public"].clone()).unwrap();
    public.validate().unwrap();
    for family in ["renewal", "full_markov", "gru"] {
        let model: policy::Policy = serde_json::from_slice(
            &std::fs::read(directory.join(format!("{family}.json"))).unwrap(),
        )
        .unwrap();
        model.validate(&public).unwrap();
        for row in golden["predictions"]
            .as_array()
            .unwrap()
            .iter()
            .filter(|r| r["family"] == family)
        {
            let i = row["state_index"].as_u64().unwrap() as usize;
            let state: task::State = serde_json::from_value(golden["states"][i].clone()).unwrap();
            let actual = serde_json::to_value(model.predict(&public, &state).unwrap()).unwrap();
            for name in ["q", "mass", "bank"] {
                let a = actual[name].as_array().unwrap();
                let b = row["prediction"][name].as_array().unwrap();
                assert_eq!(a.len(), b.len());
                for (a, b) in a.iter().zip(b) {
                    assert!((a.as_f64().unwrap() - b.as_f64().unwrap()).abs() < 5e-12);
                }
            }
            for name in ["belief", "logit"] {
                assert!(
                    (actual[name].as_f64().unwrap() - row["prediction"][name].as_f64().unwrap())
                        .abs()
                        < 5e-12
                );
            }
        }
    }
}

const AFFINE_MODEL_SHA256: &str =
    "18945a192089b98a85570fe0e1337458d73ebc1754684bc3e9b1ea09fd7c245d";

fn affine_fixture(
    value: &serde_json::Value,
) -> Result<(task::Public, Vec<(task::State, policy::Scores)>), String> {
    if value["schema"] != "joint-affine-golden-v2"
        || value["fixture_profile"] != "fit11_table_domain_dt075_positive_dt100_negative_v2"
        || value["family"] != "affine_markov"
        || value["fit"].as_u64() != Some(11)
        || value["source_model_bytes"].as_u64() != Some(413193)
        || value["source_model_sha256"] != AFFINE_MODEL_SHA256
        || value["source_deploy_sha256"]
            != "c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26"
        || value["source_fixture_sha256"]
            != "3b479f1ae1210f722e18c1bf04aaaf72096a4138bdd601286a66ab9edc756483"
        || value["source_fixture_parent_sha256"]
            != "d3314a8fd13a1363afc39413ea81d4f01c71ea4a7b2268cdef499777c957958c"
        || value["source_task_sha256"]
            != "51139ba57004f2a5d69381af2f781b3717404318f122d8b6bec8416004efffa5"
    {
        return Err("fixed affine golden provenance".into());
    }
    let public: task::Public =
        serde_json::from_value(value["public"].clone()).map_err(|e| e.to_string())?;
    public.validate()?;
    if public.id != "package-public-fixture"
        || public.duration != vec![0.25, 0.5, 0.75, 1.5, 0.5, 0.25]
        || public.drive != vec![-1, 1, 0, -1, 1, 0]
    {
        return Err("fixed dt075 table-domain fixture".into());
    }
    let negative: task::Public =
        serde_json::from_value(value["negative_domain"]["public"].clone()).map_err(|e| e.to_string())?;
    negative.validate()?;
    let mut expected_negative = public.clone();
    expected_negative.duration[2] = 1.0;
    if negative != expected_negative
        || value["negative_domain"]["status"] != "expected_rejection"
        || value["negative_domain"]["stage"] != "table_key_admission_before_predict"
        || value["negative_domain"]["error"] != "missing_public_transition_context:2:1.0:0"
        || value["negative_domain"]["prediction_calls"].as_u64() != Some(0)
    {
        return Err("preserved original dt100 negative domain".into());
    }
    let states = value["states"].as_array().ok_or("states array")?;
    let predictions = value["predictions"].as_array().ok_or("predictions array")?;
    if states.len() != 14 || predictions.len() != 14 {
        return Err("exact fourteen rows; no empty family filter".into());
    }
    let mut expected_states = Vec::new();
    for bit in [0, 1] {
        let mut state = task::State::initial();
        for action in [2, 1, 1, 1, 1, 1] {
            expected_states.push(state.clone());
            let completion = state.due(&public, action)?.map(|slot| task::Completion {
                observation_tick: slot + 1,
                failure: false,
                observation: Some(bit),
            });
            state = state.successor(&public, action, completion.as_ref())?;
        }
        expected_states.push(state);
    }
    let mut rows = Vec::new();
    for (i, row) in predictions.iter().enumerate() {
        if row["family"] != "affine_markov" || row["state_index"].as_u64() != Some(i as u64) {
            return Err("one ordered affine row for every state index".into());
        }
        let state: task::State =
            serde_json::from_value(states[i].clone()).map_err(|e| e.to_string())?;
        state.validate(&public)?;
        if state != expected_states[i] {
            return Err("original two seven-boundary observed histories".into());
        }
        let score: policy::Scores =
            serde_json::from_value(row["prediction"].clone()).map_err(|e| e.to_string())?;
        if score.mass.len() != 33
            || score.bank.len() != 9
            || score.q.iter().chain(&score.mass).chain(&score.bank)
                .chain([&score.belief, &score.belief_logit]).any(|x| !x.is_finite())
        {
            return Err("finite q6/mass33/bank9/belief/logit".into());
        }
        rows.push((state, score));
    }
    Ok((public, rows))
}

fn read_affine_golden() -> (std::path::PathBuf, serde_json::Value) {
    let directory = std::path::PathBuf::from(
        std::env::var("HEPTA_JOINT_AFFINE_GOLDEN_DIR")
            .expect("actual fit11 affine NumPy golden directory is required"),
    );
    let raw = crate::store::read(&directory.join("states_affine.json"), 128 * 1024).unwrap();
    (directory, serde_json::from_slice(&raw).unwrap())
}

#[test]
fn trained_fit11_affine_numpy_golden_covers_fourteen_public_states() {
    let (directory, golden) = read_affine_golden();
    let (public, rows) = affine_fixture(&golden).unwrap();
    let path = directory.join("affine_markov.json");
    let raw = crate::store::read(&path, 413193).unwrap();
    assert_eq!(raw.len(), 413193);
    assert_eq!(crate::store::digest(&raw), AFFINE_MODEL_SHA256);
    let model: policy::Policy = serde_json::from_slice(&raw).unwrap();
    assert_eq!(model.family, "affine_markov");
    assert_eq!(model.fit, 11);
    model.validate(&public).unwrap();
    let negative: task::Public =
        serde_json::from_value(golden["negative_domain"]["public"].clone()).unwrap();
    negative.validate().unwrap();
    assert_eq!(model.validate(&negative).unwrap_err(), "missing public transition context");
    let mut compared = 0;
    for (state, expected) in rows {
        let actual = model.predict(&public, &state).unwrap();
        assert_eq!(actual.mass.len(), 33);
        assert_eq!(actual.bank.len(), 9);
        let actual_values = actual.q.iter().chain(&actual.mass).chain(&actual.bank)
            .chain([&actual.belief, &actual.belief_logit]);
        let expected_values = expected.q.iter().chain(&expected.mass).chain(&expected.bank)
            .chain([&expected.belief, &expected.belief_logit]);
        for (a, b) in actual_values.zip(expected_values) {
            assert!(a.is_finite() && b.is_finite() && (a - b).abs() < 5e-12);
            compared += 1;
        }
    }
    assert_eq!(compared, 14 * 50);
    assert_eq!(crate::store::read(&path, 413193).unwrap(), raw);
}

#[test]
fn affine_golden_rejects_empty_duplicate_wrong_family_and_changed_history() {
    let (_, golden) = read_affine_golden();
    affine_fixture(&golden).unwrap();
    let mut changed = golden.clone();
    changed["predictions"] = serde_json::json!([]);
    assert!(affine_fixture(&changed).is_err());
    changed = golden.clone();
    changed["predictions"][1]["state_index"] = serde_json::json!(0);
    assert!(affine_fixture(&changed).is_err());
    changed = golden.clone();
    changed["predictions"][0]["family"] = serde_json::json!("full_markov");
    assert!(affine_fixture(&changed).is_err());
    changed = golden.clone();
    changed["states"][13] = golden["states"][0].clone();
    assert!(affine_fixture(&changed).is_err());
    changed = golden.clone();
    changed["predictions"][0]["prediction"]["bank"].as_array_mut().unwrap().pop();
    assert!(affine_fixture(&changed).is_err());
    changed = golden.clone();
    changed["source_model_sha256"] = serde_json::json!("0".repeat(64));
    assert!(affine_fixture(&changed).is_err());
}
