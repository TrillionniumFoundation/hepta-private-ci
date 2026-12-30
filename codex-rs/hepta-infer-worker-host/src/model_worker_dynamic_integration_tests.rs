use super::*;
use pretty_assertions::assert_eq;

fn manifest() -> ModelManifest {
    ModelManifest {
        model_id: "model.gated".into(),
        model_digest: "2".repeat(/*n*/ 64),
        weights_digest: "3".repeat(/*n*/ 64),
        tokenizer_digest: "4".repeat(/*n*/ 64),
        preprocessor_digest: "5".repeat(/*n*/ 64),
        quantization_digest: "6".repeat(/*n*/ 64),
        runtime_digest: "7".repeat(/*n*/ 64),
        device_digest: "8".repeat(/*n*/ 64),
        maximum_tokens: 128,
    }
}

#[test]
fn dynamic_head_seals_catalog_and_refuses_identityless_v1_use() {
    let candidate = DynamicGateCandidateV3 {
        cell_identity: "cell.dynamic".into(),
        encoder_digest: "a".repeat(/*n*/ 64),
        input_width: 2,
        output_width: 1,
        rank: 1,
        groups: 2,
        down_q24: vec![Q24, 0],
        up_q24: vec![Q24, Q24],
        gate_bias_q24: vec![0, 0],
        cell_state_q24: vec![0, 0],
        drive_weights_q24: vec![Q24, Q24],
        prediction_weights_q24: vec![Q24, 0],
        drive_bias_q24: vec![0],
        prediction_bias_q24: vec![0],
    };
    let mut selected = manifest();
    selected.weights_digest =
        GatedHeadCpuDriverV2::catalog_digest_for_dynamic(std::slice::from_ref(&candidate))
            .expect("catalog");
    let mut driver = GatedHeadCpuDriverV2::new(selected.clone()).expect("driver");
    let digest = driver
        .register_dynamic_head(candidate.clone())
        .expect("register");
    assert_eq!(driver.parameter_bytes(), 14 * 8);
    let handle = driver.load(&selected).expect("seal and load");
    assert_eq!(
        driver.compute_parts(
            &digest,
            &"a".repeat(/*n*/ 64),
            &[Q24, Q24],
            /*output_width*/ 1,
            /*cell_id*/ None
        ),
        Err(Error::FeatureContract)
    );
    assert_eq!(
        driver
            .compute_parts(
                &digest,
                &"a".repeat(/*n*/ 64),
                &[Q24, Q24],
                /*output_width*/ 1,
                Some("cell.dynamic")
            )
            .expect("scoped dynamic gate")
            .0,
        vec![3 * Q24 / 2]
    );
    assert_eq!(
        driver.compute_parts(
            &digest,
            &"a".repeat(/*n*/ 64),
            &[Q24, Q24],
            /*output_width*/ 1,
            Some("cell.other")
        ),
        Err(Error::FeatureOutputMismatch)
    );
    assert_eq!(
        driver.register_dynamic_head(candidate),
        Err(Error::ActiveRequests)
    );
    assert!(driver.verify_loaded(&handle).is_ok());
}

fn candidate(cell: &str) -> DynamicGateCandidateV3 {
    DynamicGateCandidateV3 {
        cell_identity: cell.into(),
        encoder_digest: "a".repeat(/*n*/ 64),
        input_width: 2,
        output_width: 1,
        rank: 1,
        groups: 2,
        down_q24: vec![Q24, 0],
        up_q24: vec![Q24, Q24],
        gate_bias_q24: vec![0, 0],
        cell_state_q24: vec![0, 0],
        drive_weights_q24: vec![Q24, Q24],
        prediction_weights_q24: vec![Q24, 0],
        drive_bias_q24: vec![0],
        prediction_bias_q24: vec![0],
    }
}

fn static_head(cell: &str) -> GatedHeadCandidateV2 {
    GatedHeadCandidateV2 {
        cell_identity: cell.into(),
        encoder_digest: "a".repeat(/*n*/ 64),
        input_width: 2,
        output_width: 1,
        gate_q24: vec![Q24, Q24],
        drive_weights_q24: vec![Q24, 0],
        prediction_weights_q24: vec![0, Q24],
        drive_bias_q24: vec![0],
        prediction_bias_q24: vec![0],
    }
}

#[test]
fn static_and_dynamic_catalogs_share_the_current_cell_registration_fence() {
    for dynamic_first in [false, true] {
        let mut driver = GatedHeadCpuDriverV2::new(manifest()).expect("driver");
        if dynamic_first {
            driver
                .register_dynamic_head(candidate("cell.a"))
                .expect("dynamic first");
            assert_eq!(
                driver.register_head(static_head("cell.a")),
                Err(Error::ModelAlreadyLoaded)
            );
            assert_eq!(driver.heads.len(), 0);
            assert_eq!(driver.dynamic_heads.len(), 1);
            assert_eq!(driver.parameter_bytes(), 112);
        } else {
            driver
                .register_head(static_head("cell.a"))
                .expect("static first");
            assert_eq!(
                driver.register_dynamic_head(candidate("cell.a")),
                Err(Error::ModelAlreadyLoaded)
            );
            assert_eq!(driver.heads.len(), 1);
            assert_eq!(driver.dynamic_heads.len(), 0);
            assert_eq!(driver.parameter_bytes(), 64);
        }
        assert_eq!(
            driver.registered_cells,
            BTreeSet::from(["cell.a".to_string()])
        );
    }
}

#[test]
fn dynamic_load_preserves_exact_resident_budget_and_reports_temporary_tensors() {
    let head = candidate("cell.a");
    let mut selected = manifest();
    selected.weights_digest =
        GatedHeadCpuDriverV2::catalog_digest_for_dynamic(std::slice::from_ref(&head))
            .expect("dynamic catalog");
    let mut driver = GatedHeadCpuDriverV2::new(selected.clone()).expect("driver");
    let digest = driver.register_dynamic_head(head).expect("registered");
    assert_eq!(driver.parameter_bytes(), 112);
    assert_eq!(
        driver.load_with_budget(&selected, /*remaining_memory_bytes*/ 111),
        Err(Error::ModelCapacity)
    );
    assert!(!driver.loaded);
    assert!(!driver.sealed);
    let handle = driver
        .load_with_budget(&selected, /*remaining_memory_bytes*/ 112)
        .expect("exact resident capacity");
    assert_eq!(handle.observed_memory_bytes, 112);
    assert_eq!(
        driver.transient_bytes_for_head(&digest, /*input_width*/ 2, /*output_width*/ 1),
        Ok(80)
    );
    assert_eq!(
        driver.register_dynamic_head(candidate("cell.b")),
        Err(Error::ActiveRequests)
    );
}
