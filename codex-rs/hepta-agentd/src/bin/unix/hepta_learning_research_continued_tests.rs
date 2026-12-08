//! Decoder-only synthetic values. No namespace, source, model or operation is
//! created; these cases cover the actual arbitrary_precision tagged-enum bug.
use super::{Request,decode_request};
use pretty_assertions::assert_eq;
use serde_json::json;
type Result<T>=std::result::Result<T,Box<dyn std::error::Error+Send+Sync>>;

fn original() -> Vec<u8> {
    serde_json::to_vec(&json!({"operation":"continue_publish_readout","schema":"hepta.research-continued-readout-command.v2",
        "data_directory":"/synthetic/no-io/data","custody_directory":"/synthetic/no-io/custody",
        "expected_pin":{"schema":"hepta.research-learning-external-pin.v1","namespace":"research:no-io-continued-decoder",
            "root_public_key":vec![0_u8;32],"identity_sha256":"1".repeat(64),"ledger_binding_sha256":"2".repeat(64),
            "root_digest":"3".repeat(64),"distribution_digest":"4".repeat(64),"generation":1},
        "clock_policy":{"maximum_anchor_age_ms":900000,"maximum_wall_clock_skew_ms":5000},
        "task":{"training":{"directory":"/synthetic/no-io/continue3","authored_root":"/synthetic/no-io/root",
            "authored_root_sha256":"5".repeat(64),"objective_sha256":"6".repeat(64),"snapshot_id":"no-io-dataset-2",
            "attempt_id":"no-io-continue3","model_lease_id":"no-io-update3","original_receptions":[],"steps":4,
            "requested_learning_rate":0.25,"l2":0.01,"maximum_numerical_elapsed_micros":5000000,
            "model_lease_lifetime_ms":60000,"maximum_source_bytes":1048576,"maximum_source_elapsed_micros":30000000},
            "parent":{"payload_sha256":"7".repeat(64),"readout_sha256":"8".repeat(64),"full_manifest_sha256":"9".repeat(64),
                "native_dataset_sha256":"a".repeat(64),"session_id":"no-io-source2","source_intent_sha256":"b".repeat(64),"source_return_sha256":"c".repeat(64)},
            "next_source_session":{"session_id":"no-io-source3","maximum_lifetime_seconds":60},"model_use_lease_id":"no-io-use3"}})).unwrap()
}

#[test]
fn actual_continuation_command_decodes_nested_raw_decimals_and_exponents() -> Result<()> {
    let raw=String::from_utf8(original())?;
    for bytes in [raw.clone(),raw.replace("0.25","2.5e-1").replace("0.01","1e-2")] {
        let Request::ContinuePublishReadout {schema,task,..}=decode_request(bytes.as_bytes())? else {
            return Err("continued request decoded as a different operation".into());
        };
        assert_eq!((schema,task.training.requested_learning_rate.to_bits(),task.training.l2.to_bits(),task.training.steps,
            task.training.maximum_numerical_elapsed_micros,task.training.model_lease_id,task.model_use_lease_id,
            task.parent.session_id,task.next_source_session.session_id),
            ("hepta.research-continued-readout-command.v2".into(),0.25_f64.to_bits(),0.01_f64.to_bits(),4,5_000_000,
                "no-io-update3".into(),"no-io-use3".into(),"no-io-source2".into(),"no-io-source3".into()));
    }Ok(())
}

#[test]
fn continued_decoder_preserves_original_duplicate_type_and_unknown_field_rejection() -> Result<()> {
    let raw=String::from_utf8(original())?;
    for bytes in [
        raw.replacen("{","{\"operation\":\"continue_publish_readout\",",1),
        raw.replace("\"l2\":0.01","\"l2\":0.01,\"l2\":0.02"),
        raw.replace("\"l2\":0.01","\"l2\":\"0.01\""),
        raw.replace("\"l2\":0.01","\"l2\":{\"$serde_json::private::Number\":\"0.01\"}"),
        raw.replace("\"l2\":0.01","\"l2\":1e999"),
        raw.replace("\"parent\":{","\"parent\":{\"current_override\":true,"),
        raw.replace("\"session_id\":\"no-io-source3\"","\"session_id\":\"no-io-source3\",\"session_id\":\"other\""),
    ] {assert!(decode_request(bytes.as_bytes()).is_err());}
    Ok(())
}
