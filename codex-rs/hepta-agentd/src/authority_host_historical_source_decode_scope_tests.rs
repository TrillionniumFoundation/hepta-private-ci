use std::future::Future;
use std::task::Context;
use std::task::Poll;
use std::task::Waker;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_paths::HeptaFleetRoot;

use super::*;
use crate::AgentdIdentity;
use crate::OriginalSingleQ24SourceConfigurationV1;

fn reset_calls() {
    PARSE_CALLS.with(|calls| calls.set(0));
}

fn calls() -> usize {
    PARSE_CALLS.with(std::cell::Cell::get)
}

fn source_bytes() -> Vec<u8> {
    ORIGINAL_SOURCE.as_bytes().to_vec()
}

fn identity(name: &str) -> AgentdIdentity {
    let agent_id = AgentId::parse(name).expect("test Agent ID");
    let root = HeptaFleetRoot::parse("/tmp/source-decode-scope-fleet").expect("test root");
    let layout = root.layout().agent(&agent_id);
    AgentdIdentity {
        agent_id,
        fleet_root: root.as_path().to_path_buf(),
        workspace: "/tmp/source-decode-scope-workspace".into(),
        resources: ResourceBudget::local_default(),
        home_root: layout.home_root().to_path_buf(),
        run_root: layout.run_root().to_path_buf(),
        control_socket: layout.agentd_control_socket().to_path_buf(),
        app_server_socket: layout.app_server_socket().to_path_buf(),
        layout,
        spawn_generation: 1,
    }
}

#[test]
fn unscoped_decodes_and_separate_frames_do_not_share_data() {
    reset_calls();
    let bytes = source_bytes();
    decode(&bytes).expect("first unscoped decode");
    decode(&bytes).expect("second unscoped decode");
    assert_eq!(calls(), 2);
    for _ in 0..2 {
        with_scope(|| {
            decode(&bytes).expect("new frame");
            decode(&bytes).expect("same frame");
        });
    }
    assert_eq!(calls(), 4);
    decode(&bytes).expect("scope ended");
    assert_eq!(calls(), 5);
}

#[test]
fn exact_complete_bytes_and_one_entry_bound_preserve_independent_results() {
    reset_calls();
    let bytes = source_bytes();
    with_scope(|| {
        let mut first = decode(&bytes).expect("first source");
        first.schema_version = 9;
        let same = decode(&bytes.clone()).expect("equal bytes at another address");
        assert_eq!(same.schema_version, 1);
        assert_eq!(calls(), 1);

        let mut changed = bytes.clone();
        changed.push(b' ');
        decode(&changed).expect("equivalent JSON with distinct complete bytes");
        decode(&changed).expect("full single-entry scope falls through again");
        assert_eq!(calls(), 3);
        decode(&bytes).expect("first exact entry retained");
        assert_eq!(calls(), 3);
    });
}

#[test]
fn malformed_and_unknown_field_errors_are_never_retained() {
    reset_calls();
    let mut value: serde_json::Value = serde_json::from_slice(&source_bytes()).unwrap();
    value["unexpected_field"] = true.into();
    let unknown = serde_json::to_vec(&value).unwrap();
    with_scope(|| {
        for bytes in [b"{".as_slice(), unknown.as_slice()] {
            let expected = serde_json::from_slice::<SourceDeploymentData>(bytes)
                .err()
                .expect("original parser rejects input")
                .to_string();
            for _ in 0..2 {
                assert_eq!(
                    decode(bytes)
                        .err()
                        .expect("decode rejects input")
                        .to_string(),
                    expected
                );
            }
        }
    });
    assert_eq!(calls(), 4);
}

#[test]
fn retention_bound_and_original_public_input_bound_remain_independent() {
    reset_calls();
    let mut bytes = source_bytes();
    bytes.resize(MAX_RETAINED_BYTES + 1, b' ');
    with_scope(|| {
        decode(&bytes).expect("uncached oversized raw parser input");
        decode(&bytes).expect("oversized raw data is not retained");
        assert_eq!(calls(), 2);
        for input in [b"".as_slice(), bytes.as_slice()] {
            let error = OriginalSingleQ24SourceConfigurationV1::from_original_deployment_bytes(
                input,
                &identity("00000000-0000-4000-8000-000000000001"),
            )
            .err()
            .expect("original public size bound");
            assert_eq!(error.to_string(), "original Source deployment size bound");
        }
        assert_eq!(calls(), 2);
    });
}

