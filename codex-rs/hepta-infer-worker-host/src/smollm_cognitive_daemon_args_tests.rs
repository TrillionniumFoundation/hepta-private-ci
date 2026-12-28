use super::*;
use pretty_assertions::assert_eq;

fn inputs(format: &str) -> Vec<OsString> {
    vec![
        "--host-format".into(),
        format.into(),
        "--host-config".into(),
        "/host.json".into(),
        "--host-config-sha256".into(),
        Digest32::from_array([1; 32]).to_string().into(),
        "--evidence-recovery-frontier-file".into(),
        "/trusted/frontier.json".into(),
        "--evidence-recovery-frontier-trust-file".into(),
        "/trusted/trust.json".into(),
    ]
}

#[test]
fn explicit_host_profiles_preserve_independent_process_recovery_inputs() {
    for (name, format) in [
        ("owner-v1", HostFormat::OwnerV1),
        ("owner-v2", HostFormat::OwnerV2),
        ("cell-v2", HostFormat::CellV2),
    ] {
        let actual = StartupInputs::parse(inputs(name).into_iter()).unwrap();
        assert_eq!(
            actual,
            StartupInputs {
                host_format: format,
                host_config: "/host.json".into(),
                host_config_sha256: Digest32::from_array([1; 32]),
                recovery_frontier: "/trusted/frontier.json".into(),
                recovery_trust: "/trusted/trust.json".into(),
                authbus: None,
                evidence_trust: None,
                objective_profile: None,
            }
        );
    }
}

#[test]
fn incomplete_legacy_duplicate_and_notes_startups_are_rejected() {
    let valid = inputs("cell-v2");
    let mut cases = vec![inputs("cell-v1"), valid[..6].to_vec(), valid[..8].to_vec()];
    let mut no_host = valid.clone();
    no_host.drain(2..4);
    cases.push(no_host);
    let mut missing_value = valid.clone();
    missing_value.pop();
    cases.push(missing_value);
    for extra in [
        vec!["--host-format", "cell-v2"],
        vec![
            "--evidence-recovery-frontier-trust-file",
            "/another/trust.json",
        ],
        vec!["--root-production-profile", "notes-organ-v1"],
        vec!["--authbus-trust-file", "/trust.json"],
        vec!["--objective-profile-file", "/objective.json"],
        vec!["--accept-unqualified-model", "true"],
    ] {
        let mut case = valid.clone();
        case.extend(extra.into_iter().map(OsString::from));
        cases.push(case);
    }
    for case in cases {
        assert!(StartupInputs::parse(case.into_iter()).is_err());
    }
}

#[test]
fn malformed_digest_and_untrusted_path_shapes_do_not_reach_an_owner() {
    use std::os::unix::ffi::OsStringExt;
    let mut cases = Vec::new();
    for value in [Digest32::ZERO.to_string(), "11".to_owned(), "g".repeat(64)] {
        let mut case = inputs("cell-v2");
        case[5] = value.into();
        cases.push(case);
    }
    for index in [3, 7, 9] {
        let mut case = inputs("cell-v2");
        case[index] = "relative.json".into();
        cases.push(case);
    }
    for index in [0, 1, 5] {
        let mut case = inputs("cell-v2");
        case[index] = OsString::from_vec(vec![0xff]);
        cases.push(case);
    }
    for case in cases {
        assert!(StartupInputs::parse(case.into_iter()).is_err());
    }
}

#[test]
fn omitted_host_format_preserves_the_reviewed_owner_v1_default() {
    let explicit = StartupInputs::parse(inputs("owner-v1").into_iter()).unwrap();
    let mut implicit = inputs("owner-v1");
    implicit.drain(..2);
    assert_eq!(
        StartupInputs::parse(implicit.into_iter()).unwrap(),
        explicit
    );
}
