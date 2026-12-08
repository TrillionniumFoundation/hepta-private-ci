//! Decode-only fixtures. No namespace, key, grant, model, draw or program runs.
use super::*;
use pretty_assertions::assert_eq;
use serde_json::{Value,json};
fn request() -> Value {
    json!({"operation":"learned_research_program","schema":"hepta.learned-research-program-command.v1",
        "data_directory":"/authored/no-io/data","custody_directory":"/authored/no-io/custody",
        "expected_pin":{"schema":"hepta.research-learning-external-pin.v1","namespace":"research:no-io-learned",
            "root_public_key":vec![0_u8;32],"identity_sha256":"1".repeat(64),"ledger_binding_sha256":"2".repeat(64),
            "root_digest":"3".repeat(64),"distribution_digest":"4".repeat(64),"generation":1},
        "clock_policy":{"maximum_anchor_age_ms":900000,"maximum_wall_clock_skew_ms":5000},
        "process":{"python":"/authored/no-io/python","project_root":"/authored/no-io/source","assets":"/authored/no-io/assets",
            "assets_sha256":"1".repeat(64),"basis":"/authored/no-io/basis","basis_sha256":"2".repeat(64),"source_pins":{},"device":"cpu","maximum_elapsed_ms":90000},
        "task":{"python":"/authored/no-io/python","project_root":"/authored/no-io/source","workload":"/authored/no-io/workload",
            "workload_sha256":"3".repeat(64),"directory":"/authored/no-io/new-task","run_id":"no-io-learned","episode_id":"no-io-episode",
            "objective_sha256":"4".repeat(64),"maximum_actor_elapsed_ms":30000,"memory":{"mode":"existing"}},
        "decision":{"candidate":{"payload_sha256":"5".repeat(64),"readout_sha256":"6".repeat(64),"full_manifest_sha256":"7".repeat(64),
            "native_dataset_sha256":"8".repeat(64),"maximum_source_bytes":1048576,"maximum_source_elapsed_micros":30000000},
            "source_session":{"session_id":"no-io-new-source","maximum_lifetime_seconds":120},"predecessor":null,
            "model_use_lease_id":"no-io-learned-model-use","model_use_lifetime_ms":60000}})
}
#[test]
fn learned_command_keeps_explicit_original_or_successor_source_and_no_rule_override() -> Result<()> {
    let mut value=request();
    let Request::LearnedResearchProgram {decision,..}=decode_request(&serde_json::to_vec(&value)?)? else {return Err("wrong command".into());};
    assert!(decision.predecessor.is_none());assert_eq!(decision.model_use_lifetime_ms,60000);
    value["decision"]["predecessor"]=json!({"session_id":"old-no-io-source","signed_intent_sha256":"9".repeat(64),"original_return_sha256":"a".repeat(64)});
    let Request::LearnedResearchProgram {decision,..}=decode_request(&serde_json::to_vec(&value)?)? else {return Err("wrong successor command".into());};
    assert_eq!(decision.predecessor.ok_or("predecessor dropped")?.session_id,"old-no-io-source");
    value["decision"]["behavior_epsilon"]=json!(0.1);assert!(decode_request(&serde_json::to_vec(&value)?).is_err());
    let raw=String::from_utf8(serde_json::to_vec(&request())?)?;
    assert!(decode_request(raw.replace("\"model_use_lifetime_ms\":60000","\"model_use_lifetime_ms\":60000,\"model_use_lifetime_ms\":60001").as_bytes()).is_err());
    Ok(())
}