#[test]
fn nested_scope_and_unwind_restore_only_the_parent_frame() {
    reset_calls();
    let bytes = source_bytes();
    with_scope(|| {
        decode(&bytes).expect("parent first decode");
        with_scope(|| {
            decode(&bytes).expect("nested first decode");
            decode(&bytes).expect("nested reuse");
        });
        assert_eq!(calls(), 2);
        decode(&bytes).expect("parent restored");
        assert_eq!(calls(), 2);
        assert!(
            std::panic::catch_unwind(|| {
                with_scope(|| {
                    decode(&bytes).expect("unwinding nested frame");
                    panic!("controlled scope unwind");
                });
            })
            .is_err()
        );
        assert_eq!(calls(), 3);
        decode(&bytes).expect("parent restored after unwind");
        assert_eq!(calls(), 3);
    });
    decode(&bytes).expect("no parent remains after outer completion");
    assert_eq!(calls(), 4);
}

#[test]
fn another_thread_cannot_reuse_the_active_frame() {
    reset_calls();
    let bytes = source_bytes();
    with_scope(|| {
        decode(&bytes).expect("parent thread");
        std::thread::spawn(|| {
            reset_calls();
            let bytes = source_bytes();
            decode(&bytes).expect("child unscoped first");
            decode(&bytes).expect("child unscoped second");
            assert_eq!(calls(), 2);
            with_scope(|| {
                decode(&bytes).expect("child own frame first");
                decode(&bytes).expect("child own frame repeated");
            });
            assert_eq!(calls(), 3);
        })
        .join()
        .expect("child thread");
        decode(&bytes).expect("parent thread still has its own entry");
        assert_eq!(calls(), 1);
    });
}

#[test]
fn a_returned_future_does_not_keep_scope_across_polls() {
    reset_calls();
    let bytes = source_bytes();
    let mut polls = 0;
    let mut future = Box::pin(with_scope(|| {
        std::future::poll_fn(move |_| {
            decode(&bytes).expect("future decode outside synchronous frame");
            polls += 1;
            if polls == 1 {
                Poll::Pending
            } else {
                Poll::Ready(())
            }
        })
    }));
    let mut context = Context::from_waker(Waker::noop());
    assert!(future.as_mut().poll(&mut context).is_pending());
    assert_eq!(calls(), 1);
    assert!(future.as_mut().poll(&mut context).is_ready());
    assert_eq!(calls(), 2);
}

#[test]
fn cache_hit_still_constructs_the_configuration_for_each_identity() {
    reset_calls();
    let bytes = source_bytes();
    let first_identity = identity("00000000-0000-4000-8000-000000000002");
    let second_identity = identity("00000000-0000-4000-8000-000000000003");
    OriginalSingleQ24SourceConfigurationV1::with_original_deployment_decode_scope(|| {
        let first = OriginalSingleQ24SourceConfigurationV1::from_original_deployment_bytes(
            &bytes,
            &first_identity,
        )
        .expect("valid first identity");
        let second = OriginalSingleQ24SourceConfigurationV1::from_original_deployment_bytes(
            &bytes,
            &second_identity,
        )
        .expect("same decoded input, different identity");
        assert_eq!(
            first.source.scope.agent_id.as_str(),
            first_identity.agent_id.as_str()
        );
        assert_eq!(
            second.source.scope.agent_id.as_str(),
            second_identity.agent_id.as_str()
        );
        assert_ne!(first.source.scope.agent_id, second.source.scope.agent_id);
        assert_eq!(calls(), 1);
    });
}

#[test]
fn decoded_invalid_configuration_is_rejected_on_every_cache_hit() {
    let identity = identity("00000000-0000-4000-8000-000000000004");
    let original: serde_json::Value = serde_json::from_slice(&source_bytes()).unwrap();
    let mut variants = Vec::new();
    let mut schema = original.clone();
    schema["schema_version"] = 2.into();
    variants.push(schema);
    let mut purpose = original.clone();
    purpose["purpose"] = "other-purpose".into();
    variants.push(purpose);
    let mut witness = original.clone();
    witness["witness_generation"] = 0.into();
    variants.push(witness);
    let mut definition = original.clone();
    definition["definition"]["native"]["width"] = 0.into();
    variants.push(definition);
    let mut circuit = original;
    circuit["circuit"]["entry_program"] = "missing-entry".into();
    variants.push(circuit);
    for value in variants {
        reset_calls();
        let bytes = serde_json::to_vec(&value).unwrap();
        OriginalSingleQ24SourceConfigurationV1::with_original_deployment_decode_scope(|| {
            let mut first_error = None;
            for _ in 0..2 {
                let error = OriginalSingleQ24SourceConfigurationV1::from_original_deployment_bytes(
                    &bytes, &identity,
                )
                .err()
                .expect("semantic validation remains required")
                .to_string();
                if let Some(first_error) = &first_error {
                    assert_eq!(&error, first_error);
                } else {
                    first_error = Some(error);
                }
            }
            assert_eq!(calls(), 1);
        });
    }
}

