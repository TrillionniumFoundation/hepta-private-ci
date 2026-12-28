//! Explicit same-user self-imitation. Default worker behavior is unchanged.

#[cfg(unix)]
#[path = "../operator_action_sample.rs"]
mod operator_action_sample;
#[cfg(unix)]
#[path = "../operator_candidate_prediction.rs"]
mod operator_candidate_prediction;
#[cfg(unix)]
#[path = "../operator_final_use.rs"]
mod operator_final_use;
#[cfg(unix)]
#[path = "../operator_memory_training.rs"]
mod operator_memory_training;
#[cfg(unix)]
#[path = "../operator_original_training.rs"]
mod operator_original_training;
#[cfg(unix)]
#[path = "../operator_private_storage.rs"]
mod operator_private_storage;
#[cfg(unix)]
#[path = "../operator_runtime.rs"]
mod operator_runtime;
#[cfg(unix)]
#[path = "../operator_runtime_config.rs"]
mod operator_runtime_config;
#[cfg(unix)]
#[path = "../operator_runtime_owners.rs"]
mod operator_runtime_owners;
#[cfg(unix)]
#[path = "../operator_runtime_restore.rs"]
mod operator_runtime_restore;

#[cfg(unix)]
#[path = "../operator_artifact_cli.rs"]
mod operator_artifact_cli;
#[cfg(unix)]
#[path = "../operator_artifact_owner.rs"]
mod operator_artifact_owner;
#[cfg(unix)]
#[path = "../operator_artifact_parent.rs"]
mod operator_artifact_parent;
#[cfg(unix)]
#[path = "../operator_artifact_publish.rs"]
mod operator_artifact_publish;
#[cfg(unix)]
#[path = "../operator_artifact_record.rs"]
mod operator_artifact_record;

#[cfg(unix)]
#[path = "../operator_parent_selection.rs"]
mod operator_parent_selection;

#[cfg(unix)]
#[path = "../operator_training_continuation.rs"]
mod operator_training_continuation;

#[cfg(unix)]
#[path = "../operator_continuation_cli.rs"]
mod operator_continuation_cli;

#[cfg(unix)]
#[path = "../operator_continued_publication.rs"]
mod operator_continued_publication;

#[cfg(unix)]
#[path = "../operator_continued_parent.rs"]
mod operator_continued_parent;

#[cfg(unix)]
#[path = "../operator_parent_use_cli.rs"]
mod operator_parent_use_cli;
#[cfg(unix)]
#[path = "../operator_parent_use_restore.rs"]
mod operator_parent_use_restore;

#[cfg(unix)]
#[tokio::main(flavor = "multi_thread", worker_threads = 2)]
async fn main() -> std::process::ExitCode {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    let result = if args.len() == 2 && args[0] == "--config" {
        operator_runtime::execute(std::path::Path::new(&args[1])).await
    } else if args.len() == 2 && args[0] == "--continue-current-cell" {
        operator_continuation_cli::train(std::path::Path::new(&args[1])).await
    } else if args.len() == 2 && args[0] == "--publish-continued-artifact" {
        operator_continuation_cli::artifact(std::path::Path::new(&args[1]), /*publish*/ true).await
    } else if args.len() == 2 && args[0] == "--read-continued-parent" {
        operator_continuation_cli::artifact(std::path::Path::new(&args[1]), /*publish*/ false).await
    } else if args.len() == 2 && args[0] == "--publish-completed-artifact" {
        operator_artifact_cli::execute(std::path::Path::new(&args[1]), /*publish*/ true).await
    } else if args.len() == 2 && args[0] == "--read-current-parent" {
        operator_artifact_cli::execute(std::path::Path::new(&args[1]), /*publish*/ false).await
    } else if args.len() == 2 && args[0] == "--issue-derived-parent-use" {
        operator_parent_use_cli::execute(std::path::Path::new(&args[1]), /*issue*/ true).await
    } else if args.len() == 2 && args[0] == "--read-derived-parent" {
        operator_parent_use_cli::execute(std::path::Path::new(&args[1]), /*issue*/ false).await
    } else if args.len() == 2 && args[0] == "--verify-current-source" {
        operator_runtime_restore::verify(std::path::Path::new(&args[1])).await
    } else if args.len() == 2 && args[0] == "--inspect" {
        operator_runtime::inspect(std::path::Path::new(&args[1]))
    } else if args.len() == 2 && args[0] == "--predict-candidate" {
        operator_candidate_prediction::predict(std::path::Path::new(&args[1]))
    } else if args.len() == 2 && args[0] == "--validate-config" {
        operator_runtime::validate(std::path::Path::new(&args[1]))
    } else {
        eprintln!(
            "usage: hepta-operator-self-imitation --config ABS_PRIVATE_JSON | --validate-config ABS_PRIVATE_JSON | --inspect ABS_ORIGINAL_RUN_ROOT | --predict-candidate ABS_PRIVATE_PREDICTION_JSON | --verify-current-source ABS_PRIVATE_RESTORE_JSON | --publish-completed-artifact ABS_PRIVATE_PUBLICATION_JSON | --read-current-parent ABS_PRIVATE_PARENT_JSON | --continue-current-cell ABS_PRIVATE_CONTINUATION_JSON | --publish-continued-artifact ABS_PRIVATE_CONTINUED_PUBLICATION_JSON | --read-continued-parent ABS_PRIVATE_CONTINUED_PARENT_JSON | --issue-derived-parent-use ABS_PRIVATE_PARENT_USE_JSON | --read-derived-parent ABS_PRIVATE_PARENT_USE_JSON"
        );
        return std::process::ExitCode::FAILURE;
    };
    match result {
        Ok(value) => {
            println!("{value}");
            std::process::ExitCode::SUCCESS
        }
        Err(_) => {
            // Provider/validation details may contain private task material.
            // The original private attempt retains its full failure report.
            eprintln!(
                "operator attempt refused or unknown; inspect the original private result, do not retry the request"
            );
            std::process::ExitCode::FAILURE
        }
    }
}

#[cfg(not(unix))]
fn main() {
    eprintln!("this explicit host-owned operator profile requires Unix");
    std::process::exit(1);
}
