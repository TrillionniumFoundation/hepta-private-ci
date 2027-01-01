use super::ExecPolicyManager;
use super::ExecPolicyUpdateError;
use super::default_policy_path;
use codex_execpolicy::AmendError;
use codex_execpolicy::Decision;
use codex_execpolicy::NetworkRuleProtocol;
use codex_execpolicy::Policy;
use codex_execpolicy::PolicyParser;
use codex_protocol::approvals::ExecPolicyAmendment;
use pretty_assertions::assert_eq;
use std::fs;
use std::fs::File;
use std::future::Future;
use std::path::Path;
use std::sync::Arc;
use std::task::Context;
use std::task::Waker;
use std::time::Duration;
use tempfile::tempdir;
use test_case::test_case;

#[derive(Clone, Copy)]
enum AmendmentKind {
    Prefix,
    NetworkDeny,
}

impl AmendmentKind {
    async fn append(
        self,
        manager: &ExecPolicyManager,
        home: &Path,
    ) -> Result<(), ExecPolicyUpdateError> {
        match self {
            Self::Prefix => {
                manager
                    .append_amendment_and_update(
                        home,
                        &ExecPolicyAmendment::from(vec![
                            "echo".to_string(),
                            "cancelled".to_string(),
                        ]),
                    )
                    .await
            }
            Self::NetworkDeny => {
                manager
                    .append_network_rule_and_update(
                        home,
                        "cancelled.example.com",
                        NetworkRuleProtocol::Https,
                        Decision::Forbidden,
                        /*justification*/ None,
                    )
                    .await
            }
        }
    }

    fn assert_present(self, policy: &Policy) {
        match self {
            Self::Prefix => assert_eq!(
                policy
                    .check(
                        &["echo".to_string(), "cancelled".to_string()],
                        &|_| Decision::Forbidden,
                    )
                    .decision,
                Decision::Allow,
            ),
            Self::NetworkDeny => assert_eq!(
                policy.compiled_network_domains(),
                (Vec::<String>::new(), vec!["cancelled.example.com".to_string()]),
            ),
        }
    }
}

#[test_case(AmendmentKind::Prefix; "prefix")]
#[test_case(AmendmentKind::NetworkDeny; "network deny")]
#[tokio::test(flavor = "current_thread")]
async fn dropped_append_keeps_serialization_and_publishes_policy(kind: AmendmentKind) {
    let home = tempdir().expect("create home");
    let policy_path = default_policy_path(home.path());
    fs::create_dir(policy_path.parent().expect("rules parent")).expect("create rules directory");
    let locked_file = File::create_new(&policy_path).expect("create rules file");
    locked_file.lock().expect("hold the actual policy file lock");
    let manager = ExecPolicyManager::default();

    // No awaited operation precedes this first poll. The real append is submitted
    // but cannot finish while the independent file handle owns its required lock.
    let mut first = Box::pin(kind.append(&manager, home.path()));
    let mut context = Context::from_waker(Waker::noop());
    assert_eq!(manager.update_lock.available_permits(), 1);
    assert!(first.as_mut().poll(&mut context).is_pending());
    assert_eq!(manager.update_lock.available_permits(), 0);
    drop(first);
    assert_eq!(manager.update_lock.available_permits(), 0);

    let second_amendment =
        ExecPolicyAmendment::from(vec!["echo".to_string(), "retained".to_string()]);
    let mut second = Box::pin(
        manager.append_amendment_and_update(home.path(), &second_amendment),
    );
    assert!(second.as_mut().poll(&mut context).is_pending());
    locked_file.unlock().expect("release file lock");
    drop(locked_file);
    tokio::time::timeout(Duration::from_secs(/*secs*/ 5), second)
        .await
        .expect("both policy updates finish")
        .expect("second policy update succeeds");

    let contents = fs::read_to_string(&policy_path).expect("read appended rules");
    let first_line = match kind {
        AmendmentKind::Prefix => {
            r#"prefix_rule(pattern=["echo", "cancelled"], decision="allow")"#
        }
        AmendmentKind::NetworkDeny => {
            r#"network_rule(host="cancelled.example.com", protocol="https", decision="deny")"#
        }
    };
    assert_eq!(
        contents,
        format!(
            "{first_line}\nprefix_rule(pattern=[\"echo\", \"retained\"], decision=\"allow\")\n"
        ),
    );
    let mut parser = PolicyParser::new();
    parser.parse("cancelled-update.rules", &contents).expect("parse disk policy");
    let reloaded = parser.build();
    let current = manager.current();
    for policy in [current.as_ref(), &reloaded] {
        kind.assert_present(policy);
        assert_eq!(
            policy
                .check(
                    &["echo".to_string(), "retained".to_string()],
                    &|_| Decision::Forbidden,
                )
                .decision,
            Decision::Allow,
        );
    }
    assert_eq!(manager.update_lock.available_permits(), 1);
}

#[test_case(AmendmentKind::Prefix; "prefix")]
#[test_case(AmendmentKind::NetworkDeny; "network deny")]
#[tokio::test]
async fn failed_append_preserves_typed_error_and_releases_owner(kind: AmendmentKind) {
    let home = tempdir().expect("create home");
    let policy_path = default_policy_path(home.path());
    fs::create_dir_all(&policy_path).expect("make policy path a directory");
    let manager = ExecPolicyManager::default();
    let before = manager.current();

    let error = kind
        .append(&manager, home.path())
        .await
        .expect_err("opening a directory as the policy file fails");
    let ExecPolicyUpdateError::AppendRule {
        path,
        source: AmendError::OpenPolicyFile { path: inner_path, .. },
    } = error
    else {
        panic!("expected the original typed file-open error");
    };
    assert_eq!((path, inner_path), (policy_path.clone(), policy_path.clone()));
    assert!(Arc::ptr_eq(&before, &manager.current()));
    assert_eq!(manager.update_lock.available_permits(), 1);

    fs::remove_dir(&policy_path).expect("remove only the test obstruction");
    tokio::time::timeout(
        Duration::from_secs(/*secs*/ 5),
        kind.append(&manager, home.path()),
    )
    .await
    .expect("next authorized update finishes")
    .expect("next authorized update succeeds");
    kind.assert_present(manager.current().as_ref());
    assert_eq!(manager.update_lock.available_permits(), 1);
}
