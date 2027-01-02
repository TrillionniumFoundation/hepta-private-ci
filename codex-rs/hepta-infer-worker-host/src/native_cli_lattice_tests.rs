use super::*;
use crate::cli;

#[test]
fn lattice_profile_requires_explicit_pins_and_cannot_mix_provider_arguments() {
    let pin = Digest32::of_bytes(b"selected descriptor").to_string();
    let base = vec![
        "--profile",
        "hcsn-lattice-query",
        "--query-config",
        "/private/query.json",
        "--query-config-digest",
        &pin,
        "--state",
        "3",
    ]
    .into_iter()
    .map(str::to_owned)
    .collect::<Vec<_>>();
    assert!(matches!(
        cli::parse(base.clone()).expect("explicit profile"),
        cli::Invocation::Lattice(cli::LatticeCliOptions { state: 3, .. })
    ));
    for (flag, value) in [
        ("--model", "provider"),
        ("--profile", "native-app-server"),
        ("--state", "4"),
    ] {
        let mut args = base.clone();
        args.extend([flag.into(), value.into()]);
        assert!(cli::parse(args).is_err());
    }
    for state in ["9", "255", "-1", "1.0", "true"] {
        let mut args = base.clone();
        *args.last_mut().expect("state") = state.into();
        assert!(cli::parse(args).is_err());
    }
    let mut args = base;
    args.truncate(6);
    assert!(cli::parse(args).is_err());
}

#[test]
fn lattice_real_payload_selection_rejects_changed_or_aliased_bytes() {
    use std::os::unix::fs::symlink;
    let root = tempfile::tempdir().expect("directory");
    let bytes = include_bytes!("../../hepta-neuron/fixtures/hcsn-lattice-stopping-v1.json");
    let pin = Digest32::of_bytes(bytes);
    let path = root.path().join("head.json");
    std::fs::write(&path, bytes).expect("actual head");
    assert_eq!(
        read_pinned(&path, pin, 16_384).expect("selected bytes"),
        bytes
    );
    assert!(read_pinned(&path, pin, 100).is_err());
    assert!(read_pinned(&path, Digest32::ZERO, 16_384).is_err());
    let alias = root.path().join("alias.json");
    symlink(&path, &alias).expect("symlink");
    assert!(read_pinned(&alias, pin, 16_384).is_err());
    std::fs::write(&path, b"changed actual payload").expect("mutation");
    assert!(read_pinned(&path, pin, 16_384).is_err());
}

#[test]
fn stopping_comparison_has_fixed_initial_state_and_rejects_mixed_profiles() {
    let pin = Digest32::of_bytes(b"comparison descriptor").to_string();
    let args = [
        "--profile",
        "hcsn-stopping-comparison",
        "--query-config",
        "/private/query.json",
        "--query-config-digest",
        &pin,
    ]
    .into_iter()
    .map(str::to_owned)
    .collect::<Vec<_>>();
    assert!(matches!(
        cli::parse(args.clone()).expect("profile"),
        cli::Invocation::StoppingComparison(_)
    ));
    for extra in [
        ["--state", "3"],
        ["--profile", "hcsn-lattice-query"],
        ["--model", "provider"],
        ["--cost", "0"],
    ] {
        let mut changed = args.clone();
        changed.extend(extra.map(str::to_owned));
        assert!(cli::parse(changed).is_err());
    }
    assert!(cli::parse(args[..4].iter().cloned()).is_err());
}