// Complete inert Source data from the original ordinary test. It contains no
// private key or file handle. These unit tests never open its paths.
const ORIGINAL_SOURCE: &str = r#"{"cell_files":{"journal":"/run/oq-1VNs7T/data/a-cell.journal","maximum_records":4,"witness":"/run/oq-1VNs7T/witnesses/a-cell.witness","witness_generation":1,"witness_objective":[193,40,31,19,1,171,22,38,82,115,159,230,0,197,157,7,29,96,200,25,224,102,238,23,74,187,219,65,68,73,171,120],"witness_records":128,"witness_scope":[97,123,147,69,242,3,179,182,38,168,146,41,118,200,63,87,204,235,229,70,85,130,201,159,90,63,83,134,149,28,181,77]},"circuit":{"circuit_id":"native-cell","entry_program":"root","limits":{"max_activations":16,"max_causal_depth":16,"max_child_depth":2,"max_elapsed_ms":120000,"max_events":64,"max_frontier":8,"max_no_progress":3,"max_quantum":8,"max_rounds":3,"work_budget":20000000},"parameter_bundle_digest":"9864e82c44d7add2b70595ab3539bf8a8b82723e1d13020f9524b97f1c71d6b7","predecessor_digest":null,"profile":"bounded_feedback_v2","programs":[{"edges":[{"edge_id":"done","feedback_delay_ms":null,"from":"decide","to":"success"},{"edge_id":"slow","feedback_delay_ms":null,"from":"decide","to":"success"}],"entry_node":"decide","fallback_node":"fallback","nodes":[{"input_schema":"d7439bee24773bcbfa2d0a97947ee36227b10d1022b1a55847e928965bb6bfde","kind":{"kind":"decide","max_work":10000000},"node_id":"decide","output_schema":"e7748686322304ae6214cb648368ae8d8ea440a500b2a80ff1e625b78add0476"},{"input_schema":"e7748686322304ae6214cb648368ae8d8ea440a500b2a80ff1e625b78add0476","kind":{"kind":"exit","outcome":"succeeded"},"node_id":"success","output_schema":"e7748686322304ae6214cb648368ae8d8ea440a500b2a80ff1e625b78add0476"},{"input_schema":"e7748686322304ae6214cb648368ae8d8ea440a500b2a80ff1e625b78add0476","kind":{"kind":"exit","outcome":"abstained"},"node_id":"fallback","output_schema":"e7748686322304ae6214cb648368ae8d8ea440a500b2a80ff1e625b78add0476"}],"program_id":"root"}],"route_policy_digest":"56dba2b691d9b126d9fdd72614387ba0609b1854c08f33bd52dbefc97c783bed","version":1},"definition":{"bundle_digest":[152,100,232,44,68,215,173,210,183,5,149,171,53,57,191,138,139,130,114,62,29,19,2,15,149,36,185,127,28,113,214,183],"candidates":[{"activation_index":0,"candidate_id":"a","kind":"action"},{"activation_index":1,"candidate_id":"b","kind":"action"},{"activation_index":4,"candidate_id":"abstain","kind":"abstain"}],"cell_id":"cell","max_input_bytes":65536,"max_queue_age_micros":120000000,"max_resident_bytes":16384,"native":{"activity_decay_q24":0,"eligibility_decay_q24":8388608,"generation":1,"inhibition":[],"inhibition_gain_q24":16777216,"model_digest":[119,217,132,7,218,66,227,169,172,144,236,108,68,24,67,249,217,167,75,24,139,49,48,198,88,223,127,169,241,56,55,99],"normalization_digest":[81,2,67,21,61,88,135,5,69,191,209,243,145,211,120,191,127,184,154,87,34,174,248,221,242,62,192,26,169,252,53,44],"target_activity_q24":2097152,"temporal_decay_q24":8388608,"threshold_max_q24":16777216,"threshold_min_q24":-16777216,"threshold_rate_q24":2097152,"top_k":1,"width":5},"runtime":{"calibration":{"calibration_artifact_digest":[225,82,51,126,78,133,170,62,129,72,47,12,227,41,174,199,191,173,83,20,19,254,83,254,248,79,31,13,65,101,202,238],"expires_after_sequence":32,"generation":1,"maximum_active_ppm":300000,"maximum_ece_ppm":50000,"maximum_false_acceptance_ppm":20000,"maximum_in_domain_error_q24":134217728,"maximum_ood_ppm":500000,"maximum_projection_count":8,"measured_ece_ppm":1000,"measured_false_acceptance_ppm":1000,"minimum_active_ppm":100000,"minimum_confidence_ppm":500000,"ood_artifact_digest":[85,93,236,201,92,9,228,203,144,188,246,64,8,4,239,216,118,51,201,26,22,88,126,87,196,115,193,3,126,94,17,5],"valid_from_sequence":1,"zero_confidence_error_q24":268435456},"config_id":"config","device_digest":[38,58,77,190,65,72,143,184,114,20,176,3,35,57,219,185,240,200,218,20,193,109,252,241,48,132,191,60,37,82,236,165],"encoder_digest":[237,187,158,215,82,126,244,150,158,219,233,40,247,60,224,206,103,91,37,235,116,150,149,114,70,26,2,163,39,115,80,203],"generation":1,"head_digest":[119,217,132,7,218,66,227,169,172,144,236,108,68,24,67,249,217,167,75,24,139,49,48,198,88,223,127,169,241,56,55,99],"input_feature_dimension":2,"model_id":"selected-candidate","model_manifest_digest":[152,100,232,44,68,215,173,210,183,5,149,171,53,57,191,138,139,130,114,62,29,19,2,15,149,36,185,127,28,113,214,183],"modulator_dimension":1,"native_config_digest":[178,178,21,2,127,101,70,56,106,72,84,112,93,177,243,117,76,61,72,227,90,66,33,127,177,214,223,163,124,182,177,55],"normalization_digest":[81,2,67,21,61,88,135,5,69,191,209,243,145,211,120,191,127,184,154,87,34,174,248,221,242,62,192,26,169,252,53,44],"preprocessor_digest":[81,2,67,21,61,88,135,5,69,191,209,243,145,211,120,191,127,184,154,87,34,174,248,221,242,62,192,26,169,252,53,44],"quantization_digest":[243,83,37,31,91,214,172,200,229,226,125,97,244,100,54,16,63,16,145,242,61,15,238,224,229,170,244,99,173,241,68,218],"resource_envelope":{"checkpoint_bytes":8192,"p95_latency_micros":1000,"p99_latency_micros":10000000,"transient_allocation_bytes":16384,"write_amplification_ppm":4000000},"runtime_digest":[98,240,47,185,81,123,227,96,186,133,179,121,13,76,116,79,136,16,231,248,153,213,213,47,12,214,42,65,11,199,245,121],"state_width":5,"tokenizer_digest":[211,212,36,0,55,197,64,48,26,205,125,12,67,33,48,213,18,236,150,20,184,249,129,192,90,103,47,173,203,107,178,230],"weights_digest":[163,133,236,92,55,246,189,192,90,32,101,21,99,34,100,51,251,89,50,80,132,206,168,83,141,115,56,119,62,43,16,133]},"state_schema_digest":[25,66,251,54,212,129,212,8,80,153,130,136,238,193,182,161,86,5,40,194,93,152,83,98,221,41,2,35,247,7,200,228]},"fence":{"fencing_token":"ordinary-original-circuit-fence","generation":2,"owner_epoch":1,"owner_id":"ordinary-original-circuit-owner"},"ledger_deployment":"/run/tca-cs929v84/state-bind/ordinary-q24-R8DyS8/ledger.json","purpose":"runtime.circuit.single-q24-source-deployment.v1","routes":[{"candidate_id":"a","outcome":"succeeded","selected_edges":["done"]},{"candidate_id":"b","outcome":"succeeded","selected_edges":["slow"]},{"candidate_id":"abstain","outcome":"abstained","selected_edges":[]}],"schema_version":1,"source":{"candidates":[{"allowed":true,"candidate_id":"a"},{"allowed":true,"candidate_id":"b"},{"allowed":true,"candidate_id":"abstain"}],"cell_id":"cell","deadline_micros":2058302448944,"lease_duration_ms":120000,"monotonic_micros":2058182448944,"ndu_snapshot_digest":[129,136,157,50,99,122,203,131,73,44,103,49,31,161,88,20,54,32,137,224,197,221,199,220,73,79,75,41,167,151,210,65],"objective_digest":[193,40,31,19,1,171,22,38,82,115,159,230,0,197,157,7,29,96,200,25,224,102,238,23,74,187,219,65,68,73,171,120],"observation":[72,81,50,52,73,48,48,49,2,0,0,0,0,1,0,0,0,0,0,0,64,0,0,0,0,0],"principal_digest":[105,224,55,80,2,126,107,30,159,149,189,33,210,39,97,60,0,36,236,121,158,191,183,254,40,19,113,225,21,63,155,218],"run_id":"ordinary-original-a","source_frontier":[121,100,222,226,68,41,44,200,252,212,67,154,202,123,8,80,2,79,216,161,68,164,179,143,185,37,161,74,197,92,122,138]},"source_journal":"/run/oq-1VNs7T/data/a-source.journal","source_witness":"/run/oq-1VNs7T/witnesses/a-source.witness","witness_generation":1,"witness_objective":[193,40,31,19,1,171,22,38,82,115,159,230,0,197,157,7,29,96,200,25,224,102,238,23,74,187,219,65,68,73,171,120],"witness_records":128,"witness_scope":[22,195,96,159,96,51,203,139,156,64,41,253,163,158,104,22,66,10,185,64,234,78,92,109,190,249,123,91,96,39,36,2]}"#;
