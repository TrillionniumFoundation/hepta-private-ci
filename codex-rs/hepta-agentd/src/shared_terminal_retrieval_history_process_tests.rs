//! Sequential real processes: producer exit, explicit restore and original load.
//! Child environment is scoped to Command; each prior process is fully waited.

use std::collections::BTreeMap;
use std::fs::File;
use std::path::Path;
use std::time::Duration;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::FixedQ32;
use pretty_assertions::assert_eq;

use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;

use super::durable_bytes;
use super::id;
use super::process_support::Floor;
use super::process_support::HostPins;
use super::process_support::Running;
use super::process_support::read_pins;
use super::process_support::write_new;
use super::require_original_ack;

const STAGE_ENV: &str = "HEPTA_RETRIEVAL_HISTORY_PROCESS_STAGE";
const HOST_ENV: &str = "HEPTA_RETRIEVAL_HISTORY_TEST_HOST";

enum OwnerBytesSource<'a> {
    Closed,
    Running(&'a Running),
}

fn owner_bytes(
    pins: &HostPins,
    source: OwnerBytesSource<'_>,
) -> BTreeMap<std::path::PathBuf, Vec<u8>> {
    fn require_original_names(root: &Path, names: &[&str]) {
        let actual = std::fs::read_dir(root)
            .expect("original owner directory")
            .map(|entry| {
                let entry = entry.expect("original owner entry");
                let kind = entry.file_type().expect("original owner type");
                assert!(
                    kind.is_file() && !kind.is_symlink(),
                    "original regular owner file"
                );
                entry.file_name()
            })
            .collect::<std::collections::BTreeSet<_>>();
        let expected = names
            .iter()
            .copied()
            .map(std::ffi::OsString::from)
            .collect::<std::collections::BTreeSet<_>>();
        assert_eq!(actual, expected, "all original owner files remain present");
    }
    let mut result = match source {
        OwnerBytesSource::Running(runtime) => {
            require_original_names(&pins.root.join("learning"), &["ledger", "witness"]);
            require_original_names(
                &pins.retrieval_root,
                &["learning.ledger", "learning.witness"],
            );
            let (ledger, witness) = runtime
                .learning
                .with_writer(LedgerWriter::durable_bytes_for_qualification)
                .expect("original learning writer")
                .expect("original learning bytes");
            let (retrieval_ledger, retrieval_witness) = runtime.retrieval.durable_bytes_for_test();
            BTreeMap::from([
                (Path::new("ledger").to_owned(), ledger),
                (Path::new("witness").to_owned(), witness),
                (
                    Path::new("retrieval/learning.ledger").to_owned(),
                    retrieval_ledger,
                ),
                (
                    Path::new("retrieval/learning.witness").to_owned(),
                    retrieval_witness,
                ),
            ])
        }
        OwnerBytesSource::Closed => {
            let mut values = durable_bytes(&pins.root.join("learning"));
            values.extend(
                durable_bytes(&pins.retrieval_root)
                    .into_iter()
                    .map(|(path, bytes)| (Path::new("retrieval").join(path), bytes)),
            );
            values
        }
    };
    result.extend(
        durable_bytes(&pins.root.join("artifacts"))
            .into_iter()
            .map(|(path, bytes)| (Path::new("artifacts").join(path), bytes)),
    );
    result
}

