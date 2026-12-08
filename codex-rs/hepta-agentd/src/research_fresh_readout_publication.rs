//! Normal command continuation after an actual successful numerical return.
//! Registry publication does not qualify, select or activate the candidate.
use super::*;
use crate::registered_software_outcome::fresh::{FreshGoalErrorDatasetV1,FreshGoalErrorTrainingCaptureV1};
use codex_hepta_memory::FederationConsumerAccess;

pub(super) async fn publish(namespace:&ResearchLearningNamespaceV1,dataset:&FreshGoalErrorDatasetV1,captured:&FreshGoalErrorTrainingCaptureV1,
    consumer:&FederationConsumerAccess,budget:SharedReplayConsumerBudgetV1,directory:&std::path::Path) -> Result<serde_json::Value> {
    let started=std::time::Instant::now();
    let material=captured.prepare_artifact(dataset,consumer,budget).await?;
    let mut owner=namespace.create_readout_artifacts(material.root())?;
    let root=owner.publish_authored_root(&material)?;let root_report=root.report();
    write_new(&directory.join("AUTHORED-PUBLICATION-RESULT.json"),&serde_json::to_vec(&root_report)?)?;
    let root_checked=root.checked().map(|_|()).map_err(|error|error.to_string());
    // Preserve the root's original ACK even if its postcheck refuses the next
    // operation. A new command cannot reset/recreate this owner namespace.
    let descendant=if root_checked.is_ok() {
        Some(captured.with_original_publication_sources(dataset,consumer,budget,|live|owner.publish_fresh_readout(&material,live)).await)
    } else {None};
    let (descendant_report,descendant_complete)=match descendant {
        Some(Ok(scope))=> {
            let checked=scope.outcome.as_ref().map_err(|error|error.to_string()).and_then(|original|original.checked().map(|_|()).map_err(|error|error.to_string()));
            let complete=checked.is_ok() && scope.dataset_postcheck.is_ok() && scope.source_postcheck.is_ok();
            (serde_json::json!({"original_publication":scope.outcome.as_ref().ok().map(|original|original.report()),
                "pre_dispatch_error":scope.outcome.as_ref().err().map(ToString::to_string),"publication_checked":checked,
                "dataset_postcheck_error":scope.dataset_postcheck.err().map(|error|error.to_string()),
                "memory_postcheck_error":scope.source_postcheck.err().map(|error|error.to_string()),"source_scope_elapsed_nanos":scope.elapsed_nanos}),complete)
        }
        Some(Err(error))=>(serde_json::json!({"source_scope_refused":error.to_string(),"retry_authorized":false}),false),
        None=>(serde_json::json!({"dispatch":"NOT_ATTEMPTED; authored root original was not currently usable"}),false),
    };
    let result=serde_json::json!({"schema":"hepta.normal-fresh-readout-publication.v1","root":root_report,"root_checked":root_checked,
        "descendant":descendant_report,"complete":descendant_complete,"payload_sha256":material.digest().to_string(),
        "readout_sha256":material.readout_digest().to_string(),"native_dataset_sha256":material.dataset_digest()?.to_string(),
        "actual_publication_elapsed_nanos":started.elapsed().as_nanos(),"qualified_risk":null,"selection_authority":false,"adoption":"NO_ADOPTION"});
    write_new(&directory.join("PUBLICATION-RESULT.json"),&serde_json::to_vec(&result)?)?;File::open(directory)?.sync_all()?;Ok(result)
}