async fn restore(host: &Path, stage: &str) {
    let pins = read_pins(&host.join("host-pins.json"));
    let before = owner_bytes(&pins, OwnerBytesSource::Closed);
    let floor = if stage == "missing-floor" {
        Floor::Missing
    } else {
        Floor::Original
    };
    let runtime = Running::open(&pins, floor).await;
    let policy_id = Sha256Digest::parse(pins.policy_id.clone()).expect("original policy ID");
    let result = runtime
        .handle
        .call(Request::RestoreStoredRetrievalPublication {
            policy_id: policy_id.clone(),
            operation_id: id(&pins.operation_id),
        })
        .await;
    if stage != "restore" {
        let error = result
            .err()
            .expect("current original authority must still be present");
        require_original_ack(&error, &pins.ack.receipt());
    } else {
        let Reply::Publication(publication) = result.expect("explicit current RestoreStored")
        else {
            panic!("publication");
        };
        assert_eq!(publication.receipt(), &pins.ack.receipt());
        let Reply::Loaded(model) = runtime
            .handle
            .call(Request::Load {
                publication,
                snapshot: File::open(&pins.snapshot).expect("original registry"),
                payload: File::open(&pins.payload).expect("original payload"),
            })
            .await
            .expect("only original physical Load creates a new slot")
        else {
            panic!("model");
        };
        for (action, expected) in [("read", FixedQ32::ONE), ("abstain", FixedQ32::ZERO)] {
            let Reply::Prediction(value) = runtime
                .handle
                .call(Request::Predict {
                    model: model.clone(),
                    sensor: id("native-qualified-state"),
                    action: id(action),
                })
                .await
                .expect("current real owners at use")
            else {
                panic!("prediction");
            };
            assert_eq!(
                (value.value, value.authority),
                (expected, AuthorityPosture::DENY_ALL)
            );
        }
        assert_eq!(
            owner_bytes(&pins, OwnerBytesSource::Running(&runtime)),
            before
        );
        let identity = runtime.state.identity();
        let consumer = FederationConsumerAccess::new(
            identity.agent_id.clone(),
            codex_hepta_memory::workspace_binding_digest(&identity.workspace),
        );
        let purpose = SharedExperiencePurposeV1::Replay {
            parameter_scope: "native.terminal".into(),
            artifact_consumer: identity.agent_id.clone(),
        };
        let current = runtime
            .source
            .read_shared_experience(&consumer, &policy_id, &purpose)
            .await
            .expect("actual current source use");
        let access = CognitiveAccess::agent_private(runtime.source.owner_agent_id().clone());
        runtime
            .source
            .revoke_shared_experience(&access, &current)
            .await
            .expect("persist actual withdrawal for next process");
    }
    runtime.close().await;
    assert_eq!(
        owner_bytes(&pins, OwnerBytesSource::Closed),
        before,
        "no Ledger, ACK, history or artifact repair during restoration"
    );
}

#[tokio::test]
async fn durable_history_reopens_in_a_new_process() {
    if let Some(stage) = std::env::var_os(STAGE_ENV) {
        let stage = stage.to_str().expect("test stage");
        let host = std::path::PathBuf::from(std::env::var_os(HOST_ENV).expect("independent host"));
        match stage {
            "publish" => super::process_publish::publish(&host, /*deadline*/ false).await,
            "deadline" => super::process_publish::publish(&host, /*deadline*/ true).await,
            "missing-floor" | "restore" | "withdrawn" => restore(&host, stage).await,
            _ => panic!("unknown scoped child stage"),
        }
        write_new(
            &host.join(format!("{stage}.json")),
            &serde_json::json!({"pid":std::process::id(),"stage":stage}),
        );
        return;
    }
    #[cfg(unix)]
    let host = {
        let parent = std::env::var_os("HEPTA_TEST_SOCKET_TMPDIR")
            .map(std::path::PathBuf::from)
            .unwrap_or_else(|| std::path::PathBuf::from("/tmp"));
        assert!(parent.is_absolute(), "absolute test host socket parent");
        tempfile::Builder::new()
            .prefix("hepta-rh-")
            .tempdir_in(parent)
            .expect("short independent test host")
    };
    #[cfg(not(unix))]
    let host = tempfile::tempdir().expect("independent test host");
    let host_path = host.path().canonicalize().expect("canonical host");
    let module = module_path!()
        .split_once("::")
        .expect("crate-qualified test module")
        .1;
    let name = format!("{module}::durable_history_reopens_in_a_new_process");
    let mut pids = std::collections::BTreeSet::from([std::process::id()]);
    for stage in [
        "publish",
        "missing-floor",
        "restore",
        "withdrawn",
        "deadline",
    ] {
        let output = tokio::time::timeout(
            Duration::from_secs(30),
            tokio::process::Command::new(
                std::env::current_exe().expect("current qualified test binary"),
            )
            .args(["--exact", &name, "--nocapture", "--test-threads=1"])
            .env(STAGE_ENV, stage)
            .env(HOST_ENV, &host_path)
            .env("HEPTA_TEST_SOCKET_TMPDIR", &host_path)
            .env("TMPDIR", &host_path)
            .env("TMP", &host_path)
            .env("TEMP", &host_path)
            .kill_on_drop(true)
            .output(),
        )
        .await
        .expect("bounded child completion")
        .expect("actual child process");
        assert!(
            output.status.success(),
            "{stage}: status={:?}\n{}\n{}",
            output.status,
            String::from_utf8_lossy(&output.stdout),
            String::from_utf8_lossy(&output.stderr)
        );
        let report: serde_json::Value = serde_json::from_slice(
            &std::fs::read(host_path.join(format!("{stage}.json"))).expect("child report"),
        )
        .expect("report");
        let pid = u32::try_from(report["pid"].as_u64().expect("actual PID")).expect("PID");
        assert!(pids.insert(pid), "each stage ran in a distinct process");
        println!("retrieval-history process stage={stage} pid={pid} exit=0");
    }
    let pins = read_pins(&host_path.join("host-pins.json"));
    assert!(pins.root.starts_with(&host_path) && pins.retrieval_root.starts_with(&host_path));
}
